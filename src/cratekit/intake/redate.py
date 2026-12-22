"""``crate playlist redate``: the playlists Cratekit dated before U1091 and U1162 take the new form (U1097).

U1091 changed only the names made from then on. This plans, then renames, every
playlist whose name ends in a form Cratekit appended before it: an account
playlist's INBOX name, ``Lisa_10_27_26 2026-10-27`` to ``Lisa_10_27_26 oct 26``,
and a set's, ``3_25_26 <DJ> <set> 2-26`` to ``... feb 26``. A name is read back
by :func:`cratekit.intake.batch_name.old_inbox_form` and ``old_set_form``,
which rebuild the old form and compare, so a date the account's own name
carries is never touched.

A DATE FIRST BATCH PLAYLIST (U1162), ``2026-12-18 Sample Crate 2``, takes the
month at the end a landing names by now, ``Sample Crate dec 26`` and its
number, read back by :func:`cratekit.intake.batch_name.date_first_form`, only
directly under INBOX or in a year of its Archive, where a batch is. Renamed when
a native landing's record names it by id, which every reader of a batch
follows; held ``referenced`` directly under INBOX when only its name and its
batch folder make it one, rotate's ``dated name``; not listed when neither
does, a person's own. Its folder on the volume is never renamed.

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

THE ACCOUNT'S OWN SET PLAYLISTS (U1105). With ``--account`` the account's root
folders are read too: a playlist in a set folder (``Downloaded Sets <year>``,
or one the ledger records for sets) whose title is a set's old form, which the
ledger does not record, is renamed to its rekordbox twin's new name, this
run's or an earlier one's, number and all, or with no twin by the same rule,
then recorded in the ledger under it. One Cratekit cannot show it made, or
whose twin cannot be told, is listed with why and left; one read again under
another title at the apply is left for the next run.

THE ACCOUNT'S EXPORTS FOLDER (U1110). A set's old form name there is an
export's copy of the set: renamed by identifier to its twin's new name when
the export ledger records it from one of its set's playlists in the landing
folders, or with no record when its twin in rekordbox carries the name, its
export record moved to the library path's new name first, never recorded as
the set and moving no job; with neither proof it is listed ``elsewhere``.

The rekordbox half renames by playlist id in one guarded commit, confined from
SQL to the names it planned. A rename changes a row that existed, so the
rehearsal rule always requires a rehearsal of it (U1092).

Layer: modules.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from cratekit.cli.output import digest_of
from cratekit.core import config, convergence, jobs, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import Remedy
from cratekit.intake import batch_name, inbox_order, ingest, native, rotate, set_playlist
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
    """One set playlist on the account under an old form name, and what ``--account`` does.

    ``recorded`` is False for one the ledger never recorded (U1105), read from
    its folder: its folder, its title as read and its set folder's year, so
    the apply reads it again, records it under ``key`` and, once retitled,
    moves the record to ``to``.
    """

    remote_id: str
    key: str
    to: str
    action: str
    why: str
    folder: str = ""
    folder_id: str = ""
    title: str = ""
    year: str = ""
    recorded: bool = True
    #: U1110. In the account's Exports folder: an export's copy of the set,
    #: renamed by identifier, never recorded as the set and moving no job.
    exported: bool = False
    #: U1110. The export ledger's key for it, its library playlist's path,
    #: and the same path under the new name it moves to; empty for none.
    export_key: str = ""
    export_to: str = ""


@dataclasses.dataclass(frozen=True, slots=True)
class Plan:
    """Both halves of a redate, planned: rekordbox's items, the jobs, and the account's items."""

    items: tuple[Item, ...]
    refreezes: tuple[Refreeze, ...]
    account: tuple[AccountItem, ...]
    asked_account: bool
    tree_id: str
    #: U1105. Jobs frozen on a set's old name that only an account playlist the
    #: ledger never recorded carries, moved once that playlist is retitled.
    account_refreezes: tuple[Refreeze, ...] = ()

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
                "account_refreezes": [dataclasses.asdict(one) for one in self.account_refreezes],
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


def _folders(rows: Mapping[str, Any], row: Any) -> list[str]:
    """The names of the folders a playlist is in, root first, the playlist root left out."""
    names: list[str] = []
    seen: set[str] = set()
    parent = str(getattr(row, "ParentID", "") or "")
    while parent in rows and parent not in seen:
        seen.add(parent)
        names.append(str(getattr(rows[parent], "Name", "") or ""))
        parent = str(getattr(rows[parent], "ParentID", "") or "")
    return list(reversed(names))


def _path(rows: Mapping[str, Any], row: Any) -> str:
    """Where a playlist outside the landing folders is, by its folders' names, root first."""
    return " / ".join(_folders(rows, row)) or "the playlist root"


def _landing_paths(db: Any, root_id: str, inspiration_id: str) -> frozenset[str]:
    """Every plain playlist under INBOX or directly in INSPIRATION, as an export's key spells it (U1110).

    The folders' names and its own, ``/`` joined with the playlist root left
    out, as ``export playlist`` records the library playlist it wrote.
    """
    children = _children(db)
    rows = {str(row.ID): row for kids in children.values() for row in kids}
    under_inbox = {str(row.ID) for row in native.inbox_nodes(db, root_id)}
    return frozenset(
        "/".join([*_folders(rows, row), str(getattr(row, "Name", "") or "")])
        for key, row in rows.items()
        if rb_writer.is_plain_playlist(row)
        and (key in under_inbox or (inspiration_id and str(getattr(row, "ParentID", "") or "") == inspiration_id))
    )


def _inspiration_id(db: Any, declared: taxonomy.Taxonomy) -> str:
    """The INSPIRATION folder's id, empty when none is declared or made."""
    if declared.inspiration is None:
        return ""
    folder_id, _node = set_playlist.folder_for(db, declared)
    return folder_id


def _batch_places(children: Mapping[str, list[Any]], root_id: str, archive: str | None) -> frozenset[str]:
    """Where a batch playlist is (U1162): directly under INBOX, or in a year of INBOX's Archive."""
    places = {root_id}
    for key, kind in rotate.archive_kinds(children.get(root_id, ()), archive).items():
        if kind != rotate.LEFT_ARCHIVE:
            continue
        places.update(
            str(row.ID)
            for row in children.get(key, ())
            if rb_writer.is_folder(row) and rotate.year_of(str(getattr(row, "Name", "") or "")) is not None
        )
    return frozenset(places)


def _found(
    db: Any, root_id: str, inspiration_id: str, *, archive: str | None,
    counted: Callable[[str], bool],
) -> tuple[list[_Found], list[Item], dict]:
    """Every old form name, in a landing folder or listed ``elsewhere``, and the names each scope holds.

    A DATE FIRST BATCH NAME (U1162) is read only where a batch is, directly
    under INBOX or in a year of its ``archive``, ``counted`` saying whether a
    name is a batch's so its last number is the folder's count.
    """
    children = _children(db)
    rows = {str(row.ID): row for kids in children.values() for row in kids}
    under_inbox = {str(row.ID) for row in native.inbox_nodes(db, root_id)}
    places = _batch_places(children, root_id, archive)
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
        parent = str(getattr(row, "ParentID", "") or "")
        old = batch_name.old_inbox_form(name) or batch_name.old_set_form(name)
        if old is None and key in under_inbox and parent in places:
            old = batch_name.date_first_form(name, counted=counted)
        if old is None:
            continue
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


#: Why each kind of INBOX name is renamed.
_RENAMED_WHY = {
    batch_name.OLD_INBOX: "an account playlist's INBOX name made before U1091",
    batch_name.OLD_BATCH: "a batch playlist named date first before U1162",
}


def _batch_held(
    one: _Found, seen: Readers, root_id: str, there: Callable[[str], bool | None]
) -> str | None:
    """Why a date first name is held, ``""`` to rename it, or None when it is no batch at all (U1162).

    A native landing's record names its batch playlist BY IDENTIFIER, the one
    way rotate, ``analyze check`` and a landing into it again find it, so the
    name is free to move. One the record does not name is a batch only by its
    name and the folder of that name (rotate's ``dated name``): directly under
    INBOX a new name would hide it from rotate, so it is held; in Archive's
    years nothing reads it by name. A name with no folder and no record is no
    batch, a person's, and not listed.
    """
    if one.row_id in seen.batch_ids:
        return ""
    present = there(one.name)
    if present is None:
        return (
            "the music folder could not be read, so whether a batch folder of this "
            "name proves it a batch cannot be told"
        )
    if not present:
        return None
    if one.parent_id == root_id:
        return (
            "no landing record names it, so rotate finds it as a batch by this name and "
            "its batch folder of the same name, which a new name would hide"
        )
    return ""


def _inbox_items(
    found: Sequence[_Found], held: set[str], seen: Readers, *, root_id: str,
    there: Callable[[str], bool | None],
) -> list[Item]:
    """Each INBOX name decided, two that become one numbered oldest first, as a landing numbers.

    An account playlist's old name and a date first batch's (U1162) are numbered
    against one set, since both become names under INBOX.
    """
    taken = set(held)
    decided: list[Item] = []
    ordered = sorted(found, key=lambda one: (one.old.base, one.old.day, one.old.count, _by_id(one.row_id)))
    for one in ordered:
        why: str | None = ""
        if one.name in seen.inbox_names:
            why = "an intake file's landing record finds it by this name"
        elif one.old.kind == batch_name.OLD_BATCH:
            why = _batch_held(one, seen, root_id, there)
            if why is None:
                continue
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
                 _RENAMED_WHY[one.old.kind])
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
) -> tuple[list[Item], list[Refreeze], list[AccountItem], dict[str, _Twin]]:
    """Each set name decided as one group with its jobs and its ledger record.

    Also each group rekordbox carries, by its key, with its new name or why it
    is held: the twin an account playlist the ledger never recorded follows.
    """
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
    twins: dict[str, _Twin] = {}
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
        twins[key] = _Twin("" if why else to, why)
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
    return items, refreezes, accounted, twins


# ---------------------------------------------------------------------------
# The account's own set playlists, those the ledger never recorded (U1105)
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True, slots=True)
class _Listed:
    """One account playlist as the plan read it, in a root folder of the account."""

    remote_id: str
    title: str
    folder_id: str
    folder: str
    #: The year of the set folder it is in, empty outside one.
    year: str
    sets: bool
    #: In the account's Exports folder (U1110), and not a set folder.
    exports: bool = False


def _set_folder_years(cfg: config.Config) -> dict[str, str]:
    """Each root folder id the ledger records for a year's sets, to its year."""
    from cratekit.modules.outbound import ledger

    return {
        folder_id: year
        for name, folder_id in ledger.set_folders(cfg).items()
        if (year := _set_year(name))
    }


def _set_year(name: str) -> str:
    """The year a ``Downloaded Sets <year>`` folder is named for, or ``""`` for any other name."""
    from cratekit.modules.outbound import sets

    year = name[len(sets.FOLDER_PREFIX):] if name.startswith(sets.FOLDER_PREFIX) else ""
    return year if len(year) == 4 and year.isascii() and year.isdigit() else ""


def _account_listed(cfg: config.Config, remote: Any) -> tuple[list[_Listed], list[AccountItem]]:
    """Every playlist in a root folder of the account, and each folder that could not be listed.

    READ ONLY. A SET FOLDER is ``Downloaded Sets <year>`` or one the ledger
    records for a year's sets; the EXPORTS FOLDER is the one ``export playlist``
    files into, as :func:`kinds.decide` finds it (U1110); the rest are read so
    a set filed elsewhere is listed rather than passed over.
    """
    from cratekit.core.cause import CratekitError
    from cratekit.modules.outbound import kinds

    recorded = _set_folder_years(cfg)
    folders = remote.folders()
    exports = kinds.decide(cfg, kinds.EXPORTS, folders).folder_id
    listed: list[_Listed] = []
    unread: list[AccountItem] = []
    for folder_id, folder in sorted(folders.items(), key=lambda one: (one[1], one[0])):
        year = recorded.get(folder_id) or _set_year(folder)
        try:
            playlists = remote.folder_playlists(folder_id)
        except CratekitError as exc:
            unread.append(
                AccountItem(
                    "", folder, "", REFERENCED,
                    f"the account folder could not be listed ({exc.cause.message}), so any "
                    f"set playlist in it is left for the next run",
                    folder=folder, folder_id=folder_id, recorded=False,
                )
            )
            continue
        for remote_id, title in sorted(playlists.items(), key=lambda one: (one[1], one[0])):
            listed.append(_Listed(
                str(remote_id), str(title or ""), folder_id, folder, year, bool(year),
                not year and folder_id == exports,
            ))
    return listed, unread


def _near_set_form(title: str) -> bool:
    """Whether a title reads as a set's old form once a zero padded month loses its zero.

    Cratekit never wrote ``05-26``, so such a title is listed and left, never renamed.
    """
    head, _, last = title.rpartition(" ")
    if not (len(last) == 5 and last[0] == "0" and last[1].isdigit() and last[2] == "-"):
        return False
    return batch_name.old_set_form(f"{head} {last[1:]}") is not None


@dataclasses.dataclass(frozen=True, slots=True)
class _Twin:
    """What the rekordbox half decided for a set this run: its new name, or why it is held."""

    to: str
    why: str


def _left(one: _Listed, key: str, action: str, why: str) -> AccountItem:
    return AccountItem(
        one.remote_id, key, "", action, why,
        folder=one.folder, folder_id=one.folder_id, title=one.title, year=one.year, recorded=False,
        exported=one.exports,
    )


def _unprovable(cfg: config.Config, one: _Listed, key: str, seen: Readers) -> str:
    """Why Cratekit cannot show it made this set playlist, or ``""`` when it can."""
    from cratekit.export import set_rename
    from cratekit.modules.outbound import ledger

    other = seen.ledger_sets.get(key)
    if other is not None:
        return (
            f"the ledger records another account playlist, {other.remote_id}, under this "
            f"name, so this one is a second copy of the set; left for a person"
        )
    if ledger.product_made(cfg, one.remote_id):
        return "the ledger records it as another kind of playlist, so it is not a set's to rename"
    if set_rename.standing_mark(cfg, one.remote_id) is not None:
        return (
            "it still carries an archive pass's mark, which crate sync unmark expects to "
            "find under this title"
        )
    return ""


def _account_target(
    one: _Listed,
    old: batch_name.OldName,
    twin: _Twin | None,
    held: Mapping[str, set[str]],
    seen: Readers,
    others: set[str],
    *,
    exports: bool = False,
) -> tuple[str, int, str]:
    """``(new title, its number, "")``, or ``("", 0, why)`` when it cannot be renamed to match.

    ``others`` are the titles the set folders hold for other playlists and
    this run's other account renames: a twin's name one of them holds is left,
    and a name with no twin is numbered past them. A name with no twin needs
    nothing else, since any number a reader holds is a twin. An export's copy
    (``exports``, U1110) reads ``others`` in the Exports folder alone and is
    never the set's ledger record, so a set copy recorded under its new name
    does not hold it.
    """
    base = old.base
    if twin is not None:
        if twin.why:
            return "", 0, f"its set's playlists in rekordbox are left as they are: {twin.why}"
        to, count = _spelled(twin.to), 0
    else:
        numbers = _numbers(_Group(_spelled(one.title), base), held, seen)
        if len(numbers) > 1:
            return "", 0, (
                f"its new name is held under several numbers "
                f"({', '.join(map(str, sorted(numbers)))}), so which is its set's twin "
                f"cannot be told"
            )
        if any(number > 1 for number in numbers) and seen.frozen.get(_spelled(one.title)):
            return "", 0, (
                "its set's job is still frozen on its old name and its new name is held "
                "numbered, so which playlist is its set's cannot be told"
            )
        count = min(numbers) if numbers else 1
        while not numbers and _spelled(batch_name.numbered(base, count)) in others:
            count += 1
        if not numbers:
            return _spelled(batch_name.numbered(base, count)), count, ""
        to = _spelled(batch_name.numbered(base, count))
    recorded = None if exports else seen.ledger_sets.get(to)
    if recorded is not None:
        return "", 0, (
            f"the ledger records another account playlist, {recorded.remote_id}, under "
            f"its new name {to!r}, so this one is a second copy of the set; left for a person"
        )
    if to in others:
        return "", 0, (
            f"its new name {to!r} is already taken by another playlist in the "
            f"{'Exports folder' if exports else 'set folders'} on the account or by another "
            f"rename, so it is left for a person"
        )
    return to, count, ""


def _account_items(
    cfg: config.Config,
    listed: Sequence[_Listed],
    twins: Mapping[str, _Twin],
    held: Mapping[str, set[str]],
    seen: Readers,
    renamed: Iterable[str],
    refrozen: Iterable[str],
    left: frozenset[str] = frozenset(),
    landing: frozenset[str] = frozenset(),
) -> tuple[list[AccountItem], list[Refreeze]]:
    """Each account set playlist the ledger does not record, decided, and the jobs it moves (U1105).

    One the ledger records as a set is left to the ledger's own item. One whose
    rekordbox twin was renamed, this run or before, takes the twin's new name,
    number and all; one with no twin takes the same rule's, numbered past every
    title the set folders hold. Every other is listed with why and left. A
    succeeded job frozen on its old name that nothing in rekordbox carries
    moves with it, unless the rekordbox half already moves it (``refrozen``).
    One in the Exports folder is an export's copy, decided by
    :func:`_export_item` (U1110); ``left`` are the set names a playlist in
    rekordbox outside the landing folders still carries, ``landing`` the
    library paths of the playlists in the landing folders.
    """
    from cratekit.modules.outbound import ledger
    from cratekit.sync.playlists import is_swept_name, untaken_name

    recorded = {one.remote_id for one in seen.ledger_sets.values()}
    keys: dict[tuple[bool, str], int] = {}
    reads: list[tuple[_Listed, batch_name.OldName]] = []
    items: list[AccountItem] = []
    for one in listed:
        if one.remote_id in recorded:
            continue
        old = batch_name.old_set_form(one.title)
        if old is None:
            if is_swept_name(one.title) and batch_name.old_set_form(untaken_name(one.title)):
                items.append(_left(one, _spelled(one.title), REFERENCED, (
                    "it carries the old DOWNLOADED prefix, so it is an archive pass's to "
                    "rename, not this one's"
                )))
            elif _near_set_form(one.title):
                items.append(_left(one, _spelled(one.title), ELSEWHERE, (
                    "it ends in a zero padded month, a form Cratekit never wrote, so it is "
                    "not Cratekit's to rename; rename it by hand"
                )))
            continue
        if not one.sets and not one.exports:
            items.append(_left(one, _spelled(one.title), ELSEWHERE, (
                "outside the account's set folders and its Exports folder, so Cratekit cannot "
                "show it made it"
            )))
            continue
        scope = (one.exports, _spelled(one.title))
        keys[scope] = keys.get(scope, 0) + 1
        reads.append((one, old))
    titles = {_spelled(one.title) for one in listed if one.sets}
    shelf = {_spelled(one.title) for one in listed if one.exports}
    exported = ledger.exported_keys(cfg)
    taken = set(renamed)
    moved = set(refrozen)
    refreezes: list[Refreeze] = []
    for one, old in reads:
        key = _spelled(one.title)
        if one.exports:
            # AN EXPORT'S COPY: its own scope, no record as the set, no job.
            items.append(_export_item(
                cfg, one, old, twins.get(key), held, seen,
                exported.get(one.remote_id, ()), keys[(True, key)] > 1,
                shelf - {key}, key in left, landing,
            ))
            continue
        why = _unprovable(cfg, one, key, seen)
        if not why and keys[(False, key)] > 1:
            why = (
                "two account playlists in the set folders carry this name, so which is the "
                "set's cannot be told; rename one by hand"
            )
        unfinished = [
            job for job, _name in seen.frozen.get(key, ())
            if job.state is not jobs.JobState.SUCCEEDED
        ]
        if not why and unfinished and key not in twins:
            why = (
                f"its set's job {unfinished[0].job_id} has not finished, so it cannot be "
                f"refrozen on its set's new name"
            )
        to, count = "", 0
        if not why:
            to, count, why = _account_target(
                one, old, twins.get(key), held, seen, {*taken, *(titles - {key})}
            )
        if why:
            items.append(_left(one, key, REFERENCED, why))
            continue
        taken.add(to)
        if key not in twins and key not in moved:
            # NOTHING IN REKORDBOX MOVES ITS JOB, so the account's rename does.
            refreezes.extend(_refrozen(_Group(key, old.base), max(count, 1), seen))
        items.append(AccountItem(
            one.remote_id, key, to, RENAME,
            "a set playlist on the account the ledger never recorded, renamed to match "
            "its set's name in rekordbox",
            folder=one.folder, folder_id=one.folder_id, title=one.title, year=one.year,
            recorded=False,
        ))
    return items, refreezes


def _export_item(
    cfg: config.Config,
    one: _Listed,
    old: batch_name.OldName,
    twin: _Twin | None,
    held: Mapping[str, set[str]],
    seen: Readers,
    records: Sequence[str],
    twice: bool,
    others: set[str],
    stays: bool,
    landing: frozenset[str],
) -> AccountItem:
    """A set's old form name in the account's Exports folder, decided (U1110).

    AN EXPORT'S COPY, NOT THE SET'S OWN PLAYLIST. Cratekit shows it made it by
    its set's twin in rekordbox, renamed this run or an earlier one, or by the
    export ledger's record of its identifier (``records``, the library paths
    it is recorded under); with neither it is listed ``elsewhere``. It takes
    the twin's name, number and all, or the same rule's name numbered past
    ``others``, the Exports folder's titles. It is renamed by identifier and
    its export record, a library path ending in its title, moves to the same
    path under the new name; a record already under the new name, as a rerun
    or an export since the rekordbox rename leaves it, stays. It is never
    recorded as the set and never moves a job.

    WHICH PLAYLIST IT WAS EXPORTED FROM DECIDES, NOT ITS NAME. One the export
    ledger records is its set's copy only when the record's library path,
    under its old name or its new one, is a playlist in the landing folders
    (``landing``), since a copy exported from a playlist a person keeps
    elsewhere, or deleted since, is not its set's (round two). One with no
    record is told by name alone, so it is held while a playlist in rekordbox
    outside the landing folders still carries its old name (``stays``,
    round one).
    """
    from cratekit.export import set_rename
    from cratekit.modules.outbound import ledger

    key = _spelled(one.title)
    if twin is None and not records and not _numbers(_Group(key, old.base), held, seen):
        return _left(one, key, ELSEWHERE, (
            "in the account's Exports folder, but no set in rekordbox, job or ledger "
            "carries its new name and the export ledger does not record it, so Cratekit "
            "cannot show it made it"
        ))
    why = ""
    if not records and ledger.product_made(cfg, one.remote_id):
        why = "the ledger records it as another kind of playlist, so it is not a set's to rename"
    elif set_rename.standing_mark(cfg, one.remote_id) is not None:
        why = (
            "it still carries an archive pass's mark, which crate sync unmark expects to "
            "find under this title"
        )
    elif stays and not records:
        why = (
            "a playlist in rekordbox outside the folders Cratekit lands into still carries "
            "this name, so which playlist it was exported from cannot be told"
        )
    elif twice:
        why = (
            "two playlists in the account's Exports folder carry this name, so which "
            "follows the set cannot be told; rename one by hand"
        )
    elif len(records) > 1:
        why = (
            f"the export ledger records it under {len(records)} library playlists "
            f"({', '.join(records)}), so which record moves with it cannot be told"
        )
    to = ""
    if not why:
        to, _count, why = _account_target(one, old, twin, held, seen, others, exports=True)
    export_to = ""
    if not why and records:
        head, sep, last = records[0].rpartition("/")
        # A RECORD ALREADY UNDER THE NEW NAME STAYS where it is.
        export_to = records[0] if last == to else f"{head}{sep}{to}"
        holder = ledger.playlist_remote_id(cfg, export_to)
        if last not in (one.title, to):
            why = (
                f"the export ledger records it from the library playlist {records[0]!r}, "
                f"whose name is neither its title nor its new name, so its record cannot "
                f"move with it"
            )
        elif records[0] not in landing and export_to not in landing:
            why = (
                f"the export ledger records it from the library playlist {records[0]!r}, "
                f"which is not one of its set's playlists in the folders Cratekit lands "
                f"into, so it is not its set's copy to rename"
            )
        elif holder and holder != one.remote_id:
            why = (
                f"the export ledger already records {export_to!r} as another account "
                f"playlist, {holder}, so its record cannot move there"
            )
    if why:
        return _left(one, key, REFERENCED, why)
    return dataclasses.replace(
        _left(one, key, RENAME, (
            "a set's copy an export filed in the account's Exports folder, renamed to "
            "match its set's name in rekordbox"
        )),
        to=to, export_key=records[0] if records else "", export_to=export_to,
    )


def plan(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    account: bool = False,
    remote: Any = None,
) -> Plan:
    """Plan both halves on a handle opened to read. Reads, writes nothing.

    With ``account`` and a ``remote``, the account's folders are read too, for
    the set playlists the ledger never recorded (U1105); a rehearsal passes
    none, since it touches nothing on the account.
    """
    tree_id = declared.intake.id
    root_id = rotate.anchored_root(db, tree_id, registry, holds="playlists", act="rename", origin=_ORIGIN)
    seen = readers(cfg)
    inbox_held = frozenset(native.inbox_held(db, root_id))
    found, elsewhere, held = _found(
        db, root_id, _inspiration_id(db, declared), archive=inbox_order.archive_display(declared),
        counted=lambda head: head in inbox_held or batch_name.taken(cfg, head),
    )
    sets, refreezes, accounted, twins = _set_items(
        [one for one in found if one.old.kind == batch_name.OLD_SET], held, seen,
        account=account, cfg=cfg,
    )
    # A SET LEFT ELSEWHERE IN REKORDBOX is a twin too: its account copy is left with it.
    for one in elsewhere:
        if one.kind == batch_name.OLD_SET:
            twins.setdefault(_spelled(one.name), _Twin("", (
                f"its playlist in rekordbox is in {one.where}, outside the folders Cratekit "
                f"lands into, and is left there"
            )))
    account_refreezes: list[Refreeze] = []
    if account and remote is not None:
        listed, unread = _account_listed(cfg, remote)
        found_items, account_refreezes = _account_items(
            cfg, listed, twins, held, seen,
            [one.to for one in accounted if one.action == RENAME],
            [one.key for one in refreezes],
            frozenset(_spelled(one.name) for one in elsewhere if one.kind == batch_name.OLD_SET),
            _landing_paths(db, root_id, _inspiration_id(db, declared)),
        )
        accounted = [*accounted, *found_items, *unread]
    # ONE NAME PER PLAYLIST UNDER INBOX, whichever form it came from: the
    # INBOX names are numbered past every set's new name, since a set's job
    # finds its INBOX playlist by that name wherever the set was renamed.
    planned_there = {one.to for one in sets if one.action == RENAME}
    inbox = _inbox_items(
        [one for one in found if one.old.kind in (batch_name.OLD_INBOX, batch_name.OLD_BATCH)],
        held[INBOX] | planned_there, seen,
        root_id=root_id, there=lambda name: rotate.batch_folder_there(cfg, name),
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
        account_refreezes=tuple(account_refreezes),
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
    # THE READING BEFORE IS TAKEN FIRST, with the automatic flush suspended
    # (U1174, as U1104 did for the twins): SQLAlchemy 2.1 flushes on the textual
    # reads in the recheck, the gates and the capture, and 2.0 does not, so a
    # reading after them held work pending on the handle on one version only.
    with rb_writer._no_autoflush(getattr(db, "session", None)):
        before = rb_writer.node_tables(db)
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
    #: U1105. Account playlists the ledger never recorded whose title, read
    #: again, was not the one planned, each left for the next run.
    stale: list[AccountItem] = dataclasses.field(default_factory=list)


def _refrozen_now(store: Any, refreezes: Sequence[Refreeze], done: AccountDone) -> None:
    for one in refreezes:
        jobs.refreeze(store, one.job_id, PLAYLIST_NAME, one.to)
        done.refrozen.append(one.job_id)


def apply_rest(cfg: config.Config, remote: Any, planned: Plan, done: AccountDone) -> AccountDone:
    """After the rekordbox commit: each set's account playlist, its record, then its jobs, into ``done``.

    SET BY SET, so a refusal part way leaves every set before it whole and
    every set after it where a rerun finds it. The jobs of a set with no
    account playlist to retitle move first; one the ledger never recorded is
    read again, recorded under its old title, retitled and its record moved in
    its turn, its jobs after it, even when it is left stale (U1105). For each one retitled: the title,
    the write a person sees, then the ledger record, then its jobs, so a rerun
    after a failure finds the playlist under the name its record still has.
    An export's copy in the Exports folder moves its export record before its
    title and no job (U1110, :func:`_export_retitled`).
    """
    from cratekit.modules.outbound import ledger

    # EVERY SET WHOSE ACCOUNT PLAYLIST IS RETITLED moves its jobs after the
    # title, a found one's too (U1105 round two): a job moved first, its title
    # then refused, would read to the rerun as another holder of the new name.
    retitled = {one.key: one for one in planned.account_renames if not one.exported}
    by_set: dict[str, list[Refreeze]] = {}
    for one in planned.refreezes:
        by_set.setdefault(one.key, []).append(one)
    with jobs.open_store() as store:
        _refrozen_now(
            store,
            [one for key, kept in by_set.items() if key not in retitled for one in kept],
            done,
        )
        moved = {}
        for one in planned.account_refreezes:
            moved.setdefault(one.key, []).append(one)
        for item in planned.account_renames:
            if item.exported:
                # An export's copy moves no job: its set's moved with the others.
                _export_retitled(cfg, remote, item, done)
                continue
            if not item.recorded:
                if _found_retitled(cfg, remote, item, done):
                    _refrozen_now(store, moved.get(item.key, ()), done)
                # Its rekordbox playlists were renamed, retitled or left stale.
                _refrozen_now(store, by_set.get(item.key, ()), done)
                continue
            remote.rename_playlist(item.remote_id, item.to)
            done.renamed.append(item.remote_id)
            if ledger.rename_set_playlist(cfg, item.key, item.to, item.remote_id):
                done.rekeyed.append(item.remote_id)
            _refrozen_now(store, by_set.get(item.key, ()), done)
    return done


def _found_retitled(cfg: config.Config, remote: Any, item: AccountItem, done: AccountDone) -> bool:
    """One account set playlist the ledger never recorded: read again, recorded, retitled (U1105).

    READ AGAIN FIRST: a playlist whose title in its folder is not the one
    planned, or which left the folder, or whose old or new name the ledger now
    holds for another, is left for the next run and named, never retitled on a
    stale reading. Then it is RECORDED UNDER ITS OLD NAME before the title is
    touched, so a retitle refused or answered as failed leaves a record the
    next run's ledger item finishes; then the title by identifier, then the
    record moved to the new name. Answers whether it was retitled.
    """
    from cratekit.modules.outbound import ledger

    now = remote.folder_playlists(item.folder_id).get(item.remote_id)
    others = [ledger.set_playlist(cfg, name) for name in (item.key, item.to)]
    if now != item.title or any(one is not None and one.remote_id != item.remote_id for one in others):
        done.stale.append(item)
        return False
    ledger.record_found_set_playlist(cfg, item.key, item.remote_id, item.year)
    remote.rename_playlist(item.remote_id, item.to)
    done.renamed.append(item.remote_id)
    if ledger.rename_set_playlist(cfg, item.key, item.to, item.remote_id):
        done.rekeyed.append(item.remote_id)
    return True


def _export_retitled(cfg: config.Config, remote: Any, item: AccountItem, done: AccountDone) -> None:
    """One export's copy in the Exports folder: read again, retitled, its export record moved (U1110).

    READ AGAIN FIRST, as a found set is: a title or folder not the planned one,
    an export record that is not the planned one, or a new path the export
    ledger now records for another playlist leaves it for the next run, named.
    Then THE RECORD FIRST, then the title by identifier: a retitle refused
    after the record moved leaves a record under the new name, which the
    next run reads as already moved and finishes with the title alone.
    """
    from cratekit.modules.outbound import ledger

    now = remote.folder_playlists(item.folder_id).get(item.remote_id)
    records = ledger.exported_keys(cfg).get(item.remote_id, ())
    holder = ledger.playlist_remote_id(cfg, item.export_to) if item.export_to else None
    planned = (item.export_key,) if item.export_key else ()
    if now != item.title or records != planned or holder not in (None, item.remote_id):
        done.stale.append(item)
        return
    if item.export_key != item.export_to and ledger.rename_exported_playlist(
        cfg, item.export_key, item.export_to, item.remote_id
    ):
        done.rekeyed.append(item.remote_id)
    remote.rename_playlist(item.remote_id, item.to)
    done.renamed.append(item.remote_id)


__all__ = [
    "ELSEWHERE", "INBOX", "INSPIRATION", "REFERENCED", "RENAME", "WORKFLOW", "AccountDone",
    "AccountItem", "Item", "Plan", "Readers", "Refreeze", "Written", "apply_rest",
    "assert_read_back", "plan", "readers", "rename_violations", "write",
]
