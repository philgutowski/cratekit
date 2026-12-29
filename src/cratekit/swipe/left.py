"""The waiting answers no pass writes anything for, kept so a status can count the rest (U1230).

A status opens no library, so what only the library can say, that a row is no longer
the track the phone was shown, is in a playlist of yours or has a file that cannot be
read, is kept here by each plan that read it (:func:`keep`), beside the answers, and read
back by :func:`unacted` with what the answers alone say (:func:`cratekit.swipe.answers.idle`).

WHAT A PLAN SAID HOLDS ONLY WHILE WHAT IT RESTS ON DOES. Each entry carries the row's
answers of its kind and the one or few facts its reason rests on (:attr:`Left.rests`), as
the plan found them, and one of these changed since puts the answer back in the count
until a plan reads it again: a track taken out of a keep folder, a file back in its place,
an undo. A reason rests on no more than could change it, since any more would hand a
person an answer with nothing to do for it: a file holding several genres rests on that
file, never on the database. An answer that is finished (its row deleted, the value
already carried), or whose row is not the track the phone was shown, rests on the answers
alone, so only a later plan or a change of those moves it.

A DESCRIPTION ONLY: read by the status and the lists a person reads, never by a plan, a
digest or a guard.

Layer: modules.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import NamedTuple

from cratekit.core import config, locations
from cratekit.swipe import answers, store

#: What a reason can rest on beside the row's answers: the rekordbox database and its log,
#: the active taxonomy, the routing tree's record and the vocal calibration, the answer's
#: file, the keep folders, and what a dislike may do, by the settings and its phone's cap.
DATABASE, TAXONOMY, TREE, FILE, KEEP, RULE = "database", "taxonomy", "tree", "file", "keep", "rule"
EVERYTHING: frozenset[str] = frozenset({DATABASE, TAXONOMY, TREE, FILE, KEEP, RULE})


class Left(NamedTuple):
    """Why one waiting answer is written nothing for, and what that rests on."""

    why: str
    rests: frozenset[str] = frozenset()


def _found(*paths: Path) -> str:
    """The files as they are now, by time and size, empty when none is there."""
    told = []
    for path in paths:
        try:
            seen = os.stat(path)
        except OSError:
            continue
        told.append(f"{path.name}:{seen.st_mtime_ns}:{seen.st_size}")
    return " ".join(told)


def facts(conn: sqlite3.Connection, cfg: config.Config) -> Callable[[answers.Answer], dict[str, str]]:
    """What a reason can rest on, read now, and for each answer with its own file and cap."""
    database = config.state_path("rekordbox_db", cfg)
    shared = {
        DATABASE: _found(database, database.with_name(f"{database.name}-wal")),
        TAXONOMY: _found(config.state_path("taxonomy_active", cfg)),
        TREE: _found(config.state_path("tree_registry", cfg), config.state_path("vocal_calibration", cfg)),
        KEEP: json.dumps(list(cfg.library.keep_folders)),
    }
    caps = {str(row[0]): str(row[1]) for row in conn.execute("SELECT phone, cap FROM phones")}
    rules = locations.prefix_rules(cfg.resolved_prefix_map())

    def of(answer: answers.Answer) -> dict[str, str]:
        path = locations.resolve_recorded_path(
            answer.location.strip(), root=cfg.library.root, prefix_map=rules).path
        return {
            **shared,
            FILE: "" if path is None else _found(Path(path)),
            RULE: f"{cfg.swipe.dislike} {caps.get(answer.phone, '')}",
        }

    return of


def _beside(rows: Iterable[answers.Recorded]) -> dict[tuple[str, str], dict[str, str]]:
    """Each row's answers of one kind and their states, a like, a dislike, a favourite, a skip
    and an undo as one kind, since each may stand over another."""
    found: dict[tuple[str, str], dict[str, str]] = {}
    for one in rows:
        found.setdefault(_group(one.answer), {})[str(one.arrival)] = str(one.state)
    return found


def _group(answer: answers.Answer) -> tuple[str, str]:
    swipe = answer.kind in answers.SWIPES or answer.kind is answers.Kind.UNDO
    return answer.content_id, "swipe" if swipe else str(answer.kind)


def keep(
    held: store.AnswerStore, history: Iterable[answers.Recorded], left: Mapping[int, Left], *,
    read: Callable[[answers.Answer], dict[str, str]], now: str,
) -> None:
    """Keep what one plan would write nothing for, in place of what a plan before said of the
    same answers. ``history`` is every answer the plan was made over, and one it did not read
    keeps what was said of it; ``read`` is :func:`facts` from before the plan was read."""
    rows = tuple(history)
    beside = _beside(rows)
    with held.immediate() as conn:
        conn.executemany("DELETE FROM left_waiting WHERE arrival = ?", [(one.arrival,) for one in rows])
        for one in rows:
            said = left.get(one.arrival)
            if said is None:
                continue
            found = read(one.answer)
            conn.execute(
                "INSERT OR REPLACE INTO left_waiting (arrival, why, beside, rests, read_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (one.arrival, said.why, json.dumps(beside[_group(one.answer)], sort_keys=True),
                 json.dumps({name: found[name] for name in sorted(said.rests)}), now),
            )


def standing(conn: sqlite3.Connection, cfg: config.Config) -> dict[int, str]:
    """Each waiting answer a plan said it would write nothing for, and why, where everything
    that rests on is as that plan found it."""
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'left_waiting'").fetchone() is None:
        # A store an earlier build made and this one has not opened to write: no plan has said.
        return {}
    said = {int(row["arrival"]): row for row in conn.execute("SELECT * FROM left_waiting")}
    if not said:
        return {}
    rows = store.beside_waiting(conn)
    beside, now = _beside(rows), facts(conn, cfg)
    return {
        one.arrival: str(said[one.arrival]["why"])
        for one in rows
        if one.state is answers.State.WAITING and one.arrival in said
        and json.loads(said[one.arrival]["beside"]) == beside[_group(one.answer)]
        and not _moved(json.loads(said[one.arrival]["rests"]), now(one.answer))
    }


def _moved(then: Mapping[str, str], now: Mapping[str, str]) -> bool:
    """Whether anything a reason rests on now differs from what the plan found. One gone is no
    change, since a volume away says nothing of an answer."""
    return any(now[name] and now[name] != held for name, held in then.items())


def carry(held: store.AnswerStore, cfg: config.Config, arrivals: Iterable[int]) -> None:
    """After a pass wrote its own plan, read ``arrivals``, what was :func:`standing` just before
    it, as said of the library and the answers that pass left. A row another answer reached
    meanwhile is not, so an undo made during the pass is still seen."""
    rows = store.beside_waiting(held.conn)
    wanted = frozenset(arrivals)
    beside, now = _beside(rows), facts(held.conn, cfg)
    with held.immediate() as conn:
        said = {int(row["arrival"]): row for row in conn.execute("SELECT * FROM left_waiting")}
        for one in rows:
            if one.arrival not in wanted or one.arrival not in said:
                continue
            found, told = now(one.answer), beside[_group(one.answer)]
            if json.loads(said[one.arrival]["beside"]).keys() != told.keys():
                continue
            conn.execute(
                "UPDATE left_waiting SET beside = ?, rests = ? WHERE arrival = ?",
                (json.dumps(told, sort_keys=True),
                 json.dumps({name: found[name] for name in json.loads(said[one.arrival]["rests"])}),
                 one.arrival),
            )


def unacted(conn: sqlite3.Connection, cfg: config.Config) -> dict[int, str]:
    """Each waiting answer a pass would write nothing for, and why, off any connection to the
    store, one that cannot write included: what the answers alone say
    (:func:`cratekit.swipe.answers.idle`), then what the last plan said that still holds."""
    return {**standing(conn, cfg), **answers.idle(store.beside_waiting(conn))}


__all__ = [
    "DATABASE", "EVERYTHING", "FILE", "KEEP", "Left", "RULE", "TAXONOMY", "TREE", "carry", "facts",
    "keep", "standing", "unacted",
]
