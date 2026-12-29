"""The one INBOX playlist an account playlist has, and what a landing adds to it (U1217).

ONE ACCOUNT PLAYLIST, ONE INBOX PLAYLIST. A later landing's tracks join the
playlist an earlier one made, in the account's order, rather than a second of
the name. THE FINDER HAS TWO HALVES, shared with any verb that asks which INBOX
playlists belong to one account playlist: :func:`recorded` reads the standing
landing records of every pass and answers each account identifier's playlists,
the earliest landed first; :func:`find` asks one open library which of them is
live, under INBOX or in Archive, and which it joins, given the folders
``rotate.places`` answers. NEVER BY NAME, and ``batch_name.records``, which
:func:`read` is handed, refuses a session record it cannot read, since that one
may name the playlist.

A LANDING TAKES NOTHING OFF. A track the account no longer lists keeps its
place after the listed ones, and one a person took off stays off: a row an
earlier job of the playlist listed and the playlist no longer holds is not
added back (``account_playlists.Earlier``). Where an earlier job cannot be read only the
files the landing brings are added, and the gate says so.

ONE A PERSON DELETED STAYS DELETED (:func:`deleted`): no later landing makes an
INBOX playlist for its account playlist again, unless it is asked for by name.
One Cratekit removed is not a person's, and there a landing makes a new one.

WHEN A PLAYLIST LANDED is read here once for the landing's order and the
rotation (:func:`raised`), so neither undoes the other.

Layer: modules. It opens no database and imports nothing of the landing, which
imports it: what joins and under which name are ``account_playlists.joining``'s
and ``batch_name.joined_name``'s to say.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from cratekit.core import rb_writer, session
from cratekit.core.cause import Remedy, refuse
from cratekit.intake import ingest
from cratekit.write import playlist_pair

#: What a landing's record says of a playlist it joined, beside the identifier
#: and name every entry carries: that it joined, the content rows it added, and
#: the last name Cratekit gave it when a person has renamed it since.
JOINED_KEY = "joined"
ADDED_KEY = "added"
GIVEN_KEY = "given"

#: The rows :data:`ADDED_KEY` names that the library held before the landing.
#: They only joined the playlist, so undoing the landing takes them off it and
#: never out of the collection.
OWNED_KEY = "owned"

#: What a landing's record says of each account playlist whose INBOX playlist a
#: person deleted: its account, its name and the rows it landed for it.
DELETED_KEY = "inbox_deleted"

#: What a landing's record says of each account playlist that lives in a working
#: folder, which gets no INBOX playlist (U1239): the same, where it lives, and as
#: :data:`OWNED_KEY` the rows listed that the library held already, so ``sync
#: pair`` finds every row its INBOX playlist would have held.
WORKING_KEY = "inbox_working"
LIVES_KEY = "lives"

#: What a merge's record says it removed: each group's ``pieces`` but its ``keep``.
#: The rotation records what it removes the same way (U1232), ``keep`` the
#: playlist that holds the tracks, or a group marked :data:`EXPIRED_KEY` and none.
MERGE_KEY = "inbox_merge"
EXPIRED_KEY = "expired"
#: The rows a piece the rotation removed held, so ``sync pair`` still finds them (U1232).
ROWS_KEY = "rows"

#: The verb that removed INBOX playlists for their age until U1120, recording no
#: identifier, so a row it removed then is known by when. Since U1232 it names each.
_ROTATED = "inbox-rotate"

#: ``crate intake unland``'s workflow, and where a removal's record and a
#: landing's name their rows, spelled here since their homes import this module.
_UNLANDED = "intake-unland"
_REMOVED_ROWS = "collection_removed"
_LANDED_ROWS = "collection_landed"

#: The verbs that put an older library back, after which a playlist not there
#: at all was never deleted by a person.
_RECOVERIES = frozenset(
    {"backup-restore", "capture-restore", "bare-metal-recovery", "tree-rebuild"}
)

#: Why a listed track is not added to a joined playlist, as a person reads it.
TAKEN_OFF = (
    "an earlier landing listed it and its INBOX playlist does not hold it, so it is read as "
    "taken off by hand and stays off"
)
EARLIER_UNREAD = (
    "what an earlier landing listed could not be read, so it is not added in case it was "
    "taken off by hand"
)

#: The landing records that still stand, :func:`account_playlists.mirrored`'s rule.
_STANDING = frozenset(
    {
        session.SessionState.AWAITING_IMPORT,
        session.SessionState.COMMITTED_UNVERIFIED,
        session.SessionState.CLOSED,
    }
)

_ORIGIN = ("intake.inbox_join",)


# ---------------------------------------------------------------------------
# The records half
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Recorded:
    """One INBOX playlist the landing records name for one account playlist."""

    playlist_id: str
    #: The last name Cratekit gave it, which a person's own name differs from.
    given: str
    #: When its first landing began, as the record stamps it.
    started: str
    #: Each landing's pass and job, oldest first, one of the two empty.
    landings: tuple[tuple[str, str], ...] = ()
    #: When its newest landing began.
    latest: str = ""


def _entries(
    records: Iterable[session.SessionRecord],
) -> Iterator[tuple[session.SessionRecord, Mapping[str, Any]]]:
    """Every account playlist a standing landing names by identifier, oldest landing first.

    An intake file's entry carries no identifier, so the bridge joins nothing.
    """
    for record in sorted(records, key=lambda one: (one.started, one.session_id)):
        if record.workflow != ingest.INTAKE_WORKFLOW or record.state not in _STANDING:
            continue
        for entry in record.detail.get(ingest.INBOX_PLAYLISTS_KEY) or ():
            if isinstance(entry, Mapping) and entry.get("id"):
                yield record, entry


def recorded(records: Iterable[session.SessionRecord]) -> dict[str, tuple[Recorded, ...]]:
    """Each account playlist's INBOX playlists by its identifier, the earliest landed first.

    An entry from before U128 names no account and is nobody's.
    """
    found: dict[str, dict[str, Recorded]] = {}
    for record, entry in _entries(records):
        account = str(entry.get(ingest.INBOX_ACCOUNT_KEY) or "")
        if not account:
            continue
        key = str(entry["id"])
        given = str(entry.get(GIVEN_KEY) or entry.get("name") or "")
        landing = (str(entry.get(ingest.INBOX_PASS_KEY) or ""), str(entry.get("job") or ""))
        held = found.setdefault(account, {})
        one = held.get(key)
        held[key] = (
            Recorded(key, given, record.started, (landing,), record.started)
            if one is None
            else replace(
                one, given=given, landings=(*one.landings, landing), latest=record.started
            )
        )
    return {account: tuple(held.values()) for account, held in found.items()}


def raised(records: Iterable[session.SessionRecord]) -> dict[str, datetime]:
    """When each joined playlist last gained tracks from a landing, by identifier, naive and local.

    THE ONE READING OF IT (U1217), for the order a landing puts INBOX in and
    for the rotation's order and age. A landing that only put a playlist in
    the account's order, or renamed it, added nothing and raises nothing.
    """
    found: dict[str, datetime] = {}
    for record, entry in _entries(records):
        moment = local_moment(record.started)
        if moment is not None and entry.get(JOINED_KEY) and entry.get(ADDED_KEY):
            found[str(entry["id"])] = moment
    return found


def outside(records: Iterable[session.SessionRecord]) -> dict[str, tuple[str, ...]]:
    """The rows standing landings brought each account playlist that no INBOX playlist holds.

    For one a person deleted (U1217) and one that lives in a working folder
    (U1239), so what finds a landed row by its INBOX playlist finds these too,
    and for one the rotation removed from the Archive (U1232).
    """
    records = list(records)
    found: dict[str, list[str]] = {}
    accounts = {
        str(entry["id"]): str(entry.get(ingest.INBOX_ACCOUNT_KEY) or "")
        for _record, entry in _entries(records)
    }
    for record in records:
        for group in _groups(record.detail.get(MERGE_KEY)) if record.workflow == _ROTATED else ():
            for piece in group["pieces"] or ():
                account = accounts.get(_identifier(piece))
                if account and isinstance(piece, Mapping):
                    found.setdefault(account, []).extend(str(one) for one in piece.get(ROWS_KEY) or ())
        if record.workflow != ingest.INTAKE_WORKFLOW or record.state not in _STANDING:
            continue
        for key in (DELETED_KEY, WORKING_KEY):
            for entry in record.detail.get(key) or ():
                account = str(entry.get(ingest.INBOX_ACCOUNT_KEY) or "") if isinstance(entry, Mapping) else ""
                if account:
                    rows = [*(entry.get(ADDED_KEY) or ()), *(entry.get(OWNED_KEY) or ())]
                    found.setdefault(account, []).extend(str(one) for one in rows)
    return {account: tuple(dict.fromkeys(rows)) for account, rows in found.items()}


def local_moment(stamp: str) -> datetime | None:
    """A record's start as a playlist row's creation time reads, naive and local."""
    try:
        moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return moment.astimezone().replace(tzinfo=None) if moment.tzinfo is not None else moment


@dataclass(frozen=True, slots=True)
class Removals:
    """What the session records say Cratekit itself removed, for :func:`deleted`."""

    #: Each playlist a merge removed, its tracks in the one it kept, or the rotation did (U1232).
    merged: frozenset[str] = frozenset()
    #: When each rotation ran, begun and ended.
    rotated: tuple[tuple[datetime, datetime], ...] = ()
    #: Each playlist every landing of which was undone, row by row.
    undone: frozenset[str] = frozenset()
    #: When each session that put an older library back began.
    recovered: tuple[datetime, ...] = ()
    #: Whether a merge's record cannot be read, so nothing is proved deleted.
    unread: bool = False


def _groups(node: Any) -> Iterator[Mapping[str, Any]]:
    """Each group a merge recorded, wherever in its detail it sits."""
    if isinstance(node, Mapping):
        if "keep" in node and "pieces" in node:
            yield node
            return
        node = list(node.values())
    if isinstance(node, (list, tuple)):
        for one in node:
            yield from _groups(one)


def _identifier(one: Any) -> str:
    if isinstance(one, Mapping):
        one = one.get("id") or one.get("playlist_id")
    return str(one) if isinstance(one, (str, int)) and not isinstance(one, bool) else ""


def _row_ids(record: session.SessionRecord, key: str) -> frozenset[str]:
    """The content ids a landing's or a removal's record names under ``key``."""
    held = record.detail.get(key)
    rows = held.get("rows") if isinstance(held, Mapping) else None
    return frozenset(
        str(row["content_id"]) for row in rows or ()
        if isinstance(row, Mapping) and row.get("content_id")
    )


def _undone(records: Sequence[session.SessionRecord]) -> frozenset[str]:
    """Each playlist whose every landing ``crate intake unland`` took back whole."""
    taken = frozenset().union(
        *(
            _row_ids(one, _REMOVED_ROWS) for one in records
            if one.workflow == _UNLANDED and one.state in _STANDING
        )
    )
    found: set[str] = set()
    kept: set[str] = set()
    for record, entry in _entries(records):
        made = _row_ids(record, _LANDED_ROWS)
        (found if made and made <= taken else kept).add(str(entry["id"]))
    return frozenset(found - kept)


def removals(records: Iterable[session.SessionRecord]) -> Removals:
    """What the standing session records say Cratekit removed or put back (U1217)."""
    records = list(records)
    merged: set[str] = set()
    rotated: list[tuple[datetime, datetime]] = []
    recovered: list[datetime] = []
    unread = False
    for record in records:
        # A ROTATION THAT ENDED ABANDONED STILL REMOVED WHAT IT NAMES (U1232): it
        # names them only once they are about to go, and takes the names back when none went.
        if record.state not in _STANDING:
            if record.workflow != _ROTATED or MERGE_KEY not in record.detail:
                continue
        began = local_moment(record.started)
        if record.workflow in _RECOVERIES and began is not None:
            recovered.append(began)
        ended = local_moment(record.ended or "")
        # ONE THAT NAMES WHAT IT REMOVED NEEDS NO TIMES, and a killed one ends at a later sweep.
        by_time = record.workflow == _ROTATED and MERGE_KEY not in record.detail
        if by_time and began is not None and ended is not None:
            # A record's stamp may drop the part of a second its rows keep.
            rotated.append((began, ended + timedelta(seconds=1)))
        if MERGE_KEY in record.detail:
            groups = list(_groups(record.detail[MERGE_KEY]))
            for group in groups:
                keep = _identifier(group["keep"])
                pieces = [_identifier(one) for one in group["pieces"] or ()]
                named = bool(keep) or group.get(EXPIRED_KEY) is True
                unread = unread or not named or not pieces or "" in pieces
                merged.update(one for one in pieces if one and one != keep)
            unread = unread or not groups
    return Removals(
        merged=frozenset(merged), rotated=tuple(rotated), undone=_undone(records),
        recovered=tuple(recovered), unread=unread,
    )


@dataclass(frozen=True, slots=True)
class Records:
    """What one plan read of the session records, every answer from one reading."""

    by_account: Mapping[str, tuple[Recorded, ...]]
    raised: Mapping[str, datetime]
    removals: Removals = Removals()


def read(records: Sequence[session.SessionRecord]) -> Records:
    """What the session records say, ``batch_name.records``'s, which REFUSES an unreadable one.

    A landing that claims no account playlist joins none, and asks only the
    order, so it hands what could be read and is not refused over the rest.
    """
    return Records(recorded(records), raised(records), removals(records))


# ---------------------------------------------------------------------------
# The library half
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Found:
    """The live INBOX playlist an account playlist has, and the others it has."""

    recorded: Recorded
    name: str
    parent_id: str
    #: Where in Archive it sits, ``Archive / 2026``, empty directly under INBOX.
    place: str = ""
    #: Its other live playlists, each ``(identifier, name, place)``, left alone.
    others: tuple[tuple[str, str, str], ...] = ()


def find(db: Any, known: Sequence[Recorded], places: Mapping[str, str]) -> Found | None:
    """The one of ``known`` a landing joins on this library, or None when none is INBOX's.

    THE EARLIEST LANDED ONE DIRECTLY UNDER INBOX, else the earliest in
    Archive. One moved by hand anywhere else is the person's, left alone and
    never named, and whether none is there since a person deleted it is
    :func:`deleted`'s to say. ``places`` is ``rotate.places``'s answer.
    """
    if not known:
        return None
    live: list[Found] = []
    for one in known:
        row = db.get_playlist(ID=one.playlist_id)
        if row is None or rb_writer.node_removed(row) or not rb_writer.is_plain_playlist(row):
            continue
        parent = str(getattr(row, "ParentID", "") or "")
        if parent in places:
            live.append(Found(one, str(getattr(row, "Name", "") or ""), parent, places[parent]))
    if not live:
        return None
    chosen = next((one for one in live if not one.place), live[0])
    others = tuple(
        (one.recorded.playlist_id, one.name, one.place) for one in live if one is not chosen
    )
    return replace(chosen, others=others)


def deleted(db: Any, known: Sequence[Recorded], removed: Removals) -> bool:
    """Whether a person deleted the account playlist's INBOX playlist, so none is made again (U1217).

    EVERY ONE THE RECORDS NAME IS GONE, and at least one by nobody but a person.
    One live anywhere, moved out of INBOX or not, is not deleted, and one in a
    folder a person deleted is. A merge's pieces, a playlist the old rotation
    removed for its age, one whose landings were all undone, and one absent since
    an older library was put back are Cratekit's own, and a merge that cannot be
    read proves nothing.
    """
    by_person = False
    for one in known:
        row = db.get_playlist(ID=one.playlist_id)
        gone = row is None or rb_writer.node_removed(row)
        if not gone and not _folder_removed(db, row):
            return False
        if one.playlist_id in removed.merged or one.playlist_id in removed.undone:
            continue
        if row is None:
            last = local_moment(one.latest)
            if any(last is None or moment > last for moment in removed.recovered):
                continue
        elif gone:
            when = row_moment(getattr(row, "updated_at", None))
            if when is not None and any(start <= when <= end for start, end in removed.rotated):
                continue
        by_person = True
    return by_person and not removed.unread


def _folder_removed(db: Any, row: Any) -> bool:
    """Whether a folder above ``row`` was removed, so nobody can see the row."""
    seen: set[str] = set()
    parent = str(getattr(row, "ParentID", None) or "")
    while parent and parent != "root" and parent not in seen:
        seen.add(parent)
        above = db.get_playlist(ID=parent)
        if above is None:
            return False
        if rb_writer.node_removed(above):
            return True
        parent = str(getattr(above, "ParentID", None) or "")
    return False


def row_moment(value: Any) -> datetime | None:
    """A playlist row's own time, naive and local, or None when it carries none."""
    if isinstance(value, datetime):
        return value.astimezone().replace(tzinfo=None) if value.tzinfo is not None else value
    return local_moment(value) if isinstance(value, str) else None


# ---------------------------------------------------------------------------
# The plan
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Settled:
    """What a joined playlist reads once written, and how that differs from now."""

    #: The rows it gains, and every row in order, each by content row or target.
    adds: tuple[str, ...]
    after: tuple[str, ...]
    name: str
    #: Whether it comes back from Archive, is renamed, or is only reordered.
    returns: bool
    renames: bool
    reorders: bool

    @property
    def writes(self) -> bool:
        return bool(self.adds) or self.updates > 0

    @property
    def updates(self) -> int:
        """How many of a return, a rename and a new order it makes, for the session's count."""
        return sum((self.returns, self.renames, self.reorders))


@dataclass(frozen=True, slots=True)
class Joined:
    """The live INBOX playlist a landing joins, as the plan read it."""

    playlist_id: str
    #: The name it carries now, and the last one Cratekit gave it once written.
    was: str
    given: str
    parent_id: str
    #: Its live memberships in order, each ``(content row, membership)``.
    before: tuple[tuple[str, str], ...]
    #: Where in Archive it sits, empty directly under INBOX.
    place: str = ""
    #: The account playlist's other live INBOX playlists, ``(identifier, name, place)``.
    others: tuple[tuple[str, str, str], ...] = ()
    #: The listed rows it does not take, off by hand or in doubt.
    off: tuple[str, ...] = ()
    #: Why an earlier landing's list could not be read, empty when every one was.
    unread: str = ""

    def settle(self, name: str, wanted: Iterable[str]) -> Settled:
        """What it reads once ``wanted`` is written under ``name``, never a row fewer.

        ``wanted`` are the listed rows in the account's order. The rest it
        holds follow in the order they stand, by the writer's own numbering.
        ONE IN ARCHIVE THAT GAINS NOTHING STAYS THERE as it is.
        """
        wanted = list(dict.fromkeys(wanted))
        held = [content_id for content_id, _row in self.before]
        there = frozenset(held)
        adds = tuple(key for key in wanted if key not in there)
        added = frozenset(adds)
        if self.place and not adds:
            return Settled((), tuple(held), self.was, False, False, False)
        rows = [(f"{place:09d}", key, place) for place, key in enumerate([*held, *adds], start=1)]
        named = {row: key for row, key, _place in rows}
        after = tuple(named[row] for row in playlist_pair.numbered(rows, wanted))
        return Settled(
            adds, after, name, bool(self.place), name != self.was,
            tuple(key for key in after if key not in added) != tuple(held),
        )

    def identity(self, settled: Settled) -> dict[str, Any]:
        """The digest's view: every row before and after, and each other thing only when it is so."""
        found: dict[str, Any] = {
            "id": self.playlist_id,
            "before": [content_id for content_id, _row in self.before],
            "after": [f"row {key}" if key.isdigit() else key for key in settled.after],
        }
        if settled.renames:
            found["renamed from"] = self.was
        if self.place:
            found["archived in"] = self.place
        if self.given != settled.name:
            found["given"] = self.given
        if self.others:
            found["others"] = [list(one) for one in self.others]
        if self.off:
            found["not added back"] = list(self.off)
        if self.unread:
            found["earlier list unread"] = self.unread
        return found

    def said(self, settled: Settled) -> str:
        """The playlist on a gate screen: its tracks before, added and after, and what else moves."""
        parts = [
            f"{len(self.before)} track(s) before, {len(settled.adds)} added, {len(settled.after)} after"
        ]
        if settled.renames:
            parts.append(f"renamed from {self.was}")
        if self.place:
            parts.append(
                f"back from {self.place}" if settled.returns else f"stays in {self.place}"
            )
        if settled.reorders:
            parts.append("put in the account's order")
        if self.unread:
            parts.append(
                f"only this landing's files are added, since what an earlier landing listed "
                f"could not be read ({self.unread})"
            )
        if self.others:
            parts.append(
                "beside "
                + ", ".join(
                    f"{name} (row {key}{', in ' + place if place else ''})"
                    for key, name, place in self.others
                )
                + ", left as they are"
            )
        return "; ".join(parts)

    def changes(self, settled: Settled) -> tuple[str, ...]:
        """Each change to what INBOX already held, in words, for the rehearsal rule."""
        shown = f"the playlist {self.playlist_id} already in INBOX"
        found = []
        if settled.adds:
            found.append(f"{shown} gains {len(settled.adds)} track(s) in the account's order")
        if settled.reorders:
            found.append(f"{shown} is put in the account's order")
        if settled.renames:
            found.append(f"{shown} is renamed from {self.was!r} to {settled.name!r}")
        if settled.returns:
            found.append(f"{shown} comes back from {self.place}")
        return tuple(found)


# ---------------------------------------------------------------------------
# The write
# ---------------------------------------------------------------------------


def recheck(db: Any, joins: Iterable[Joined]) -> None:
    """Refuse when a playlist to join is not as the plan read it, before anything is written."""
    for one in joins:
        now = playlist_pair.read_playlist(db, one.playlist_id)
        row = db.get_playlist(ID=one.playlist_id)
        if (
            now is None or now.removed or not now.plain or now.name != one.was
            or str(getattr(row, "ParentID", "") or "") != one.parent_id
            or now.memberships() != one.before
        ):
            raise refuse(
                "decision-stale",
                f"the INBOX playlist {one.was!r} (row {one.playlist_id}) this landing adds to is "
                f"not as the plan read it, so nothing was written; plan the landing again",
                origin=_ORIGIN,
                detail={"playlist": one.playlist_id, "name": one.was},
            )


def write(db: Any, one: Joined, name: str, wanted: Sequence[str], *, root: Any) -> Settled:
    """Write one joined playlist, pending on the landing's handle, and prove nothing left it.

    Its folder, its name, the rows it gains and the order, in that order.
    PROVEN FROM SQL BEFORE THE COMMIT: every membership it held is still held,
    and it reads as :meth:`Joined.settle` said. DOES NOT COMMIT.
    """
    settled = one.settle(name, wanted)
    if not settled.writes:
        return settled
    playlist = db.get_playlist(ID=one.playlist_id)
    if settled.returns:
        rb_writer.move_playlist_node(db, playlist, root)
    if settled.renames:
        db.rename_playlist(playlist, settled.name)
    rb_writer.add_memberships(db, playlist, settled.adds)
    db.session.flush()
    playlist_pair.renumber(db, one.playlist_id, wanted)
    db.session.flush()
    now = playlist_pair.read_playlist(db, one.playlist_id)
    rows = now.memberships() if now is not None else ()
    if (
        now is None
        or now.name != settled.name
        or tuple(key for key, _row in rows) != settled.after
        or not {row for _key, row in one.before} <= {row for _key, row in rows}
    ):
        raise refuse(
            "whitelist-violation",
            f"the INBOX playlist {one.was!r} (row {one.playlist_id}) did not read back before "
            f"the commit as planned, every track it held kept, so nothing was written",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"playlist": one.playlist_id, "planned": list(settled.after)},
        )
    return settled


__all__ = [
    "ADDED_KEY", "DELETED_KEY", "EARLIER_UNREAD", "EXPIRED_KEY", "Found", "GIVEN_KEY", "JOINED_KEY",
    "Joined",
    "LIVES_KEY", "MERGE_KEY", "OWNED_KEY", "Recorded", "Records", "ROWS_KEY", "Removals", "Settled",
    "TAKEN_OFF",
    "WORKING_KEY", "deleted", "find", "local_moment", "outside", "raised", "read", "recheck",
    "recorded", "removals", "row_moment", "write",
]
