"""``crate organize``: plan both areas, ask each its own question, then write (U112).

THE ORDER IS PLAN, ASK, WRITE, ``sync all``'s order: both areas are planned,
then the database area's gate is asked, then the account area's, and nothing
writes until both are answered. ONE EXPLICIT GATE PER AREA, bound to its
digest, so approving one and aborting the other writes only the approved one.
The database area is not asked when the backup acknowledgment is missing.

AN APPLIED STEP THAT FAILS DOES NOT STOP THE STEPS AFTER IT; the failure is
raised once every approved step has run, naming the steps that did write.

``--report`` asks and writes nothing and OPENS THE DATABASE ONCE (U267).
``--only KIND`` narrows both areas to the kinds it names (U137): an area with
none named is not planned, asked or written. THE MIRROR'S PLAN IS FROZEN ON
THE RUN THAT SHOWS ITS GATE (R-1031) and rebuilt from that record on the run
that answers. ``--rematch`` asks the provider again about every unmatched row.
``--folder NAME`` beside ``--only mirror`` alone narrows the mirror to the folders it
names (U1246, :mod:`cratekit.organize.mirror_scope`). A LIBRARY WRITTEN SINCE THE
PLAN BEGAN IS SAID, on the gate, by ``crate run show`` and on the answer's result,
and the answer still applies what its gate showed (R-2809).

A PLAN THAT UNFILES MORE THAN 50 TRACKS WAITS FOR A PERSON (U1242), at
``swipe.auto_apply_max_removals`` (U1235): a session's yes is not taken, neither
side is written, and the gate says the count first.

THE DATABASE AREA IS ALWAYS REHEARSED (U1194): its gate shows the rehearsal
rule's verdict, and once both gates are answered an approved plan with no equal
rehearsal is refused BEFORE EITHER AREA WRITES. ``--rehearse`` plans that area
alone and writes the plan on a copy (:mod:`cratekit.organize.rehearsed`).

``--if-writes`` ends a plan with nothing to write with no question, so a sync
pass leaves no empty gate waiting (U1159): with nothing refused, a run that
showed its gate and now plans nothing waits no more, its offer withdrawn; with
a step refused, as when the hour's line stops the mirror's read, nothing is
withdrawn, since what could not be read is not read as nothing to write. The
account gate names each mirrored folder's counts under ``mirror counts``.

Layer: modules. The builder's parameters are unannotated so this file does not
import the CLI registry (KTD23).
"""

from __future__ import annotations

import dataclasses
from typing import Any

from cratekit.cli.output import Envelope, approving_actor
from cratekit.core import provider_gate, rb_writer
from cratekit.core.cause import Cause, CratekitError, Outcome, Remediation, rebuilt, refuse
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.intake import rehearsal_scoped, rehearsal_verbs, rotate_cli
from cratekit.modules.outbound import mirror_edits
from cratekit.organize import (
    account,
    account_mirror,
    mirror_frozen,
    mirror_scope,
    rehearsed,
    rekordbox,
)
from cratekit.organize import mirror_edits as carry
from cratekit.organize.steps import (
    FAILED,
    FOLDERS_FACT,
    LISTED,
    Area,
    area_check,
    check,
    held_back,
    selection,
)

#: The two gates, one per area. Looked up on ``ctx.entry.gates`` by name.
REKORDBOX_GATE = "organize.rekordbox.approve"
ACCOUNT_GATE = "organize.account.apply"

#: Every step kind ``--only`` may name, each area's in its own order. ``yours``
#: is a kind of both areas, and names both.
KINDS = tuple(dict.fromkeys((*rekordbox.STEPS, *account.STEPS)))

#: A plan with nothing to write, ended with no question under ``--if-writes`` (U1159).
NOTHING_TO_WRITE = "organize-nothing-to-write"

#: The verb on the rehearsal rule, which its database area alone is held to (U1194).
VERB = rehearsed.VERB

#: The database area written on a copy and recorded.
REHEARSED = "organize-rehearsed"

#: The account gate's fact naming each mirrored folder's counts (U1159).
MIRROR_COUNTS_FACT = "mirror counts"

#: The account gate's fact naming the ceiling its continue needs (U1159), the
#: name the menu bar app reads to continue with ``--calls`` (``pair_screen.CALLS_FACT``).
CALLS_FACT = "calls to continue"

#: The database gate's first fact when a plan unfiles more tracks than may go with
#: nobody at the gate (U1242), named to sort before every other, since the app and an
#: envelope show a gate's facts by name; and the warning a session's dropped answer leaves.
UNFILED_FACT = "a person answers this"
OVER_LIMIT = "organize-over-removal-limit"

#: What each gate's go option is.
APPROVE = "approve"
APPLY = "apply"

_ORIGIN = ("organize", "cli")


def build(parser, entry) -> None:
    """Declare the verb. THERE IS NO ``--yes``: each area's gate is its only answer."""
    del entry
    shown = parser.add_mutually_exclusive_group()
    shown.add_argument(
        "--report", action="store_true", default=False,
        help="print both plans and write nothing; no question is asked",
    )
    shown.add_argument(
        "--rehearse", action="store_true", default=False,
        help=(
            "rehearse the rekordbox side instead of asking to apply it: write its plan, "
            "step by step, on a copy of the database and the library state in a scratch "
            "area of this run's own, check the copy, record the plan's digest and remove "
            "the area; the account is never written, no download is queued, no file is "
            "touched, and a step left unwritten for that is named. Give the same --only "
            "and --as-of as the run that applies"
        ),
    )
    parser.add_argument(
        "--only", dest="only", action="append",
        choices=KINDS,
        default=None, metavar="KIND",
        help=(
            "plan, ask and write only this kind of step; repeat it for more. An "
            "area with no step named is not asked. One of: " + ", ".join(KINDS)
        ),
    )
    parser.add_argument(
        "--folder", dest="folder", action="append", default=None, metavar="NAME",
        help=(
            "with --only mirror alone, mirror only this folder: a genre folder, Favorites, "
            "INBOX or WIP by its name; repeat it for more. The folders left out are not read "
            "on the account, written or recorded, and a track that moved to one stays where "
            "it is until that folder is mirrored too"
        ),
    )
    parser.add_argument(
        "--as-of", dest="as_of", default=None, metavar="DATE",
        help=(
            "the ISO date INBOX batches are aged against; today by default. Give "
            "the same date on the run that applies, or the plan is a different one"
        ),
    )
    parser.add_argument(
        "--rematch", action="store_true", default=False,
        help=(
            "ask the provider again about every row the account mirror remembers "
            "as unmatched, rather than only the rows that changed"
        ),
    )
    parser.add_argument(
        "--if-writes", dest="if_writes", action="store_true", default=False,
        help=(
            "end with no question when no area has anything to write, as a sync pass "
            "asks it; a run that showed its gate and now plans nothing waits no more"
        ),
    )
    parser.set_defaults(_handler=organize)


def _gate(entry, name: str):
    for spec in entry.gates:
        if spec.name == name:
            return spec
    raise CratekitError(
        Cause(
            reason="internal-error",
            message=f"{entry.name} declares no gate named {name!r}, so an area has no question",
            remediation=Remediation(remedy=Remedy.REPORT_DEFECT),
            origin=_ORIGIN, detail={"verb": entry.name, "gate": name},
        )
    )


def _followed() -> tuple[tuple, CratekitError | None]:
    """Every followed label, or none and the registry's refusal when it cannot be read.

    THE REFUSAL IS THE LABEL STEP'S AND THE FILING'S, not the verb's (U137),
    so an unreadable registry refuses only the steps that need it.
    """
    from cratekit.label import registry as labels

    try:
        held = labels.RegistryStore().load()
    except CratekitError as exc:
        return (), exc
    return tuple(sorted(held.labels.values(), key=lambda one: (one.name, one.label_id))), None


def _hold_over_limit(ctx, cfg, area: Area) -> list[dict[str, str]]:
    """Leave a plan that would unfile too many tracks at its gate for a person (U1242).

    Every track taken off a genre playlist loses its genre and energy, so more than
    ``swipe.auto_apply_max_removals`` (U1235) is a person's to approve: a yes a
    session recorded is dropped, unspent, and the gate asked again with the count
    first. A yes at a terminal or in the menu bar app is a person's and stands, and
    a no always does. NEITHER SIDE IS WRITTEN: this gate is asked before the other.
    """
    count = sum(
        step.counts.get(mirror_edits.UNFILE, 0) for step in area.steps
        if step.key == carry.KIND and step.writes
    )
    limit = cfg.swipe.auto_apply_max_removals
    if count <= limit:
        return []
    said = (
        f"this would unfile {count} track{'' if count == 1 else 's'}, each losing its genre and "
        f"energy, over the limit of {limit} with nobody at the gate"
    )
    area.facts = {UNFILED_FACT: said, **area.facts}
    decided = ctx.gate.state.decisions
    if not ctx.gate.answered_by_session(REKORDBOX_GATE) or decided[REKORDBOX_GATE].option != APPROVE:
        return []
    decided.pop(REKORDBOX_GATE)
    return [{
        "code": OVER_LIMIT,
        "message": f"{said}, so the session's answer was not taken and nothing was written; a "
        f"person approves it in the menu bar app or at a terminal",
    }]


def _ask(ctx, area: Area, name: str, held: list[dict[str, str]] | None = None) -> str | None:
    """The area's answer, or ``None`` for an area refused before it was planned.

    A STALE ANSWER SAYS WHAT MOVED (U222): an area that can say which of its
    steps moved since its gate showed them adds that to the gate's refusal.
    """
    if area.cause is not None:
        return None
    shown = area.shown()
    if UNFILED_FACT in shown:
        shown = {UNFILED_FACT: shown.pop(UNFILED_FACT), **shown}
    try:
        return ctx.gate.require(
            _gate(ctx.entry, name), plan=area.payload(), context=shown, waiting=held or ()
        )
    except CratekitError as exc:
        # BY ITS CODE, the gate's own ``DecisionStale``, so this file keeps off
        # the CLI's modules; a refusal of any other code leaves as raised.
        if exc.cause.code != ExitCode.DECISION_STALE or not area.stale:
            raise
        cause = exc.cause
        raise rebuilt(
            exc,
            dataclasses.replace(
                cause,
                message=f"{cause.message}; {area.name}: " + "; ".join(area.stale),
                detail={**dict(cause.detail or {}), "stale": list(area.stale)},
            ),
        ) from exc


def _apply(area: Area) -> None:
    for step in area.steps:
        if step.apply is None:
            continue
        try:
            # NEVER WITHOUT THE STEP IT WAITS ON (R-2917): a batch is not filed away
            # when the account's edits to it were not taken.
            if step.waits_on is not None and step.waits_on.applied is None:
                raise held_back(step)
            step.applied = step.apply()
        except CratekitError as exc:
            step.error = exc
        except Exception as exc:  # noqa: BLE001 - recorded, never swallowed
            # ANY OTHER FAILURE IS THIS BUILD'S OWN and the step's; the steps
            # after it still run, and it is raised once they have.
            step.error = refuse(
                "internal-error",
                f"{step.title} failed in a way this build does not expect "
                f"({type(exc).__name__}: {exc})",
                remedy=Remedy.REPORT_DEFECT, origin=_ORIGIN,
                detail={"step": step.key, "kind": type(exc).__name__},
            )


def _report(areas: list[Area], *, report: bool, answers: dict[str, str | None]) -> dict[str, Any]:
    return {
        "checks": [
            row for area in areas for row in (area_check(area), *(check(area, s) for s in area.steps))
        ],
        "summary": {
            "report": report, "answers": answers,
            "areas": {area.name: area.block() for area in areas},
        },
    }


def _warnings(areas: list[Area]) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    for area in areas:
        found.extend(area.warnings)
        if area.cause is not None:
            found.append(
                {"code": "organize-area-refused", "message": f"{area.name}: {area.cause.message}"}
            )
        for step in area.steps:
            found.extend(step.warnings)
            if step.cause is not None:
                said = f"{area.name}, {step.title}: {step.cause.message}"
                found.append({"code": "organize-step-refused", "message": said})
    return found


def _raise_failed(areas: list[Area], data: dict[str, Any]) -> None:
    failed = [(area, step) for area in areas for step in area.steps if step.failed is not None]
    if not failed:
        return
    wrote = [f"{a.name}, {s.title}" for a in areas for s in a.steps if s.applied is not None]
    area, step = failed[0]
    first = step.failed
    said = (
        f"{len(failed)} approved step(s) failed, the first {area.name}, {step.title}: "
        f"{first.message}. "
        + (
            "These were written and stay written: " + "; ".join(wrote)
            if wrote
            else "No other step was written"
        )
    )
    # THROUGH ``rebuilt``, so a parked adoption job's ``JobBlocked`` leaves as
    # the blocked refusal it is rather than as a plain failure.
    raise rebuilt(
        step.error,
        dataclasses.replace(
            first,
            message=said,
            origin=(*first.origin, *_ORIGIN),
            detail={**dict(first.detail or {}), "organize": data, "state": FAILED},
        ),
    )


def _mirror_counts(area: Area) -> list[str]:
    """Each mirrored folder with something to write or a row unmatched, its counts in words (U1159).

    A folder or playlist renamed in rekordbox is renamed on the account
    (U1160), except INBOX's batches, which tie by name, so a batch renamed
    there is one made and one removed.
    """
    lines: list[str] = []
    for step in area.steps:
        kind, _colon, folder = step.key.partition(":")
        if kind != account_mirror.MIRROR or not folder or step.cause is not None:
            continue
        counts = {key: value for key, value in step.counts.items() if isinstance(value, int)}
        if not step.writes and not counts.get("unmatched"):
            continue
        lines.append(
            f"{folder}: {counts.get('create playlist', 0)} playlist(s) made, "
            f"{counts.get('remove playlist', 0)} removed, {counts.get('rename', 0)} renamed, "
            f"{counts.get('add', 0)} track(s) added, "
            f"{counts.get('remove', 0)} taken off, {counts.get('unmatched', 0)} row(s) unmatched"
        )
    return lines


def _rehearse(ctx, cfg, area: Area) -> Envelope:
    """``--rehearse``: the database area's plan written on a copy and recorded (U1194)."""
    if area.cause is not None:
        # What the live run would be refused for, said as the refusal it is.
        raise CratekitError(area.cause)
    if not area.writes:
        said = {
            "code": NOTHING_TO_WRITE,
            "message": "the rekordbox side has nothing to write, so there is nothing to rehearse",
        }
        return ctx.envelope(
            data=_report([area], report=False, answers={}), outcome=Outcome.NO_OP,
            warnings=[*_warnings([area]), said],
        )
    kept = rehearsed.rehearse(area, cfg, ctx.run.run_id)
    left = kept[rehearsed.NOT_REHEARSED]
    said = (
        f"the rekordbox side was rehearsed on a copy of "
        f"{rehearsal_scoped.copied_sentence(kept['copied'])}: {len(kept['steps'])} step(s), "
        + (f"these not written there: {'; '.join(left)}; " if left else "each written, ")
        + f"the copy checked, and {rehearsal_scoped.removal_said(kept)}; nothing in the "
        f"library or on the account was written and nothing was queued, so run the same "
        f"organize without --rehearse to apply it"
    )
    data = _report([area], report=False, answers={})
    data["summary"]["rehearsal"] = kept
    return ctx.envelope(data=data, warnings=[*_warnings([area]), {"code": REHEARSED, "message": said}])


#: The step the mirror lists INBOX under when it cannot read INBOX's batches (U1159).
INBOX_UNREAD_STEP = f"{account_mirror.MIRROR}:inbox"


def _calls_to_continue(cfg, area: Area, spent_from: Any) -> dict[str, Any]:
    """The ``--calls`` and hour the run that applies this plan needs (U1159).

    A continue lists the account again as the plan did, then writes, so it
    needs about what the plan spent plus one call a write, with half again for
    a margin, in hundreds, never under the configured ceiling. Without it a
    continue from the app's Approve runs under the configured ceiling, which a
    whole mirror passes.
    """
    settings = provider_gate.GateSettings.from_config(cfg)
    planned = provider_gate.process_spend().since(spent_from).calls
    writes = sum(_write_calls(step.counts) for step in area.steps if step.writes)
    needed = max(settings.calls_per_command, -(-(planned + writes) * 3 // 200) * 100)
    return {"calls": needed, "calls_per_hour": provider_gate.hour_to_name(needed, settings)}


def _write_calls(counts: dict[str, Any]) -> int:
    """About the calls one mirror step's writes make: one a node made, removed or renamed, one a hundred tracks."""

    def count(key: str) -> int:
        value = counts.get(key)
        return value if isinstance(value, int) and value > 0 else 0

    made = count("create folder") + count("create playlist") + count("remove playlist") + count("rename")
    return made + -(-count("add") // 100) + -(-count("remove") // 100)


def _unread_steps(area: Area) -> list[Any]:
    """Every step refused, and INBOX listed as unread: what a plan could not read whole (U1159).

    The mirror LISTS INBOX, rather than refusing it, when the intake tree cannot
    be read, so a plan with INBOX unread is not one with nothing to write there.
    """
    return [
        step for step in area.steps
        if step.cause is not None or (step.key == INBOX_UNREAD_STEP and step.state == LISTED)
    ]


def _unasked(ctx, areas: list[Area], names: list[str]) -> Envelope:
    """No area has anything to write: no question is asked (U1159).

    A PASS ASKS NO EMPTY QUESTION. With nothing refused, a run that showed a
    gate and now plans nothing waits no more there, its offer withdrawn unless
    answered (R-2669). With anything refused, nothing is withdrawn: a plan that
    could not be read is not a plan with nothing to write.
    """
    refused = [area.name for area in areas if area.cause is not None or _unread_steps(area)]
    said = "no area has anything to write, so no question is asked"
    if refused:
        said += f"; {', '.join(refused)} could not be planned whole, its refusal said, so no offer is withdrawn"
    else:
        withdrawn = [name for name in names if ctx.gate.state.withdraw(name)]
        if withdrawn:
            said += (
                f"; run {ctx.gate.state.run_id} waits no more at {', '.join(withdrawn)}, "
                f"its offer withdrawn"
            )
    data = _report(areas, report=False, answers={})
    warnings = [*_warnings(areas), {"code": NOTHING_TO_WRITE, "message": said}]
    return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=warnings)


def _folders(ctx, only: frozenset[str] | None) -> tuple[str, ...]:
    """The folders ``--folder`` named (U1246), refused beside any step but the mirror."""
    folders = mirror_scope.names(getattr(ctx.args, "folder", None) or ())
    if folders and only != {account_mirror.MIRROR}:
        raise refuse(
            mirror_scope.USAGE_REASON,
            "--folder narrows the account mirror, so it is given with --only mirror and no other "
            "step, and nothing was planned",
            steps=("give --only mirror beside --folder, and run any other step on its own",),
            origin=_ORIGIN, detail={"folders": list(folders), "only": sorted(only or ())},
        )
    return folders


def _written_since(ctx, cfg, shared: account_mirror.Shared, run: account_mirror.Run, area: Area) -> None:
    """Say on the area that the library was written since its plan began (U1246)."""
    if not run.record or not area.wants(account_mirror.MIRROR):
        return
    argv = ctx.gate.state.argv or (VERB,)
    command = ("crate", *argv) if run.decided else ("crate", "--run", run.run_id, *argv)
    try:
        library = shared.reading().library
    except CratekitError:
        # Its step says why, and there is no plan to compare.
        return
    said = _library_said(cfg, library, command, answered=run.decided)
    if said:
        area.facts[mirror_scope.CHANGED_FACT] = said
        if run.decided:
            area.warnings.append({"code": mirror_scope.CHANGED, "message": f"{area.name}: {said}"})


def _library_said(cfg, library: Any, command: tuple[str, ...], *, answered: bool = False) -> str:
    try:
        moved = account_mirror.moved_since(cfg, library)
    except CratekitError as exc:
        return mirror_scope.unread(exc.cause)
    return mirror_scope.changed(moved, command, answered=answered)


def since_shown(run_id: str, command: tuple[str, ...]) -> tuple[str, str] | None:
    """The fact a waiting account gate gains when it is read again (U1246), or ``None``.

    ``command`` plans the run again in place. A run whose frozen plan cannot be read
    is planned again before anything of it applies, so there is nothing to compare. The
    words are ``""`` for a library that stands as planned, which drops the fact.
    """
    from cratekit.modules.outbound import shell

    try:
        cfg = shell.load_config("organize.cli")
    except CratekitError as exc:
        return mirror_scope.CHANGED_FACT, mirror_scope.unread(exc.cause)
    frozen, _why = mirror_frozen.load(cfg, run_id)
    return (mirror_scope.CHANGED_FACT, _library_said(cfg, frozen.library, command)) if frozen is not None else None


def _named(kinds: tuple[str, ...], only: frozenset[str] | None) -> bool:
    """Whether ``--only`` named any of these kinds, or named nothing at all."""
    return selection(kinds, only) != ()


def organize(ctx) -> Envelope:
    """Plan both areas, ask each its own question, then write what was approved."""
    from cratekit.modules.outbound import account as outbound_account
    from cratekit.modules.outbound import shell

    cfg = shell.load_config("organize.cli")
    # U1159. WHAT THIS PLAN SPENDS, this process's count, so a plan nested in a
    # sync pass is measured alone rather than as the pass's whole spend.
    spent_from = provider_gate.process_spend()
    report = bool(getattr(ctx.args, "report", False))
    rehearse = bool(getattr(ctx.args, "rehearse", False))
    chosen = getattr(ctx.args, "only", None)
    only = frozenset(chosen) if chosen else None
    folders = _folders(ctx, only)
    membership = cfg.membership()
    # THE REGISTRY IS READ ONLY FOR A STEP THAT USES IT: every account step
    # may, and on the database side only the author's own, for a home.
    followed, unfollowed = (
        _followed()
        if _named(account.STEPS, only) or _named((rekordbox.YOURS,), only)
        else ((), None)
    )
    today = rotate_cli.as_of(ctx)
    areas: list[Area] = []
    gates: list[tuple[Area, str, str]] = []
    database: Area | None = None
    judged = None
    state = ctx.gate.state
    run = account_mirror.Run(
        run_id=state.run_id, record=not (report or rehearse),
        decided=not (report or rehearse) and ACCOUNT_GATE in state.decisions,
        rematch=bool(getattr(ctx.args, "rematch", False)), folders=folders,
    )
    # ONE READ HANDLE FOR THE WHOLE REPORT (U267), and only for the report,
    # which writes nothing; closed in the ``finally`` on every way out.
    one_read = rb_writer.SharedRead(cfg) if report else None
    try:
        # ONE ACCOUNT AND ONE MIRROR READING FOR BOTH AREAS (U201), so the edit
        # the database area takes is the edit the account area's mirror holds.
        shared = account_mirror.Shared(cfg, lambda: outbound_account.resolve(cfg), run, one_read=one_read)
        # EACH AREA IS PLANNED ONLY WHEN ONE OF ITS KINDS IS NAMED (U137).
        if _named(rekordbox.STEPS, only):
            database = rekordbox.plan_area(
                cfg, ctx, gate=REKORDBOX_GATE, today=today,
                labels=tuple(entry.name for entry in followed), report=report, only=only,
                available=membership.available, shared=shared, one_read=one_read,
            )
            judged = rehearsed.judged(database, cfg)
            if judged is not None:
                database.facts.update(rehearsed.facts(database, judged))
            areas.append(database)
            gates.append((database, REKORDBOX_GATE, APPROVE))
        if rehearse:
            # THE ACCOUNT AREA IS NEVER PLANNED, so nothing is asked of it past the plan.
            return _rehearse(ctx, cfg, database or rekordbox.empty_area())
        if _named(account.STEPS, only):
            remote = account.plan_area(
                cfg, available=membership.available, followed=followed, unfollowed=unfollowed,
                only=only, run=run, shared=shared, one_read=one_read,
            )
            if remote.folders:
                remote.facts[FOLDERS_FACT] = ", ".join(remote.folders)
            _written_since(ctx, cfg, shared, run, remote)
            counted = _mirror_counts(remote)
            if counted:
                remote.facts[MIRROR_COUNTS_FACT] = counted
            if remote.writes and not report:
                remote.facts[CALLS_FACT] = _calls_to_continue(cfg, remote, spent_from)
            areas.append(remote)
            gates.append((remote, ACCOUNT_GATE, APPLY))
    finally:
        if one_read is not None:
            one_read.close()

    if report:
        data = _report(areas, report=True, answers={})
        return ctx.envelope(data=data, outcome=Outcome.NO_OP, warnings=_warnings(areas))

    if getattr(ctx.args, "if_writes", False) and not any(area.writes for area, _name, _go in gates):
        return _unasked(ctx, areas, [name for _area, name, _go in gates])

    held = _hold_over_limit(ctx, cfg, database) if database is not None else []
    answers = {area.name: _ask(ctx, area, name, held) for area, name, _go in gates}
    approved = [area for area, _name, go in gates if answers[area.name] == go and area.writes]
    ruled = judged if any(area is database for area in approved) else None
    if ruled is not None:
        # BOTH GATES ANSWERED AND NEITHER AREA WRITTEN (U1194), so a refusal
        # leaves the database and the account as they were.
        rehearsal_scoped.assert_may_apply(
            rehearsed.verb(ctx.args), REKORDBOX_GATE, ruled[1], ruled[0],
            actor=approving_actor(ctx, _gate(ctx.entry, REKORDBOX_GATE)),
        )
    for area in approved:
        _apply(area)
    if ruled is not None and all(step.failed is None for step in database.steps):
        rehearsal_verbs.prove(VERB, ctx.run.run_id, ruled[1], ruled[0])

    data = _report(areas, report=False, answers=answers)
    _raise_failed(areas, data)
    wrote = any(step.applied is not None for area in areas for step in area.steps)
    return ctx.envelope(
        data=data,
        outcome=Outcome.OK if wrote else Outcome.NO_OP,
        warnings=_warnings(areas),
    )


__all__ = [
    "ACCOUNT_GATE", "CALLS_FACT", "INBOX_UNREAD_STEP", "KINDS", "MIRROR_COUNTS_FACT",
    "NOTHING_TO_WRITE", "OVER_LIMIT", "REHEARSED", "REKORDBOX_GATE", "UNFILED_FACT", "VERB", "build",
    "organize", "since_shown",
]
