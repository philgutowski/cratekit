"""The one INBOX playlist an account playlist has, and what a landing adds to it (U1217).

ONE ACCOUNT PLAYLIST, ONE INBOX PLAYLIST. A later landing's tracks join the
playlist an earlier one made, in the account's order, rather than a second of
the name. THE FINDER HAS TWO HALVES, shared with any verb that asks which INBOX
playlists belong to one account playlist: :func:`recorded` reads the standing
landing records of every pass and answers each account identifier's playlists,
the earliest landed first; :func:`find` asks one open library which of them is
live, under INBOX or in Archive, and which it joins. NEVER BY NAME, and
:func:`read` refuses a session record it cannot read, since that one may name
the playlist.

A LANDING TAKES NOTHING OFF. A track the account no longer lists keeps its
place after the listed ones, and one a person took off stays off: a row an
earlier job of the playlist listed and the playlist no longer holds is not
added back (:class:`Earlier`). Where an earlier job cannot be read only the
files the landing brings are added, and the gate says so.

WHEN A PLAYLIST LANDED is read here once for the landing's order and the
rotation (:func:`raised`), so neither undoes the other.

Layer: modules. It opens no database, and imports the landing only inside its
functions, since the landing imports it.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cratekit.core import config, jobs, rb_writer, session
from cratekit.core.cause import CratekitError, Remedy, refuse
from cratekit.intake import ingest
from cratekit.write import playlist_pair, trees

if TYPE_CHECKING:
    from cratekit.intake.account_playlists import Claimed, Left, Member, Row

#: What a landing's record says of a playlist it joined, beside the identifier
#: and name every entry carries: that it joined, the content rows it added, and
#: the last name Cratekit gave it when a person has renamed it since.
JOINED_KEY = "joined"
ADDED_KEY = "added"
GIVEN_KEY = "given"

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
            Recorded(key, given, record.started, (landing,))
            if one is None
            else replace(one, given=given, landings=(*one.landings, landing))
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


def local_moment(stamp: str) -> datetime | None:
    """A record's start as a playlist row's creation time reads, naive and local."""
    try:
        moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return moment.astimezone().replace(tzinfo=None) if moment.tzinfo is not None else moment


@dataclass(frozen=True, slots=True)
class Records:
    """What one plan read of the landing records, both answers from one reading."""

    by_account: Mapping[str, tuple[Recorded, ...]]
    raised: Mapping[str, datetime]


def read(cfg: config.Config, *, strict: bool = True) -> Records:
    """Every standing landing record, REFUSING one that cannot be read when ``strict``.

    A landing that claims no account playlist joins none, and asks only the
    order, so it is not refused over a record it would not have used.
    """
    from cratekit.intake import batch_name  # noqa: PLC0415 - it imports the landing

    records = batch_name.records(cfg) if strict else session.scan_log(cfg)[0]
    return Records(recorded(records), raised(records))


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


def _places(db: Any, root_id: str, display: str | None) -> dict[str, str]:
    """Each folder an INBOX playlist of the landings' may sit in, by identifier, and its place.

    INBOX itself, its Archive (or the Old it replaced) and that folder's
    years, as the rotation reads them. A folder of a person's own is none.
    """
    from cratekit.intake import rotate  # noqa: PLC0415 - it imports this module

    def folders(parent: str) -> list[Any]:
        return [
            row for row in db.get_playlist(ParentID=parent)
            if rb_writer.is_folder(row) and not rb_writer.node_removed(row)
        ]

    found = {str(root_id): ""}
    children = folders(str(root_id))
    archives = rotate.archive_kinds(children, display)
    for row in children:
        if str(row.ID) not in archives:
            continue
        found[str(row.ID)] = str(row.Name)
        found.update(
            {
                str(year.ID): f"{row.Name} / {year.Name}"
                for year in folders(str(row.ID))
                if rotate.year_of(str(year.Name)) is not None
            }
        )
    return found


def find(
    db: Any, root_id: str, known: Sequence[Recorded], *, display: str | None
) -> Found | None:
    """The one of ``known`` a landing joins on this library, or None when none is INBOX's.

    THE EARLIEST LANDED ONE DIRECTLY UNDER INBOX, else the earliest in
    Archive. One deleted, or moved by hand anywhere else, is the person's:
    left alone and never named. ``display`` is Archive's name.
    """
    if not known:
        return None
    places = _places(db, root_id, display)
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


# ---------------------------------------------------------------------------
# What an earlier landing listed
# ---------------------------------------------------------------------------


def _keys(ref: str, isrc: str | None, paths: Iterable[str]) -> frozenset[tuple[str, str]]:
    """What one row of an account playlist is known by: its identifier, its ISRC, its files."""
    from cratekit.acquire import match  # noqa: PLC0415 - beside its one use

    named = (("ref", ref.strip()), ("isrc", match.isrc_token(isrc or "")))
    return frozenset({*(one for one in named if one[1]), *(("file", str(path)) for path in paths)})


class Earlier:
    """What the earlier landings of a playlist listed, from their jobs, each read once."""

    def __init__(self, cfg: config.Config) -> None:
        self._cfg = cfg
        self._queued: tuple[jobs.Job, ...] | None = None
        self._read: dict[str, frozenset[tuple[str, str]]] = {}

    def of(self, account: str, one: Recorded) -> tuple[frozenset[tuple[str, str]], str]:
        """Every row an earlier landing could have put in ``one``, and why it cannot be said.

        A row the job called missing or offered was landed for it, and one it
        called owned with a file joined it; any other row never did. ANY JOB
        NOT READ ANSWERS NOTHING, since the row it listed is the one in doubt.
        """
        from cratekit.intake import account_playlists as accounts  # noqa: PLC0415 - it imports the landing
        from cratekit.intake import batch_name, missing_cli  # noqa: PLC0415 - the same

        listed: set[tuple[str, str]] = set()
        with jobs.open_store() as store:
            if self._queued is None:
                self._queued = tuple(batch_name.succeeded_intake_jobs(store, self._cfg))
            for pass_name, job_id in dict.fromkeys(one.landings):
                mine = [
                    job for job in self._queued
                    if job.handler_key == accounts.PLAYLIST_KEY
                    and (job.job_id == job_id if job_id else missing_cli.in_pass(job, pass_name))
                    and accounts.account_of(job) == account
                ]
                if not mine:
                    return frozenset(), f"no finished job of {job_id or pass_name or 'an unnamed pass'} lists it"
                for job in mine:
                    if job.job_id not in self._read:
                        try:
                            source = accounts.read_source(store, job, "")
                        except CratekitError as exc:
                            return frozenset(), exc.cause.message
                        self._read[job.job_id] = frozenset(
                            key for row in source.rows
                            if row.carried or (row.state == accounts.OWNED and row.paths)
                            for key in row_keys(row)
                        )
                    listed |= self._read[job.job_id]
        return frozenset(listed), ""


def row_keys(row: Row) -> frozenset[tuple[str, str]]:
    """:func:`_keys` of one row a job reported."""
    return _keys(row.wanted.ref, row.wanted.isrc, row.paths)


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
        adds = tuple(key for key in wanted if key not in set(held))
        if self.place and not adds:
            return Settled((), tuple(held), self.was, False, False, False)
        rows = [(f"{place:09d}", key, place) for place, key in enumerate([*held, *adds], start=1)]
        named = {row: key for row, key, _place in rows}
        after = tuple(named[row] for row in playlist_pair.numbered(rows, wanted))
        return Settled(
            adds, after, name, bool(self.place), name != self.was,
            tuple(key for key in after if key not in set(adds)) != tuple(held),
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


def new_name(found: Found, account_name: str, taken: Collection[str]) -> tuple[str, str]:
    """The name the joined playlist takes, and the one the record says Cratekit gave it.

    A NAME A PERSON GAVE IT STAYS. Otherwise it changes only when the account
    playlist was renamed: the new name with the month it first landed, counted
    past every name ``taken``. ``crate playlist redate``'s reading of the given
    name is Cratekit's own.
    """
    from cratekit.intake import batch_name  # noqa: PLC0415 - it imports the landing

    was, given = found.name, found.recorded.given
    form = batch_name.account_form(given)
    if was != given and (form is None or batch_name.account_form(was) != form):
        return was, given
    if form is not None and form[0] == account_name:
        return was, was
    if given == account_name or batch_name.counted_from(given, account_name):
        return was, was
    if form is None:
        landed = local_moment(found.recorded.started)
        base = batch_name.dated(account_name, landed.date() if landed else date.today())
    else:
        base = f"{account_name} {form[1]}"
    name = batch_name.free_inbox(base, set(taken) - {was})
    return name, name


def plan(
    cfg: config.Config, db: Any, found: Found, claimed: Claimed, rows: Sequence[Row], *,
    listed: tuple[frozenset[tuple[str, str]], str], landing: Mapping[Path, str], given: str,
    template: Any,
) -> tuple[Claimed, Joined]:
    """``claimed`` as its live playlist takes it: every listed row found, and the ones left off.

    A LISTED ROW IS THE ONE THE PLAYLIST HOLDS when any of its files is that
    row's, or the match rule ties it to one, so none is added twice and each
    takes its place. ``rows`` are the job's rows in order, ``listed`` what
    :meth:`Earlier.of` answered and ``landing`` the content row each landing
    file already has. ``cfg`` is the library the files are read on.
    """
    from cratekit.intake import account_playlists as accounts  # noqa: PLC0415 - it imports the landing

    playlist = playlist_pair.read_playlist(db, found.recorded.playlist_id)
    held = playlist.rows if playlist is not None else ()
    ids = {row.content_id for row in held}
    rules = trees.prefix_rules(cfg)
    located = trees.index_active_rows(
        [trees.ContentRow(row.content_id, row.path, False) for row in held],
        root=cfg.library.root, prefix_map=rules,
    )

    def on_files(paths: Sequence[str]) -> str:
        for one in trees.match_indexed_rows(paths, located, root=cfg.library.root, prefix_map=rules):
            if one.content_id or one.content_ids:
                return str(one.content_id or one.content_ids[0])
        return ""

    earlier, unread = listed
    members: list[Member] = []
    left: list[Left] = []
    off: list[str] = []
    for one in claimed.members:
        if one.file is not None:
            members.append(replace(one, row=landing.get(one.file, "")))
            continue
        here = on_files(one.paths) or one.row
        members.append(replace(one, row=here))
        if here not in ids and (unread or row_keys(rows[one.position - 1]) & earlier):
            off.append(here)
            left.append(one.left(EARLIER_UNREAD if unread else TAKEN_OFF))
    files = {Path(path): one_id for path, each in located.items() for one_id in each[:1]}
    answers = accounts.answering(list(files), template) if claimed.left and files else None
    for one in claimed.left:
        row = rows[one.position - 1]
        here = on_files(row.paths)
        tied = [here] if here else [files[path] for path in (answers(row.wanted) if answers else ())]
        if not tied:
            left.append(one)
        members.extend(
            accounts.Member(
                position=one.position, row=key, artist=one.artist, title=one.title, state=one.state
            )
            for key in tied
        )
    new = {one.row for one in members if one.file is not None}
    return (
        replace(
            claimed, members=tuple(sorted(members, key=lambda one: one.position)),
            left=tuple(sorted(left, key=lambda one: one.position)),
        ),
        Joined(
            playlist_id=found.recorded.playlist_id, was=found.name, given=given,
            parent_id=found.parent_id,
            before=playlist.memberships() if playlist is not None else (),
            place=found.place, others=found.others,
            off=tuple(key for key in dict.fromkeys(off) if key not in new), unread=unread,
        ),
    )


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
    playlist_pair.renumber(db, one.playlist_id, settled.after)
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
    "ADDED_KEY", "EARLIER_UNREAD", "Earlier", "Found", "GIVEN_KEY", "JOINED_KEY", "Joined",
    "Recorded", "Records", "Settled", "TAKEN_OFF", "find", "local_moment", "new_name", "plan",
    "raised", "read", "recheck", "recorded", "row_keys", "write",
]
