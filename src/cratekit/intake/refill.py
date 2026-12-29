"""Refill an INBOX account playlist from the pass that mirrored it (U134).

The rebuild of an INBOX playlist a landing mirrored from the account (U113,
U128): WHAT IT SHOULD HOLD IS READ FROM THE PASS's recorded jobs and reports,
never from the account, each row resolved by the set backfill's rule (U121),
and a row not owned, claimed twice or suppressed is LEFT with why.

THE PLAYLIST IS FOUND BEFORE ONE REPORT IS READ, by :func:`locate`. ONLY WHAT
IT LACKS IS PLANNED, so a second run plans nothing, and a membership is the
only thing written, never a beat grid.

Layer: modules. It opens no database of its own.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from cratekit.cli.output import digest_of
from cratekit.core import config, convergence, jobs, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import Remedy, refuse
from cratekit.intake import account_playlists, ingest, native, rotate, set_playlist
from cratekit.write import numbers, trees

#: The session workflow a refill's write is recorded under.
WORKFLOW = "inbox-refill"

#: The session record field naming what a refill wrote, by playlist.
RECORD_KEY = "inbox_refill"

#: The refusal this module owns, reserved in the cause vocabulary.
OUTSIDE_INBOX = "refill-playlist-outside-inbox"

#: How the INBOX playlist was found, as the screen says it.
BY_RECORD = "the landing record names it"
BY_NAME = "found by the account's name under INBOX"

#: Why an account playlist of the pass gets no refill, as the screen says it.
NOT_FOUND = "no live INBOX playlist answers it, by record or by name"
TWO_FOUND = "two live INBOX playlists answer it, so neither is the one"
GONE = "the INBOX playlist the landing record names is gone or removed"
SHARED = "another account playlist of the pass answers to the same INBOX playlist"
UNREADABLE = (
    "no landing record names it and a session record could not be read, so a "
    "name alone is not trusted"
)

#: What each row of a planned playlist does; ``again`` is a track an earlier row is.
ADD = "add"
HELD = "held"
AGAIN = "again"

#: The landing records that still stand, the U128 rule (:func:`account_playlists.mirrored`).
_STANDING = frozenset(
    {
        session.SessionState.AWAITING_IMPORT,
        session.SessionState.COMMITTED_UNVERIFIED,
        session.SessionState.CLOSED,
    }
)

_ORIGIN = ("intake.refill",)


@dataclass(frozen=True, slots=True)
class Target:
    """One INBOX playlist the pass mirrored, and what a refill puts in it."""

    #: The account's identifier and name for the playlist, and its job.
    account: str
    account_name: str
    job_id: str
    #: The INBOX playlist's row and the name rekordbox shows.
    playlist_id: str
    name: str
    found_by: str
    #: Every row of the account playlist the library owns, in the account's order.
    members: tuple[set_playlist.Member, ...] = ()
    #: The content rows the playlist lacks, in the account's order.
    adds: tuple[str, ...] = ()
    #: Every row of the account playlist it will not hold, each with why.
    left: tuple[set_playlist.Left, ...] = ()

    @property
    def distinct(self) -> tuple[str, ...]:
        """The content rows the playlist should hold, each once, in the account's order."""
        return tuple(dict.fromkeys(one.content_id for one in self.members))

    def rows(self) -> list[dict[str, Any]]:
        """Each member with what the refill does to it, then each left row."""
        adds = set(self.adds)
        seen: set[str] = set()
        shown: list[dict[str, Any]] = []
        for one in self.members:
            if one.content_id in seen:
                action = AGAIN
            else:
                action = ADD if one.content_id in adds else HELD
            seen.add(one.content_id)
            shown.append({"action": action, **one.identity()})
        shown.extend({"action": "leave", **one.identity()} for one in self.left)
        return shown

    def identity(self) -> dict[str, Any]:
        return {
            "account": self.account,
            "account_name": self.account_name,
            "job": self.job_id,
            "playlist": self.playlist_id,
            "name": self.name,
            "found_by": self.found_by,
            "rows": self.rows(),
        }


@dataclass(frozen=True, slots=True)
class Unfound:
    """One account playlist of the pass that no single INBOX playlist answers."""

    account: str
    account_name: str
    job_id: str
    why: str
    #: The playlists that answered, when more than one did.
    candidates: tuple[str, ...] = ()

    def identity(self) -> dict[str, Any]:
        return {
            "account": self.account,
            "account_name": self.account_name,
            "job": self.job_id,
            "why": self.why,
            "candidates": list(self.candidates),
        }


@dataclass(frozen=True, slots=True)
class RefillPlan:
    """What a refill of one pass writes, every row named, digested."""

    pass_name: str
    tree_id: str
    root_id: str
    root_name: str
    targets: tuple[Target, ...]
    unfound: tuple[Unfound, ...] = ()
    #: The jobs named outright in place of a pass (U1171), in queue order.
    jobs: tuple[str, ...] = ()
    #: Session records that could not be read, an unlisted log counting as one.
    unreadable: int = 0
    digest: str = ""
    #: The session log could not be listed, so the warning names no count (R-1255).
    log_unlisted: bool = False
    #: Each membership already held that the commit's closing up of a playlist
    #: it adds to would move (R-2585), as :func:`numbers.held_moves` reads them.
    #: Read by the verb's classification (U1180), and not in :func:`identity`.
    gaps: tuple[tuple[str, str, int, int], ...] = ()
    #: Each job whose name was read from the account, and the name (U1205), so the
    #: apply takes this plan again without asking. Not in :func:`identity`.
    asked: tuple[tuple[str, str], ...] = ()

    @property
    def writes(self) -> bool:
        return any(one.adds for one in self.targets)

    @property
    def adds(self) -> int:
        return sum(len(one.adds) for one in self.targets)


@dataclass(frozen=True, slots=True)
class Filled:
    """One playlist a refill wrote into, read back from SQL after the commit."""

    playlist_id: str
    name: str
    #: The distinct rows the playlist should hold, in the account's order.
    wanted: tuple[str, ...]
    #: The memberships this commit added.
    added: tuple[str, ...]
    #: Every content row read back under the playlist after the commit, in order.
    read_back: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Refilled:
    """What a refill's one commit wrote."""

    session_id: str
    filled: tuple[Filled, ...]

    @property
    def added(self) -> int:
        return sum(len(one.added) for one in self.filled)


@dataclass(frozen=True, slots=True)
class PassRead:
    """A plan's jobs and their reports, read once on the live installation (U1180).

    A REHEARSAL REDIRECTS THE INSTALLATION'S STATE, the job store with it, so
    the copy's plan is given what the live plan read, as a split's jobs are.
    """

    named: tuple[tuple[jobs.Job, str], ...]
    #: Every report of each job the plan resolved, by job.
    reports: Mapping[str, tuple[dict[str, Any], ...]]


def _named(
    cfg: config.Config, pass_name: str, job_ids: Sequence[str],
    asked: Sequence[tuple[str, str]] = (),
) -> tuple[tuple[jobs.Job, str], ...]:
    """The jobs named outright, else the pass's, each with the account's name for it."""
    if job_ids:
        return account_playlists.named_jobs(cfg, job_ids, asked=asked)
    return account_playlists.playlist_jobs(cfg, pass_name)


def read_pass(cfg: config.Config, plan: RefillPlan) -> PassRead:
    """What ``plan`` read of the job store, for the plan a rehearsal takes again on its copy."""
    wanted = {one.job_id for one in plan.targets}
    named = _named(cfg, plan.pass_name, plan.jobs, plan.asked)
    with jobs.open_store() as store:
        return PassRead(
            named=named,
            reports={
                job.job_id: set_playlist.reports_of(store, job)
                for job, _name in named
                if job.job_id in wanted
            },
        )


def identity(plan: RefillPlan) -> dict[str, Any]:
    """What the digest covers: the pass, the root, every playlist and every row of it."""
    return {
        "kind": "inbox-refill",
        "pass": plan.pass_name,
        "tree": plan.tree_id,
        "root": plan.root_id,
        "targets": [one.identity() for one in plan.targets],
        "unfound": [one.identity() for one in plan.unfound],
        "unreadable": plan.unreadable,
        **({"jobs": list(plan.jobs)} if plan.jobs else {}),
    }


def anchored_root(db: Any, tree_id: str, registry: tree_registry.Registry) -> str:
    """The intake tree's adopted root, or the refusal that names ``tree cutover``."""
    return rotate.anchored_root(
        db, tree_id, registry, holds="playlists", act="fill", origin=_ORIGIN
    )


@dataclass(frozen=True, slots=True)
class Recorded:
    """One account playlist a standing landing record names, and the pass it was landed for."""

    session_id: str
    pass_name: str
    #: The account's identifier, empty on an entry written before U128.
    account: str
    name: str
    playlist_id: str
    #: The job named outright the entry mirrors (U1171), ``""`` for a pass's.
    job: str = ""


def recorded_entries(records: Iterable[session.SessionRecord]) -> tuple[Recorded, ...]:
    """Every account playlist a standing intake landing record names by id, oldest record first.

    An entry from before U128 carries no account and no pass, and its pass is
    its record's. ORDERED BY START TIME to the microsecond before identifier,
    since two landings in one second would otherwise sort by chance, and the
    first landing is the mirror.
    """
    found: list[Recorded] = []
    for record in sorted(records, key=lambda one: (one.started, one.session_id)):
        if record.workflow != ingest.INTAKE_WORKFLOW or record.state not in _STANDING:
            continue
        for entry in record.detail.get(ingest.INBOX_PLAYLISTS_KEY) or ():
            if not isinstance(entry, Mapping) or not entry.get("id"):
                continue
            account = str(entry.get(ingest.INBOX_ACCOUNT_KEY) or "")
            own = entry.get(ingest.INBOX_PASS_KEY) if account else None
            pass_name = str(own or record.detail.get(native.PASS_KEY) or "")
            name = str(entry.get("name") or "")
            job = str(entry.get(native.INBOX_JOB_KEY) or "") if account else ""
            found.append(
                Recorded(record.session_id, pass_name, account, name, str(entry["id"]), job)
            )
    return tuple(found)


def bridge_names(
    records: Iterable[session.SessionRecord], *, pass_name: str, account: str
) -> tuple[str, ...]:
    """The INBOX names intake file landings of ``pass_name`` recorded for ``account``, oldest first.

    An intake file's entry carries no identifier, and since U175 its name is
    dated, so the account's own name no longer finds the playlist and
    :func:`locate` asks this one too. Only this account and pass count.
    """
    names: list[str] = []
    for record in sorted(records, key=lambda one: (one.started, one.session_id)):
        if record.workflow != ingest.INTAKE_WORKFLOW or record.state not in _STANDING:
            continue
        for entry in record.detail.get(ingest.INBOX_PLAYLISTS_KEY) or ():
            if (
                isinstance(entry, Mapping)
                and not entry.get("id")
                and entry.get("name")
                and str(entry.get(ingest.INBOX_ACCOUNT_KEY) or "") == account
                and str(entry.get(ingest.INBOX_PASS_KEY) or "") == pass_name
            ):
                names.append(str(entry["name"]))
    return tuple(dict.fromkeys(names))


def ours(entry: Recorded, *, pass_name: str, account: str, name: str, job: str = "") -> bool:
    """Whether the entry names the INBOX mirror of this account playlist in this pass.

    By the account's identifier since U128, by its name EXACTLY before, since a
    second landing's ``Name 2`` held only that landing's new files. A job
    named outright (U1171) is its entry's by that job and account alone.
    """
    if job:
        return entry.job == job and entry.account == account
    if entry.job or entry.pass_name != pass_name:
        return False
    return entry.account == account if entry.account else entry.name == name


def recorded_ids(
    entries: Iterable[Recorded], *, pass_name: str, account: str, name: str, job: str = ""
) -> tuple[str, ...]:
    """The playlist ids the landing records of ``pass_name`` give the account playlist, oldest first."""
    return tuple(
        dict.fromkeys(
            one.playlist_id
            for one in entries
            if ours(one, pass_name=pass_name, account=account, name=name, job=job)
        )
    )


def _live_playlist(db: Any, playlist_id: str) -> Any | None:
    row = db.get_playlist(ID=playlist_id)
    if row is None or rb_writer.is_folder(row) or rb_writer.node_removed(row):
        return None
    return row


def locate(
    db: Any,
    under: Mapping[str, Any],
    recorded: Sequence[str],
    *,
    others: frozenset[str] = frozenset(),
    unreadable: int = 0,
    account: str,
    name: str,
    job_id: str,
    recorded_name: str = "",
) -> Target | Unfound:
    """The one INBOX playlist the account playlist was mirrored into, or why there is none.

    THE FIRST RECORDED IS THE MIRROR, since a later landing of the pass made a
    ``Name 2`` with only its new files before U1217 joined the first. It is refused by name when live outside
    INBOX, and listed when gone. THE NAME IS ASKED ONLY WHEN NO RECORD NAMES
    IT: the account's, and the dated one an intake file recorded
    (``recorded_name``), only of playlists no record gives another pass or
    account (``others``), only while every record could be read, and never of
    INBOX / Analyze (U166), whose rows are already analysed. Two answering is
    two, and nothing is filled.
    """

    def unfound(why: str, rows: Sequence[Any] = ()) -> Unfound:
        return Unfound(account, name, job_id, why, tuple(str(row.ID) for row in rows))

    if recorded:
        mirror = _live_playlist(db, recorded[0])
        if mirror is None:
            return unfound(GONE)
        if str(mirror.ID) not in under:
            raise refuse(
                OUTSIDE_INBOX,
                f"the landing record of this pass names {getattr(mirror, 'Name', '')!r} "
                f"(row {mirror.ID}) as the INBOX playlist of the account's {name!r}, and "
                f"it is no longer under INBOX, so it is not this verb's to fill; nothing "
                f"was read from the pass or written",
                remedy=Remedy.COMPLETE_PENDING_ACTION,
                steps=(
                    "move the playlist back under INBOX in rekordbox and run it again",
                    "or leave it where it is: a playlist kept outside INBOX is the person's",
                ),
                origin=_ORIGIN,
                detail={"account": account, "account_name": name, "playlist": str(mirror.ID)},
            )
        found_by, row = BY_RECORD, mirror
    else:
        if unreadable:
            return unfound(UNREADABLE)
        asked = {name, recorded_name} - {"", native.ANALYZE}
        rows = [
            row
            for key, row in under.items()
            if key not in others
            and not rb_writer.is_folder(row)
            and str(getattr(row, "Name", "") or "") in asked
        ]
        if len(rows) != 1:
            return unfound(TWO_FOUND if rows else NOT_FOUND, rows)
        found_by, (row,) = BY_NAME, rows
    return Target(account, name, job_id, str(row.ID), str(getattr(row, "Name", "") or ""), found_by)


def _pass_unknown(cfg: config.Config, pass_name: str) -> Exception:
    return refuse(
        "job-unknown",
        f"no finished account playlist job of this library carries the pass "
        f"{pass_name!r}, so there is no recorded playlist to refill from",
        steps=(
            "name the pass as crate intake missing --run printed it, ending in _synced",
            "a pass that queued no playlist of the account has nothing to refill",
        ),
        origin=_ORIGIN,
        detail={"pass": pass_name, "library_id": cfg.library.volume_id},
    )


def _shared(located: Sequence[tuple[jobs.Job, Target | Unfound]]) -> list[tuple[jobs.Job, Target | Unfound]]:
    """Each target whose INBOX playlist another target of the pass also answers to, as unfound.

    One playlist is not two account playlists' mirror: two fills of it against
    one state would each be wrong.
    """
    counts: dict[str, int] = {}
    for _job, one in located:
        if isinstance(one, Target):
            counts[one.playlist_id] = counts.get(one.playlist_id, 0) + 1
    return [
        (
            job,
            Unfound(one.account, one.account_name, one.job_id, SHARED, (one.playlist_id,))
            if isinstance(one, Target) and counts[one.playlist_id] > 1
            else one,
        )
        for job, one in located
    ]


def plan_refill(
    cfg: config.Config,
    db: Any,
    *,
    declared: taxonomy.Taxonomy,
    registry: tree_registry.Registry,
    pass_name: str = "",
    job_ids: Sequence[str] = (),
    read: PassRead | None = None,
    records: config.Config | None = None,
    asked_already: Sequence[tuple[str, str]] = (),
) -> RefillPlan:
    """Plan the refill of every INBOX playlist the pass, or the jobs named, mirrored. Reads, writes nothing.

    JOBS NAMED OUTRIGHT (U1171) take the pass's place: each refused by name
    unless an account playlist job here, its playlist found by the job its
    landing or split recorded.

    ``read`` is the jobs and reports already read, and ``records`` the library
    whose session records and files are asked, ``cfg`` unless given: a
    rehearsal's area holds none of the three, so its plan is given the live
    library's (U1180). ``asked_already`` is the names a first plan read (U1205).
    """
    reads = cfg if records is None else records
    tree_id = declared.intake.id
    root_id = anchored_root(db, tree_id, registry)
    if job_ids:
        pass_name = ""
    named = _named(cfg, pass_name, job_ids, asked_already) if read is None else read.named
    if not named:
        raise _pass_unknown(cfg, pass_name)
    under = {str(row.ID): row for row in native.inbox_nodes(db, str(root_id))}
    logged, unreadable = session.scan_log(reads)
    entries = recorded_entries(logged)

    # EVERY PLAYLIST FOUND, OR THE REFUSAL MADE, BEFORE ONE REPORT IS READ.
    located: list[tuple[jobs.Job, Target | Unfound]] = []
    for job, name in named:
        account = account_playlists.account_of(job)
        asked = {
            "pass_name": pass_name, "account": account, "name": name,
            "job": job.job_id if job_ids else "",
        }
        others = frozenset(one.playlist_id for one in entries if not ours(one, **asked))
        # A JOB NAMED OUTRIGHT IS NEVER ON THE BRIDGE, which ``--jobs`` refuses.
        bridged = () if job_ids else bridge_names(logged, pass_name=pass_name, account=account)
        found = locate(
            db,
            under,
            recorded_ids(entries, **asked),
            others=others,
            unreadable=len(unreadable),
            account=account,
            name=name,
            job_id=job.job_id,
            recorded_name=next(iter(bridged), ""),
        )
        located.append((job, found))
    located = _shared(located)

    targets: list[Target] = []
    unfound = [one for _job, one in located if isinstance(one, Unfound)]
    wanted = [(job, one) for job, one in located if isinstance(one, Target)]
    if wanted:
        resolve = set_playlist.backfill_resolver(reads, db)
        if read is None:
            with jobs.open_store() as store:
                reports = {job.job_id: set_playlist.reports_of(store, job) for job, _t in wanted}
        else:
            reports = read.reports
        for job, target in wanted:
            members, left = resolve(reports[job.job_id])
            present = set(set_playlist.read_back(db, target.playlist_id))
            filled = replace(target, members=members, left=left)
            adds = tuple(one for one in filled.distinct if one not in present)
            targets.append(replace(filled, adds=adds))
    plan = RefillPlan(
        pass_name=pass_name,
        tree_id=tree_id,
        root_id=str(root_id),
        root_name=str(getattr(db.get_playlist(ID=root_id), "Name", "") or ""),
        targets=tuple(targets),
        unfound=tuple(unfound),
        unreadable=len(unreadable),
        log_unlisted=session.log_unlisted(unreadable, reads),
        jobs=tuple(job.job_id for job, _name in named) if job_ids else (),
        gaps=numbers.held_moves(db, [one.playlist_id for one in targets if one.adds]),
        asked=account_playlists.asked_names(named) if job_ids else (),
    )
    return replace(plan, digest=digest_of(identity(plan)))


def apply_refill(
    cfg: config.Config,
    db: Any,
    plan: RefillPlan,
    *,
    declared: taxonomy.Taxonomy,
    analysis_roots: Iterable[Path | str],
    read: PassRead | None = None,
    records: config.Config | None = None,
) -> Refilled:
    """Write the approved plan's memberships in one guarded commit and read them back.

    The plan is taken again on this handle first and a moved digest refuses,
    the rotation's rule; the session spine is every tree writer's. ``read`` and
    ``records`` are :func:`plan_refill`'s, given on a rehearsal's copy alone.
    """
    watched = rotate.watched_roots(analysis_roots)
    registry = tree_registry.read(cfg)
    again = plan_refill(
        cfg, db, declared=declared, registry=registry, pass_name=plan.pass_name,
        job_ids=plan.jobs, read=read, records=records, asked_already=plan.asked,
    )
    if again.digest != plan.digest:
        raise refuse(
            "decision-stale",
            "INBOX, the collection or the pass is not as the approved plan read it, so "
            "nothing was written; run it again and approve what it shows now",
            origin=_ORIGIN,
            detail={"approved": plan.digest, "now": again.digest},
        )
    convergence.assert_tree_writable(cfg, db, plan.tree_id, registry)

    added: dict[str, tuple[str, ...]] = {}
    with (
        session.assert_gates(
            cfg, workflow=WORKFLOW, analysis_roots=watched, keep=session.Keep.RECORD
        ) as gates,
        rb_writer.commit_witness(db) as witness,
    ):
        record, capture = trees.attached_capture(gates, cfg, db)
        try:
            for target in plan.targets:
                if not target.adds:
                    continue
                playlist = db.get_playlist(ID=target.playlist_id)
                added[target.playlist_id] = tuple(
                    rb_writer.add_memberships(db, playlist, target.adds)
                )
            rb_writer.commit_guarded(db)
        except BaseException:
            trees.rollback_quietly(db)
            if witness.landed:
                _record_refill_commit(record, plan, added, cfg)
            raise
        _record_refill_commit(record, plan, added, cfg)
        convergence.record_fingerprint(cfg, db)
        filled = tuple(
            Filled(
                target.playlist_id,
                target.name,
                target.distinct,
                added.get(target.playlist_id, ()),
                set_playlist.read_back(db, target.playlist_id),
            )
            for target in plan.targets
            if target.adds
        )
        session_id = record.session_id
    return Refilled(session_id=session_id, filled=filled)


def _record_refill_commit(
    record: session.SessionRecord,
    plan: RefillPlan,
    added: Mapping[str, Sequence[str]],
    cfg: config.Config,
) -> None:
    """Record the commit under the intake tree, each playlist named, only when one was added.

    A record saying the tree committed with no change would mislead a restore.
    """
    count = sum(len(ids) for ids in added.values())
    if not count:
        return
    names = {one.playlist_id: one.name for one in plan.targets}
    record.detail[RECORD_KEY] = {
        "pass": plan.pass_name,
        **({"jobs": list(plan.jobs)} if plan.jobs else {}),
        "playlists": [
            {"id": playlist_id, "name": names.get(playlist_id, ""), "added": len(ids)}
            for playlist_id, ids in added.items()
            if ids
        ],
    }
    changes = (session.TreeChange(tree=plan.tree_id, created=count),)
    session.record_commit(record, plan.tree_id, session.ChangeSummary(changes), cfg)


def assert_read_back(refilled: Refilled) -> None:
    """Refuse an answer the database does not hold: every wanted row live, in order when filled.

    The account's order is held only for a playlist that held none of its rows
    before: one that held some appends after them, rekordbox's own order.
    """
    for one in refilled.filled:
        live, wanted = set(one.read_back), set(one.wanted)
        missing = [content_id for content_id in one.wanted if content_id not in live]
        filled = len(one.added) == len(one.wanted)
        in_order = [cid for cid in one.read_back if cid in wanted] == list(one.wanted)
        if missing or (filled and not in_order):
            raise refuse(
                "session-committed-unverified",
                f"the INBOX playlist {one.name!r} ({one.playlist_id}) read back from the "
                f"database holds {len(one.read_back)} live track(s), {len(missing)} of "
                f"the {len(one.wanted)} the plan named not among them"
                + ("" if missing else " and not in the account's order")
                + "; the commit landed and this answer cannot be vouched for",
                origin=_ORIGIN,
                detail={
                    "playlist_id": one.playlist_id,
                    "planned": list(one.wanted),
                    "read": list(one.read_back),
                    "missing": missing,
                },
            )
