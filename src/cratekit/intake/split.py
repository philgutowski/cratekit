"""A batch landed by hand, split into one INBOX playlist per account playlist (U1171).

A landing given no pass makes one batch playlist and nothing else, since no
claim names its files. ``crate inbox split BATCH --jobs JOB [JOB ...]`` gives
that batch what a pass's landing would have: ONE INBOX PLAYLIST PER JOB,
named in the month form, every track the library owns in the account's order,
recorded under the INBOX record keys so ``inbox refill``, ``inbox rotate``,
the account mirror and a rerun read it as a pass batch.

THE SAME CLAIMS AS A LANDING: :func:`cratekit.intake.account_playlists.claims`
over the batch's own files, the new members, and the collection found by path
for the owned ones, :func:`account_playlists.resolve_owned`. The names are the
landing's (:func:`batch_name.inbox_names`), on the day the batch landed, read
from its landing's record, so a split made weeks later names that month.

A PLAYLIST OF THE PLANNED NAME MADE BY HAND IS ADOPTED, never doubled: one
live ordinary playlist directly under INBOX that no landing record names, its
memberships brought to the planned set and order. Two such playlists, or a
record that could not be read, refuse, since a name alone is then no answer.

THE CLAIMED MEMBERSHIPS LEAVE THE BATCH, and a batch left holding nothing is
removed: memberships and that one playlist node, never a track, a file or a
row of the collection. Every removal is a change, so the verb is always
rehearsed (U1092). The plan is taken again on the write handle.

INBOX IS LEFT IN ORDER (U1248), by the landing's own step in the same commit,
so the playlists made read on top and never under Analyze. Each row already in
INBOX that moves is in the plan and its digest, a change to the rehearsal rule.

Layer: modules. It opens no database of its own: the verb hands it a handle.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

from cratekit.acquire import match_cli
from cratekit.cli.output import digest_of
from cratekit.core import config, convergence, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import Remedy, refuse
from cratekit.intake import (
    account_playlists,
    archive_removal,
    batch_name,
    inbox_join,
    inbox_order,
    ingest,
    native,
    refill,
    rotate,
)
from cratekit.intake.set_playlist import Left
from cratekit.write import trees

#: The workflow a split is recorded under: a landing's, so every reader of the
#: INBOX record (rotate, refill, the account mirror, a rerun) reads it as one.
WORKFLOW = ingest.INTAKE_WORKFLOW

#: The record field naming the batch a split read and what it took out of it.
RECORD_KEY = "inbox_split"

#: The tables the split's commit admits a soft delete in: memberships, and the
#: emptied batch playlist's own row. The rotation's removals are held to the same (U1232).
REMOVALS = archive_removal.REMOVALS

#: The refusals this module owns, reserved in the cause vocabulary.
BATCH_UNFOUND = "inbox-split-batch-unfound"
NAME_HELD = "inbox-split-name-held"

#: How a planned playlist is written.
NEW = "new"
ADOPTED = "adopted"

#: Why a playlist of the planned name made by hand is not adopted.
TWO_HELD = "two playlists under INBOX that no landing recorded carry the name"
UNREAD = "a session record could not be read, so a name alone is not trusted"

_ORIGIN = ("intake.split",)


@dataclass(frozen=True, slots=True)
class Target:
    """One INBOX playlist the split writes for one account playlist job."""

    name: str
    account: str
    account_name: str
    job_id: str
    #: Every member, in the account playlist's order, each row once.
    members: tuple[str, ...]
    #: The playlist adopted, ``""`` for one the split creates.
    playlist_id: str = ""
    #: What the adopted playlist holds live now, in its order.
    held: tuple[str, ...] = ()
    left: tuple[Left, ...] = ()

    @property
    def how(self) -> str:
        return ADOPTED if self.playlist_id else NEW

    @property
    def kept(self) -> int:
        """How many of the adopted playlist's first rows are already the plan's."""
        count = 0
        for now, wanted in zip(self.held, self.members):
            if now != wanted:
                break
            count += 1
        return count

    def removes(self) -> tuple[str, ...]:
        """The adopted playlist's rows taken out, to be put back in order or not at all."""
        return tuple(dict.fromkeys(self.held[self.kept:]))

    def adds(self) -> tuple[str, ...]:
        """The rows added, in the account playlist's order, after the rows kept."""
        return self.members[self.kept:]

    def identity(self) -> dict[str, Any]:
        identity: dict[str, Any] = {
            "name": self.name,
            "account": self.account,
            "job": self.job_id,
            "members": list(self.members),
        }
        if self.playlist_id:
            identity["adopted"] = {"id": self.playlist_id, "held": list(self.held)}
        if self.left:
            identity["left"] = [one.identity() for one in self.left]
        return identity


@dataclass(frozen=True, slots=True)
class JobsRead:
    """The jobs named, read once on the live library before any handle opens.

    A REHEARSAL REDIRECTS THE INSTALLATION'S STATE, the job store with it, so
    the copy's plan is given what the live plan read, as a landing's claims are.
    """

    jobs: tuple[str, ...]
    sources: tuple[account_playlists.Source, ...]
    #: The account playlists an earlier landing or split of these jobs recorded.
    mirrored: frozenset[str] = frozenset()
    #: Each job whose name was read from the account, and the name (U1205).
    asked: tuple[tuple[str, str], ...] = ()


def read_jobs(cfg: config.Config, job_ids: Sequence[str]) -> JobsRead:
    """The jobs named, each refused by name unless an account playlist job here, and their reports."""
    named = account_playlists.named_jobs(cfg, job_ids)
    ids = tuple(job.job_id for job, _name in named)
    return JobsRead(
        jobs=ids,
        sources=account_playlists.job_sources(cfg, named),
        mirrored=account_playlists.mirrored_jobs(cfg, ids),
        asked=account_playlists.asked_names(named),
    )


@dataclass(frozen=True, slots=True)
class SplitPlan:
    """What :func:`apply_split` will write, and the digest it was planned at."""

    batch: str
    tree_id: str
    root_id: str
    root_name: str
    #: The batch's INBOX playlist and the name it carries now.
    batch_playlist_id: str
    batch_playlist: str
    #: Every row the batch playlist holds live, in its order.
    batch_members: tuple[str, ...]
    jobs: tuple[str, ...]
    targets: tuple[Target, ...] = ()
    #: The left rows of each account playlist holding nothing of the batch.
    unplanned_left: tuple[tuple[str, Left], ...] = ()
    #: Each batch row's title, for the screen; never digested.
    titles: Mapping[str, str] = field(default_factory=dict, compare=False)
    #: Each live INBOX row already there that the order moves, ``(playlist id, place now)`` (U1248).
    inbox_moves: tuple[tuple[str, int], ...] = ()
    #: What the order is read with: Archive's name, and :func:`inbox_join.raised`'s answer.
    old_display: str | None = None
    raised: Mapping[str, datetime] = field(default_factory=dict, compare=False)
    digest: str = ""

    def moved(self) -> tuple[str, ...]:
        """The batch rows an account playlist holds, which leave the batch."""
        claimed = {one for target in self.targets for one in target.members}
        return tuple(dict.fromkeys(one for one in self.batch_members if one in claimed))

    def stays(self) -> tuple[str, ...]:
        """The batch rows no account playlist holds, which stay in the batch."""
        moved = set(self.moved())
        return tuple(dict.fromkeys(one for one in self.batch_members if one not in moved))

    @property
    def empties(self) -> bool:
        """Whether the batch is left holding nothing, and so is removed."""
        return bool(self.targets) and bool(self.batch_members) and not self.stays()

    @property
    def writes(self) -> bool:
        return bool(self.targets)


@dataclass(frozen=True, slots=True)
class Written:
    """One INBOX playlist the commit wrote, and what it holds read back."""

    name: str
    playlist_id: str
    account: str
    job_id: str
    how: str
    read_back: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Split:
    """What the commit wrote, read back."""

    session_id: str
    written: tuple[Written, ...]
    #: The batch's rows read back, empty and ``batch_removed`` when it went.
    batch_read_back: tuple[str, ...]
    batch_removed: bool


def identity(plan: SplitPlan) -> dict[str, Any]:
    """What the digest covers: every fact the apply writes, and where."""
    found: dict[str, Any] = {
        "batch": plan.batch,
        "tree": plan.tree_id,
        "root": plan.root_id,
        "batch_playlist": plan.batch_playlist_id,
        "batch_members": list(plan.batch_members),
        "jobs": list(plan.jobs),
        "targets": [one.identity() for one in plan.targets],
    }
    if plan.unplanned_left:
        found["unplanned_left"] = [[name, one.identity()] for name, one in plan.unplanned_left]
    if plan.inbox_moves:
        found["inbox_moves"] = [list(one) for one in plan.inbox_moves]
    return found


def batch_day(batch: str) -> date | None:
    """The day a date first batch name opens with, which its INBOX playlists are named on."""
    if not batch_name.is_default_shape(batch):
        return None
    try:
        return date.fromisoformat(batch[:10])
    except ValueError:
        return None


@dataclass(frozen=True, slots=True)
class Batch:
    """The batch a split reads: its INBOX playlist, the folder it landed as, the day it landed."""

    playlist: Any
    #: The batch's folder name, as its landing filed it.
    landed: str
    #: The day its playlists are named on: the folder name's, else its landing's.
    day: date | None


def _live_child(db: Any, playlist_id: str, root_id: str) -> Any | None:
    row = db.get_playlist(ID=playlist_id) if playlist_id else None
    if (
        row is None
        or not rb_writer.is_plain_playlist(row)
        or rb_writer.node_removed(row)
        or str(getattr(row, "ParentID", "") or "") != str(root_id)
    ):
        return None
    return row


def _named_children(db: Any, name: str, root_id: str) -> list[Any]:
    """Every live ordinary playlist named exactly ``name`` directly under the intake root."""
    return [
        row
        for row in list(db.get_playlist(Name=name))
        if rb_writer.is_plain_playlist(row)
        and not rb_writer.node_removed(row)
        and str(getattr(row, "ParentID", "") or "") == str(root_id)
    ]


def _landing_day(record: session.SessionRecord, landed: str) -> date | None:
    day = batch_day(landed)
    if day is not None:
        return day
    # THE LOCAL CALENDAR'S DAY, as the landing named by and rotate reads it.
    return rotate._local_date(str(record.started))


def _batch_landings(records: Iterable[session.SessionRecord]) -> list[tuple[session.SessionRecord, str, str]]:
    """Each committed landing's batch playlist: the record, its identifier, its folder name.

    A set's batch playlist is the set's own and no batch to split (U135).
    """
    found = []
    for record in records:
        if record.workflow != ingest.INTAKE_WORKFLOW or record.state is not session.SessionState.CLOSED:
            continue
        if str(session.SourceState.COMMITTED) not in record.sources.values():
            continue
        filed = record.detail.get(native.FILED_BATCH_KEY)
        kept = record.detail.get(native.BATCH_PLAYLIST_KEY)
        if not (isinstance(filed, Mapping) and isinstance(kept, Mapping)):
            continue
        if not kept.get("id") or kept.get(native.INBOX_JOB_KEY) or not filed.get("batch"):
            continue
        found.append((record, str(kept["id"]), str(filed["batch"])))
    return sorted(found, key=lambda one: one[0].session_id, reverse=True)


def _batch_unfound(batch: str, why: str, found: Sequence[str] = ()) -> Exception:
    return refuse(
        BATCH_UNFOUND,
        f"{why}; nothing was planned or written",
        remedy=Remedy.FIX_COMMAND_LINE,
        steps=(
            "name the batch as its folder under the music folder is named, for example "
            "2026-12-01 Downloads, or as its INBOX playlist a landing made is named now",
        ),
        origin=_ORIGIN,
        detail={"batch": batch, "found": list(found)},
    )


def batch_playlist(cfg: config.Config, db: Any, batch: str, root_id: str) -> Batch:
    """The batch's INBOX playlist, ONLY EVER ONE A LANDING MADE AS A BATCH (U1171 review).

    In order: the playlist the newest landing filed under the folder ``batch``
    recorded (U1162); the one landing's batch playlist live under the name
    ``batch`` now; a live playlist of a date first name ``batch`` directly
    under INBOX that no record names an account or a set playlist, a batch
    landed before U1162, proved one by its folder under the music folder. So
    Analyze, a playlist made by hand, an account or a set playlist is never a
    batch, and its removal is never planned. Anything else refuses by name,
    before a report is read.
    """
    # EVERY RECORD READ, REFUSING an unreadable one, which may be the batch's.
    records = batch_name.records(cfg)
    landings = _batch_landings(records)
    for record, playlist_id, landed in landings:
        if landed == batch:
            row = _live_child(db, playlist_id, root_id)
            if row is not None:
                return Batch(row, landed, _landing_day(record, landed))
    named = {
        playlist_id: (record, landed)
        for record, playlist_id, landed in reversed(landings)
        if (row := _live_child(db, playlist_id, root_id)) is not None
        and str(getattr(row, "Name", "") or "") == batch
    }
    if len(named) > 1:
        raise _batch_unfound(
            batch,
            f"{len(named)} batches landed live under INBOX are named {batch!r}, so neither is the one",
            tuple(named),
        )
    if named:
        ((playlist_id, (record, landed)),) = named.items()
        return Batch(db.get_playlist(ID=playlist_id), landed, _landing_day(record, landed))
    claimed = _claimed_playlists(records)
    found = [
        row for row in _named_children(db, batch, root_id) if str(row.ID) not in claimed
    ]
    if batch_day(batch) is not None and len(found) > 1:
        raise _batch_unfound(
            batch,
            f"{len(found)} live playlists directly under INBOX are named {batch!r}, so neither is the one",
            [str(row.ID) for row in found],
        )
    if batch_day(batch) is not None and found:
        # A DATE FIRST NAME IS A BATCH ONLY WITH ITS FOLDER (round two), as
        # rotate's dated name and playlist redate prove one, so a playlist made
        # by hand of that shape is never split and removed.
        there = rotate.batch_folder_there(cfg, batch)
        if there is None:
            raise _batch_unfound(
                batch,
                f"the music folder could not be read, so {batch!r} is not proved a batch by its folder",
            )
        if there:
            return Batch(found[0], batch, batch_day(batch))
    raise _batch_unfound(
        batch,
        f"no landing made a batch playlist live under INBOX for {batch!r}, as its folder or "
        f"its playlist's name, and no batch before U1162 directly under INBOX carries that "
        f"date first name",
    )


def _claimed_playlists(records: Iterable[session.SessionRecord]) -> frozenset[str]:
    """Every account and set playlist an intake record names, which is never a batch to split."""
    ids: set[str] = set()
    for record in records:
        if record.workflow != ingest.INTAKE_WORKFLOW:
            continue
        kept = record.detail.get(native.BATCH_PLAYLIST_KEY)
        if isinstance(kept, Mapping) and kept.get("id") and kept.get(native.INBOX_JOB_KEY):
            ids.add(str(kept["id"]))
        for entry in record.detail.get(ingest.INBOX_PLAYLISTS_KEY) or ():
            if isinstance(entry, Mapping) and entry.get("id"):
                ids.add(str(entry["id"]))
    return frozenset(ids)


def recorded_playlists(records: Iterable[session.SessionRecord]) -> frozenset[str]:
    """Every playlist identifier an intake record names: a batch, a set, an account playlist."""
    ids: set[str] = set()
    for record in records:
        if record.workflow != ingest.INTAKE_WORKFLOW:
            continue
        batch = record.detail.get(native.BATCH_PLAYLIST_KEY)
        if isinstance(batch, Mapping) and batch.get("id"):
            ids.add(str(batch["id"]))
        for entry in record.detail.get(ingest.INBOX_PLAYLISTS_KEY) or ():
            if isinstance(entry, Mapping) and entry.get("id"):
                ids.add(str(entry["id"]))
    return frozenset(ids)


def hand_made(cfg: config.Config, db: Any, root_id: str, names: Iterable[str]) -> dict[str, Any]:
    """Each of ``names`` a playlist made by hand carries directly under INBOX, and that playlist.

    Made by hand means live, ordinary, directly under the intake root, and
    named by no intake record. Two of one name, or an unreadable record while
    any is found, refuse by name: a name alone is then no answer.
    """
    wanted = list(dict.fromkeys(names))
    found: dict[str, list[Any]] = {name: _named_children(db, name, root_id) for name in wanted}
    if not any(found.values()):
        return {}
    records, unreadable = session.scan_log(cfg)
    recorded = recorded_playlists(records)
    kept: dict[str, Any] = {}
    for name, rows in found.items():
        mine = [row for row in rows if str(row.ID) not in recorded]
        if not mine:
            continue
        why = TWO_HELD if len(mine) > 1 else UNREAD if unreadable else ""
        if why:
            raise refuse(
                NAME_HELD,
                f"{name!r} is to be an account playlist's INBOX playlist, and {why}; "
                f"nothing was planned or written",
                remedy=Remedy.COMPLETE_PENDING_ACTION,
                steps=(f"leave one playlist named {name!r} under INBOX and run it again",),
                origin=_ORIGIN,
                detail={"name": name, "found": [str(row.ID) for row in mine]},
            )
        kept[name] = mine[0]
    return kept


def refuse_hand_made(
    cfg: config.Config, db: Any, root_id: str, claims: Sequence[account_playlists.Claim]
) -> None:
    """Refuse a landing of jobs named outright whose planned name a playlist made by hand holds.

    A LANDING ADDS ONLY, so it neither doubles that playlist with ``<name> 2``
    nor rewrites what it holds; the split adopts it, after a landing without
    ``--jobs``. Asked on the handle the landing plans on.
    """
    bases = [batch_name.dated(one.source.name, batch_name.today()) for one in claims]
    held = hand_made(cfg, db, root_id, bases)
    if not held:
        return
    name, row = next(iter(held.items()))
    raise refuse(
        NAME_HELD,
        f"{name!r} is to be an account playlist's INBOX playlist, and a playlist no landing "
        f"recorded, one made by hand, carries that name under INBOX (row {row.ID}); a landing "
        f"only adds, so it neither doubles that playlist nor rewrites it, and nothing was moved",
        remedy=Remedy.FIX_COMMAND_LINE,
        steps=(
            "land without --jobs, then run crate inbox split BATCH --jobs with the same jobs, "
            "which adopts the playlist made by hand and puts it in the account's order",
        ),
        origin=_ORIGIN,
        detail={"name": name, "playlist_id": str(row.ID)},
    )


def _files(cfg: config.Config, db: Any, members: Sequence[str]) -> dict[Path, str]:
    """Each batch row's file on this machine, and the row, the first row of a file twice held."""
    rules = trees.prefix_rules(cfg)
    found: dict[Path, str] = {}
    for content_id in members:
        row = db.get_content(ID=content_id)
        if row is None or rb_writer.soft_deleted(
            row,
            message=f"the batch row {content_id!r} cannot say whether rekordbox removed it",
            origin=_ORIGIN,
            detail={"content_id": str(content_id)},
        ):
            continue
        _decoded, resolved = trees.located(
            str(getattr(row, "FolderPath", "") or ""), root=cfg.library.root, prefix_map=rules
        )
        if resolved.path is None:
            continue
        found.setdefault(Path(resolved.path), str(content_id))
    return found


def _titles(db: Any, members: Sequence[str]) -> dict[str, str]:
    titles: dict[str, str] = {}
    for content_id in members:
        row = db.get_content(ID=content_id)
        titles[content_id] = str(getattr(row, "Title", "") or "") if row is not None else ""
    return titles


def plan_split(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    batch: str,
    read: JobsRead,
) -> SplitPlan:
    """Plan the split of ``batch`` by the account playlist jobs read. Reads, writes nothing.

    ``cfg`` is the live library's whichever handle plans: its session records,
    its files and its name template, which a rehearsal's area does not hold.
    """
    tree_id = declared.intake.id
    root_id = str(refill.anchored_root(db, tree_id, registry))
    root_name = str(getattr(db.get_playlist(ID=root_id), "Name", "") or "")
    found = batch_playlist(cfg, db, batch, root_id)
    playlist = found.playlist
    members = native_members(db, str(playlist.ID))
    files = _files(cfg, db, members)
    claims = account_playlists.claims(
        read.sources,
        tuple(files),
        template=match_cli.library_template(cfg),
        mirrored=read.mirrored,
    )
    with batch_name.named_on(found.day, None):
        targets, emptied = _targets(cfg, db, claims, files, root_id=root_id, batch=playlist)
    plan = SplitPlan(
        batch=batch,
        tree_id=tree_id,
        root_id=root_id,
        root_name=root_name,
        batch_playlist_id=str(playlist.ID),
        batch_playlist=str(getattr(playlist, "Name", "") or ""),
        batch_members=members,
        jobs=read.jobs,
        targets=targets,
        unplanned_left=emptied,
        titles=_titles(db, members),
        old_display=inbox_order.archive_display(declared),
        raised=inbox_join.raised(batch_name.records(cfg)),
    )
    plan = replace(plan, inbox_moves=_inbox_moves(db, plan))
    return replace(plan, digest=digest_of(identity(plan)))


def _inbox_moves(db: Any, plan: SplitPlan) -> tuple[tuple[str, int], ...]:
    """Each row the split leaves in INBOX that putting it in order moves, none for a plan of nothing."""
    if not plan.writes:
        return ()
    there = [
        one
        for _row, one in native.inbox_children(db, plan.root_id, plan.old_display, raised=plan.raised)
        if not (plan.empties and one.playlist_id == plan.batch_playlist_id)
    ]
    top = max((one.seq for one in there), default=0)
    made = [
        inbox_order.Child(f"<new {at}>", inbox_order.SORTED, datetime.now(), top + at)
        for at in range(1, 1 + sum(1 for one in plan.targets if not one.playlist_id))
    ]
    return inbox_order.moves(there, made)


def native_members(db: Any, playlist_id: str) -> tuple[str, ...]:
    """Every row a playlist holds live, in its track order, each row once."""
    songs = [
        song
        for song in db.get_playlist_songs(PlaylistID=str(playlist_id))
        if not rb_writer.membership_removed(song)
    ]
    songs.sort(key=lambda song: int(getattr(song, "TrackNo", 0) or 0))
    return tuple(dict.fromkeys(str(song.ContentID) for song in songs))


def _targets(
    cfg: config.Config,
    db: Any,
    claims: Sequence[account_playlists.Claim],
    files: Mapping[Path, str],
    *,
    root_id: str,
    batch: Any,
) -> tuple[tuple[Target, ...], tuple[tuple[str, Left], ...]]:
    """Each claim named as a landing names it, a hand made namesake adopted, its rows found."""
    if not claims:
        return (), ()
    bases = [batch_name.dated(one.source.name, batch_name.today()) for one in claims]
    # ADOPTED ONLY AS THE ONE NODE OF ITS NAME DIRECTLY UNDER INBOX (round
    # two): beside a recorded namesake it would make two live playlists of one
    # name there, so the plan numbers past both instead.
    beside = [
        str(getattr(row, "Name", "") or "")
        for row in native.inbox_nodes(db, root_id)
        if str(getattr(row, "ParentID", "") or "") == str(root_id)
    ]
    adoptable = {
        name: row
        for name, row in hand_made(cfg, db, root_id, bases).items()
        if str(row.ID) != str(getattr(batch, "ID", "")) and beside.count(name) == 1
    }
    # THE ADOPTED PLAYLIST FREES ITS NAME wherever under INBOX it is held, an
    # Archive namesake included, so the plan names it and never ``<name> 2``.
    held = [name for name in native.inbox_held(db, root_id) if name not in adoptable]
    named = account_playlists.named(claims, held, batch=str(getattr(batch, "Name", "") or ""))
    paths = {Path(path).name for one in named for member in one.members for path in member.paths}
    resolved, emptied = account_playlists.resolve_owned(cfg, named, native.candidate_rows(db, paths))
    targets: list[Target] = []
    taken: set[str] = set()
    for one in resolved:
        ids = tuple(
            dict.fromkeys(
                files[member.file] if member.file is not None else member.row
                for member in one.members
            )
        )
        adopted = adoptable.get(one.name) if one.name not in taken else None
        taken.add(one.name)
        targets.append(
            Target(
                name=one.name,
                account=one.playlist_id,
                account_name=one.account_name,
                job_id=one.job_id,
                members=ids,
                playlist_id=str(adopted.ID) if adopted is not None else "",
                held=native_members(db, str(adopted.ID)) if adopted is not None else (),
                left=one.left,
            )
        )
    return tuple(targets), emptied


def apply_split(
    cfg: config.Config,
    db: Any,
    plan: SplitPlan,
    *,
    declared: taxonomy.Taxonomy,
    analysis_roots: Iterable[Path | str],
    read: JobsRead,
    reads: config.Config | None = None,
) -> Split:
    """Write the approved split in one guarded commit and read it back.

    ``reads`` is the library the plan's records and files are asked of, the
    live one on a rehearsal's copy; ``cfg`` is written to.

    The plan is taken again on this handle first and a moved digest refuses.
    The new playlists and their memberships, an adopted playlist brought to
    order, the claimed rows out of the batch, an emptied batch removed and INBOX
    put in order, all in one commit admitting a soft delete in the membership and playlist tables.
    """
    watched = rotate.watched_roots(analysis_roots)
    registry = tree_registry.read(cfg)
    again = plan_split(
        reads or cfg, db, declared=declared, registry=registry, batch=plan.batch, read=read
    )
    if again.digest != plan.digest:
        raise refuse(
            "decision-stale",
            "INBOX, the batch, the collection or the jobs are not as the approved plan read "
            "them, so nothing was written; run it again and approve what it shows now",
            origin=_ORIGIN,
            detail={"approved": plan.digest, "now": again.digest},
        )
    convergence.assert_tree_writable(cfg, db, plan.tree_id, registry)

    written: list[tuple[Target, str]] = []
    moved: list[str] = []
    with (
        session.assert_gates(
            cfg, workflow=WORKFLOW, analysis_roots=watched, keep=session.Keep.RECORD
        ) as gates,
        rb_writer.commit_witness(db) as witness,
    ):
        record, _capture = trees.attached_capture(gates, cfg, db)
        try:
            anchor = db.get_playlist(ID=plan.root_id)
            for target in plan.targets:
                if target.playlist_id:
                    row = db.get_playlist(ID=target.playlist_id)
                    rb_writer.remove_memberships(db, row, target.removes())
                else:
                    row = db.create_playlist(target.name, parent=anchor)
                rb_writer.add_memberships(db, row, target.adds())
                written.append((target, str(row.ID)))
            batch = db.get_playlist(ID=plan.batch_playlist_id)
            if plan.empties:
                db.session.flush()
                before = rb_writer.node_tables(db)
                moved = rb_writer.remove_playlist_node(db, batch)
                rb_writer.assert_node_changes_confined(
                    db, before, moved={}, removed=[plan.batch_playlist_id]
                )
            else:
                moved = rb_writer.remove_memberships(db, batch, plan.moved())
            native.put_inbox_in_order(db, plan, anchor, plan.raised)
            rb_writer.commit_guarded(db, removals=REMOVALS)
        except BaseException:
            trees.rollback_quietly(db)
            if witness.landed:
                _record_split_commit(record, plan, written, moved, cfg)
            raise
        _record_split_commit(record, plan, written, moved, cfg)
        convergence.record_fingerprint(cfg, db)
        done = tuple(
            Written(
                target.name, playlist_id, target.account, target.job_id, target.how,
                native_members(db, playlist_id),
            )
            for target, playlist_id in written
        )
        batch_row = db.get_playlist(ID=plan.batch_playlist_id)
        removed = batch_row is None or rb_writer.node_removed(batch_row)
        batch_back = () if removed else native_members(db, plan.batch_playlist_id)
        session_id = record.session_id
    return Split(session_id, done, batch_back, removed)


def _record_split_commit(
    record: session.SessionRecord,
    plan: SplitPlan,
    written: Sequence[tuple[Target, str]],
    moved: Sequence[str],
    cfg: config.Config,
) -> None:
    """Record the commit as a landing records its account playlists, and what left the batch.

    EACH PLAYLIST UNDER THE INBOX RECORD KEYS (U128) with its job, the pass
    left empty since no pass queued it, so a refill, a rotation, the account
    mirror and a rerun of the jobs find it by identifier.
    """
    if not written and not moved:
        return
    record.detail[ingest.INBOX_PLAYLISTS_KEY] = [
        {
            "id": playlist_id,
            "name": target.name,
            ingest.INBOX_ACCOUNT_KEY: target.account,
            ingest.INBOX_PASS_KEY: "",
            native.INBOX_JOB_KEY: target.job_id,
        }
        for target, playlist_id in written
    ]
    record.detail[RECORD_KEY] = {
        "batch": plan.batch,
        "playlist": {"id": plan.batch_playlist_id, "name": plan.batch_playlist},
        "jobs": list(plan.jobs),
        "moved": list(moved),
        "removed": plan.empties,
        "adopted": [playlist_id for target, playlist_id in written if target.playlist_id],
    }
    created = sum(len(target.adds()) for target, _id in written) + sum(
        1 for target, _id in written if not target.playlist_id
    )
    updated = len(moved) + sum(len(target.removes()) for target, _id in written)
    change = session.TreeChange(tree=plan.tree_id, created=created, updated=updated)
    session.record_commit(record, plan.tree_id, session.ChangeSummary((change,)), cfg)


def assert_read_back(plan: SplitPlan, done: Split) -> None:
    """Refuse an answer the database does not hold: each playlist is its plan, the batch the rest."""
    wrong = [
        f"{one.name} ({one.playlist_id})"
        for one, target in zip(done.written, plan.targets, strict=True)
        if one.read_back != target.members
    ]
    if plan.empties != done.batch_removed or (
        not done.batch_removed and done.batch_read_back != plan.stays()
    ):
        wrong.append(f"{plan.batch_playlist} ({plan.batch_playlist_id})")
    if wrong:
        raise refuse(
            "session-committed-unverified",
            f"read back from the database, {', '.join(wrong)} do not hold what the split "
            f"planned; the commit landed and this answer cannot be vouched for",
            origin=_ORIGIN,
            detail={"wrong": wrong, "session": done.session_id},
        )
