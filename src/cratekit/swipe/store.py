"""The library's record of what each phone answered: kept whole, never rewritten.

One SQLite store in the declared ``swipe_answers`` directory, opened through
``core.private_store`` (by way of ``core.review``) on the review queue's
pragmas: owner only, ``synchronous=FULL``, every write one immediate
transaction, so a batch is recorded whole or not at all. An answer's row is never
deleted and its answer never edited; a pairing code's row is (U993). A state
moves from ``waiting`` only: through :func:`settle` or, for a whole ``swipe
apply`` pass, :func:`settle_pass`, the functions an applier calls, or by an
undo retracting a waiting swipe, all passing the same guard.

Layer: modules. It opens no rekordbox database and writes nothing outside its
own directory.
"""

from __future__ import annotations

import errno
import os
import sqlite3
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from cratekit.core import config
from cratekit.core.cause import refuse
from cratekit.core.review import ReviewStore
from cratekit.favorites import people as whose
from cratekit.swipe import deck, rules
from cratekit.swipe.answers import SWIPES, Answer, Kind, Latest, Recorded, State, latest

#: The store's schema. A cross version read refuses rather than guessing.
SCHEMA_VERSION = 1

#: The database inside the declared ``swipe_answers`` directory, which holds the
#: write ahead sidecars beside it.
STORE_FILENAME = "answers.db"

_ORIGIN = ("swipe", "store")

_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS swipe_schema (version INTEGER NOT NULL)",
    """
    CREATE TABLE IF NOT EXISTS answers (
        arrival INTEGER PRIMARY KEY AUTOINCREMENT,
        phone TEXT NOT NULL,
        answer_id TEXT NOT NULL,
        content_id TEXT NOT NULL,
        artist TEXT NOT NULL,
        title TEXT NOT NULL,
        location TEXT NOT NULL,
        kind TEXT NOT NULL,
        value TEXT NOT NULL,
        phone_time TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        state TEXT NOT NULL,
        reason TEXT NOT NULL DEFAULT '',
        retracts INTEGER REFERENCES answers (arrival),
        undone_by INTEGER REFERENCES answers (arrival),
        UNIQUE (phone, answer_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS answers_by_row ON answers (content_id)",
    # U986. What was last dealt to each phone, beside the answers. Additive, so a
    # store U985 made gains it on open and keeps schema 1.
    """
    CREATE TABLE IF NOT EXISTS dealt (
        phone TEXT NOT NULL,
        content_id TEXT NOT NULL,
        dealt_at TEXT NOT NULL,
        after_arrival INTEGER NOT NULL,
        PRIMARY KEY (phone, content_id)
    )
    """,
    # U993. The paired phones, each token kept only as its SHA-256, and the
    # pairing codes, each kept only as its digest. Additive, as ``dealt`` is.
    """
    CREATE TABLE IF NOT EXISTS phones (
        phone TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        token_hash TEXT NOT NULL UNIQUE,
        paired_at TEXT NOT NULL,
        revoked_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS pair_codes (
        code_hash TEXT PRIMARY KEY,
        made_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        used TEXT,
        tries INTEGER NOT NULL DEFAULT 0
    )
    """,
    # U991. Each version a dislike took out of the collection, to come off the
    # account's playlists (U1001). Additive, so the store keeps schema 1.
    """
    CREATE TABLE IF NOT EXISTS off_account (
        arrival INTEGER PRIMARY KEY REFERENCES answers (arrival),
        content_id TEXT NOT NULL,
        artist TEXT NOT NULL,
        title TEXT NOT NULL,
        location TEXT NOT NULL,
        session_id TEXT NOT NULL,
        recorded_at TEXT NOT NULL
    )
    """,
    # U1002. Each of those versions that was a favourite when it left, whose
    # heart comes off the account too. Additive: a version recorded before it
    # has no row here, so it reads as no favourite and its heart stays.
    """
    CREATE TABLE IF NOT EXISTS off_account_favourite (
        arrival INTEGER PRIMARY KEY REFERENCES off_account (arrival)
    )
    """,
    # U994. Who applied each applied answer, on which run and when, written in
    # the transaction that moves it; and each unattended run, applied or
    # waiting with its reason. Additive, so the store keeps schema 1.
    """
    CREATE TABLE IF NOT EXISTS applied_by (
        arrival INTEGER PRIMARY KEY REFERENCES answers (arrival),
        run_id TEXT NOT NULL,
        actor TEXT NOT NULL,
        applied_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS unattended_runs (
        number INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        outcome TEXT NOT NULL,
        reason TEXT NOT NULL,
        message TEXT NOT NULL,
        started_at TEXT NOT NULL,
        ended_at TEXT NOT NULL
    )
    """,
    # U1235. What each unattended run that waited over the removal limit would have
    # removed, null when it could not be counted, and the limit it was held to.
    # Additive, and read only for a run kept as waiting on that limit.
    """
    CREATE TABLE IF NOT EXISTS unattended_removals (
        number INTEGER PRIMARY KEY REFERENCES unattended_runs (number),
        removals INTEGER,
        allowed INTEGER NOT NULL
    )
    """,
    # U1003. Each playlist Cratekit made to mirror the answers, by role and row,
    # never by name. Additive, so the store keeps schema 1.
    """
    CREATE TABLE IF NOT EXISTS swipe_playlists (
        role TEXT NOT NULL,
        playlist_id TEXT NOT NULL,
        made_at TEXT NOT NULL,
        PRIMARY KEY (role, playlist_id)
    )
    """,
    # U1066. Whose favourite each row is: general, phil or lisa, one row each,
    # kept when a pass places a favourite, so its colour can always be told again.
    # Add only, like the favourites. Additive, so the store keeps schema 1.
    """
    CREATE TABLE IF NOT EXISTS favourite_people (
        content_id TEXT NOT NULL,
        person TEXT NOT NULL,
        arrival INTEGER NOT NULL REFERENCES answers (arrival),
        recorded_at TEXT NOT NULL,
        PRIMARY KEY (content_id, person)
    )
    """,
    # U1230. Each answer the last plan that read it would write nothing for, and why, so
    # the status counts what a review can act on without opening the library
    # (cratekit.swipe.left).
    # Additive, so the store keeps schema 1.
    """
    CREATE TABLE IF NOT EXISTS left_waiting (
        arrival INTEGER PRIMARY KEY REFERENCES answers (arrival),
        why TEXT NOT NULL,
        stands INTEGER NOT NULL,
        beside TEXT NOT NULL,
        library TEXT NOT NULL,
        file TEXT NOT NULL,
        read_at TEXT NOT NULL
    )
    """,
)

#: U1003. Columns added to a table an earlier build made, so the store keeps
#: schema 1: each phone's cap, and the cap a pairing code carries to its phone.
#: A row from before reads NULL, which a phone reads as ``mark``. U1066: each
#: phone's person, and the person a code carries; NULL is nobody, a general favourite.
#: U1187 adds ``phones.landing``: ``on`` once the Mac turns landing approval on for a
#: phone, empty for every other, a phone paired before it included, so it is off.
_COLUMNS = (
    ("phones", "cap"), ("pair_codes", "cap"), ("phones", "person"), ("pair_codes", "person"),
    ("phones", "landing"),
)

#: What a reply says of each answer in a batch.
RECORDED = "recorded"
ALREADY_RECORDED = "already recorded"
UNDONE = "undone"
NOT_UNDONE = "not undone"

#: The reason an answer of a revoked phone is kept: one waiting at the revoke,
#: or one recorded after it by ``swipe record`` (R-2270).
REVOKED = "its phone was revoked before it was applied"
#: The reason an undo that retracted nothing gives, and a retracted swipe's.
NOTHING_TO_UNDO = "this phone had no swipe on the row to undo"
UNDONE_ON_PHONE = "undone on the phone"
#: The reason a swipe gives that arrived after the undo its phone made later.
UNDONE_BEFORE_ARRIVAL = "undone on the phone before it arrived"


def _own_only(path: Path) -> None:
    """Owner only, absence tolerated: the answers are one person's judgment."""
    if not hasattr(os, "chmod"):  # pragma: no cover - platforms without POSIX modes
        return
    try:
        os.chmod(path, config.PRIVATE_FILE_MODE)
    except OSError as exc:
        if exc.errno == errno.ENOENT:
            return
        raise refuse(
            "swipe-store-unusable",
            f"{path.name} could not be made owner only ({exc.strerror}), so what "
            f"this library's phones answered would be readable by any account here",
            steps=("put the library on a filesystem that carries POSIX modes",),
            origin=_ORIGIN, detail={"path": str(path)},
        ) from exc


class AnswerStore(ReviewStore):
    """The connection to the answers, on the review queue's pragmas.

    A ``ReviewStore`` by inheritance only for its ``core.private_store`` base,
    reached through ``core.review`` because that is the core interface feature
    packages may cross into; it keeps its own refusal for a mode it cannot set.
    """

    _own_only = staticmethod(_own_only)


def store_path(cfg: config.Config) -> Path:
    """The database, inside the declared directory. Resolved, never composed."""
    return config.state_path("swipe_answers", cfg) / STORE_FILENAME


def open_store(cfg: config.Config | None = None, *, path: Path | None = None) -> AnswerStore:
    """Open, and create if needed, the store, its directory made private."""
    resolved = path or store_path(cfg or config.load())
    config.mkdir_private(resolved.parent)
    store = AnswerStore(resolved)
    try:
        _initialize(store)
    except BaseException:
        store.close()
        raise
    return store


def _initialize(store: AnswerStore) -> None:
    with store.immediate() as conn:
        for statement in _SCHEMA:
            conn.execute(statement)
        for table, column in _COLUMNS:
            if column not in {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
        row = conn.execute("SELECT version FROM swipe_schema").fetchone()
        if row is None:
            conn.execute("INSERT INTO swipe_schema (version) VALUES (?)", (SCHEMA_VERSION,))
            return
    found = int(row["version"])
    if found != SCHEMA_VERSION:
        raise refuse(
            "swipe-store-unusable",
            f"the answers were written at schema {found} and this build reads "
            f"{SCHEMA_VERSION}; reading an answer across versions refuses rather "
            f"than guessing what the other version meant",
            steps=("run the version of Cratekit that wrote them",),
            origin=_ORIGIN, detail={"found": found, "expected": SCHEMA_VERSION},
        )


@dataclass(frozen=True, slots=True)
class Reply:
    """What recording said of one answer, for the phone to read back."""

    phone: str
    answer_id: str
    outcome: str
    detail: str = ""

    def to_json(self) -> dict[str, str]:
        return {"phone": self.phone, "id": self.answer_id, "outcome": self.outcome,
                "detail": self.detail}


def _recorded(row: sqlite3.Row) -> Recorded:
    return Recorded(
        arrival=int(row["arrival"]),
        answer=Answer(
            phone=row["phone"], answer_id=row["answer_id"], content_id=row["content_id"],
            artist=row["artist"], title=row["title"], location=row["location"],
            kind=Kind(row["kind"]), value=row["value"], phone_time=row["phone_time"],
        ),
        state=State(row["state"]),
        reason=row["reason"],
        retracts=row["retracts"],
        undone_by=row["undone_by"],
    )


def history(store: AnswerStore, *, state: State | None = None) -> tuple[Recorded, ...]:
    """Every answer in arrival order, or those in one state."""
    if state is None:
        rows = store.conn.execute("SELECT * FROM answers ORDER BY arrival")
    else:
        rows = store.conn.execute(
            "SELECT * FROM answers WHERE state = ? ORDER BY arrival", (str(state),))
    return tuple(_recorded(row) for row in rows)


def phone_history(store: AnswerStore, phone: str, limit: int) -> tuple[Recorded, ...]:
    """One phone's answers, the latest arrival first, at most ``limit`` (U993)."""
    rows = store.conn.execute(
        "SELECT * FROM answers WHERE phone = ? ORDER BY arrival DESC LIMIT ?", (phone, limit))
    return tuple(_recorded(row) for row in rows)


def standing(store: AnswerStore) -> dict[str, Latest]:
    """Per row, the answers that stand, by decision 10."""
    return latest(history(store))


_SWIPE_KINDS = tuple(sorted(str(kind) for kind in SWIPES))
_IN_SWIPES = f"({','.join('?' * len(_SWIPE_KINDS))})"


def _undo_target(conn: sqlite3.Connection, answer: Answer) -> sqlite3.Row | None:
    """This phone's last swipe on the row, made no later than the undo, that no
    undo has taken back. A swipe made after the undo is never its target."""
    return conn.execute(
        f"""
        SELECT * FROM answers AS a
        WHERE a.phone = ? AND a.content_id = ? AND a.kind IN {_IN_SWIPES}
          AND a.phone_time <= ? AND a.undone_by IS NULL
          AND NOT EXISTS (SELECT 1 FROM answers AS u WHERE u.retracts = a.arrival)
        ORDER BY a.phone_time DESC, a.arrival DESC LIMIT 1
        """,
        (answer.phone, answer.content_id, *_SWIPE_KINDS, answer.phone_time),
    ).fetchone()


def _early_undo(conn: sqlite3.Connection, answer: Answer) -> sqlite3.Row | None:
    """An undo this phone made strictly after this swipe that arrived first and found
    nothing to take back, with no other swipe of the phone's between the two.
    The swipe a delayed delivery brings is the one the person undid."""
    return conn.execute(
        f"""
        SELECT * FROM answers AS u
        WHERE u.phone = ? AND u.content_id = ? AND u.kind = ? AND u.phone_time > ?
          AND u.retracts IS NULL AND u.reason = ?
          AND NOT EXISTS (SELECT 1 FROM answers AS t WHERE t.undone_by = u.arrival)
          AND NOT EXISTS (
            SELECT 1 FROM answers AS s
            WHERE s.phone = u.phone AND s.content_id = u.content_id AND s.kind IN {_IN_SWIPES}
              AND s.phone_time > ? AND s.phone_time <= u.phone_time)
        ORDER BY u.phone_time ASC, u.arrival ASC LIMIT 1
        """,
        (answer.phone, answer.content_id, str(Kind.UNDO), answer.phone_time, NOTHING_TO_UNDO,
         *_SWIPE_KINDS, answer.phone_time),
    ).fetchone()


def _insert(conn: sqlite3.Connection, answer: Answer, *, state: State, reason: str,
            retracts: int | None, now: str, undone_by: int | None = None) -> int:
    cursor = conn.execute(
        """
        INSERT INTO answers (phone, answer_id, content_id, artist, title, location, kind,
                             value, phone_time, recorded_at, state, reason, retracts,
                             undone_by)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (answer.phone, answer.answer_id, answer.content_id, answer.artist, answer.title,
         answer.location, str(answer.kind), answer.value, answer.phone_time, now,
         str(state), reason, retracts, undone_by),
    )
    return int(cursor.lastrowid)


def _same(row: sqlite3.Row, answer: Answer) -> bool:
    return all(row[field] == value for field, value in answer.content().items())


def record(store: AnswerStore, answers: Sequence[Answer], *, now: str) -> tuple[Reply, ...]:
    """Record a parsed batch in one transaction, and say what became of each answer.

    The batch is taken in the phones' time order, so an undo meets the swipes
    made before it. An answer whose ``(phone, id)`` is already held is recorded
    once: the reply says so, with what became of it. The same id naming a
    different answer refuses the batch whole. An undo retracts that phone's last
    swipe on the row made before it, while it waits, moving it to ``no effect``
    by :func:`settle`'s guard; one already settled is not undone, and the reply
    says why. A swipe that arrives after the undo its phone made later is
    recorded as undone.
    """
    replies: dict[int, Reply] = {}
    order = sorted(range(len(answers)), key=lambda index: answers[index].phone_time)
    with store.immediate() as conn:
        for index in order:
            answer = answers[index]
            replies[index] = _record_one(conn, answer, now)
    return tuple(replies[index] for index in range(len(answers)))


def _record_one(conn: sqlite3.Connection, answer: Answer, now: str) -> Reply:
    """One answer, inside the batch's transaction."""
    held = conn.execute(
        "SELECT * FROM answers WHERE phone = ? AND answer_id = ?",
        (answer.phone, answer.answer_id),
    ).fetchone()
    if held is not None:
        if not _same(held, answer):
            raise refuse(
                "swipe-batch-invalid",
                f"the id {answer.answer_id!r} from phone {answer.phone!r} already "
                f"names a different answer, so the whole batch was refused and "
                f"nothing in it was recorded",
                steps=("give each answer on a phone its own id",),
                origin=_ORIGIN, detail={"phone": answer.phone, "id": answer.answer_id},
            )
        # What became of it, so a resent undo still says whether it undid anything.
        return Reply(answer.phone, answer.answer_id, ALREADY_RECORDED, held["reason"])
    if answer.kind in SWIPES:
        early = _early_undo(conn, answer)
        if early is not None:
            _insert(conn, answer, state=State.NO_EFFECT, reason=UNDONE_BEFORE_ARRIVAL,
                    retracts=None, now=now, undone_by=int(early["arrival"]))
            return Reply(answer.phone, answer.answer_id, RECORDED, UNDONE_BEFORE_ARRIVAL)
    if answer.kind is not Kind.UNDO:
        if _revoked(conn, answer.phone):
            _insert(conn, answer, state=State.KEPT, reason=REVOKED, retracts=None, now=now)
            return Reply(answer.phone, answer.answer_id, RECORDED, REVOKED)
        _insert(conn, answer, state=State.WAITING, reason="", retracts=None, now=now)
        return Reply(answer.phone, answer.answer_id, RECORDED)
    target = _undo_target(conn, answer)
    if target is None:
        _insert(conn, answer, state=State.NO_EFFECT, reason=NOTHING_TO_UNDO,
                retracts=None, now=now)
        return Reply(answer.phone, answer.answer_id, NOT_UNDONE, NOTHING_TO_UNDO)
    if target["state"] != State.WAITING:
        why = (f"the swipe {target['answer_id']!r} is already {target['state']}, "
               f"and an answer already settled cannot be undone")
        _insert(conn, answer, state=State.NO_EFFECT, reason=why, retracts=None, now=now)
        return Reply(answer.phone, answer.answer_id, NOT_UNDONE, why)
    _insert(conn, answer, state=State.APPLIED,
            reason=f"retracted {target['answer_id']!r}",
            retracts=int(target["arrival"]), now=now)
    _move(conn, (int(target["arrival"]),), State.NO_EFFECT, UNDONE_ON_PHONE)
    return Reply(answer.phone, answer.answer_id, UNDONE, f"retracted {target['answer_id']!r}")


def _revoked(conn: sqlite3.Connection, phone: str) -> bool:
    """Whether ``phone`` is a paired phone since revoked (R-2270)."""
    row = conn.execute("SELECT revoked_at FROM phones WHERE phone = ?", (phone,)).fetchone()
    return row is not None and row["revoked_at"] is not None


def _move(conn: sqlite3.Connection, arrivals: Iterable[int], state: State, reason: str) -> None:
    """The one place a state changes, inside the caller's transaction."""
    wanted = tuple(dict.fromkeys(arrivals))
    if state is State.WAITING:
        raise ValueError("an answer is never moved back to waiting")
    if state in (State.KEPT, State.NO_EFFECT) and not reason.strip():
        raise ValueError(f"an answer moved to {state} says why")
    for arrival in wanted:
        row = conn.execute("SELECT state FROM answers WHERE arrival = ?", (arrival,)).fetchone()
        if row is None:
            raise refuse(
                "swipe-store-unusable", f"no answer arrived as {arrival}",
                steps=("read the answers again with `crate swipe verdicts`",),
                origin=_ORIGIN, detail={"arrival": arrival},
            )
        if row["state"] != State.WAITING:
            raise refuse(
                "swipe-store-unusable",
                f"answer {arrival} is already {row['state']}, and a settled answer is "
                f"never moved again",
                steps=("read the answers again with `crate swipe verdicts`",),
                origin=_ORIGIN, detail={"arrival": arrival, "state": row["state"]},
            )
    for arrival in wanted:
        conn.execute("UPDATE answers SET state = ?, reason = ? WHERE arrival = ?",
                     (str(state), reason.strip(), arrival))


def settle(store: AnswerStore, arrivals: Iterable[int], state: State, reason: str = "") -> None:
    """Move waiting answers to ``applied``, ``kept`` or ``no effect``, all or none.

    The function an applier moves a state through, beside :func:`settle_pass`. ``kept`` and ``no
    effect`` carry their reason; an answer already settled refuses the call.
    """
    with store.immediate() as conn:
        _move(conn, arrivals, State(state), reason)


def keep_waiting_of(conn: sqlite3.Connection, phone: str, reason: str) -> tuple[int, ...]:
    """Move every answer of ``phone`` still waiting to ``kept`` with ``reason`` (R-2270).

    Run inside the caller's transaction, as a revoke runs it, through the one
    guard every state change passes. Returns the arrivals it kept; an answer
    already settled, applied or not, is left as it is.
    """
    arrivals = tuple(
        int(row["arrival"]) for row in conn.execute(
            "SELECT arrival FROM answers WHERE phone = ? AND state = ? ORDER BY arrival",
            (phone, str(State.WAITING)))
    )
    _move(conn, arrivals, State.KEPT, reason)
    return arrivals


@dataclass(frozen=True, slots=True)
class OffAccount:
    """One version a dislike took out of the collection, to come off the account's playlists (U991).

    Written beside the answer's move to ``applied``, in one transaction, and
    read by the step of the sync pass that takes it off the account (U1001).
    ``session_id`` is the removal's record, which names every column of the row.
    """

    arrival: int
    content_id: str
    artist: str
    title: str
    location: str
    session_id: str
    #: U1002. Whether the row was a favourite when it left, read as ``sync favorites``
    #: reads one, so ``swipe unheart`` takes its heart off the account.
    favourite: bool = False


@dataclass(frozen=True, slots=True)
class AppliedBy:
    """Who applied one answer, on which run, and when (U994)."""

    run_id: str
    actor: str
    applied_at: str

    def to_json(self) -> dict[str, str]:
        return {"run": self.run_id, "actor": self.actor, "at": self.applied_at}


@dataclass(frozen=True, slots=True)
class UnattendedRun:
    """One run ``crate swipe serve`` started on its own: applied, nothing to apply, or
    waiting with its reason (U994)."""

    run_id: str = ""
    outcome: str = ""
    reason: str = ""
    message: str = ""
    started_at: str = ""
    ended_at: str = ""
    #: U1235. On a run that waited over the removal limit, the tracks its plan would
    #: remove, None when they could not be counted, and the limit; no limit otherwise.
    removals: int | None = None
    allowed: int | None = None


def settle_pass(
    store: AnswerStore,
    *,
    applied: Sequence[OffAccount],
    settled: Sequence[tuple[int, State, str]],
    now: str,
    by: tuple[str, str] | None = None,
    favoured: Sequence[tuple[int, str, Sequence[str]]] = (),
) -> tuple[int, ...]:
    """Settle one ``swipe apply`` pass in one transaction: each applied answer with its
    version's record, each other with its state and reason, so a stopped pass settles nothing.

    AN ANSWER NO LONGER WAITING IS LEFT AS IT IS and its arrival returned, since an
    undo may settle it while the pass runs; the pass then says what it did to that row.
    ``by``, the run and the actor that answered its gate, is kept beside each answer
    moved to applied, in the same transaction (U994). ``favoured``, each placed
    favourite's ``(arrival, content id, people)``, joins Cratekit's record of
    whose favourite the row is (U1066), in the same transaction, add only.
    """
    with store.immediate() as conn:
        asked = [one.arrival for one in applied] + [arrival for arrival, _state, _reason in settled]
        moved = tuple(
            arrival
            for arrival in asked
            if (row := conn.execute("SELECT state FROM answers WHERE arrival = ?", (arrival,)).fetchone())
            is not None
            and row["state"] != State.WAITING
        )
        applied = [one for one in applied if one.arrival not in moved]
        _move(conn, (one.arrival for one in applied), State.APPLIED, "")
        for arrival, state, reason in settled:
            if arrival not in moved:
                _move(conn, (arrival,), state, reason)
        conn.executemany(
            "INSERT INTO off_account (arrival, content_id, artist, title, location, session_id, "
            "recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (one.arrival, one.content_id, one.artist, one.title, one.location, one.session_id, now)
                for one in applied
            ],
        )
        conn.executemany(
            "INSERT INTO off_account_favourite (arrival) VALUES (?)",
            [(one.arrival,) for one in applied if one.favourite],
        )
        conn.executemany(
            "INSERT OR IGNORE INTO favourite_people (content_id, person, arrival, recorded_at) "
            "VALUES (?, ?, ?, ?)",
            [
                (str(content_id), person, arrival, now)
                for arrival, content_id, people in favoured
                if arrival not in moved
                for person in sorted(frozenset(people) & frozenset(whose.KINDS))
            ],
        )
        if by is not None:
            made = [one.arrival for one in applied] + [
                arrival for arrival, state, _reason in settled
                if state is State.APPLIED and arrival not in moved
            ]
            conn.executemany(
                "INSERT INTO applied_by (arrival, run_id, actor, applied_at) VALUES (?, ?, ?, ?)",
                [(arrival, by[0], by[1], now) for arrival in dict.fromkeys(made)],
            )
    return moved


def applied_by(store: AnswerStore) -> dict[int, AppliedBy]:
    """Who applied each answer that records it, by arrival (U994)."""
    rows = store.conn.execute("SELECT arrival, run_id, actor, applied_at FROM applied_by")
    return {
        int(row["arrival"]): AppliedBy(row["run_id"], row["actor"], row["applied_at"])
        for row in rows
    }


def beside_waiting(conn: sqlite3.Connection) -> tuple[Recorded, ...]:
    """Every answer of each row that has one waiting, in arrival order, off any connection to
    the store, one that cannot write included (U1230)."""
    rows = conn.execute(
        "SELECT * FROM answers WHERE content_id IN (SELECT content_id FROM answers WHERE state = ?) "
        "ORDER BY arrival", (str(State.WAITING),))
    return tuple(_recorded(row) for row in rows)


def record_run(store: AnswerStore, run: UnattendedRun) -> None:
    """Keep one unattended run, applied or waiting with its reason (U994)."""
    with store.immediate() as conn:
        made = conn.execute(
            "INSERT INTO unattended_runs (run_id, outcome, reason, message, started_at, ended_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (run.run_id, run.outcome, run.reason, run.message, run.started_at, run.ended_at),
        )
        if run.allowed is not None:
            conn.execute(
                "INSERT INTO unattended_removals (number, removals, allowed) VALUES (?, ?, ?)",
                (made.lastrowid, run.removals, run.allowed),
            )


def held_run(store: AnswerStore) -> str | None:
    """The latest run left at its gate for removing over the limit, or None (U1235).

    Whether it waits there still is the run's own record to say.
    """
    row = store.conn.execute(
        "SELECT r.run_id FROM unattended_runs r JOIN unattended_removals h ON h.number = r.number "
        "WHERE r.run_id != '' ORDER BY r.number DESC LIMIT 1"
    ).fetchone()
    return None if row is None else str(row["run_id"])


def last_run(store: AnswerStore) -> UnattendedRun | None:
    """The latest unattended run, or None before the first (U994)."""
    row = store.conn.execute(
        "SELECT * FROM unattended_runs ORDER BY number DESC LIMIT 1"
    ).fetchone()
    if row is None:
        return None
    return UnattendedRun(
        run_id=row["run_id"], outcome=row["outcome"], reason=row["reason"],
        message=row["message"], started_at=row["started_at"], ended_at=row["ended_at"],
    )


def off_account(store: AnswerStore) -> tuple[OffAccount, ...]:
    """Every version a dislike took out of the collection, in arrival order."""
    rows = store.conn.execute(
        "SELECT o.arrival, o.content_id, o.artist, o.title, o.location, o.session_id, "
        "f.arrival IS NOT NULL AS favourite FROM off_account o "
        "LEFT JOIN off_account_favourite f ON f.arrival = o.arrival ORDER BY o.arrival"
    )
    return tuple(
        OffAccount(
            arrival=int(row["arrival"]), content_id=row["content_id"], artist=row["artist"],
            title=row["title"], location=row["location"], session_id=row["session_id"],
            favourite=bool(row["favourite"]),
        )
        for row in rows
    )


def record_playlist(store: AnswerStore, role: str, playlist_id: str, *, now: str) -> None:
    """Record a playlist Cratekit made to mirror the answers (U1003)."""
    with store.immediate() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO swipe_playlists (role, playlist_id, made_at) VALUES (?, ?, ?)",
            (role, playlist_id, now),
        )


def recorded_playlists(conn: sqlite3.Connection) -> dict[str, tuple[str, ...]]:
    """Each role's playlists Cratekit recorded making (U1003), in the order made, off any
    connection to the store, one that cannot write included (U1132)."""
    found: dict[str, list[str]] = {}
    for row in conn.execute(
        "SELECT role, playlist_id FROM swipe_playlists ORDER BY role, made_at, playlist_id"
    ):
        found.setdefault(str(row[0]), []).append(str(row[1]))
    return {role: tuple(ids) for role, ids in found.items()}


def read_context(store: AnswerStore, cfg: config.Config) -> rules.Context:
    """What the rule reads besides the answers, as it stands now (U1003): the library's
    settings, every paired phone's cap, a phone paired before caps read as ``mark``, the
    playlists Cratekit recorded making, by role, and (U1066) each phone's person and the
    people the record says favourited each row."""
    caps = {
        row["phone"]: row["cap"] if row["cap"] in rules.CAPS else rules.UNRECORDED_CAP
        for row in store.conn.execute("SELECT phone, cap FROM phones")
    }
    people = {
        row["phone"]: row["person"]
        for row in store.conn.execute("SELECT phone, person FROM phones")
        if row["person"] in whose.PEOPLE
    }
    favoured: dict[str, list[str]] = {}
    for row in store.conn.execute(
        "SELECT content_id, person FROM favourite_people ORDER BY content_id, person"
    ):
        favoured.setdefault(row["content_id"], []).append(row["person"])
    return rules.Context(
        settings=rules.settings_of(cfg),
        caps=caps,
        playlists=recorded_playlists(store.conn),
        people=people,
        favoured={row: tuple(kinds) for row, kinds in favoured.items()},
    )


def _dealt(conn: sqlite3.Connection) -> tuple[deck.Dealt, ...]:
    return tuple(
        deck.Dealt(phone=row["phone"], content_id=row["content_id"],
                   dealt_at=row["dealt_at"], after_arrival=int(row["after_arrival"]))
        for row in conn.execute("SELECT * FROM dealt ORDER BY phone, content_id")
    )


def revoked_phones(conn: sqlite3.Connection) -> frozenset[str]:
    """Every phone revoked, whose deals and answers no longer split the work (U1058)."""
    return frozenset(
        row[0] for row in conn.execute("SELECT phone FROM phones WHERE revoked_at IS NOT NULL"))


def holding(conn: sqlite3.Connection, *, now: datetime, waits: deck.Waits) -> dict[str, frozenset[str]]:
    """The rows each phone not revoked holds in a deal it has not answered (U1058), off
    any connection to the store, one that cannot write included."""
    gone = revoked_phones(conn)
    history = tuple(_recorded(r) for r in conn.execute("SELECT * FROM answers ORDER BY arrival"))
    return deck.holding(history, (d for d in _dealt(conn) if d.phone not in gone), now=now, waits=waits)


def dealt(store: AnswerStore) -> tuple[deck.Dealt, ...]:
    """What was last dealt to each phone, one entry per phone and row."""
    return _dealt(store.conn)


def deal(
    store: AnswerStore, *, phone: str, rows: Iterable[str], now: datetime,
    waits: deck.Waits, count: int, seed: int, released: Iterable[str] = (),
    sort: str = deck.SHUFFLE, added: Mapping[str, str] | None = None,
    present: Callable[[str], bool] | None = None,
) -> tuple[list[str], int, dict[str, Latest]]:
    """Deal ``count`` rows to one phone and record them dealt, in one transaction.

    Returns the rows dealt in order, how many more the phone could be dealt now,
    and the answers standing per row. Read and record under one write lock, so
    two deals to one phone at once never deal a row twice.

    ``released`` names rows this phone let go unanswered (U1027), to make room
    for another source or from a deal a switch stopped (U1045): their record of being dealt to this phone is dropped first, so the
    unanswered hold no longer covers them and they may be dealt again at once.
    A row the phone answered keeps its wait, which its swipe holds, not this
    record; a row never dealt to this phone, or dealt to another, is untouched.

    ``sort`` and ``added`` are :func:`deck.order`'s (U1046).

    ``present`` is asked of each row as its turn comes, until the deal is full
    (U1229): one it refuses is passed over, neither dealt, recorded nor counted
    as left. The rows after the last one dealt are counted unasked, so what is
    left may count some it would refuse; a deal that came short asked them all.
    """
    let_go = sorted({str(content_id) for content_id in released})
    with store.immediate() as conn:
        conn.executemany("DELETE FROM dealt WHERE phone = ? AND content_id = ?",
                         [(phone, content_id) for content_id in let_go])
        held = tuple(_recorded(r) for r in conn.execute("SELECT * FROM answers ORDER BY arrival"))
        ordered = deck.order(rows, held, _dealt(conn), phone=phone, now=now, waits=waits,
                             seed=seed, sort=sort, added=added, revoked=revoked_phones(conn))
        chosen: list[str] = []
        passed = 0
        for content_id in ordered:
            if len(chosen) == count:
                break
            if present is None or present(content_id):
                chosen.append(content_id)
            else:
                passed += 1
        after = max((r.arrival for r in held), default=0)
        stamp = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        conn.executemany(
            "INSERT OR REPLACE INTO dealt (phone, content_id, dealt_at, after_arrival) "
            "VALUES (?, ?, ?, ?)",
            [(phone, content_id, stamp, after) for content_id in chosen],
        )
    return chosen, len(ordered) - len(chosen) - passed, latest(held)


__all__ = [
    "ALREADY_RECORDED", "NOTHING_TO_UNDO", "NOT_UNDONE", "RECORDED", "REVOKED", "SCHEMA_VERSION",
    "STORE_FILENAME", "UNDONE", "UNDONE_BEFORE_ARRIVAL", "UNDONE_ON_PHONE", "AnswerStore",
    "AppliedBy", "Reply", "UnattendedRun", "applied_by", "deal", "dealt", "history", "holding",
    "held_run", "keep_waiting_of", "last_run", "phone_history", "open_store", "read_context", "record",
    "record_playlist", "record_run", "recorded_playlists", "revoked_phones", "settle",
    "standing", "store_path",
]
