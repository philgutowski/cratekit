"""The waiting answers no pass writes anything for, kept so a status can count the rest (U1230).

A status opens no library, so what only the library can say, that a row is no longer
the track the phone was shown, is in a playlist of yours or has a file that cannot be
read, is kept here by each plan that read it (:func:`keep`), beside the answers, and read
back by :func:`unacted` with what the answers alone say (:func:`cratekit.swipe.answers.idle`).

WHAT A PLAN SAID HOLDS ONLY WHILE WHAT IT READ DOES. Each entry carries the row's
answers of its kind, the library's own files and the answer's file as the plan found
them, and one of these changed since puts the answer back in the count until a plan
reads it again: a track taken out of a keep folder, a file back in its place, an undo.
An answer that is finished (its row deleted, the value already carried) or whose row is
not the track the phone was shown STANDS whatever the library's files do, since any
write to the library would bring it back to a person who has nothing to do for it; only
a change of the row's answers, or a later plan, moves it.

A DESCRIPTION ONLY: read by the status and the lists a person reads, never by a plan, a
digest or a guard.

Layer: modules.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import NamedTuple

from cratekit.core import config
from cratekit.swipe import answers, store


class Left(NamedTuple):
    """Why one waiting answer is written nothing for, and whether that stands whatever the
    library's files do."""

    why: str
    stands: bool = False


def _found(path: Path) -> str:
    """One file as it is now, by its time and size, empty when it is not there."""
    try:
        seen = os.stat(path)
    except OSError:
        return ""
    return f"{seen.st_mtime_ns}:{seen.st_size}"


def library(cfg: config.Config) -> dict[str, str]:
    """What a plan reads beside the answers, as it is now: the database and its log, the
    active taxonomy, the vocal calibration and the keep folders."""
    database = config.state_path("rekordbox_db", cfg)
    return {
        "database": _found(database),
        "log": _found(database.with_name(f"{database.name}-wal")),
        "taxonomy": _found(config.state_path("taxonomy_active", cfg)),
        "calibration": _found(config.state_path("vocal_calibration", cfg)),
        "keep": json.dumps(list(cfg.library.keep_folders)),
    }


def _moved(then: Mapping[str, str], now: Mapping[str, str]) -> bool:
    """Whether anything there now differs from what a plan found. One gone is no change: a
    volume away says nothing of an answer, and a log is gone once the database holds it."""
    return any(held and held != then.get(name, "") for name, held in now.items())


def _beside(rows: Iterable[answers.Recorded]) -> dict[tuple[str, str], str]:
    """Each row's answers of one kind and their states, a like, a dislike, a favourite, a skip
    and an undo as one kind, since each may stand over another."""
    found: dict[tuple[str, str], list[str]] = {}
    for one in rows:
        found.setdefault(_group(one.answer), []).append(f"{one.arrival}:{one.state}")
    return {group: ",".join(sorted(told)) for group, told in found.items()}


def _group(answer: answers.Answer) -> tuple[str, str]:
    swipe = answer.kind in answers.SWIPES or answer.kind is answers.Kind.UNDO
    return answer.content_id, "swipe" if swipe else str(answer.kind)


def keep(
    held: store.AnswerStore, history: Iterable[answers.Recorded], left: Mapping[int, Left], *,
    read: Mapping[str, str], now: str,
) -> None:
    """Keep what one plan would write nothing for, in place of what a plan before said of the
    same answers. ``history`` is every answer the plan was made over, and one it did not read
    keeps what was said of it; ``read`` is :func:`library` from before the plan was read."""
    rows = tuple(history)
    beside = _beside(rows)
    library_read = json.dumps(dict(read), sort_keys=True)
    with held.immediate() as conn:
        conn.executemany("DELETE FROM left_waiting WHERE arrival = ?", [(one.arrival,) for one in rows])
        conn.executemany(
            "INSERT OR REPLACE INTO left_waiting (arrival, why, stands, beside, library, file, read_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    one.arrival, left[one.arrival].why, int(left[one.arrival].stands),
                    beside[_group(one.answer)], library_read, _found(Path(one.answer.location.strip())),
                    now,
                )
                for one in rows if one.arrival in left
            ],
        )


def carry(held: store.AnswerStore, before: Mapping[str, str], after: Mapping[str, str]) -> None:
    """Read what was said of the library as it was just before a pass wrote as said of the
    library that pass left: the pass wrote its own plan and nothing else."""
    with held.immediate() as conn:
        conn.execute(
            "UPDATE left_waiting SET library = ? WHERE library = ?",
            (json.dumps(dict(after), sort_keys=True), json.dumps(dict(before), sort_keys=True)),
        )


def unacted(conn: sqlite3.Connection, cfg: config.Config) -> dict[int, str]:
    """Each waiting answer a pass would write nothing for, and why, off any connection to the
    store, one that cannot write included."""
    rows = store.beside_waiting(conn)
    found = answers.idle(rows)
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'left_waiting'").fetchone() is None:
        # A store an earlier build made and this one has not opened to write: no plan has said.
        return found
    said = {int(row["arrival"]): row for row in conn.execute("SELECT * FROM left_waiting")}
    asked = [
        one for one in rows
        if one.state is answers.State.WAITING and one.arrival in said and one.arrival not in found
    ]
    if not asked:
        return found
    beside, now = _beside(rows), library(cfg)
    for one in asked:
        row = said[one.arrival]
        if row["beside"] != beside[_group(one.answer)]:
            continue
        if not row["stands"] and (
            _moved(json.loads(row["library"]), now)
            or _moved({"file": row["file"]}, {"file": _found(Path(one.answer.location.strip()))})
        ):
            continue
        found[one.arrival] = str(row["why"])
    return found


__all__ = ["Left", "carry", "keep", "library", "unacted"]
