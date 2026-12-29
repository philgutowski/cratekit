"""``crate status``: open runs, per source sync state, trees, and the glance an app shows.

Split out of ``cli.doctor`` by U1004. The menu bar app reads this verb again and
again, so it imports only what it reports from: the run records, the session
log, the watermarks, the tree registry and the glance, never the doctor's
checks. ``tests/test_cli_lazy.py`` holds that by counting the modules it loads.
Two states still load the write and catalogue packages: a night pass waiting at
its gate or at the acknowledgment, whose glance asks ``intake.native`` whether
the pass has landed.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cratekit.cli import gates, output, registry
from cratekit.cli.findings import Finding, Status
from cratekit.cli.output import Envelope
from cratekit.core import config, session, tree_registry
from cratekit.core.cause import CratekitError, Outcome, refuse
from cratekit.core.exit_codes import Remedy

if TYPE_CHECKING:
    from cratekit.cli import Context


def build_status(parser: argparse.ArgumentParser, entry: registry.Entry) -> None:
    parser.add_argument(
        "--owed", action="store_true",
        help=(
            "also list what is still owed, each with its count and the command that clears "
            "it: sync pair runs waiting at a gate, approved jobs nobody ran, trees a resort "
            "owes, open review questions, rows held back playlists owe, and releases the "
            "label genre gate holds; reads only"
        ),
    )
    parser.set_defaults(_handler=status)


#: The key of ``crate status``'s one line for the open gates nobody will
#: answer (U170). Not under ``run.``, since it is many runs and not one.
OLD_GATES_KEY = "runs.old"


#: U1145. ``pair_model``'s verb, gate and option names, spelled here so a status
#: read loads no part of the pair verb; ``tests/test_sync_pair_unwritten.py``
#: holds them equal.
PAIR_VERB = "sync.pair"
PAIR_REKORDBOX_GATE = "sync.pair.rekordbox"
PAIR_ACCOUNT_GATE = "sync.pair.account"
PAIR_APPLY = "apply"


def _pair_unwritten(state: gates.RunState) -> str:
    """What a pair run open at its account gate with its rekordbox half approved has written (U1145).

    Nothing: ``sync pair`` writes neither side until both gates are
    answered, and an open account gate holds no answer. Said on its run
    line, so a run left open never reads as a rekordbox half written, and
    only while the approval binds the run's current offer.
    """
    if state.verb != PAIR_VERB or state.open_gate != PAIR_ACCOUNT_GATE:
        return ""
    approved = state.decisions.get(PAIR_REKORDBOX_GATE)
    if approved is None or approved.option != PAIR_APPLY:
        return ""
    if gates.answer_moved(state, PAIR_REKORDBOX_GATE):
        # The approval binds a plan since replaced, so the next resume refuses
        # it stale: it approves nothing, and skip on the account writes nothing.
        return ""
    return (
        f"; its rekordbox half is approved and not written yet, since sync pair writes "
        f"neither side until both gates are answered: answer skip on {PAIR_ACCOUNT_GATE} "
        f"to write the rekordbox half alone and leave the account as it is, refused "
        f"with nothing written if a list moved since the plan or the rehearsal rule "
        f"now asks for a rehearsal"
    )


def _run_findings(
    older_than: timedelta | None = None, now: datetime | None = None
) -> list[Finding]:
    """Runs that stopped at a gate or are waiting on a person; :func:`_run_report`'s findings."""
    return _run_report(older_than, now)[0]


def _globbed_runs() -> list[tuple[Path, gates.RunState | Exception]]:
    """The run records, each loaded once, for a caller that did not read them."""
    try:
        records = sorted(gates.run_dir().glob("*.json"))
    except OSError:
        # A walk that refuses costs the report its run records, not the verb.
        # ``Path.glob`` swallows these errors today, but that is not a promise,
        # so the handler stays and ``tests/test_doctor.py`` exercises it.
        return []
    loaded: list[tuple[Path, gates.RunState | Exception]] = []
    for path in records:
        try:
            loaded.append((path, gates.load(path.stem)))
        except CratekitError as exc:
            loaded.append((path, exc))
    return loaded


def _run_report(
    older_than: timedelta | None = None,
    now: datetime | None = None,
    runs: Sequence[tuple[Path, gates.RunState | Exception]] | None = None,
) -> tuple[list[Finding], int]:
    """Runs that stopped at a gate or are waiting on a person, and how many were folded away.

    Read from the dispatcher's run records, the same state ``crate run show``
    addresses. Open gates idle past ``older_than`` that ``crate run retire``
    would retire, by :func:`gates.old_gate`, fold into one line (U170); every
    other run is listed. ``older_than`` None folds nothing. ``runs`` is the
    records already loaded (R-2084), None to read them here.
    """
    found: list[Finding] = []
    old: list[gates.OldGate] = []
    moment = now or datetime.now(timezone.utc)
    for path, state in _globbed_runs() if runs is None else runs:
        if isinstance(state, Exception):
            # Any record that will not load is a line of its own, as the glance
            # reads it, never a crash that hides the runs beside it.
            found.append(
                Finding(
                    key=f"run.{path.stem}",
                    title="run record",
                    status=Status.FAIL,
                    detail=state.cause.message
                    if isinstance(state, CratekitError)
                    else f"the run record for {path.stem!r} could not be read: "
                    f"{type(state).__name__}: {state}",
                    remedy=Remedy.REPORT_DEFECT,
                )
            )
            continue
        if state.open_gate is None and state.pending is None:
            continue
        if older_than is not None:
            aged = gates.old_gate(state, path, older_than=older_than, now=moment)
            if aged is not None and aged.retirable:
                old.append(aged)
                continue
        waiting = (
            f"open gate {state.open_gate}"
            if state.open_gate is not None
            else f"awaiting {state.pending.kind}"
        )
        found.append(
            Finding(
                key=f"run.{state.run_id}",
                title=state.verb,
                status=Status.INFO,
                detail=f"{waiting}, started {state.created}{_pair_unwritten(state)}",
                remedy=Remedy.ANSWER_DECISION
                if state.open_gate is not None
                else Remedy.COMPLETE_PENDING_ACTION,
            )
        )
    if old and older_than is not None:
        found.append(_old_gates_line(old, older_than))
    return found, len(old)


def _old_gates_line(old: Sequence[gates.OldGate], older_than: timedelta) -> Finding:
    """The one line every retirable old gate is folded into, with the command (U170).

    The command is in ``detail`` because it carries the threshold, which a
    remedy token cannot.
    """
    days = older_than.days
    spans = sorted(one.idle_since[:10] for one in old)
    gates_word = "gate" if len(old) == 1 else "gates"
    days_word = "day" if days == 1 else "days"
    return Finding(
        key=OLD_GATES_KEY,
        title="old open gates",
        status=Status.INFO,
        detail=(
            f"{len(old)} open {gates_word} idle for more than {days} {days_word}, "
            f"from {spans[0]} to {spans[-1]}; crate run retire --older-than {days}d "
            f"answers each one abort after a confirm"
        ),
    )


def _source_findings(cfg: config.Config) -> list[Finding]:
    """Per-source sync state, from the session log and the watermark store.

    Each source's session state shows whether a resume would redo or skip work
    (R29), and its watermark is its last clean completion (U22). The watermark
    rows come from ``status_rows``, which derives the source set, so a new
    source cannot go unreported (P3).
    """
    from cratekit.sync import watermarks as sync_watermarks

    found: list[Finding] = []
    parsed, unreadable = session.scan_log(cfg)
    if session.log_unlisted(unreadable, cfg):
        # A log nobody could list is reported, never read as no source in
        # flight (R-1255).
        found.append(
            Finding(
                key="source.session-log",
                title="sources in the session log",
                status=Status.FAIL,
                detail=(
                    f"the session log directory {session.log_dir(cfg)} exists and "
                    f"cannot be listed by this account, so whether a source is "
                    f"refused or still in flight is unknown"
                ),
                remedy=Remedy.REPORT_DEFECT,
            )
        )
    for record in parsed:
        if record.terminal:
            continue
        for source, state in sorted(record.sources.items()):
            found.append(
                Finding(
                    key=f"source.{source}",
                    title=f"{source} in session {record.session_id}",
                    status=Status.FAIL
                    if state == str(session.SourceState.REFUSED)
                    else Status.INFO,
                    detail=f"{state} in workflow {record.workflow}",
                    remedy=Remedy.RESUME_JOB
                    if state == str(session.SourceState.REFUSED)
                    else None,
                )
            )
    try:
        rows = sync_watermarks.status_rows(cfg)
    except CratekitError as exc:
        found.append(
            Finding(
                key="source.watermarks",
                title="source watermarks",
                status=Status.FAIL,
                detail=exc.cause.message,
                remedy=exc.cause.remediation.remedy,
            )
        )
        return found
    for row in rows:
        found.append(
            Finding(
                key=f"source.{row['source_id']}.watermark",
                title=f"{row['source_id']} watermark",
                status=Status.INFO,
                detail=row["detail"],
            )
        )
    return found


def _tree_findings(cfg: config.Config) -> list[Finding]:
    """What medium owns each tree, and whether the registry can be read at all.

    An unreadable registry is a FAIL, never "no record", since no record reads
    as every tree still on the bridge and would send a byte write at a tree the
    database owns. This reports the record, not whether the database matches it.
    """
    try:
        found_registry = tree_registry.read(cfg)
    except CratekitError as exc:
        return [
            Finding(
                key="tree.registry",
                title="tree registry",
                status=Status.FAIL,
                detail=exc.cause.message,
                remedy=exc.cause.remediation.remedy,
            )
        ]
    return [
        Finding(
            key=f"tree.{record.tree_id}",
            title=f"tree {record.tree_id}",
            status=Status.INFO,
            detail=(
                f"{record.mode}, cutover {record.cutover_on or 'not recorded'}, "
                f"adopted root {record.root_id or 'none'}"
            ),
        )
        for record in found_registry.trees
    ]


def _swipe_findings(glance: Mapping[str, Any]) -> list[Finding]:
    """The phones' swipes held for removing more than may go with nobody at the gate (U1235)."""
    held = glance.get("swipe")
    over = held.get("over_limit") if isinstance(held, Mapping) else None
    if not isinstance(over, Mapping):
        return []
    removes = over["remove"]
    what = (
        "how many tracks they would remove could not be read"
        if removes is None
        else f"they would remove {removes} track{'' if removes == 1 else 's'}, over the limit of "
        f"{over['limit']} with nobody at the gate"
    )
    return [
        Finding(
            key="swipe.over-limit",
            title="swipes waiting",
            status=Status.INFO,
            detail=f"a person approves them on a phone or at the Mac: {what}",
            remedy=Remedy.ANSWER_DECISION,
        )
    ]


def status(ctx: "Context") -> Envelope:
    # Here, so ``crate status --help`` loads none of what the glance reads.
    from cratekit.cli import status_glance  # noqa: PLC0415 - status's own assembly

    cfg = config.load()
    # Listed and loaded once, for the run lines and the glance both (R-2084).
    records: list[status_glance.LoadedRun] | Exception
    try:
        records = status_glance.read_runs()
    except Exception as exc:  # noqa: BLE001 - the glance says it, the run lines read none
        records = exc
    runs, folded = _run_report(
        timedelta(days=cfg.reports.open_gate_stale_days),
        runs=[] if isinstance(records, Exception) else records,
    )
    # One machine readable object an app shows (U960).
    glance = status_glance.glance(cfg, runs=records)
    findings = runs + _swipe_findings(glance) + _source_findings(cfg) + _tree_findings(cfg)
    data = {
        "checks": [finding.to_json() for finding in findings],
        "summary": {
            # Every open run, folded ones included.
            "open_runs": sum(1 for f in findings if f.key.startswith("run.")) + folded,
            "old_gates": folded,
            "sources": sum(1 for f in findings if f.key.startswith("source.")),
            "trees": sum(1 for f in findings if f.key.startswith("tree.")),
            "library": str(cfg.library.root),
            "glance": glance,
        },
    }
    if getattr(ctx.args, "owed", False):
        return _with_owed(ctx, cfg, data, records)
    return ctx.envelope(data=data, outcome=Outcome.OK if findings else Outcome.NO_OP)


def _with_owed(
    ctx: "Context", cfg: config.Config, data: dict, records: list | Exception
) -> Envelope:
    """``--owed``'s list under ``summary.owed`` (U1188), its outcome failed while a source is unread.

    Imported here, so plain status loads none of the readers it projects.
    """
    from cratekit.cli import status_owed  # noqa: PLC0415 - read only behind its flag

    found = status_owed.owed(cfg, runs=records)
    data["summary"]["owed"] = found
    unread = status_owed.unreadable_kinds(found)
    if not unread:
        return ctx.envelope(data=data, outcome=Outcome.OK)
    # Never a clean list over a source nobody could read (METHOD's first pattern).
    cause = refuse(
        "status-owed-unreadable",
        f"what is owed could not be read for {', '.join(unread)}, so the list is not "
        f"whole and nothing it leaves out reads as nothing owed",
        steps=tuple(
            f"{entry['kind']}: {entry[status_owed.UNREADABLE]}"
            for entry in found if status_owed.is_unreadable(entry)
        ),
        origin=("status",),
        detail={"unreadable": unread},
    ).cause
    return output.build(
        verb=ctx.entry.name, run_id=ctx.run.run_id,
        schema=ctx.entry.output_schema or output.current_schema("diagnostic"),
        started=ctx.started, outcome=Outcome.FAILED, code=cause.code, data=data, cause=cause,
    )


__all__ = [
    "OLD_GATES_KEY", "PAIR_ACCOUNT_GATE", "PAIR_APPLY", "PAIR_REKORDBOX_GATE", "PAIR_VERB",
    "build_status", "status",
]
