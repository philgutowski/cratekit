"""What a test reads of the live library around a rehearsal, and of the area it left (U1138).

Measured here, never by the code under test: the live database file set's bytes
hashed, every file under the live library state folder hashed, the rehearsal
areas' own root left out, and whether any area half is still on disk.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from cratekit.core import config


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def live(cfg: config.Config) -> dict[str, str]:
    """Every live database file and live library state file, by path, hashed."""
    database = Path(cfg.library.db_path)
    found = {
        str(one): _digest(one)
        for one in database.parent.iterdir()
        if one.is_file() and one.name.startswith(database.name)
    }
    state = config.library_state_dir(cfg)
    areas = state / "rehearsals"
    for one in sorted(state.rglob("*")):
        if one.is_file() and not one.is_relative_to(areas):
            found[str(one)] = _digest(one)
    return found


def areas_left(cfg: config.Config) -> list[str]:
    """Every rehearsal area half still on disk: a folder under either root, the
    proven verbs' records aside."""
    roots = (config.library_state_dir(cfg) / "rehearsals", config.state_path("rehearsals"))
    return sorted(
        str(one)
        for root in roots
        if root.is_dir()
        for one in root.iterdir()
        if one.is_dir() and one.name != "proven"
    )
