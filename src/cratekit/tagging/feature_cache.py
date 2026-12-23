"""The vectors ``crate tag measure`` has computed, one line per file (U1203).

A vector costs seconds and a library has thousands, so each is kept the moment it
is made: one JSON line, appended and synced, holding the file's path under the
library root, its size and change time, the recipe that made the vector, how long
it took, and the vector. A run that is stopped loses at most the one it was on.

A LINE IS READ ONLY WHILE IT STILL DESCRIBES ITS FILE. A file changed since, its
tags included, is computed again, since nothing cheaper can say its sound is the
same. The last line for a file wins. A line cut short by a stop does not parse
and is counted, never guessed at.

THE NUMBERS ARE KEPT AT HALF PRECISION, five kilobytes a track, and a new vector is
handed back as the line reads, so the run that computes one and the run that
finds it work from the same numbers.

Layer: modules. The one file it writes is the library's ``genre_feature_cache``.
"""

from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cratekit.core import config

if TYPE_CHECKING:  # pragma: no cover
    import numpy as np

#: The inventory entry this module owns.
STATE_KEY = "genre_feature_cache"


@dataclass(frozen=True, slots=True)
class Kept:
    """One file's vector, and the seconds it took to make."""

    vector: "np.ndarray"
    seconds: float


def _stamp(path: Path) -> list[int] | None:
    """What a file was when it was heard, or None when it cannot be asked."""
    try:
        found = path.stat()
    except OSError:
        return None
    return [found.st_size, found.st_mtime_ns]


def _decoded(text: str) -> "np.ndarray":
    import numpy as np

    return np.frombuffer(base64.b64decode(text, validate=True), dtype="<f2").astype(np.float64)


class Cache:
    """The kept vectors of one library made by one recipe, read once and added to."""

    def __init__(self, cfg: config.Config, recipe: str) -> None:
        self.path = config.state_path(STATE_KEY, cfg)
        self.root = Path(cfg.library.root)
        self.recipe = recipe
        #: Lines that could not be read, so their files are computed again.
        self.unreadable = 0
        self._lines: dict[str, tuple[list[int], str, float]] = {}
        if self.path.exists():
            with self.path.open("rb") as handle:
                for line in handle:
                    self._take(line)

    def _take(self, line: bytes) -> None:
        if not line.strip():
            return
        try:
            row: Any = json.loads(line)
            held = (list(row["stamp"]), str(row["vector"]), float(row["seconds"]))
            name, recipe = str(row["file"]), row["recipe"]
        except (ValueError, TypeError, KeyError):
            self.unreadable += 1
            return
        if recipe == self.recipe:
            self._lines[name] = held

    def _name(self, path: Path) -> str:
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return str(path)

    def get(self, path: Path) -> Kept | None:
        """The file's vector, or None when none is kept for the file as it is now."""
        held = self._lines.get(self._name(path))
        if held is None or held[0] != _stamp(path):
            return None
        try:
            return Kept(_decoded(held[1]), held[2])
        except ValueError:
            return None

    def put(self, path: Path, vector: "np.ndarray", seconds: float) -> Kept | None:
        """Keep one vector and hand it back as it reads, or None when the file went away."""
        import numpy as np

        stamp = _stamp(path)
        if stamp is None:
            return None
        packed = base64.b64encode(np.asarray(vector, dtype="<f2").tobytes()).decode("ascii")
        took = round(seconds, 3)
        name = self._name(path)
        line = json.dumps(
            {"file": name, "recipe": self.recipe, "stamp": stamp, "seconds": took, "vector": packed}
        ).encode()
        with config.exclusive_lock(self.path.with_name(self.path.name + ".lock")):
            if not self.path.exists():
                config.atomic_write_bytes(line + b"\n", self.path)
            else:
                lead = b"" if _ends_whole(self.path) else b"\n"
                config.append_durable_bytes(lead + line + b"\n", self.path)
        self._lines[name] = (stamp, packed, took)
        return Kept(_decoded(packed), took)


def _ends_whole(path: Path) -> bool:
    """Whether the file is empty or ends its last line, so a torn line stays one line."""
    with path.open("rb") as handle:
        if handle.seek(0, os.SEEK_END) == 0:
            return True
        handle.seek(-1, os.SEEK_END)
        return handle.read(1) == b"\n"


__all__ = ["Cache", "Kept", "STATE_KEY"]
