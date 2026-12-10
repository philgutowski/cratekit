"""``crate playlist redate``: the playlists Cratekit dated before U1091 take the new form (U1097).

U1091 changed only the names made from then on. This plans, then renames, every
playlist whose name ends in a form Cratekit appended before it: an account
playlist's INBOX name, ``Lisa_10_27_26 2026-10-27`` to ``Lisa_10_27_26 oct 26``,
and a set's, ``3_25_26 <DJ> <set> 2-26`` to ``... feb 26``. A name is read back
by :func:`cratekit.intake.batch_name.old_inbox_form` and ``old_set_form``,
which rebuild the old form and compare, so a date the account's own name
carries is never touched.

WHERE CRATEKIT LANDS ONLY: an INBOX form anywhere under the INBOX root, a set
form under it or directly in the INSPIRATION folder. A name of either form
anywhere else is listed ``elsewhere`` and left.

NUMBERED AS A LANDING NUMBERS: two old names that become one, or a new name
already held where it would go, take `` 2`` and on, oldest first, compared
exactly as the database writer finds a playlist; nothing is ever merged.

NO READER LOSES A PLAYLIST IT FOUND. An INBOX name an intake file's record
finds by name, or a landing's batch playlist, is held ``referenced``. A set's
name is how its job, its INSPIRATION and INBOX playlists and its account
playlist find one another, so it is planned as one group: a job whose frozen
name is it is refrozen with it, a job that recomputes it is left to find the
new form while that needs no number, and the outbound ledger's record of its
account playlist moves only when ``--account`` renames that playlist too, by
identifier. A group any of these cannot follow is held ``referenced`` whole.

The rekordbox half renames by playlist id in one guarded commit, confined from
SQL to the names it planned. A rename changes a row that existed, so the
rehearsal rule always requires a rehearsal of it (U1092).

Layer: modules.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from cratekit.cli.output import digest_of
from cratekit.core import config, convergence, jobs, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import batch_name, ingest, native, rotate, set_playlist
from cratekit.intake.cli import PLAYLIST_NAME
from cratekit.write import trees

_ORIGIN = ("intake", "redate")

#: The session record's workflow and the source its commit is recorded under.
WORKFLOW = "playlist-redate"
RECORD_KEY = "playlist_redate"

#: What the plan does with each playlist it lists.
RENAME = "rename"
ELSEWHERE = "elsewhere"
REFERENCED = "referenced"

#: Where a listed playlist is.
INBOX = "INBOX"
INSPIRATION = "INSPIRATION"

#: What a rename may change on its own row, read from SQL; nothing else may change.
RENAMED_COLUMNS = frozenset({"Name", "updated_at", "usn", "rb_local_usn"})


@dataclasses.dataclass(frozen=True, slots=True)
class Item:
    """One rekordbox playlist whose name ends in an old form, and what the plan does with it."""

    playlist_id: str
    parent_id: str
    where: str
    kind: str
    name: str
    to: str
    action: str
    why: str


@dataclasses.dataclass(frozen=True, slots=True)
class Refreeze:
    """A set job whose frozen name moves with its playlists, ``name`` empty for one frozen first.

    ``key`` is the set's old name, spelled as the account and the ledger spell
    it, so the apply moves each job as soon as its own set's writes landed.
    """

    job_id: str
    name: str
    to: str
    key: str = ""


@dataclasses.dataclass(frozen=True, slots=True)
class AccountItem:
    """One set playlist on the account, recorded under an old form name, and what ``--account`` does."""

    remote_id: str
    key: str
    to: str
    action: str
    why: str


@dataclasses.dataclass(frozen=True, slots=True)
class Plan:
    """Both halves of a redate, planned: rekordbox's items, the jobs, and the account's items."""

    items: tuple[Item, ...]
    refreezes: tuple[Refreeze, ...]
    account: tuple[AccountItem, ...]
    asked_account: bool
    tree_id: str

    @property
    def renames(self) -> tuple[Item, ...]:
        return tuple(one for one in self.items if one.action == RENAME)

    @property
    def account_renames(self) -> tuple[AccountItem, ...]:
        return tuple(one for one in self.account if one.action == RENAME)

    @property
    def local_writes(self) -> bool:
        """Whether the rekordbox half writes: a rename, or a job refrozen."""
        return bool(self.renames or self.refreezes)

    @property
    def digest(self) -> str:
        """The rekordbox half's digest, which its gate and its rehearsal are bound to."""
        return digest_of(
            {
                "kind": "playlist.redate",
                "items": [dataclasses.asdict(one) for one in self.items],
                "refreezes": [dataclasses.asdict(one) for one in self.refreezes],
            }
        )

    @property
    def account_digest(self) -> str:
        """The account half's digest, which its own gate is bound to."""
        return digest_of(
            {
                "kind": "playlist.redate.account",
                "account": [dataclasses.asdict(one) for one in self.account],
                "refreezes": [dataclasses.asdict(one) for one in self.refreezes],
            }
        )


# ---------------------------------------------------------------------------
# What a reader finds by name
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True, slots=True)
class Readers:
    """Every record that finds a playlist by name, read once before anything is planned."""

    #: INBOX names an intake file's landing recorded with no id, found by name (U175).
    inbox_names: frozenset[str]
    #: Batch playlists a native landing recorded, by id: their name is the batch's.
    batch_ids: frozenset[str]
    #: Set jobs by the name they find their playlists by, each with the name
    #: frozen on it: its own, or empty for a job with none whose landing
    #: recorded its INSPIRATION playlist under that name (R-1017), which is
    #: frozen with the new name so the job still finds it.
    frozen: Mapping[str, tuple[tuple[jobs.Job, str], ...]]
    #: Set jobs with no frozen name, by each name they recompute.
    computed: Mapping[str, tuple[jobs.Job, ...]]
    #: The outbound ledger's set playlists, by the key each is recorded under.
    ledger_sets: Mapping[str, Any]


def _records(cfg: config.Config) -> list[session.SessionRecord]:
    """Every session record, REFUSED WHEN ONE CANNOT BE READ, since it may find a playlist by name."""
    parsed, unreadable = session.scan_log(cfg)
    if unreadable:
        raise refuse(
            "internal-error",
            f"{session.unread_clause(unreadable, cfg)}, so whether a landing finds one of "
            f"these playlists by its name cannot be said; nothing was planned or written",
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={
                "unreadable": [str(path) for path in unreadable],
                "unlisted": session.log_unlisted(unreadable, cfg),
            },
        )
    return list(parsed)


def readers(cfg: config.Config) -> Readers:
    """The records, the set jobs and the ledger, each read once, refusing an unreadable one."""
    from cratekit.export import set_common
    from cratekit.modules.outbound import ledger

    inbox_names: set[str] = set()
    batch_ids: set[str] = set()
    landed: dict[str, set[str]] = {}
    for record in _records(cfg):
        kept = record.detail.get(set_playlist.RECORD_KEY)
        if isinstance(kept, Mapping) and kept.get("job") and kept.get("name"):
            landed.setdefault(str(kept["job"]), set()).add(str(kept["name"]))
        for entry in record.detail.get(ingest.INBOX_PLAYLISTS_KEY) or ():
            if isinstance(entry, Mapping) and not entry.get("id") and entry.get("name"):
                inbox_names.add(str(entry["name"]))
        batch = record.detail.get(native.BATCH_PLAYLIST_KEY)
        if isinstance(batch, Mapping) and batch.get("id"):
            batch_ids.add(str(batch["id"]))
    frozen: dict[str, list[tuple[jobs.Job, str]]] = {}
    computed: dict[str, list[jobs.Job]] = {}
    with jobs.open_store() as store:
        set_jobs = [one for one in jobs.list_jobs(store) if one.handler_key == set_playlist.SET_KEY]
    for job in set_jobs:
        held = set_playlist.frozen_name(job)
        if held:
            frozen.setdefault(set_common.set_name(held), []).append((job, held))
            continue
        for name in set_common.names_for_job(job):
            computed.setdefault(name, []).append(job)
        # R-1017: a name its landing recorded, which no page word spells now.
        for name in sorted(landed.get(job.job_id, ())):
            frozen.setdefault(set_common.set_name(name), []).append((job, ""))
    ledger_sets = {name: ledger.set_playlist(cfg, name) for name in ledger.set_playlist_names(cfg)}
    return Readers(
        inbox_names=frozenset(inbox_names),
        batch_ids=frozenset(batch_ids),
        frozen={key: tuple(value) for key, value in frozen.items()},
        computed={key: tuple(value) for key, value in computed.items()},
        ledger_sets={key: value for key, value in ledger_sets.items() if value is not None},
    )


# ---------------------------------------------------------------------------
# The plan
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True, slots=True)
class _Found:
    """One live plain playlist whose name reads as an old form, before it is decided."""

    row_id: str
    parent_id: str
    where: str
    name: str
    old: batch_name.OldName


def _children(db: Any) -> dict[str, list[Any]]:
    children: dict[str, list[Any]] = {}
    for row in list(db.get_playlist()):
        if not rb_writer.node_removed(row):
            children.setdefault(str(getattr(row, "ParentID", "") or ""), []).append(row)
    return children


def _path(rows: Mapping[str, Any], row: Any) -> str:
    """Where a playlist outside the landing folders is, by its folders' names, root first."""
    names: list[str] = []
    seen: set[str] = set()
    parent = str(getattr(row, "ParentID", "") or "")
    while parent in rows and parent not in seen:
        seen.add(parent)
        names.append(str(getattr(rows[parent], "Name", "") or ""))
        parent = str(getattr(rows[parent], "ParentID", "") or "")
    return " / ".join(reversed(names)) or "the playlist root"


def _inspiration_id(db: Any, declared: taxonomy.Taxonomy) -> str:
    """The INSPIRATION folder's id, empty when none is declared or made."""
    if declared.inspiration is None:
        return ""
    folder_id, _node = set_playlist.folder_for(db, declared)
    return folder_id


def _found(db: Any, root_id: str, inspiration_id: str) -> tuple[list[_Found], list[Item], dict]:
    """Every old form name, in a landing folder or listed ``elsewhere``, and the names each scope holds."""
    children = _children(db)
    rows = {str(row.ID): row for kids in children.values() for row in kids}
    under_inbox = {str(row.ID) for row in native.inbox_nodes(db, root_id)}
    held = {
        INBOX: {str(getattr(rows[key], "Name", "") or "") for key in under_inbox if key in rows},
        INSPIRATION: {
            str(getattr(row, "Name", "") or "") for row in children.get(inspiration_id, ())
        } if inspiration_id else set(),
    }
    found: list[_Found] = []
    elsewhere: list[Item] = []
    for key in sorted(rows, key=_by_id):
        row = rows[key]
        if not rb_writer.is_plain_playlist(row):
            continue
        name = str(getattr(row, "Name", "") or "")
        old = batch_name.old_inbox_form(name) or batch_name.old_set_form(name)
        if old is None:
            continue
        parent = str(getattr(row, "ParentID", "") or "")
        if key in under_inbox:
            where = INBOX
        elif old.kind == batch_name.OLD_SET and inspiration_id and parent == inspiration_id:
            where = INSPIRATION
        else:
            elsewhere.append(
                Item(
                    key, parent, _path(rows, row), old.kind, name, "", ELSEWHERE,
                    "outside the folders Cratekit lands into, so it is not Cratekit's to rename",
                )
            )
            continue
        found.append(_Found(key, parent, where, name, old))
    return found, elsewhere, held


def _by_id(key: str) -> tuple[int, str]:
    return (int(key), key) if key.isdigit() else (1 << 62, key)


def _inbox_items(found: Sequence[_Found], held: set[str], seen: Readers) -> list[Item]:
    """Each INBOX name decided, two that become one numbered oldest first, as a landing numbers."""
    taken = set(held)
    decided: list[Item] = []
    ordered = sorted(found, key=lambda one: (one.old.base, one.old.day, one.old.count, _by_id(one.row_id)))
    for one in ordered:
        why = ""
        if one.name in seen.inbox_names:
            why = "an intake file's landing record finds it by this name"
        elif one.row_id in seen.batch_ids:
            why = "a landing records it as its batch, whose name names a folder of the music folder"
        if why:
            decided.append(Item(one.row_id, one.parent_id, one.where, one.old.kind, one.name, "", REFERENCED, why))
            continue
        count = 1
        while batch_name.numbered(one.old.base, count) in taken:
            count += 1
        to = batch_name.numbered(one.old.base, count)
        taken.add(to)
        decided.append(
            Item(one.row_id, one.parent_id, one.where, one.old.kind, one.name, to, RENAME,
                 "an account playlist's INBOX name made before U1091")
        )
    return decided


@dataclasses.dataclass
class _Group:
    """Everything that finds a set by one name, keyed by its account spelling."""

    key: str
    base: str
    found: list[_Found] = dataclasses.field(default_factory=list)


def _spelled(name: str) -> str:
    from cratekit.export import set_common

    return set_common.set_name(name)


def _free(group: _Group, count: int, held: Mapping[str, set[str]], seen: Readers) -> bool:
    """Whether the group's new name, numbered ``count``, is held nowhere a reader looks."""
    name = batch_name.numbered(group.base, count)
    spelled = _spelled(name)
    if any(name in held[one.where] for one in group.found):
        return False
    return spelled not in seen.ledger_sets and spelled not in seen.frozen


def _numbers(group: _Group, held: Mapping[str, set[str]], seen: Readers) -> set[int]:
    """Every number the group's new name is held under anywhere a reader looks, 1 for none.

    What a rerun reads when nothing carries the old name any more: a set
    renamed with a number cannot be told from another playlist holding the
    name without one, so it is never guessed.
    """
    names = {*held[INBOX], *held[INSPIRATION], *seen.ledger_sets, *seen.frozen}
    spelled = _spelled(group.base)
    found: set[int] = set()
    for name in names:
        for base in {group.base, spelled}:
            if name == base:
                found.add(1)
            elif name.startswith(base + " ") and (count := batch_name.count_of(name[len(base) + 1:])):
                found.add(count)
    return found


def _stranded(group: _Group, seen: Readers, numbers: set[int]) -> list[Item]:
    """The group's jobs, held, when a rerun cannot tell which numbered name is their set's."""
    why = (
        f"nothing carries its old name any more and its new name is held numbered "
        f"({', '.join(map(str, sorted(numbers)))}), so which playlist is its set's cannot "
        f"be told; its job keeps the name frozen on it"
    )
    return [
        Item(job.job_id, "", "frozen name", "job", name or group.key, "", REFERENCED, why)
        for job, name in seen.frozen.get(group.key, ())
    ]


def _held_by_reader(group: _Group, count: int, seen: Readers, *, account: bool, cfg) -> str:
    """Why a reader could not follow the group's rename, or ``""`` when every one can."""
    from cratekit.export import set_rename
    from cratekit.modules.outbound import ledger

    recorded = seen.ledger_sets.get(group.key)
    unfinished = [
        job for job, _name in seen.frozen.get(group.key, ())
        if job.state is not jobs.JobState.SUCCEEDED
    ]
    if count > 1 and seen.computed.get(group.key):
        return (
            f"its new name {group.base!r} is already held, and its set's job finds it by "
            f"that name with no number"
        )
    if unfinished:
        return (
            f"its set's job {unfinished[0].job_id} has not finished, so it cannot be "
            f"refrozen on its set's new name"
        )
    if recorded is not None and not account:
        return (
            "its set's account playlist is recorded under this name, so it is renamed only "
            "with --account, which moves the two together"
        )
    if recorded is not None and not ledger.product_made(cfg, recorded.remote_id):
        return "the account playlist recorded under this name is not one this product made"
    if recorded is not None and set_rename.standing_mark(cfg, recorded.remote_id) is not None:
        return (
            "its account playlist still carries an archive pass's mark, which crate sync "
            "unmark expects to find under this title"
        )
    return ""


def _refrozen(group: _Group, count: int, seen: Readers) -> list[Refreeze]:
    """Each succeeded job that finds the set by its old name, moved to the new one."""
    to = batch_name.numbered(group.base, count)
    moved: list[Refreeze] = []
    for job, name in seen.frozen.get(group.key, ()):
        if job.state is not jobs.JobState.SUCCEEDED:
            continue
        old = batch_name.old_set_form(name) if name else None
        # A frozen name keeps its own spelling; one frozen first takes the library's.
        moved.append(Refreeze(job.job_id, name, batch_name.numbered(old.base, count) if old else to, group.key))
    return moved


def _set_items(
    found: Sequence[_Found],
    held: Mapping[str, set[str]],
    seen: Readers,
    *,
    account: bool,
    cfg: config.Config,
) -> tuple[list[Item], list[Refreeze], list[AccountItem]]:
    """Each set name decided as one group with its jobs and its ledger record."""
    groups: dict[str, _Group] = {}
    for one in found:
        key = _spelled(one.name)
        groups.setdefault(key, _Group(key, one.old.base)).found.append(one)
    # A GROUP NOTHING IN REKORDBOX CARRIES ANY MORE: its account playlist, with
    # --account, and the jobs frozen on it once a rename has landed, so a
    # rerun finishes what a failure part way left (U1097).
    extra = set(seen.frozen)
    if account:
        extra |= set(seen.ledger_sets)
    for key in sorted(extra - set(groups)):
        old = batch_name.old_set_form(key)
        if old is not None:
            groups[key] = _Group(key, _spelled(old.base))
    items: list[Item] = []
    refreezes: list[Refreeze] = []
    accounted: list[AccountItem] = []
    for key in sorted(groups):
        group = groups[key]
        recorded = seen.ledger_sets.get(key)
        if not group.found:
            # A RERUN AFTER A FAILURE PART WAY: the old name is gone from
            # rekordbox. Finished only when the new name is held unnumbered.
            numbers = _numbers(group, held, seen)
            if any(number > 1 for number in numbers):
                if recorded is not None and account:
                    accounted.append(
                        AccountItem(recorded.remote_id, key, "", REFERENCED,
                                    _stranded(group, seen, numbers)[0].why
                                    if seen.frozen.get(key) else
                                    "its new name is held numbered, so which is its own "
                                    "cannot be told")
                    )
                items.extend(_stranded(group, seen, numbers))
                continue
            if recorded is None:
                if numbers == {1}:
                    refreezes.extend(_refrozen(group, 1, seen))
                continue
            if not account:
                continue
        count = 1
        while not _free(group, count, held, seen):
            count += 1
        why = _held_by_reader(group, count, seen, account=account, cfg=cfg)
        parents = [one.parent_id for one in group.found]
        if not why and len(parents) != len(set(parents)):
            why = (
                "two playlists in one folder carry this name, so which is the set's cannot "
                "be told; rename one by hand"
            )
        to = batch_name.numbered(group.base, count)
        for one in sorted(group.found, key=lambda each: _by_id(each.row_id)):
            items.append(
                Item(one.row_id, one.parent_id, one.where, one.old.kind, one.name,
                     "" if why else to, REFERENCED if why else RENAME,
                     why or "a set playlist's name made before U1091")
            )
        if recorded is not None and account:
            accounted.append(
                AccountItem(recorded.remote_id, key, "" if why else _spelled(to),
                            REFERENCED if why else RENAME,
                            why or "a set playlist's name made before U1091")
            )
        if not why:
            refreezes.extend(_refrozen(group, count, seen))
    return items, refreezes, accounted


def plan(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    account: bool = False,
) -> Plan:
    """Plan both halves on a handle opened to read. Reads, writes nothing."""
    tree_id = declared.intake.id
    root_id = rotate.anchored_root(db, tree_id, registry, holds="playlists", act="rename", origin=_ORIGIN)
    found, elsewhere, held = _found(db, root_id, _inspiration_id(db, declared))
    seen = readers(cfg)
    sets, refreezes, accounted = _set_items(
        [one for one in found if one.old.kind == batch_name.OLD_SET], held, seen,
        account=account, cfg=cfg,
    )
    # ONE NAME PER PLAYLIST UNDER INBOX, whichever form it came from: the
    # INBOX names are numbered past every set's new name, since a set's job
    # finds its INBOX playlist by that name wherever the set was renamed.
    planned_there = {one.to for one in sets if one.action == RENAME}
    inbox = _inbox_items(
        [one for one in found if one.old.kind == batch_name.OLD_INBOX],
        held[INBOX] | planned_there, seen,
    )
    items = sorted(
        [*inbox, *sets, *elsewhere],
        key=lambda one: (one.action != RENAME, one.where, one.name, _by_id(one.playlist_id)),
    )
    return Plan(
        items=tuple(items),
        refreezes=tuple(refreezes),
        account=tuple(accounted),
        asked_account=account,
        tree_id=tree_id,
    )


# ---------------------------------------------------------------------------
# The rekordbox write
# ---------------------------------------------------------------------------


def rename_violations(
    before: rb_writer.NodeTables, after: rb_writer.NodeTables, renamed: Mapping[str, str]
) -> list[str]:
    """Every difference between two readings the planned renames do not explain. PURE.

    Content and memberships unchanged; no playlist row added or gone; each
    renamed row carrying its new name and changing nothing but its name and
    bookkeeping; every other row unchanged.
    """
    violations: list[str] = []
    if before.content != after.content:
        violations.append("a content row changed, and a rename touches no track")
    if before.memberships != after.memberships:
        violations.append("a membership row changed, and a rename moves no track")
    if set(before.playlists) != set(after.playlists):
        violations.append("a playlist row was added or disappeared")
    columns = before.playlist_columns
    name_at = columns.index("Name")
    for key in sorted(set(before.playlists) & set(after.playlists)):
        old, new = before.playlists[key], after.playlists[key]
        changed = {column for column, was, now in zip(columns, old, new) if was != now}
        if key in renamed:
            if str(new[name_at]) != renamed[key]:
                violations.append(f"the playlist {key!r} is not named {renamed[key]!r}")
            stray = changed - RENAMED_COLUMNS
        else:
            stray = changed
        if stray:
            violations.append(
                f"the playlist {key!r} changed {sorted(stray)}, which no planned rename explains"
            )
    return violations


def _stale(item: Item, why: str) -> Exception:
    return refuse(
        "decision-stale",
        f"the playlist {item.name!r} (row {item.playlist_id}) {why} since the plan was read, "
        f"so nothing was written",
        steps=("run crate playlist redate again and approve the plan as it is now",),
        origin=_ORIGIN,
        detail={"playlist": item.playlist_id, "name": item.name, "to": item.to},
    )


def _recheck(db: Any, renames: Sequence[Item]) -> dict[str, Any]:
    """Each planned playlist live, plain, under its parent and named as planned, on this handle."""
    rows: dict[str, Any] = {}
    siblings: dict[str, set[str]] = {}
    for item in renames:
        row = db.get_playlist(ID=item.playlist_id)
        if row is None or rb_writer.node_removed(row) or not rb_writer.is_plain_playlist(row):
            raise _stale(item, "is not a live playlist any more")
        if str(getattr(row, "Name", "") or "") != item.name:
            raise _stale(item, "was renamed")
        if str(getattr(row, "ParentID", "") or "") != item.parent_id:
            raise _stale(item, "was moved")
        rows[item.playlist_id] = row
    for row in list(db.get_playlist()):
        if not rb_writer.node_removed(row):
            siblings.setdefault(str(getattr(row, "ParentID", "") or ""), set()).add(
                str(getattr(row, "Name", "") or "")
            )
    targets: set[tuple[str, str]] = set()
    for item in renames:
        if item.to in siblings.get(item.parent_id, set()):
            raise _stale(item, f"would take the name {item.to!r}, which its folder now holds,")
        if (item.parent_id, item.to) in targets:
            raise _stale(item, f"would take the name {item.to!r}, which another rename takes,")
        targets.add((item.parent_id, item.to))
    return rows


def _record_redate_commit(record: session.SessionRecord, *, renamed: int, cfg: config.Config) -> None:
    if renamed <= 0:
        return
    session.record_commit(
        record,
        RECORD_KEY,
        session.ChangeSummary((session.TreeChange(tree=RECORD_KEY, updated=renamed),)),
        cfg,
    )


@dataclasses.dataclass(frozen=True, slots=True)
class Written:
    """What the rekordbox half wrote, read back after the commit."""

    renamed: tuple[tuple[str, str], ...]
    session_id: str


def write(
    cfg: config.Config,
    db: Any,
    planned: Plan,
    *,
    analysis_roots: Iterable[Path | str],
    registry: tree_registry.Registry | None = None,
) -> Written:
    """Rename every planned playlist by id in one guarded commit, confined from SQL, and read back.

    THE PLAN IS CHECKED AGAIN ON THIS HANDLE, and the commit refused before it
    lands if SQL shows any change but the planned names.
    """
    watched = [Path(root) for root in analysis_roots]
    renames = planned.renames
    if not renames:
        return Written((), "")
    rows = _recheck(db, renames)
    if any(item.where == INBOX for item in renames):
        convergence.assert_tree_writable(
            cfg, db, planned.tree_id, registry if registry is not None else tree_registry.read(cfg)
        )
    renamed = {item.playlist_id: item.to for item in renames}
    with session.assert_gates(
        cfg, workflow=WORKFLOW, analysis_roots=watched, keep=session.Keep.RECORD
    ) as gates:
        record, _capture = trees.attached_capture(gates, cfg, db)
        with rb_writer.commit_witness(db) as witness:
            try:
                before = rb_writer.node_tables(db)
                for item in renames:
                    db.rename_playlist(rows[item.playlist_id], item.to)
                db.session.flush()
                violations = rename_violations(before, rb_writer.node_tables(db), renamed)
                if violations:
                    db.rollback()
                    raise refuse(
                        "whitelist-violation",
                        "the renames reached rows the plan did not name, read from SQL "
                        "before the commit, so nothing was written:\n  - "
                        + "\n  - ".join(violations),
                        origin=_ORIGIN,
                        detail={"violations": violations},
                    )
                rb_writer.commit_guarded(db)
            except BaseException:
                trees.rollback_quietly(db)
                if witness.landed:
                    _record_redate_commit(record, renamed=len(renames), cfg=cfg)
                raise
        _record_redate_commit(record, renamed=len(renames), cfg=cfg)
        convergence.record_fingerprint(cfg, db)
        session_id = record.session_id
    read = tuple(
        (item.playlist_id, str(getattr(db.get_playlist(ID=item.playlist_id), "Name", "") or ""))
        for item in renames
    )
    return Written(read, session_id)


def assert_read_back(planned: Plan, written: Written) -> None:
    """Refuse an answer the database does not hold: each renamed playlist under its new name."""
    wanted = {item.playlist_id: item.to for item in planned.renames}
    wrong = [f"{key}: {name!r}, planned {wanted.get(key)!r}" for key, name in written.renamed if wanted.get(key) != name]
    if wrong or len(written.renamed) != len(wanted):
        raise refuse(
            "internal-error",
            "the renames committed but did not read back as planned: " + "; ".join(wrong or ["a rename is missing"]),
            remedy=Remedy.REPORT_DEFECT,
            origin=_ORIGIN,
            detail={"wrong": wrong},
        )


# ---------------------------------------------------------------------------
# The account and the jobs
# ---------------------------------------------------------------------------


@dataclasses.dataclass
class AccountDone:
    """What the account half and the jobs wrote, for the report and a failure part way."""

    renamed: list[str] = dataclasses.field(default_factory=list)
    rekeyed: list[str] = dataclasses.field(default_factory=list)
    refrozen: list[str] = dataclasses.field(default_factory=list)


def _refrozen_now(store: Any, refreezes: Sequence[Refreeze], done: AccountDone) -> None:
    for one in refreezes:
        jobs.refreeze(store, one.job_id, PLAYLIST_NAME, one.to)
        done.refrozen.append(one.job_id)


def apply_rest(cfg: config.Config, remote: Any, planned: Plan, done: AccountDone) -> AccountDone:
    """After the rekordbox commit: each set's account playlist, its record, then its jobs, into ``done``.

    SET BY SET, so a refusal part way leaves every set before it whole and
    every set after it where a rerun finds it. The jobs of a set with no
    account playlist to retitle move first. For each one retitled: the title,
    the write a person sees, then the ledger record, then its jobs, so a rerun
    after a failure finds the playlist under the name its record still has.
    """
    from cratekit.modules.outbound import ledger

    retitled = {one.key: one for one in planned.account_renames}
    by_set: dict[str, list[Refreeze]] = {}
    for one in planned.refreezes:
        by_set.setdefault(one.key, []).append(one)
    with jobs.open_store() as store:
        _refrozen_now(
            store,
            [one for key, kept in by_set.items() if key not in retitled for one in kept],
            done,
        )
        for item in planned.account_renames:
            remote.rename_playlist(item.remote_id, item.to)
            done.renamed.append(item.remote_id)
            if ledger.rename_set_playlist(cfg, item.key, item.to, item.remote_id):
                done.rekeyed.append(item.remote_id)
            _refrozen_now(store, by_set.get(item.key, ()), done)
    return done


__all__ = [
    "ELSEWHERE", "INBOX", "INSPIRATION", "REFERENCED", "RENAME", "WORKFLOW", "AccountDone",
    "AccountItem", "Item", "Plan", "Readers", "Refreeze", "Written", "apply_rest",
    "assert_read_back", "plan", "readers", "rename_violations", "write",
]
