"""Which owned whole playlists three passes in a row listed and left (U1139).

A pass names each playlist taken with every track already owned and not yet
both marked and twinned (U1116), with the commands that finish it. One a
person leaves alone is offered again by every pass, so the list stops reading
as work. This record keeps, per playlist the pass lists, what it was listed
as (its job, whether marked, whether paired, its track count) and the passes
that listed it so in a row. From the fourth such pass it is named as left,
with no command, and the pass's owned step plans nothing for it; anything
about it changing, or a pass that no longer lists it, starts it over.

A PASS IS ITS RUN. A pass continued under the same run, or read again after
its landing, is the same pass and adds nothing.

NEVER IN THE WAY, AND IN DOUBT LISTED. A record that cannot be read leaves
every playlist listed with its commands, as before this unit; one that cannot
be written costs the count and nothing else. Nothing here raises.

INSTALLATION STATE, never on the music volume, kept per library by its volume.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cratekit.core import config

log = logging.getLogger(__name__)

#: The inventory entry this module owns.
STATE_KEY = "owned_left"
SCHEMA = 1
#: How many passes in a row list a playlist unchanged before it is named as left.
LEFT_AFTER = 3


def path_for() -> Path:
    """Where the record lives, through ``state_path`` so the inventory knows it."""
    return config.state_path(STATE_KEY)


def fingerprint(row: Mapping[str, Any]) -> list[Any]:
    """What a listed row is listed as; any change to it starts the count over."""
    return [str(row.get("job") or ""), bool(row.get("marked")), bool(row.get("paired")),
            int(row.get("tracks") or 0)]


@dataclass(frozen=True, slots=True)
class Split:
    """This pass's rows: those still offered their commands, and those left."""

    listed: tuple[dict[str, Any], ...]
    left: tuple[dict[str, Any], ...]
    #: Why the record could not be read or kept, or ``""``.
    trouble: str = ""


def _read() -> dict[str, Any] | None:
    """The whole record, an empty one when there is none, None when unreadable."""
    try:
        text = path_for().read_text(encoding="utf-8")
    except FileNotFoundError:
        return {"schema": SCHEMA, "libraries": {}}
    except (OSError, ValueError):
        return None
    try:
        record = json.loads(text)
    except ValueError:
        return None
    if (
        not isinstance(record, dict)
        or record.get("schema") != SCHEMA
        or not isinstance(record.get("libraries"), dict)
        or not all(isinstance(one, dict) for one in record["libraries"].values())
    ):
        return None
    return record


def _write(record: Mapping[str, Any]) -> None:
    target = path_for()
    config.mkdir_private(target.parent)
    payload = json.dumps(dict(record), indent=2, sort_keys=True) + "\n"
    config.atomic_write_bytes(payload.encode("utf-8"), target)


def _passes(entry: Any, now: list[Any], pass_key: str) -> list[str]:
    """The passes in a row that listed it as ``now``, this one included."""
    if not isinstance(entry, dict) or entry.get("fingerprint") != now:
        return [pass_key]
    before = [str(one) for one in entry.get("passes") or () if isinstance(one, str)]
    if pass_key in before:
        return before
    # Bounded: past LEFT_AFTER + 1 the answer is the same, so no more is kept.
    return [*before, pass_key][-(LEFT_AFTER + 1):]


def split(rows: Sequence[Mapping[str, Any]], *, library: str, pass_key: str) -> Split:
    """Split this pass's rows into listed and left, and keep the count. Never raises.

    ``rows`` is every playlist the pass would list. With no ``pass_key`` or no
    readable record, every row is listed and nothing is kept.
    """
    every = tuple(dict(row) for row in rows)
    if not pass_key:
        return Split(every, ())
    record = _read()
    if record is None:
        return Split(every, (), trouble=f"{path_for()} could not be read")
    kept = record["libraries"].get(library) or {}
    fresh: dict[str, dict[str, Any]] = {}
    listed: list[dict[str, Any]] = []
    left: list[dict[str, Any]] = []
    for row in every:
        identity = str(row.get("playlist") or "")
        now = fingerprint(row)
        passes = _passes(kept.get(identity), now, pass_key)
        fresh[identity] = {"fingerprint": now, "passes": passes}
        if len(passes) > LEFT_AFTER:
            left.append({**row, "commands": []})
        else:
            listed.append(row)
    # A PLAYLIST NO LONGER LISTED STARTS OVER, so only this pass's are kept.
    libraries = {**record["libraries"], library: fresh}
    if not fresh:
        libraries.pop(library, None)
    if libraries == record["libraries"]:
        return Split(tuple(listed), tuple(left))
    try:
        _write({"schema": SCHEMA, "libraries": libraries})
    except OSError as exc:
        log.warning("the owned left record could not be written: %s", exc)
        return Split(tuple(listed), tuple(left), trouble=f"{path_for()} could not be written")
    return Split(tuple(listed), tuple(left))


__all__ = ["LEFT_AFTER", "SCHEMA", "STATE_KEY", "Split", "fingerprint", "path_for", "split"]
