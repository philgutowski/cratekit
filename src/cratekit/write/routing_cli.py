"""The four ``route.*`` verbs: inbox, unplaced, resort, pending (U20).

The registry names this module path for ``unplaced`` alone. The shells of the
other three, each its gate, its rehearsal and its refusal, sit a layer above,
where the rehearsal rule can be read: :mod:`cratekit.cli.verbs.route_resort`
(U1138), ``route_inbox`` and ``route_pending`` beside it (U1194). Their plans and
writers are here. The export path lives in
:mod:`cratekit.write.routing_export`. It imports :mod:`cratekit.cli.output`
alone, never ``cratekit.cli.registry``, which would be an upward import.
EVERY CLOSE GOES THROUGH :func:`cratekit.write.routing_pass.close_run`, never
``session.close_session``, which bypasses its gates.

Nothing about where a track goes is decided here: the placements, the
destinations and the write are the rebuild's and the tree writers'. Every verb
does the work it reports (U53), and the database path plans before its gate
(R-691).

Layer: write.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cratekit.cli.output import Envelope, digest_of, load_config, no_job
from cratekit.core import (
    active_taxonomy,
    analysis_store,
    config,
    convergence,
    jobs,
    rb_writer,
    session,
    taxonomy,
    tree_registry,
)
from cratekit.core.cause import CratekitError, Outcome, refuse
from cratekit.core.exit_codes import Remedy
from cratekit.write import filing, metadata_cli, rebuild, routing_pass, trees
from cratekit.write.routing_export import (
    UNPLACED_EXPORT_REMEDY,
    _column,
    _placed_counts,
    _shown,
    export_remedy,
    native_trees,
    plan_data,
    route_unplaced_export,
    unplaced_items,
)

#: The session log's name for a write this verb performed, one per verb and
#: none shared with the rebuild, so the log can say which act touched a library.
INBOX_WORKFLOW = "route-inbox"
RESORT_WORKFLOW = "route-resort"

#: Where a resort's job freezes the adds its gate showed and a person approved
#: (U219), and the database file that answer was pinned to (U161).
RESORT_ADDS_KEY = "adds"
RESORT_DATABASE_KEY = "database"
RESORT_FACTS_KEY = "facts"

#: The digest source of the resort's gate, found by it and never by position.
RESORT_PLAN = "plan"

#: The warning a sweep over every native tree carries for a tree it left
#: alone because the taxonomy does not derive it (U219).
TREE_NOT_DERIVED = "tree-not-derived"

#: Where each resorted tree's report is committed (R-312). ONE REPORT PER ITEM,
#: MADE DURABLE BY THE DRIVER before the item flips to done, so it survives a
#: killed process.
RESORT_ARTIFACTS = jobs.Artifacts(final="resort-artifacts", staging="resort-staging")



def routed_trees(
    entries: tree_registry.Registry, declared: taxonomy.Taxonomy
) -> tuple[str, ...]:
    """Every native tree the taxonomy derivation describes, in a stable order (U219).

    The items of a resort, the trees an inbox files into, and those ``analyze
    adopt`` files a row it gives ``vox`` into (U1158). A native tree the
    declaration names as something else, the intake flow above all, is left out.
    """
    return tuple(t for t in native_trees(entries) if rebuild.derivable(declared, t))


def _passed_over(
    entries: tree_registry.Registry, declared: taxonomy.Taxonomy
) -> list[dict[str, str]]:
    """The warning naming each native tree a sweep left alone, and why (U219).

    Said rather than silent, so a person reads that the resort skipped it on purpose.
    """
    others = rebuild.other_declared_trees(declared)
    skipped = [t for t in native_trees(entries) if t in others]
    if not skipped:
        return []
    named = ", ".join(f"{others[t]} ({t})" for t in skipped)
    return [
        {
            "code": TREE_NOT_DERIVED,
            "message": f"left alone: {named}, which holds what the verbs that "
            f"write it put there and not anything a tag decides, so the "
            f"taxonomy derives nothing for it",
        }
    ]


def _inbox_files(folder: Path) -> list[Path]:
    """Every file in the intake folder, sorted, dotfiles left out."""
    if not folder.is_dir():
        return []
    return [
        path
        for path in sorted(folder.iterdir())
        if path.is_file() and not path.name.startswith(".")
    ]


@dataclass(frozen=True)
class InboxPlan:
    """Where the database path puts each intake file, decided BEFORE the gate (R-691).

    ``items`` is what the digest covers and the person is shown.
    ``placements`` is the same decision in the engine's terms, one tuple per
    native tree, which the write consumes, so it cannot differ from the screen.
    """

    folder: Path
    items: list[dict[str, str]]
    entries: tree_registry.Registry
    native: tuple[str, ...]
    declared: taxonomy.Taxonomy
    placements: dict[str, tuple[rebuild.DeclaredPlacement, ...]]
    gaps: tuple[str, ...]
    warnings: list[dict[str, str]]


#: The warning naming each intake file the vocal score clears and the vox My
#: Tag does not file, so it goes in without its vocal sub (R-2062).
INBOX_VOCAL_UNTAGGED = "inbox-vocal-untagged"


def _inbox_vox(
    cfg: config.Config, declared: taxonomy.Taxonomy, threshold: float | None
) -> Callable[[str], bool] | None:
    """The vox My Tag's answer for each intake file, read before the gate (R-2062).

    The intake rows are in the database by the time the inbox files them, so
    the plan opens one read, as ``route resort``'s preview does, and the gate
    does not move. Read only where the tag could file something, so an
    uncalibrated library opens nothing here.
    """
    if not rebuild.reads_vox_tag(declared, threshold):
        return None
    handle = rb_writer.open_db(cfg=cfg)
    try:
        return rebuild.vox_carrier(cfg, handle, list(routing_pass.content_rows(handle)))
    finally:
        rb_writer.close_db(handle)


def _untagged_warnings(untagged: Iterable[rebuild.DeclaredPlacement]) -> list[dict[str, str]]:
    """The one warning naming every intake file filed without the vocal sub its score clears."""
    names = sorted({Path(entry.location).name for entry in untagged})
    if not names:
        return []
    return [{
        "code": INBOX_VOCAL_UNTAGGED,
        "message": (
            f"{len(names)} intake file(s) clear the vocal cut and no row of theirs "
            f"carries the vox My Tag, which is what files the vocal sub, so they "
            f"are filed without it: {'; '.join(names)}. crate metadata "
            f"mytags-vocals --apply tags a row whose file clears the cut and that "
            f"never carried the tag, and route resort then files it; a file "
            f"rekordbox has not imported has no row to tag until it is imported"
        ),
    }]


def plan_inbox(cfg: config.Config, declared: taxonomy.Taxonomy) -> InboxPlan:
    """Decide where every intake file goes, before the gate.

    By the calls the write makes, so the screen and the write cannot disagree
    (R-691). The calibrated cut is read here so a corrupt one refuses before any
    write (U89), and only when something will be derived. THE VOX MY TAG FILES
    THE VOCAL SUB (U127, R-2062), read here on the one database read this plan
    makes, and only on a calibrated library with a vocal sub. A library with
    nothing native reads no file, opens no database and carries the export
    remedy.
    """
    folder = Path(cfg.library.root) / declared.intake.display
    files = _inbox_files(folder)
    entries = tree_registry.read(cfg)
    # THE ROUTED TREES, NOT EVERY NATIVE ONE (U219): filing into the native
    # intake tree put the routing tree's genre folders under INBOX.
    native = routed_trees(entries, declared)
    placements: dict[str, tuple[rebuild.DeclaredPlacement, ...]] = {
        tree_id: () for tree_id in native
    }
    gaps: set[str] = set()
    warnings: list[dict[str, str]] = []
    if not native:
        warnings.append({"code": "no-native-tree", "message": export_remedy(declared)})
    elif files:
        threshold = metadata_cli.load_vocal_threshold(cfg)
        readings = [rebuild.read_truth(path) for path in files]
        carries = _inbox_vox(cfg, declared, threshold)
        derived: dict[tree_registry.DerivationSource | None, rebuild.Membership] = {}
        untagged: list[rebuild.DeclaredPlacement] = []
        for tree_id in native:
            source = entries.derivation_source(tree_id)
            if source not in derived:
                derived[source] = rebuild.declared_membership(
                    cfg, declared, tree_id=tree_id, source=source, vocal_threshold=threshold,
                    truth=readings, carries_vox=carries,
                )
                untagged.extend(derived[source].untagged)
            placements[tree_id] = derived[source].placements
            gaps.update(derived[source].not_compared)
        warnings.extend(_untagged_warnings(untagged))
    destined: dict[str, str] = {}
    vocal: dict[str, str] = {}
    genre: dict[str, str] = {}
    for placed in placements.values():
        for placement in placed:
            folder_name, sub = routing_pass.destination(declared, placement.bucket, placement.sub)
            named = _column(declared, placement, destined=destined, vocal=vocal, genre=genre)
            _shown(named, placement.location, f"{folder_name}/{sub}")
    items = [
        {
            "path": str(path),
            "name": path.name,
            "destination": destined.get(str(path), ""),
            "vocal": vocal.get(str(path), ""),
            "genre": genre.get(str(path), ""),
        }
        for path in files
    ]
    return InboxPlan(
        folder=folder, items=items, entries=entries, native=native, declared=declared,
        placements=placements, gaps=tuple(sorted(gaps)), warnings=warnings,
    )


def inbox_facts(plan: InboxPlan) -> dict[str, Any]:
    """The database gate's totals, counted off the items it lists (R-691).

    The export gate's shape, so a total cannot disagree with the list under it.
    """
    return {
        "intake": str(plan.folder),
        "tracks": len(plan.items),
        **_placed_counts(plan.items),
        "trees": list(plan.native),
        "not derived": list(plan.gaps),
        "warnings": [warning["message"] for warning in plan.warnings],
    }



def apply_gate(ctx, plan: dict, facts: dict[str, Any]) -> str:
    """Ask the apply gate over ``plan``, showing it whole (R-686).

    The gate shows the facts, the digest, the count and EVERY item the digest
    covers, unbounded (R-693). The export route asks this through the module,
    which tests patch.
    """
    spec = ctx.entry.gates[0]
    return ctx.gate.require(spec, plan=plan, context=facts)


def _close_run(record, cfg: config.Config):
    """The one close this surface may perform.

    Named so the AST walk that forbids ``close_session`` finds this call.
    """
    return routing_pass.close_run(record, cfg)


#: The evidence recorded when the routing pass proved an import. It names no
#: verb, since the record outlives one, and claims no row for an acknowledged track.
PLACED_EVIDENCE = (
    "the routing pass reached a row for every track this run landed that nobody "
    "acknowledged as gone"
)


def _close_if_settled(cfg: config.Config, session_id: str) -> None:
    for record in session.records(cfg):
        if record.session_id != session_id or record.terminal:
            continue
        if record.state is session.SessionState.AWAITING_IMPORT and _all_settled(
            cfg, session_id
        ):
            # AN INTAKE RUN ENDS ``awaiting-import`` (R-501), which the gated
            # close refuses. A row reached for every recorded track is stronger
            # proof than any export, so it is recorded; a run with no ROUTED
            # track proves nothing and is left for the close to refuse.
            session.mark_import_verified(record, cfg, evidence=PLACED_EVIDENCE)
        _close_run(record, cfg)
        return


def _all_settled(cfg: config.Config, session_id: str) -> bool:
    """True when nothing is outstanding for this run AND the pass reached a row for it.

    SETTLED IS NOT IMPORTED: an acknowledged track settles with no row, so at
    least one routed track is required before the pass proves an import.
    """
    ledger = routing_pass.read(cfg)
    routed = [
        entry
        for entry in ledger.intents
        if entry.session_id == session_id and entry.state is routing_pass.TrackState.ROUTED
    ]
    return bool(routed) and not ledger.outstanding(session_id)


def build_unplaced(parser, entry) -> None:
    parser.add_argument(
        "--export",
        default=None,
        metavar="PATH",
        help="place every track the routing tree of this fresh export does not "
        "hold and write <name>_placed.xml beside it, for a tree that has not cut over",
    )
    parser.set_defaults(_handler=route_unplaced)


def resort_argv(job) -> list[str]:
    """The command line that continues one queued resort.

    It carries ``--run`` (U219), or the spawned child cannot find the answer its
    explicit gate recorded. The flag goes before the verb path, since it belongs
    to the root parser.
    """
    gate_run = (job.payload or {}).get(jobs.GATE_RUN_KEY)
    resume = ["--run", str(gate_run)] if gate_run else []
    return [*resume, "route", "resort", "--job", job.job_id]


#: The warning a confirmed apply carries for the files it could not file: the
#: code every routing write uses for "a write the tree could not take".
SKIPPED_WARNING = "route-write-skipped"

#: How many file names one skip warning spells out; the count is always whole.
SKIPPED_NAMED = 10

#: Why a file was not filed and what a person does about it, in the deferred
#: pass's vocabulary (R-318). Each sentence follows "was not filed because".
SKIP_NEXT_ACT: dict[routing_pass.Placement, str] = {
    routing_pass.Placement.NOT_IMPORTED: (
        "rekordbox holds no row for it yet. Import it into rekordbox, then run "
        "route inbox again"
    ),
    routing_pass.Placement.WITHDRAWN: (
        "it was imported and then removed in rekordbox. Import it again if it "
        "belongs in the library, or take it out of the intake folder"
    ),
    routing_pass.Placement.AMBIGUOUS: (
        "two or more collection rows claim its location. Remove the duplicate in "
        "rekordbox, then run route inbox again"
    ),
    routing_pass.Placement.UNRESOLVED: (
        "its location maps to no path this machine can read. Check the library "
        "root and the prefix map with crate doctor, then run route inbox again"
    ),
}


def _skipped_files(
    cfg: config.Config,
    rows: list[trees.ContentRow],
    skipped: dict[str, tuple[trees.RowMatch, list[str]]],
) -> list[dict[str, Any]]:
    """One record per file the write skipped, with the reason and the rows named.

    The writer's ``absent`` is two states, never imported and imported then
    removed, so both halves are indexed again here and read through
    :func:`routing_pass.row_placement`. One record per file; ``trees`` says which
    trees it was declared into.
    """
    if not skipped:
        return []
    rules = trees.prefix_rules(cfg)
    index = routing_pass.index_rows(rows, root=cfg.library.root, prefix_map=rules)
    paths = sorted(skipped)
    removed = trees.match_indexed_rows(
        paths, index.by_tombstoned_location, root=cfg.library.root, prefix_map=rules
    )
    out: list[dict[str, Any]] = []
    for path, dead in zip(paths, removed):
        alive, tree_ids = skipped[path]
        placement = routing_pass.row_placement(alive, dead)
        if placement is routing_pass.Placement.AMBIGUOUS:
            ids = alive.content_ids
        elif placement is routing_pass.Placement.WITHDRAWN:
            ids = dead.content_ids or ((dead.content_id,) if dead.content_id else ())
        else:
            ids = ()
        out.append(
            {
                "path": path,
                "reason": str(placement),
                # A SET: an additive sub-class files one file twice in one tree.
                "trees": sorted(set(tree_ids)),
                "content_ids": list(ids),
            }
        )
    return out


def skipped_warnings(records: list[dict[str, Any]]) -> list[dict[str, str]]:
    """The envelope warnings over ``skipped_files``, one per reason.

    The warnings are the human surface, since the default renderer prints no
    totals. Files are named by file name, sorted.
    """
    by_reason: dict[str, list[str]] = {}
    for record in records:
        by_reason.setdefault(record["reason"], []).append(Path(record["path"]).name)
    warnings: list[dict[str, str]] = []
    for reason in sorted(by_reason):
        names = sorted(by_reason[reason])
        named = names[:SKIPPED_NAMED]
        rest = len(names) - len(named)
        why = SKIP_NEXT_ACT[routing_pass.Placement(reason)]
        warnings.append(
            {
                "code": SKIPPED_WARNING,
                "message": (
                    f"{len(names)} file(s) in the intake folder were not filed because "
                    f"{why}. Not filed ({reason}): {'; '.join(named)}"
                    + (f"; and {rest} more" if rest else "")
                ),
            }
        )
    return warnings


def _inbox_destinations(
    cfg: config.Config, handle: Any, planned: InboxPlan, tree_id: str, known: set[str]
) -> tuple[str, dict]:
    """One tree's root and its plan by display pair, as the write files it."""
    root_id = tree_registry.anchored_root(
        tree_id, planned.entries, root_exists=lambda root: root in known
    )
    standing = rebuild.read_tree(handle, root_id)
    # THE NODE MAP U36 RECORDED, so a re-run after a rename converges.
    record = convergence.read(cfg).tree(tree_id)
    _destinations, plan = rebuild.plan_destinations(
        planned.declared, planned.placements[tree_id], standing, record, tree_id=tree_id
    )
    return root_id, plan


def _inbox_filing(
    cfg: config.Config, handle: Any, planned: InboxPlan, rows: list[trees.ContentRow],
    known: set[str],
) -> filing.Filing:
    """What :func:`apply_inbox` writes of ``planned`` on this library, tree by tree. Reads only."""
    rules = trees.prefix_rules(cfg)
    index = trees.index_active_rows(rows, root=cfg.library.root, prefix_map=rules)
    found = filing.Filing()
    for tree_id in planned.native:
        root_id, plan = _inbox_destinations(cfg, handle, planned, tree_id, known)
        wanted = [
            filing.Wanted(
                folder, sub, str(match.requested),
                match.content_id if match.outcome is trees.MatchOutcome.MATCHED else None,
                str(match.outcome.value),
            )
            for (folder, sub), requested in sorted(plan.items())
            for match in trees.match_indexed_rows(
                requested, index, root=cfg.library.root, prefix_map=rules
            )
        ]
        found += filing.read(handle, tree_id=tree_id, root_id=root_id, wanted=wanted)
    return found


def inbox_filing(cfg: config.Config, planned: InboxPlan) -> filing.Filing:
    """What filing ``planned`` would write now, read on a read only handle (U1194)."""
    handle = rb_writer.open_db(cfg=cfg)
    try:
        return _inbox_filing(
            cfg, handle, planned, list(routing_pass.content_rows(handle)),
            {str(row.ID) for row in handle.get_playlist()},
        )
    finally:
        rb_writer.close_db(handle)


def apply_inbox(
    cfg: config.Config, planned: InboxPlan, *, admit: Callable[[filing.Filing], None]
) -> dict[str, Any]:
    """File the intake folder into every tree that has cut over.

    The placements the gate showed, consumed rather than remade (R-691). A
    library with nothing native writes nothing and answers ``no-native-tree``,
    since the next import would overwrite a bridge tree's membership. ``admit``
    IS HANDED WHAT THE WRITE WILL DO ON ITS OWN HANDLE, before the first write,
    and refuses by raising (U1194).
    """
    entries = planned.entries
    native = planned.native
    if not native:
        return {
            "applied": False,
            "reason": "no-native-tree",
            "added": 0,
            "skipped": 0,
            "skipped_files": [],
        }
    added = 0
    skipped = 0
    # WHICH FILES, AND WHY, kept rather than counted (R-318).
    missed: dict[str, tuple[trees.RowMatch, list[str]]] = {}
    # WRITE INTENT (R-2132): the pin, the probe of an update and a running rekordbox, at the open.
    handle = rb_writer.open_db(cfg=cfg, require_closed=True)
    try:
        known = {str(row.ID) for row in handle.get_playlist()}
        rows = list(routing_pass.content_rows(handle))
        admit(_inbox_filing(cfg, handle, planned, rows, known))
        for tree_id in native:
            _root_id, plan = _inbox_destinations(cfg, handle, planned, tree_id, known)
            report = trees.write_tree_membership(
                cfg,
                handle,
                tree_id=tree_id,
                registry=entries,
                plan=plan,
                rows=rows,
                root_exists=lambda root: root in known,
                # THE LIBRARY ROOT, as ``route_pending`` names it: ANLZ files
                # do not sit beside the audio, so a narrower root watches nothing.
                analysis_roots=analysis_store.watch_roots(cfg),
                workflow=INBOX_WORKFLOW,
            )
            added += report.added
            skipped += len(report.skipped)
            for match in report.skipped:
                missed.setdefault(match.requested, (match, []))[1].append(tree_id)
    finally:
        rb_writer.close_db(handle)
    return {
        "applied": True,
        "reason": None,
        "added": added,
        "skipped": skipped,
        "skipped_files": _skipped_files(cfg, rows, missed),
        "trees": len(native),
        # WHAT THE ENGINE DID NOT COMPARE, kept rather than dropped (R-316).
        "not_compared": planned.gaps,
    }


#: The no native tree warning for the deferred placements, which wait for a cutover.
PENDING_REMEDY = (
    "no tree has cut over, so no deferred placement can be made and none was "
    "read: these tracks are placed once a tree is database native. An import is "
    "proven by intake imported --export with a Fresh Export, not by this verb"
)


def route_unplaced(ctx) -> Envelope:
    """Report tracks no governed tree places, or write a review of where they go.

    Without ``--export`` it is read only (R-313): no write intent and no session,
    so it is safe with rekordbox open. With ``--export`` it writes a review (U91,
    R-694): see :func:`route_unplaced_export`.
    """
    cfg = load_config(("routing_cli",))
    if ctx.args.export:
        return route_unplaced_export(ctx, cfg, Path(ctx.args.export))
    items, totals = unplaced_items(cfg)
    return ctx.envelope(
        data=plan_data(items, kind="unplaced", **totals),
        outcome=Outcome.OK if totals["compared"] else Outcome.NO_OP,
        warnings=(
            [{"code": "no-native-tree", "message": UNPLACED_EXPORT_REMEDY}]
            if totals["reason"] == "no-native-tree"
            else []
        ),
    )


def resume_resort(ctx, store, job_id: str) -> Envelope:
    """Reconcile, refuse a foreign or itemless job, drive it, and report how it ended.

    Reconcile first, since a dead driver may have left a claim. A job with no
    items would be walked to SUCCEEDED, so it refuses. A job that ended badly is
    not an ok exit (R-225), even one failed on entry.
    """
    job = jobs.reconcile(store, job_id)
    if job.handler_key != ctx.entry.handler_key:
        raise refuse(
            "job-unknown",
            f"job {job.job_id} was queued for {job.handler_key!r}, which is not a "
            f"resort, so this verb will not drive it",
            remedy=Remedy.FIX_COMMAND_LINE,
            steps=("resume this job through the verb that queued it, or through the "
                   "job resume verb, which reads the worker off the job itself",),
            origin=("routing_cli",),
            detail={"job_id": job.job_id, "handler": job.handler_key},
        )
    # THE GATE IS ANSWERED FROM THE FROZEN PLAN (U219), never a fresh read: the
    # first tree may already hold its adds, and a fresh digest would stall.
    payload = job.payload or {}
    if job.is_open() and RESORT_ADDS_KEY not in payload:
        raise refuse(
            "resort-plan-stale",
            f"job {job.job_id} was queued by a build that showed no plan before "
            f"it, so there is nothing a person approved for it to write",
            remedy=Remedy.REPLAN_THEN_DECIDE,
            steps=(
                f"cancel it with: crate job cancel {job.job_id}",
                "then run the resort again, read its plan, and answer its gate",
            ),
            origin=("routing_cli",),
            detail={"job_id": job.job_id},
        )
    adds = [dict(row) for row in payload.get(RESORT_ADDS_KEY) or ()]
    option = ctx.gate.require(
        resort_gate(ctx),
        plan=plan_data(adds, kind="resort"),
        context=resort_facts(adds, payload.get(RESORT_FACTS_KEY) or {}),
        pinned=resort_pin(payload),
    )
    if option != "apply":
        return ctx.envelope(data=no_job("declined"), outcome=Outcome.NO_OP)
    warnings: tuple[dict[str, str], ...] = ()
    if job.is_open():
        if not jobs.items(store, job.job_id):
            raise refuse(
                "internal-error",
                f"job {job.job_id} has no tree to resort, so driving it would "
                f"report a resort that swept a library nothing read. It was queued "
                f"by a build that did not record its items",
                remedy=Remedy.REPORT_DEFECT,
                steps=(
                    "cancel this job, then queue the resort again, which records "
                    "one item per governed tree",
                ),
                origin=("routing_cli",),
                detail={"job_id": job.job_id},
            )
        # THE CUT THE WORKER WILL READ, read first (U89), so a corrupt
        # calibration refuses before any item is claimed.
        threshold = metadata_cli.load_vocal_threshold(jobs.frozen_config(job))
        declared = active_taxonomy.load(jobs.frozen_config(job))
        # THE SAME ENGINE AS THE REBUILD, SO THE SAME DRIVE: the gap (R-316),
        # the skipped step (U132), the leftovers (R-312) and the playlists not
        # compared (R-2020), only on the branch that drove, on BOTH its exits.
        drive = rebuild.ReportedDrive.of(store, job, RESORT_ARTIFACTS)
        with drive.owing():
            _, warnings = ctx.run_job(store, job)
            job = jobs.get(store, job.job_id)
            jobs.raise_for_state(job)
        warnings = (
            *warnings,
            *drive.found(threshold, declared),
            *_due_again_warnings(drive.frozen, job.job_id),
        )
    jobs.raise_for_state(job)
    return ctx.envelope(data=jobs.reported(store, job), warnings=warnings)


def resort_gate(ctx):
    """The resort's declared gate over its plan, found by digest source (U219).

    Refuses rather than defaulting: a resort whose entry lost its gate would queue
    writes nobody was shown.
    """
    for spec in ctx.entry.gates:
        if spec.digest_source == RESORT_PLAN:
            return spec
    raise refuse(
        "refused-by-policy",
        "route resort writes the routing tree and its registry entry declares no "
        "decision made against its plan, so there is nothing for a person to approve",
        remedy=Remedy.REPORT_DEFECT,
        origin=("routing_cli",),
        detail={"verb": ctx.entry.name},
    )


def resort_pin(payload: dict[str, Any]) -> dict[str, str] | None:
    """The database file the answer is pinned to, when the plan read one."""
    opened = payload.get(RESORT_DATABASE_KEY)
    return {RESORT_DATABASE_KEY: str(opened)} if opened else None


#: What the resume's gate shows of a plan frozen by a build that did not record
#: the playlists its check could not compare (R-2020), never an empty list.
UNRECORDED_UNREAD = (
    "the plan this job was queued from did not record the playlists its check "
    "could not compare, so the left behind count may leave some out; the drive "
    "names any it finds, and a new resort's gate names them before it is queued"
)


#: What the resume's gate shows of a plan frozen by a build that did not count
#: the vocal memberships the vox My Tag does not place (R-2056), never a zero.
UNRECORDED_UNTAGGED = (
    "not counted by the build this plan was queued from; the drive names any "
    "it finds"
)


def resort_facts(adds: list[dict[str, str]], facts: dict[str, Any]) -> dict[str, Any]:
    """What the gate shows in front of the adds, counted off them (R-691's rule).

    The trees, the count, the memberships the additive resort leaves where
    they are, and every playlist the check could not compare, which that count
    cannot include (R-2020). Facts frozen by a build before R-2020 carry no
    such list, and say so rather than show an empty one.
    """
    if "unidentified" in facts:
        unread = rebuild.unidentified_message(facts["unidentified"] or ())
        playlists = [] if unread is None else [unread]
    else:
        playlists = [UNRECORDED_UNREAD]
    return {
        "trees": sorted({row["tree"] for row in adds}) or list(facts.get("trees") or ()),
        "adds": len(adds),
        "left behind": int(facts.get("left_behind") or 0),
        # A plan frozen before R-2056 never counted them, which is not zero.
        "vocal untagged": (
            int(facts.get("untagged") or 0) if "untagged" in facts else UNRECORDED_UNTAGGED
        ),
        "playlists not compared": playlists,
        "not derived": list(facts.get("not_derived") or ()),
        "left alone": list(facts.get("left_alone") or ()),
    }


@dataclass(frozen=True, slots=True)
class ResortPlan:
    """What a resort's gate shows: the routed trees, every add, the facts in front of
    them, the warnings, and the database file the plan read."""

    entries: Any
    routed: tuple[str, ...]
    adds: list[dict[str, str]]
    facts: dict[str, Any]
    warnings: list[dict[str, str]]
    opened: str | None

    @property
    def payload(self) -> dict[str, Any]:
        """What the job freezes beside the adds: the database file the answer is pinned to."""
        return {RESORT_DATABASE_KEY: self.opened} if self.opened else {}

    @property
    def gate_plan(self) -> dict[str, Any]:
        """The plan the gate digests: the adds alone."""
        return plan_data(self.adds, kind="resort")

    @property
    def native(self) -> tuple[str, ...]:
        """The database native trees, derivable or not, for the screen of a plan that routes none."""
        return tuple(native_trees(self.entries))


def resort_plan(cfg: config.Config) -> ResortPlan:
    """Every add a resort would make, read only, as its gate shows them (U219).

    Public for the rehearsal (U1138), which writes the same adds on a copy.
    """
    declared = active_taxonomy.load(cfg)
    entries = tree_registry.read(cfg)
    routed = routed_trees(entries, declared)
    warnings = _passed_over(entries, declared)
    adds: list[dict[str, str]] = []
    # The list is recorded even when empty, since a job without it is one an
    # older build froze, which the resume's gate says (R-2020).
    facts: dict[str, Any] = {"trees": list(routed), "unidentified": [], "untagged": 0}
    opened: str | None = None
    left: set[str] = set()
    if routed:
        threshold = metadata_cli.load_vocal_threshold(cfg)
        reports, opened = rebuild.preview_governed_trees(
            cfg, tree_ids=routed, vocal_threshold=threshold
        )
        for report in reports:
            adds.extend(rebuild.additions(report))
        facts["left_behind"] = sum(len(report.unexpected) for report in reports)
        # In a vocal sub by the score and not the tag (R-2056), not left behind.
        facts["untagged"] = sum(len(report.untagged) for report in reports)
        facts["not_derived"] = sorted(
            {gap for report in reports for gap in report.not_compared}
        )
        # NOT A DIFFERENCE, SO NOT IN THE COUNT ABOVE, SO NAMED (R-2020).
        facts["unidentified"] = sorted(
            entry for report in reports for entry in report.unidentified
        )
        # EACH FILE ROUTING LEAVES ALONE, NAMED (U1169): a separator under the
        # tools folder, or a genre of punctuation alone, files into no tree.
        left = {
            rebuild.left_alone_message(location, why, root=cfg.library.root)
            for report in reports
            for location, why in report.left_alone
        }
    facts["left_alone"] = [row["message"] for row in warnings] + sorted(left)
    # And on every envelope after the gate, since each reads as the whole answer.
    warnings = [*warnings, *rebuild.unidentified_warnings(facts.get("unidentified") or ())]
    return ResortPlan(
        entries=entries, routed=tuple(routed), adds=adds, facts=facts, warnings=warnings,
        opened=opened,
    )


def handle_resort(job, item, cfg) -> None:
    """Re-place one governed tree from the declaration. The ``route.resort`` worker.

    The rebuild engine, additive, so the resume names what was left (R-312). The
    engine's ``after`` check is kept as this item's report. ``cfg`` is the job's
    frozen configuration (KTD9).
    """
    tree_id = str(item.item_id)
    report = rebuild.rebuild_governed_tree(
        cfg,
        tree_id=tree_id,
        workflow=RESORT_WORKFLOW,
        # THE CALIBRATED CUT, through the one loader, at the path the frozen
        # configuration names. None on a library never calibrated (U89, D7).
        vocal_threshold=metadata_cli.load_vocal_threshold(cfg),
        # THIS TREE'S APPROVED ADDS (U219), beyond which the engine refuses.
        approved=[
            dict(row)
            for row in (job.payload or {}).get(RESORT_ADDS_KEY) or ()
            if row.get("tree") == tree_id
        ],
    )
    return RESORT_ARTIFACTS.produced(
        cfg,
        job,
        item,
        {
            # What it left (R-312) and could not compare (R-2020).
            **rebuild.after_report(tree_id, report.after, active_taxonomy.load(cfg)),
            # WHAT CAME DUE ONLY FROM THIS RESORT'S OWN WRITES (U219).
            "due_again": len(report.after.missing),
        },
    )


#: The warning a resort carries when its own writes made adds due that its
#: plan could not show (U219).
DUE_AGAIN = "resort-again"


def _due_again_warnings(cfg: config.Config, job_id: str) -> list[dict[str, str]]:
    """Say that a second resort has more to show, and what stands until it runs.

    A resort writes only what its gate showed, so what its own writes made due
    waits for the next plan.
    """
    due: dict[str, int] = {}
    for report in RESORT_ARTIFACTS.committed(cfg, job_id):
        count = int(report.get("due_again") or 0)
        if count:
            due[str(report.get("tree_id"))] = due.get(str(report.get("tree_id")), 0) + count
    if not due:
        return []
    recorded = convergence.read(cfg)
    held = sorted(
        tree for tree in due if (record := recorded.tree(tree)) is not None and record.blocking
    )
    message = (
        f"{sum(due.values())} add(s) came due only from this resort's own writes, "
        f"a favourite whose track it filed into a new folder, so they were not on "
        f"its plan and were not written; run the resort again to see and file them"
    )
    if held:
        message += (
            f". Until then {', '.join(held)} stays unconverged and its writes refuse"
        )
    return [{"code": DUE_AGAIN, "message": message}]


@dataclass(frozen=True, slots=True)
class PendingPlan:
    """What a deferred pass would write, read whole before its first write (U1194).

    One item per track the library now holds a row for, across every run named:
    the run, the tree, the playlist and the file it files. Empty when nothing
    is imported yet, and a pass over an empty plan writes no database row.
    """

    items: list[dict[str, str]]
    #: What filing them writes on this library: each membership new or already
    #: there, and each held one a commit would move.
    filing: filing.Filing = filing.Filing()
    #: The runs the pass covers, those before the first run it refuses.
    runs: tuple[str, ...] = ()
    #: Why the next run cannot be planned, or ``None`` when every run was.
    refusal: CratekitError | None = None

    @property
    def digest(self) -> str:
        placed = plan_data(self.items, kind="pending-placements")["digest"]
        if self.filing.plain:
            return placed
        return digest_of({"plan": placed, "writes": self.filing.lines, "gaps": self.filing.gaps})


def _pending_plan(
    cfg: config.Config, handle: Any, session_ids: Iterable[str], entries: tree_registry.Registry,
    declared: taxonomy.Taxonomy, rows: list[trees.ContentRow], known: set[str],
) -> PendingPlan:
    """Every placement the pass would make, by the calls the pass makes. Reads only.

    A RUN THAT CANNOT BE PLANNED ENDS THE PLAN AND NOT THE PASS: the runs before
    it are planned and placed, and its refusal is raised in its turn.
    """
    rules = trees.prefix_rules(cfg)
    index = routing_pass.index_rows(rows, root=cfg.library.root, prefix_map=rules)
    items: list[dict[str, str]] = []
    found = filing.Filing()
    runs: list[str] = []
    for session_id in session_ids:
        placed = routing_pass.resolve_placements(
            routing_pass.read(cfg).outstanding(session_id), index, declared,
            root=cfg.library.root, prefix_map=rules,
        )
        try:
            by_tree = routing_pass.writable(
                cfg, handle, placed, registry=entries, declared=declared,
                root_exists=lambda root_id: root_id in known,
            )
        except CratekitError as exc:
            return PendingPlan(items, found, tuple(runs), exc)
        runs.append(session_id)
        for tree_id in sorted(by_tree):
            found += filing.read(
                handle, tree_id=tree_id,
                root_id=tree_registry.anchored_root(
                    tree_id, entries, root_exists=lambda root_id: root_id in known
                ),
                wanted=[
                    filing.Wanted(one.folder, one.sub, one.intent.location, one.content_id)
                    for one in by_tree[tree_id]
                ],
            )
        items.extend(
            {
                "session_id": session_id, "tree": tree_id,
                "playlist": f"{one.folder}/{one.sub}", "path": one.intent.location,
            }
            for tree_id in sorted(by_tree)
            for one in by_tree[tree_id]
        )
    return PendingPlan(items, found, tuple(runs))


def pending_sessions(cfg: config.Config, wanted: str | None) -> tuple[str, ...]:
    """The runs a deferred pass covers: the one named, or every run with a track outstanding."""
    if wanted:
        return (wanted,)
    ledger = routing_pass.read(cfg)
    return tuple(sorted({entry.session_id for entry in ledger.outstanding()}))


def plan_pending(cfg: config.Config, session_ids: Iterable[str]) -> PendingPlan:
    """What :func:`apply_pending` would file, read on a read only handle and written nowhere."""
    handle = rb_writer.open_db(cfg=cfg)
    try:
        return _pending_plan(
            cfg, handle, session_ids, tree_registry.read(cfg), active_taxonomy.load(cfg),
            list(routing_pass.content_rows(handle)),
            {str(row.ID) for row in handle.get_playlist()},
        )
    finally:
        rb_writer.close_db(handle)


def apply_pending(
    cfg: config.Config, session_ids: Iterable[str], *, admit: Callable[[PendingPlan], None]
) -> PendingPlan:
    """Place each run's outstanding tracks and close every run it settles.

    ``admit`` IS HANDED THE WHOLE PLAN BEFORE THE FIRST WRITE of any run, on the
    handle that writes it, and refuses by raising (U1194): it has no default, so
    no caller writes a plan nobody judged. A plan that files nothing is not
    asked about, since it writes no database row. A run that cannot be planned
    is refused once every run before it is placed, as it always was.
    """
    session_ids = tuple(session_ids)
    entries = tree_registry.read(cfg)
    declared = active_taxonomy.load(cfg)
    # WRITE INTENT (R-2132), as ``apply_inbox`` opens.
    handle = rb_writer.open_db(cfg=cfg, require_closed=True)
    try:
        known = {str(row.ID) for row in handle.get_playlist()}
        rows = list(routing_pass.content_rows(handle))
        planned = _pending_plan(cfg, handle, session_ids, entries, declared, rows, known)
        if planned.items:
            admit(planned)
        for session_id in planned.runs:
            if not routing_pass.read(cfg).outstanding(session_id):
                _close_if_settled(cfg, session_id)
                continue
            routing_pass.route(
                cfg,
                handle,
                session_id=session_id,
                registry=entries,
                declared=declared,
                rows=rows,
                root_exists=lambda root_id: root_id in known,
                analysis_roots=analysis_store.watch_roots(cfg),
            )
            if not routing_pass.read(cfg).outstanding(session_id):
                _close_if_settled(cfg, session_id)
        if planned.refusal is not None:
            raise planned.refusal
    finally:
        rb_writer.close_db(handle)
    return planned
