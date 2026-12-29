"""``crate sync twins``: every downloaded custom playlist gets its permanent rekordbox twin (U149).

The backfill: for every taken custom playlist in an account year folder that
is unpaired, plan its twin (``sync/twins.py``), gate every twin and miss, then
write in one guarded commit, read back and mark each pair. Misses become the
pair's hold (U221) until ``crate sync release``.

A SECOND RUN PLANS NOTHING, since a paired playlist is never planned, so it
opens no gate and ends NO_OP. Planned again in place, a run that showed its
gate and holds no answer has its offer, screen and open gate withdrawn
(R-2669), so a twin made another way is offered no more.

``--job`` PLANS THE TWIN OF A PLAYLIST TAKEN OWNED WHOLE (U1116): one intake
job, by hand or of a sync pass, whose every track the library already owned,
so nothing lands for it and no landing writes its twin. A job by hand is
read against the library as it stands (U1168), so one whose missing tracks
landed since (``intake land FOLDER``, no pass) is planned too, every track
owned now or settled for good; one still missing a track is refused, naming
it and the commands that land it. Its twin goes into
the year filing files the playlist into, its mark's in local time or else
this year's, whether or not it is filed or marked yet, on the same gate and
rehearsal rule; one already paired is counted, not planned.
``crate sync land`` names each such playlist with this command.

THE CHECK AND THE PLAN READ ONE ANSWER (U1206): a track the database names
nowhere is looked for in the music files, as the job's check reads it, and is
the row on the file found (``sync/track_rows.py``), in the backfill and with
``--job`` alike. A track the job reads as owned with no row to hold is refused
by name (:func:`refuse_unplaced`), never planned short, and a twin that would
hold no track is left, so neither reaches the gate.

EXISTING TWINS MOVE TO THEIR HOME (U1133): a twin a landing put in
``Custom Playlists <year>`` whose account playlist sits in an account folder
named as a rekordbox top level folder (``twins.home_of``) is moved there, on
the same gate, keeping its row, its pair, its rows and their order. With
``--job`` no move is planned, and the twin a job names is made in its home.

``--moves`` PLANS THE MOVES ALONE (U1204), and makes no twin: the step a sync
pass takes beside its pairs, so a twin whose account playlist changed folder
follows it with no verb to remember. With no move owed it opens no gate. An
account folder ``outbound.twin_homes`` names has its twins under the top
folder it is mapped to, made in the same commit when absent; one the account
does not hold is named, and its twins stay. A playlist whose account name starts
with a word ``outbound.twin_name_homes`` maps has its twin directly in that
word's top folder (U1219), made there by every way a twin is made and moved
there out of any year folder.

ON THE REHEARSAL RULE (U1093): every item the backfill makes is new, a year
folder, a twin playlist and its memberships, so a plan of those only adds, and goes
straight to its gate, read ``skipped``, unless it is larger than
``gates.rehearsal_threshold`` or its write is unproven or changed since its
last equal rehearsal. A move is a change (U1133), so a plan holding one is
rehearsed first. ``--rehearse`` writes the plan on a copy instead, and
the write's handle is marked adds only, live and on the copy, so a twin that
would change a row already there is refused by the guarded writer.

THE ORDER IS THE OTHER DATABASE WRITERS': the backup acknowledgment before
anything is read (R-733), the plan on a read handle closed after, the gate,
then the write on a write handle that rechecks the plan.

Layer: modules.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence, Set
from dataclasses import replace
from typing import Any

from cratekit.cli.output import Envelope, approving_actor, declared_gate
from cratekit.core import analysis_store, config, rb_writer, session
from cratekit.core.cause import CratekitError, Outcome
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.sync import cli as sync_cli
from cratekit.sync import mark_cli, marks, track_rows, twins

#: The gate, explicit: a write to the live library's playlist tree.
APPROVE_GATE = "sync.twins.approve"

#: The notes the verb carries on its warnings channel.
NOTHING = "sync-twins-nothing"
MADE = "sync-twins-made"
LEFT = "sync-twins-left"
MISSING = "sync-twins-missing"
MOVED = "sync-twins-moved"
UNMOVED = "sync-twins-not-moved"
SHORT = "sync-twins-listing-short"
#: U1204. A folder ``outbound.twin_homes`` names is not on the account.
ABSENT = "sync-twins-folder-absent"
REHEARSED = "sync-twins-rehearsed"

#: The verb on the rehearsal rule (U1093), as its records and refusals name it.
VERB = rehearsal_verbs.Verb(name="sync twins", rehearse="crate sync twins --rehearse")

def build(parser, entry) -> None:
    """Declare the surface. ``entry`` is untyped so this layer does not name it."""
    del entry
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the backfill instead of asking to apply it: write the plan on a "
            "copy of the database in a scratch area of this run's own, check the "
            "copy, record the plan's digest and remove the area; nothing in the "
            "library is written and nothing is paired"
        ),
    )
    parser.add_argument(
        "--if-required", action="store_true",
        help=(
            "rehearse only when the rehearsal rule requires it: the "
            "plan holds more items than gates.rehearsal_threshold, or the backfill's "
            "write is unproven or changed since its last equal rehearsal; otherwise "
            "nothing is copied and the answer says skipped, adds only, and why; implies --rehearse"
        ),
    )
    only = parser.add_mutually_exclusive_group()
    only.add_argument(
        "--moves", action="store_true",
        help=(
            "plan only the moves: each twin in its Custom Playlists year folder, or in a "
            "folder outbound.twin_homes or outbound.twin_name_homes maps, whose account "
            "folder or name now gives it another home; "
            "no twin is made, and with no move owed no gate opens"
        ),
    )
    only.add_argument(
        "--job", action="append", default=[], metavar="JOB_ID", dest="job",
        help=(
            "plan only the twin of the playlist this intake job took, by hand or in a "
            "sync pass, when every track it asked for was already owned, or, by hand, "
            "is owned now or settled for good, into the year filing reads (its mark's, "
            "else this year's), filed or not; repeatable"
        ),
    )
    parser.set_defaults(_handler=sync_twins)


def classify(plan: twins.Backfill) -> rehearsal_rule.Classified:
    """The backfill's plan split into adds and changes, from its own twins (U1093).

    A twin made is adds: a folder made where none was, a twin playlist
    made beside what the folder holds (made last, so no sibling is renumbered),
    and each membership of a twin. A twin moved to its home (U1133) is a
    change, one per move, so a plan holding one is rehearsed and its handle
    is not marked adds only. :func:`twins.assert_confined` reads from SQL
    that nothing else changed.
    """
    adds = len(plan.new_folders) + sum(1 + len(one.rows) for one in plan.made)
    return rehearsal_rule.Classified(adds=adds, changes=len(plan.moved))


def _named(
    cfg: config.Config, job_ids: Sequence[str], own: Mapping[str, str], excluded: Set[str]
) -> tuple[list[tuple[str, str, str]], list[Any]]:
    """The playlists ``--job`` names, as ``(year, id, name)``, and each job as
    :func:`mark_cli.twin_job` read it, or the refusal (U1116).

    Each job must have found every track already owned, or by hand have every
    track owned now or settled for good (:func:`mark_cli.twin_job`, U1168),
    and its playlist must still be the account's and no label's, set's or mirror's,
    nor one ``crate export playlist`` made or the set archive took (U1139).
    THE YEAR IS THE ONE FILING READS (``filing.year_of_mark``): a marked
    playlist's stamp in local time, else this year, when its mark will be
    made, so the twin's folder and the account's year folder agree.
    """
    from cratekit.core import jobs
    from cratekit.intake import batch_name
    from cratekit.organize import filing
    from cratekit.sync import mark_record

    this_year = str(batch_name.today().year)
    marked = mark_record.MarkRecord(cfg).taken()
    found: dict[str, tuple[str, str, str]] = {}
    with jobs.open_store() as store:
        wanted = [mark_cli.twin_job(store, cfg, one) for one in dict.fromkeys(job_ids)]
    for one in wanted:
        if one.identity not in own:
            raise mark_cli.blocked_twin(
                f"the account no longer lists playlist {one.name} of job {one.job.job_id}, "
                f"so there is nothing to make its twin of",
                "name the job of a playlist the account still lists, as crate job list shows it",
                job_id=one.job.job_id,
                playlist=one.identity,
            )
        if one.identity in excluded:
            raise mark_cli.blocked_twin(
                f"playlist {own[one.identity]} of job {one.job.job_id} is kept by a label, "
                f"a set or the account mirror, which file it themselves, or is Cratekit's "
                f"own, made by crate export playlist or taken by the set archive, so it gets no twin",
                "name the job of a custom playlist",
                job_id=one.job.job_id,
                playlist=one.identity,
            )
        entry = marked.get(one.identity)
        stamped = (
            filing.year_of_mark(entry.at) if entry is not None and entry.held and entry.dated
            else ""
        )
        year = stamped if twins.YEAR.fullmatch(stamped) else this_year
        found.setdefault(one.identity, (year, one.identity, own[one.identity]))
    return list(found.values()), wanted


def _asked(jobs_read: Sequence[Any]) -> dict[str, dict[str, Any]]:
    """What the jobs named own, by account playlist then track id, as each job froze it (U1206)."""
    asked: dict[str, dict[str, Any]] = {}
    for one in jobs_read:
        asked.setdefault(one.identity, {}).update(one.owned)
    return asked


def refuse_unplaced(plan: twins.Backfill, jobs_read: Sequence[Any]) -> None:
    """Refuse a plan whose job reads a track as owned that no library row was found for (U1206).

    The check and the plan answer one question, so they can never both stand:
    a twin short of a track its job counts owned would say it is missing. A
    track two rows carry has its rows, and one deleted on purpose is settled,
    so each is left off and named as every twin leaves it.
    """
    for one in jobs_read:
        lost = [
            miss
            for twin in plan.twins
            if twin.account_id == one.identity
            for miss in twin.misses
            if miss.remote_id in one.owned
            and miss.why not in (twins.AMBIGUOUS, track_rows.DELETED)
        ]
        if not lost:
            continue
        raise mark_cli.blocked_twin(
            f"job {one.job.job_id} reads {len(lost)} track(s) of {one.name} as owned that no "
            f"rekordbox row was found for: " + "; ".join(miss.said() for miss in lost),
            "bring each track named back into rekordbox, or take it off the account playlist",
            "if the library no longer holds its file, take the playlist again with crate "
            "intake playlist and land what that job lacks",
            f"then run crate sync twins --job {one.job.job_id} again, or name the new job",
            job_id=one.job.job_id,
            playlist=one.identity,
            unplaced=[miss.remote_id for miss in lost],
        )


def kept(cfg: config.Config) -> frozenset[str]:
    """The account playlists a label, a set or the mirror keeps, which get no twin.

    U1139. Nor one ``crate export playlist`` made, a set copy in Exports among them, nor
    one the set archive's record took: Cratekit's own, never owed a twin.
    """
    from cratekit.modules.outbound import ledger
    from cratekit.sync import mark_record

    return frozenset(
        ledger.label_playlist_ids(cfg)
        | ledger.label_dated_ids(cfg)
        | ledger.set_playlist_ids(cfg)
        | ledger.mirror_playlist_ids(cfg)
        | ledger.exported_playlist_ids(cfg)
        | mark_record.MarkRecord(cfg).set_ids()
    )


def _planned_moves(cfg: config.Config) -> twins.Backfill:
    """``--moves``: the moves alone, reading the account's folders and no playlist's tracks (U1204)."""
    from cratekit.modules.outbound import account, pairs

    held = pairs.PairStore(cfg).all()
    remote = account.resolve(cfg)
    names = twins.current_names(cfg)
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        moves, absent = _moves(cfg, db, remote, held, names)
        return twins.Backfill(moves=moves, absent=absent)
    finally:
        rb_writer.close_db(db)


def planned(cfg: config.Config, job_ids: Sequence[str] = ()) -> twins.Backfill:
    """Read the account, then plan over the library through a handle opened to read and closed.

    ``job_ids`` plans only those jobs' playlists (U1116), else every candidate.
    """
    from cratekit.label import catalogue
    from cratekit.modules.outbound import account, pairs
    from cratekit.sync import playlists

    found = catalogue.resolve(cfg)
    own = {one.playlist_id: str(one.name or "") for one in playlists._listed_or_refuse(found)}
    excluded = kept(cfg)
    held = pairs.PairStore(cfg).all()
    paired = frozenset(held)
    named, jobs_read = _named(cfg, job_ids, own, excluded) if job_ids else (None, [])
    remote = None if job_ids else account.resolve(cfg)
    db = rb_writer.open_db(
        rb_writer.live_db_path(cfg), require_closed=False, check_app_version=False, cfg=cfg
    )
    try:
        # U1133. A PLAYLIST A JOB NAMES HAS ITS TWIN IN ITS HOME, the account's
        # folders read once; one it cannot read leaves it in its year folder.
        homed = (
            twins.read_places(cfg, db, [one[1] for one in named if one[1] not in paired], own)
            if named
            else None
        )
        if remote is not None and cfg.outbound.twin_name_homes:
            # U1219. A TWIN WHOSE NAME GIVES IT A HOME IS MADE THERE, never in its
            # year folder to be moved by the next run; no other playlist is asked for.
            homed = _places(
                cfg, db, remote, own,
                [
                    key for key, name in own.items()
                    if key not in paired and twins.word_of(cfg.outbound.twin_name_homes, name)
                ],
            )
        plan = twins.plan_backfill(
            cfg, db, remote=remote, found=found, own=own, excluded=excluded, paired=paired,
            named=named, places=homed, shut=_shut(cfg) if homed is not None else None,
            asked=_asked(jobs_read),
        )
        refuse_unplaced(plan, jobs_read)
        if remote is None:
            return plan
        moves, absent = _moves(cfg, db, remote, held, own, plan.made)
        return replace(plan, moves=moves, absent=absent)
    finally:
        rb_writer.close_db(db)


def _places(
    cfg: config.Config, db: Any, remote: Any, names: Mapping[str, str], wanted: Iterable[str]
) -> twins.Places:
    from cratekit.sync import removed

    return twins.places(
        remote, removed.root_keys(db), wanted, cfg.outbound.twin_homes,
        words=cfg.outbound.twin_name_homes, names=names,
    )


def _moves(
    cfg: config.Config, db: Any, remote: Any, held: Mapping[str, Any],
    names: Mapping[str, str], made: Sequence[twins.Twin] = (),
) -> tuple[tuple[twins.Move, ...], tuple[str, ...]]:
    """Every twin a pair marks that its account folder now homes elsewhere (U1133), and
    each mapped folder the account does not hold (U1204)."""
    twinned = [key for key, one in held.items() if one.twin]
    if not twinned and not cfg.outbound.twin_homes and not cfg.outbound.twin_name_homes:
        return (), ()
    where = _places(cfg, db, remote, names, twinned)
    return twins.plan_moves(db, held, where, _shut(cfg), made), where.absent


def _shut(cfg: config.Config) -> twins.Shut:
    """The tops no twin lands in, from the configured taxonomy and registry (U1133)."""
    from cratekit.core import active_taxonomy, tree_registry

    return twins.shut_for(cfg, active_taxonomy.load(cfg), tree_registry.read(cfg))


def written(
    cfg: config.Config, approved: twins.Backfill, *, adds_only: bool = False
) -> twins.Written:
    """Write the plan through a handle of this function's own, opened to write.

    MARKED ADDS ONLY when the plan is (U1093), the guarded writer's backstop.
    """
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
    try:
        with rb_writer.adds_only(db, adds_only):
            return twins.write(cfg, db, approved, analysis_roots=analysis_store.watch_roots(cfg))
    finally:
        rb_writer.close_db(db)


def _rehearsed_write(approved: twins.Backfill):
    """The backfill's write on a rehearsal's copy, read back; answers what it made."""

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        done = twins.write(
            area_cfg, db, approved, analysis_roots=analysis_store.watch_roots(area_cfg)
        )
        twins.assert_read_back(approved, done)
        return {
            "made": len(done.twins), "folders_made": len(done.folders_made), "added": done.added,
            "moved": len(done.moved),
        }

    return write


def _rehearse(ctx, cfg: config.Config, plan: twins.Backfill, data: dict[str, Any], notes, needed):
    """``--rehearse``: the plan written on a copy and recorded, or skipped when not required."""
    if getattr(ctx.args, "if_required", False) and not needed.required:
        said = rehearsal_verbs.skipped(plan.digest, needed)
        return ctx.envelope(
            data={**data, "totals": {**data["totals"], "rehearsal": said}}, warnings=notes
        )
    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, VERB, digest=plan.digest,
        plan=[str(item) for item in data["items"]], needed=needed,
        write=_rehearsed_write(plan),
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts}},
        warnings=[
            *notes,
            {
                "code": REHEARSED,
                "message": (
                    f"the backfill was rehearsed on a copy: {facts['made']} twin(s), "
                    f"{facts['added']} track(s), {facts.get('moved', 0)} moved, read back "
                    f"and checked; nothing in the "
                    f"library was written and nothing was paired, so run "
                    f"{_again(ctx)} to make them"
                ),
            },
        ],
    )


def _again(ctx) -> str:
    """The command that makes what a rehearsal wrote on its copy, its jobs named (U1116)."""
    jobs_named = [str(one) for one in getattr(ctx.args, "job", None) or ()]
    moves = ["--moves"] if getattr(ctx.args, "moves", False) else []
    return " ".join(["crate sync twins", *moves, *(f"--job {one}" for one in jobs_named)])


def _notes(plan: twins.Backfill) -> list[dict[str, str]]:
    """What a person reads beside the counts, whatever the answer."""
    notes: list[dict[str, str]] = []
    if plan.left:
        notes.append(
            {
                "code": LEFT,
                "message": (
                    f"{len(plan.left)} downloaded playlist(s) get no twin this run: "
                    + "; ".join(f"{one.account_name}: {one.why}" for one in plan.left)
                ),
            }
        )
    missing = [(one, miss) for one in plan.made for miss in one.misses]
    if missing:
        notes.append(
            {
                "code": MISSING,
                "message": (
                    f"{len(missing)} account track(s) are not in their twin and are held "
                    f"for your choice: the next crate sync pair adds each one it finds in "
                    f"the library, names the rest and queues none of them until crate sync "
                    f"release names its twin's account playlist (U221): "
                    + "; ".join(f"{one.name}: {miss.said()}" for one, miss in missing)
                ),
            }
        )
    if plan.unmoved:
        notes.append(
            {
                "code": UNMOVED,
                "message": (
                    f"{len(plan.unmoved)} twin(s) stay "
                    + (
                        "where they are"
                        if any(one.above for one in plan.unmoved)
                        else "in their year folder"
                    )
                    + " this run: "
                    + "; ".join(f"{one.source} / {one.name}: {one.why}" for one in plan.unmoved)
                ),
            }
        )
    if plan.absent:
        notes.append({"code": ABSENT, "message": twins.absent_said(plan.absent)})
    short = [one for one in plan.made if not one.whole]
    if short:
        notes.append(
            {
                "code": SHORT,
                "message": (
                    f"the account withheld tracks of {len(short)} playlist(s), so each is "
                    f"paired with no snapshot and its first crate sync pair adds only: "
                    + ", ".join(one.account_name for one in short)
                ),
            }
        )
    return notes


def sync_twins(ctx) -> Envelope:
    """Plan every missing twin, ask, then make them and mark their pairs."""
    cfg = sync_cli._load()
    spec = declared_gate(ctx.entry, APPROVE_GATE)
    # --if-required ALONE IS A REHEARSAL ONLY WHEN THE RULE REQUIRES ONE.
    rehearse = bool(getattr(ctx.args, "rehearse", False) or getattr(ctx.args, "if_required", False))
    # BEFORE THE PLAN IS BUILT AND BEFORE THE GATE (R-733).
    session.assert_backup_acknowledged(cfg)
    job_ids = [str(one) for one in getattr(ctx.args, "job", None) or ()]
    moves_only = bool(getattr(ctx.args, "moves", False))
    try:
        plan = _planned_moves(cfg) if moves_only else planned(cfg, job_ids)
    except CratekitError as exc:
        # U1206. A JOB THAT PLANS NO TWIN NOW OFFERS NONE: a run of it that
        # waits at the gate from an earlier reading is withdrawn, or a window
        # would keep offering an Approve that can only be refused.
        if exc.cause.reason == marks.BLOCKED:
            ctx.run.withdraw(APPROVE_GATE)
        raise
    data = twins.payload(plan)
    notes = _notes(plan)
    if not plan.writes:
        # NOTHING TO MAKE, NO QUESTION. A RUN THAT SHOWED THE GATE and now
        # plans nothing waits no more, its offer withdrawn unless answered,
        # so no window offers an Approve that makes nothing (R-2669).
        withdrawn = ctx.run.withdraw(APPROVE_GATE)
        return ctx.envelope(
            data=data,
            outcome=Outcome.NO_OP,
            warnings=[
                *notes,
                {
                    "code": NOTHING,
                    "message": (
                        # U1172. A TWIN LEFT IS NO TWIN HAD: two folders of the
                        # year's name, or a name its folder holds, leave it unmade.
                        "no twin is to move to its home, so nothing was written"
                        if moves_only
                        else (
                            f"no twin can be made this run ({len(plan.left)} left, as "
                            f"{LEFT} says; {plan.paired} already paired), so nothing "
                            f"was written"
                        )
                        if plan.left
                        else (
                            f"the playlist of every job named has its twin already "
                            f"({plan.paired} already paired), so nothing was written"
                        )
                        if job_ids
                        else (
                            f"no downloaded custom playlist in a year folder lacks its twin "
                            f"({plan.paired} already paired) and no twin can move to its "
                            f"home, so nothing was written"
                        )
                    )
                    + (
                        f"; run {ctx.run.run_id} waits no more at {APPROVE_GATE}, its offer "
                        f"withdrawn"
                        if withdrawn
                        else ""
                    ),
                },
            ],
        )
    # WHAT THE PLAN ADDS, AND WHETHER IT IS REHEARSED (U1093).
    needed = rehearsal_verbs.requirement(VERB, classify(plan), cfg)
    if rehearse:
        return _rehearse(ctx, cfg, plan, data, notes, needed)
    found = rehearsal_verbs.verdict(VERB, plan.digest, needed)
    shown = {**twins.facts(plan), **rehearsal_verbs.facts(needed, found)}
    if ctx.gate.require(spec, plan=data, context=shown) != "approve":
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=notes)
    # ANY ANSWER ONLY OVER ONE THE RULE REQUIRES (U1093).
    rehearsal_verbs.assert_may_apply(
        VERB, spec.name, found, needed, actor=approving_actor(ctx, spec)
    )
    done = written(cfg, plan, adds_only=needed.classified.adds_only)
    # PROVEN ONLY BY A WRITE THAT READ BACK (U1094).
    twins.assert_read_back(plan, done)
    rehearsal_verbs.prove(VERB, ctx.run.run_id, found, needed)
    marked = twins.pair_backfilled(cfg, plan, done)
    totals: dict[str, Any] = {
        **data["totals"],
        "made": len(done.twins),
        "folders_made": len(done.folders_made),
        "added": done.added,
        "paired": marked,
    }
    if done.moved:
        totals["moved"] = len(done.moved)
        notes.append(
            {
                "code": MOVED,
                "message": (
                    f"{len(done.moved)} twin(s) moved to their home, each keeping its pair, "
                    f"its rows and their order: "
                    + "; ".join(one.said() for one in plan.moved)
                ),
            }
        )
    return ctx.envelope(
        data={**data, "totals": totals},
        warnings=[
            *notes,
            {
                "code": MADE,
                "message": (
                    f"{len(done.twins)} twin(s) made and paired in rekordbox, "
                    f"{done.added} track(s) in all"
                    + (
                        f", in {len(done.folders_made)} new folder(s): "
                        + ", ".join(done.folders_made)
                        if done.folders_made
                        else ""
                    )
                    + f"; session {done.session_id}"
                ),
            },
        ],
    )


__all__ = [
    "APPROVE_GATE", "VERB", "build", "classify", "kept", "planned", "refuse_unplaced",
    "sync_twins", "written",
]
