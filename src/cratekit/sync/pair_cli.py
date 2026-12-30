"""``crate sync pair``: keep the author's own account playlist and its rekordbox playlist one list.

U130. Each side is merged against the last sync (``sync/pair_merge.py``), so a
removal on either side lands on both, as an addition does, and a first sync,
having no base, adds only. A pair holds one of the author's own account
playlists and one plain rekordbox playlist, each named by its identifier, never
its name (R-906). Refused before any track is read: the hearts, a label's, a
set's or a mirrored playlist, the source system's debris and placeholders, a
rekordbox folder or smart playlist, and anything under Cratekit's own trees,
since those lists already have a writer. A pair is named with
``crate sync pair ACCOUNT_ID --rekordbox PLAYLIST_ID`` and recorded when its
first sync is approved (``modules/outbound/pairs.py``); with no argument every
marked pair syncs.

A sync of every pair also pairs each plain rekordbox playlist the author made
outside Cratekit's trees, Favorites and ``outbound.pair_skip_folders``, and not
one under WIP the account mirror already copies (U959), nor Sift's Liked and
Disliked, which are named and never written (U1132), with an
account playlist it makes (U198, ``sync/pair_discover.py``), and makes in
rekordbox each playlist made on the account in a synced folder (U202,
``sync/pair_reverse.py``). A playlist a folder already held when it was adopted,
and a downloaded copy of a paired one, are named and never made (U216). A made
pair that loses a side is unpaired and its survivor released, so it is never
made again.

A track is matched through a recorded link, else on its ISRC, the database's
and else its file's; an unmatched row is named and stays. An ISRC naming
several agreeing releases takes the hearted one, else the lowest numbered
(U208). An account track the library lacks is queued once through
``intake.playlist``, never written as a row without a file, and a track any
pair already queued awaits it (R-1385); a twin's missing tracks are held for the
author's choice until ``crate sync release`` (U221). Where one side added a
track and the other removed it, the later change wins (U202); the account keeps
no removal date, so its removal never beats an addition, and a moment unknown
keeps the track. A twin follows its account playlist's name, unless a person named it in
rekordbox (U1238, ``sync/pair_rename.py``).

Two gates, ``sync.pair.rekordbox`` and ``sync.pair.account``, each show the
whole plan and answer for their own side before anything is written; rekordbox
is written first, behind the backup acknowledgment. The snapshot moves only when
both sides were applied, every write landed and the account listed the whole
playlist, so anything less merges again against the same base and the next sync
finishes it. A short account listing removes and reorders nothing, since a
withheld track would read as removed. A track listed with no title or artist is
unread, kept by its id in its place, and the pair still syncs whole, since the
provider may list it so for good (R-1264, R-1446); a row with no provider id
leaves its pair out.

One plan per run (U209), held by the command that plans (``sync/held_plan.py``)
and read back by digest in its later commands, and :func:`check` refuses
``decision-stale`` before the first write when a list it read has moved,
naming the calls the command spent and letting go of the held read of each
account playlist it proved moved, so the next plan reads it afresh (U1144). The
write records each step as it lands (U210), so a continue starts each pair at
its first unfinished step and never makes a side twice. A fresh plan reads
every run's kept steps (U225, ``sync/pair_stopped.py``), so a write stopped part
way through its account order is finished rather than its moves read as the
person's reorder, an account off those moves' path leading only once settled
readings show it moved (U234), and a first sync reads such a stop too (R-1376).

Both gates and the closing message count the tracks that change place on each
side, and the order each side had is kept 30 days, before the first write
(U1224, ``sync/pair_orders.py``).

ON THE REHEARSAL RULE (U1095): the rekordbox half's plan is classified into
adds and changes (:func:`classify`), a membership added and a playlist a
reverse pair makes adds, a removal and each held membership the write moves
changes; the account half is no database write and stays outside the rule.
The rekordbox gate shows ``plan writes``, ``rehearsal requirement`` and
``rehearsal_verdict``, and an apply of it the rule requires a rehearsal for
is refused ``rehearsal-required`` for every actor before the account gate is
asked. ``--rehearse`` writes the rekordbox half alone on a copy, reading the
run's held plan under ``--run``; a plan that only adds, of a verb proven,
goes straight to its gate, read ``skipped``, its handles marked adds only.

Layer: modules.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import shlex
from collections.abc import Sequence
from typing import Any

from cratekit.cli.output import Envelope, approving_actor
from cratekit.core import config, jobs, session
from cratekit.core.cause import CratekitError, Outcome
from cratekit.intake import rehearsal_rule, rehearsal_verbs
from cratekit.sync import cli as sync_cli
from cratekit.sync import pair_calls, pair_orders, pair_rename, pair_screen
from cratekit.sync.pair_check import (
    GATES,
    HELD_KIND,
    REPLANNED,
    Moved,
    _asked,
    _calls_said,
    _held_plan,
    _hold,
    _release,
    _spent,
    _steps_of,
    _with_calls,
    check,
    refused_stale,
)
from cratekit.sync.pair_model import (
    _ORIGIN,
    ACCOUNT_GATE,
    AMBIGUOUS,
    APPLY,
    AWAITING,
    BROUGHT_REASONS,
    FINISHING,
    FOLDER_ADOPT,
    FOLDER_CREATE,
    INTAKE_HANDLER,
    LANDING_UNREAD,
    LANDING_UNREAD_ACTION,
    LATER_CHANGE,
    LEFT_OUT,
    MADE_AGAIN,
    NEW,
    NO_ISRC,
    NOT_BROUGHT,
    NOT_DISCOVERED,
    NOTHING,
    ON_HOLD,
    ON_HOLD_ACTION,
    ORDER_FOLDER,
    ORDER_REFUSALS,
    OWNED_STATE,
    PAIR_SOURCE,
    PENDING,
    QUEUED_HERE,
    REKORDBOX_GATE,
    RELEASED,
    SETTLING,
    SKIPPED,
    STEP_ACCOUNT,
    STEP_DONE,
    STEP_MADE,
    STEP_MAKING,
    STEP_MOVED,
    STEP_MOVING,
    STEP_ORDER_REFUSED,
    STEP_ORDERING,
    STEP_QUEUED,
    STEP_REKORDBOX,
    STEPS_UNWRITTEN,
    STOPPED_UNREAD,
    TIME_UNKNOWN,
    UNCONFIRMED,
    UNMATCHED,
    UNPAIRED,
    UNREAD,
    UNWRITTEN,
    WITHHELD,
    WRITTEN,
    Named,
    PairPlan,
    Place,
    Target,
    generated_tops,
    targets,
)
from cratekit.sync.pair_model import _scope_account as _scope_account  # noqa: PLC0414
from cratekit.sync.pair_plan import (
    AGREE_AFTER,
    held_for_choice,
    plan_pair,
)
from cratekit.sync.pair_read import (
    file_identity,
    landed_inbox_playlists,
    landed_isrcs,
    pair_jobs,
)
from cratekit.sync.pair_screen import (
    CALLS_FACT,
    Plan,
    Unpaired,
    _warnings,
    facts,
    payload,
    plan,
)
from cratekit.sync.pair_write import (
    SETTLE_SECONDS,
    Done,
    PairSteps,
    _settle,
    apply_pair,
    keep_rows_read,
    rekordbox_half,
    steps_unwritten,
)


def build(parser, entry) -> None:
    """Declare the surface. ``entry`` is untyped so this layer does not name it."""
    del entry
    parser.add_argument(
        "account",
        nargs="?",
        default=None,
        metavar="ACCOUNT_PLAYLIST",
        help=(
            "the account playlist's identifier; with no argument every marked "
            "pair is synced"
        ),
    )
    parser.add_argument(
        "--rekordbox",
        default=None,
        metavar="PLAYLIST_ID",
        help=(
            "the rekordbox playlist's identifier, to mark a new pair; a marked "
            "pair needs none"
        ),
    )
    parser.add_argument(
        "--rehearse", action="store_true",
        help=(
            "rehearse the rekordbox half instead of asking to apply it: write it on a "
            "copy of the database in a scratch area of this run's own, check the copy, "
            "record the plan's digest and remove the area; under --run it reads the "
            "plan the run's gate showed; nothing in the library or on the account is "
            "written, no pair is recorded and nothing is queued"
        ),
    )
    parser.add_argument(
        "--if-required", action="store_true",
        help=(
            "rehearse only when the rehearsal rule requires it: the rekordbox half "
            "removes or moves a track a playlist held or renames a twin, holds more items than "
            "gates.rehearsal_threshold, or its write is unproven or changed since its "
            "last equal rehearsal; otherwise nothing is copied and the answer says "
            "skipped, adds only, and why; implies --rehearse"
        ),
    )
    parser.set_defaults(_handler=sync_pair)



#: U210. Warnings for pairs an earlier command of the run finished, and for
#: steps that could not be read.
RESUMED = "sync-pair-resumed"

STEPS_UNREAD = "sync-pair-steps-unread"


#: The verb's own words, for a command line named when the run kept none.
VERB_PATH = ("sync", "pair")

#: U1095. The verb on the rehearsal rule, as its records and refusals name it;
#: a refusal names the command that rehearses its own run (:func:`_verb`).
VERB = rehearsal_verbs.Verb(name="sync pair", rehearse="crate sync pair --rehearse")
REHEARSED = "sync-pair-rehearsed"


def classify(planned: Plan) -> rehearsal_rule.Classified:
    """The rekordbox half of ``planned`` split into adds and changes (U1095).

    An add: each membership a pair's change adds, and a playlist a reverse
    pair makes with each of its rows (appended to its folder, renumbering no
    sibling). A change: each membership a change removes, and each held
    membership the write moves, by the merged order or a closing up
    (:attr:`PairPlan.held_moves`, read with the plan), and a twin renamed (U1238). The account half is no
    database write and is not counted.
    """
    adds = 0
    changed: list[str] = []
    for one in planned.pairs:
        named = one.rekordbox_name or one.name or one.target.key
        if one.target.rekordbox_new:
            if one.home is not None:
                adds += 1 + len(dict.fromkeys(one.change.order))
            continue
        if not one.rekordbox_writes:
            continue
        adds += len(one.change.adds)
        if one.change.rename:
            changed.append(f"{named}: renamed to {one.change.rename}")
        changed.extend(f"{named}: takes the track {track} off" for track in one.change.removes)
        changed.extend(
            f"{named}: moves the membership {row} from place {before} to {after}"
            for row, before, after in one.held_moves
        )
    return rehearsal_rule.Classified(adds=adds, changes=len(changed), changed=tuple(changed))


def requirement(planned: Plan, cfg: config.Config) -> rehearsal_rule.Requirement:
    """Whether ``planned``'s rekordbox half must be rehearsed; never when it writes nothing there."""
    classified = classify(planned)
    if not classified.items:
        return rehearsal_rule.Requirement(
            verb=VERB.name, classified=classified,
            fingerprint=rehearsal_rule.fingerprint(VERB.sources), reasons=(),
        )
    return rehearsal_verbs.requirement(VERB, classified, cfg)


def _rekordbox_left(planned: Plan, steps: Any) -> tuple[PairPlan, ...]:
    """The pairs whose rekordbox half the plan writes and no command of the run has landed (U1095).

    A continued run (U210) whose rekordbox half landed asks no rehearsal of
    it again, and a rehearsal under such a run writes only what is left, so
    the copy, which holds what landed, is never written twice.
    """
    return tuple(
        one
        for one in planned.pairs
        if (one.home is not None if one.target.rekordbox_new else one.rekordbox_writes)
        and not _steps_of(steps, one).has(STEP_REKORDBOX)
    )


def _rehearsal_key(planned: Plan, left: Sequence[PairPlan]) -> str:
    """The digest a rehearsal of ``left`` is kept and read under (U1095).

    The plan's own digest when every rekordbox write of it is left, as at a
    first command. With fewer, that digest and the pairs left, so a rehearsal
    of part of a plan is never read as one of the whole by another run.
    """
    whole = {one.target.key for one in _rekordbox_left(planned, None)}
    named = sorted(one.target.key for one in left)
    if set(named) == whole:
        return planned.digest
    part = hashlib.sha256(json.dumps(named).encode()).hexdigest()[:16]
    return f"{planned.digest}+{part}"


def _writing(argv: Sequence[str] | None) -> tuple[str, ...]:
    """The run's own words without its rehearsal's, for a command named to finish the write (R-2926).

    A run begun with ``--rehearse`` keeps the flag in its words, and continued
    with it rehearses again and writes nothing.
    """
    words = tuple(word for word in argv or () if word not in ("--rehearse", "--if-required"))
    return words or VERB_PATH


def _verb(ctx) -> rehearsal_verbs.Verb:
    """The verb as this run's refusal names it: the command that rehearses this run's plan."""
    words = ["crate", "--run", ctx.run.run_id, *(ctx.run.argv or VERB_PATH), "--rehearse"]
    return dataclasses.replace(VERB, rehearse=shlex.join(words))


def _rehearse(
    ctx, cfg: config.Config, planned: Plan, data, warnings, needed, steps: Any = None
) -> Envelope:
    """``--rehearse``: the rekordbox half written on a copy and recorded, or skipped when not required.

    ``steps`` are the run's own (U210): a pair whose rekordbox half an earlier
    command landed is not written again, and with none left nothing is copied.
    """
    left = _rekordbox_left(planned, steps)
    if (getattr(ctx.args, "if_required", False) and not needed.required) or not left:
        said = rehearsal_verbs.skipped(planned.digest, needed)
        if not left and planned.pairs:
            said["reason"] = (
                f"no rekordbox write of run {ctx.run.run_id} is left to make, so nothing "
                f"was rehearsed"
            )
        return ctx.envelope(
            data={**data, "totals": {**data["totals"], "rehearsal": said}}, warnings=warnings
        )

    def write(area_cfg: config.Config, db: Any) -> dict[str, Any]:
        return rekordbox_half(area_cfg, db, left)

    facts = rehearsal_verbs.rehearse(
        cfg, ctx.run.run_id, _verb(ctx), digest=_rehearsal_key(planned, left),
        plan=[str(item) for item in data["items"]], needed=needed, write=write,
    )
    return ctx.envelope(
        data={**data, "totals": {**data["totals"], "rehearsal": facts}},
        warnings=[
            *warnings,
            {
                "code": REHEARSED,
                "message": (
                    f"the rekordbox half was rehearsed on a copy: {facts['pairs_written']} "
                    f"pair(s) written and {facts['made_in_rekordbox']} playlist(s) made, "
                    f"{facts['added']} added, {facts['removed']} taken off and "
                    f"{facts['renumbered']} moved"
                    + (f", {facts['renamed']} renamed" if facts["renamed"] else "")
                    + f", read back and checked; nothing in the "
                    f"library or on the account was written, so answer the gates of run "
                    f"{ctx.run.run_id} to write it"
                ),
            },
        ],
    )



def _expected(planned: Plan, steps: Any) -> tuple[int, int]:
    """The calls the writing command is expected to make, the check's and the write's (U210).

    Counted from what is LEFT, so at a continue a finished pair costs nothing
    and a made playlist only its filling; a rekordbox write makes no call.
    """
    left = [one for one in planned.pairs if not _steps_of(steps, one).has(STEP_DONE)]
    check_calls = pair_calls.check(left, create=FOLDER_CREATE)
    # A FOLDER THIS RUN BEGAN A MADE PAIR IN EXISTS ALREADY, so the rest make none.
    begun_in = {
        one.place.folder
        for one in planned.pairs
        if one.place is not None and _steps_of(steps, one).has(STEP_MAKING)
    }
    write_calls = pair_calls.folders_made(
        [one for one in left if one.place is None or one.place.folder not in begun_in],
        FOLDER_CREATE,
    )
    for one in left:
        made = one.target.new and bool(_steps_of(steps, one).get(STEP_MADE))
        if made:
            # The check reads its listing like any paired playlist's, with the
            # unpaged read beside it (U226).
            check_calls += pair_calls.judged_calls(0)
        write_calls += pair_calls.pair_write(
            one, made_before=made, sent=_steps_of(steps, one).has(STEP_MOVING)
        )
    return check_calls, write_calls



def _ceiling(cfg: config.Config) -> int:
    """The call ceiling this command runs under: ``--calls`` when given, else the configured."""
    from cratekit.core import provider_gate

    return provider_gate.ceiling(provider_gate.GateSettings.from_config(cfg))



def _stopped(
    cause: Any,
    planned: Plan,
    steps: Any,
    *,
    run_id: str,
    argv: Sequence[str] | None,
    cfg: config.Config,
) -> Any:
    """A park raised in the check or the write, said with how far the run got (U210).

    A stop on the call ceiling names the run and a ``--calls`` sized from what
    is left, never below the ceiling it stopped at.
    """
    import dataclasses

    from cratekit.core import provider_gate

    if steps is None:
        # NOTHING WAS RECORDED, so a continue would refuse stale on the lists
        # this write moved; no run is named.
        return dataclasses.replace(
            cause,
            message=(
                f"{cause.message}; this run's plan could not be held, so the steps it "
                f"wrote were not recorded and it cannot be continued: run crate sync "
                f"pair again and answer both gates over the plan it shows"
            ),
            detail={**dict(cause.detail or {}), "fresh": True},
        )
    finished = sum(1 for one in planned.pairs if _steps_of(steps, one).has(STEP_DONE))
    said = (
        f"; run {run_id} finished {finished} of {len(planned.pairs)} pair(s) before it "
        f"stopped and recorded each step it took, so continuing the run writes only what "
        f"is left, with no new plan and no new answer"
    )
    detail = {**dict(cause.detail or {}), "run_id": run_id, "finished": finished}
    if cause.reason != provider_gate.CEILING:
        # ANY OTHER PARK names the same command too, to give once it has passed.
        said += ", once that has passed: " + shlex.join(
            ["crate", "--run", run_id, *_writing(argv)]
        )
    if cause.reason == provider_gate.CEILING:
        check_calls, write_calls = _expected(planned, steps)
        line = int(detail.get("ceiling") or _ceiling(cfg))
        higher = pair_calls.named(check_calls + write_calls, line)
        # THE HOUR TOO (U278), when the ceiling named is above it, or the
        # continue printed here is refused as printed.
        hour = provider_gate.hour_to_name(higher, provider_gate.GateSettings.from_config(cfg))
        detail.update(
            {"higher": higher, "expected": check_calls + write_calls, "calls_per_hour": hour}
        )
        said += (
            f"; what is left is expected to take about {check_calls + write_calls} calls, "
            f"so continue it with --calls {higher}: "
            + shlex.join(
                [
                    "crate",
                    "--calls",
                    str(higher),
                    *(["--calls-per-hour", str(hour)] if hour is not None else []),
                    "--run",
                    run_id,
                    *_writing(argv),
                ]
            )
        )
    return dataclasses.replace(cause, message=f"{cause.message}{said}", detail=detail)



def _awaited(waiting: Sequence[tuple[str, int]]) -> dict[str, str]:
    """The warning naming each pair left pending for its own add to show, by its tracks (R-3035)."""
    return {
        "code": UNCONFIRMED,
        "message": (
            f"whether {sum(count for _name, count in waiting)} track(s) taken off in rekordbox are still on "
            f"the account is not known for {len(waiting)} pair(s): this pair's own add asked "
            f"for each under six hours ago and may have landed, and the playlist the provider "
            f"served lists none of them and may be from before that add, so each pair is "
            f"pending and nothing is recorded as synced for it; wait a few minutes, then run "
            f"crate sync pair again, which takes off one that landed once it is listed, and "
            f"records the pair as synced without it once those six hours have passed: "
            + "; ".join(name for name, _count in waiting)
        ),
    }


def _nothing_to_write(planned: Plan) -> str:
    """Why a plan of every pair asked no gate, never calling one that waits the same list (R-3035)."""
    waiting = [one.name or one.target.account_id for one in planned.pairs if one.own_adds_awaited]
    same = len(planned.pairs) - len(waiting)
    said = (
        f"every {'other ' if planned.left_out or waiting else ''}pair is already the same "
        f"list on both sides ({same} pair(s) read)"
        if same
        else ""
    )
    if waiting:
        said += (
            f"{' and ' if said else ''}{len(waiting)} pair(s) are pending, whether a track "
            f"taken off in rekordbox is still on the account not being known: "
            + "; ".join(waiting)
        )
    return f"{said}, so no gate was asked and nothing was written"


def _unordered(
    unordered: Sequence[Done],
    planned: Plan,
    steps: Any,
    *,
    run_id: str,
    argv: Sequence[str] | None,
    unconfirmed: Sequence[Done] = (),
) -> Any:
    """The stop a write ends in when a pair's account order did not finish (U220).

    Built on the first refusal's own cause, so its reason and remedy stand.
    ``unconfirmed`` (R-2941) are the pairs left pending beside them, named here
    since a stop carries no warning.
    """
    import dataclasses

    first = unordered[0].order_refused
    command = ""
    named = "; ".join(
        f"{one.name or one.account_id} ({one.order_refused.message})" for one in unordered
    )
    said = (
        f"the account order of {len(unordered)} pair(s) did not finish, so their "
        f"tracks are all on the account and not yet in rekordbox's order: {named}"
    )
    if unconfirmed:
        said += (
            f"; and whether an added track landed is not known for {len(unconfirmed)} "
            f"more pair(s), left pending until the provider serves the playlist as it "
            f"stands: " + "; ".join(one.name or one.account_id for one in unconfirmed)
        )
    detail: dict[str, Any] = {
        **dict(first.detail or {}),
        "unordered": [
            {"account_id": one.account_id, "name": one.name, "why": one.order_refused.message}
            for one in unordered
        ],
    }
    if steps is None:
        said += (
            "; every other pair was written, and this run's plan could not be held, "
            "so it cannot be continued: run crate sync pair again and answer both "
            "gates over the plan it shows"
        )
        detail["fresh"] = True
    else:
        finished = sum(1 for one in planned.pairs if _steps_of(steps, one).has(STEP_DONE))
        said += (
            f"; run {run_id} finished {finished} of {len(planned.pairs)} pair(s), wrote "
            f"every other write of these, and recorded each step it took, so "
            f"continuing the run tries their order again with no new plan and no "
            f"new answer, and moves nothing until its reading agrees with the "
            f"check's, while an order whose moves had begun is only read, never "
            f"moved again; first do what each refusal above asks, then: "
            + (command := shlex.join(["crate", "--run", run_id, *_writing(argv)]))
        )
        detail.update({"run_id": run_id, "finished": finished})
    # EVERY REFUSAL'S STEPS, once each, since the message asks for each.
    steps_said = tuple(
        dict.fromkeys(
            step for one in unordered for step in one.order_refused.remediation.steps
        )
    )
    if command and any(
        (one.order_refused.detail or {}).get("problem") in ("count-stale", "read-stale")
        for one in unordered
    ):
        # U1201, R-2926. Only the provider is waited on, so the retry is a step.
        steps_said = (*steps_said, f"continue the run: {command}")
    return dataclasses.replace(
        first,
        message=said,
        detail=detail,
        remediation=dataclasses.replace(first.remediation, steps=steps_said),
    )



def _unread_stop(planned: Plan) -> Any:
    """The park a plan stopped part way ends in when the pairs it read have nothing to write (U1115)."""
    import dataclasses

    cause = planned.stop.cause
    return dataclasses.replace(
        cause,
        message=(
            f"{cause.message}; {planned.stopped}, and none of the "
            f"{len(planned.pairs)} pair(s) planned has anything to write"
            + (
                f", so {len(planned.not_read)} marked pair(s) were left out unread, "
                f"expected to take about {planned.not_read_calls} calls to read"
                if planned.not_read
                else ""
            )
        ),
        detail={
            **dict(cause.detail or {}),
            "left_out": list(planned.not_read),
            "left_out_calls": planned.not_read_calls,
            "planned": len(planned.pairs),
        },
    )



def _with_spent(exc: CratekitError, calls: dict[str, int]) -> CratekitError:
    """A stale refusal with the provider calls its command spent, in its message and detail (U1144)."""
    cause = exc.cause
    return type(exc)(
        dataclasses.replace(
            cause,
            message=f"{cause.message}; {_calls_said(calls, held=True)}",
            detail={**cause.detail, "calls": dict(calls)},
        )
    )


#: U1145. The account gate's fact when the rekordbox half is approved, and its words.
UNWRITTEN_FACT = "rekordbox half"
UNWRITTEN_LINE = (
    "approved and not written yet: sync pair writes neither side until this gate is "
    "answered; skip writes the rekordbox half alone and leaves the account as it is, "
    "and apply writes both, either refused with nothing written if a list moved since "
    "the plan or the rehearsal rule now asks for a rehearsal"
)


def _unwritten(run_id: str) -> dict[str, str]:
    """The warning a stop at the account gate carries with the rekordbox half approved (U1145)."""
    return {
        "code": UNWRITTEN,
        "message": (
            f"nothing has been written: run {run_id} has its rekordbox half approved and "
            f"waits at {ACCOUNT_GATE}, and sync pair writes neither side until that gate "
            f"is answered; answer it skip to write the rekordbox half alone and leave the "
            f"account as it is, or apply to write both, either refused with nothing "
            f"written if a list moved since the plan or the rehearsal rule now asks for "
            f"a rehearsal"
        ),
    }


def sync_pair(ctx) -> Envelope:
    """Plan every asked pair once, ask both gates, check the lists, then write each side approved.

    U209. A later command of the run reads the held plan back rather than
    planning again; a plan made in this same command needs no check.
    """
    from cratekit.modules.outbound import pairs
    from cratekit.modules.outbound.pairs import ACCOUNT_SIDE, REKORDBOX_SIDE
    from cratekit.sync import held_plan

    cfg = sync_cli._load()
    # --if-required ALONE IS A REHEARSAL ONLY WHEN THE RULE REQUIRES ONE (U1095).
    rehearse = bool(getattr(ctx.args, "rehearse", False) or getattr(ctx.args, "if_required", False))
    # BEFORE THE PLAN AND THE GATE (R-733), as every verb writing the database.
    session.assert_backup_acknowledged(cfg)
    store_of_pairs = pairs.PairStore(cfg)
    wanted = targets(
        store_of_pairs, getattr(ctx.args, "account", None), getattr(ctx.args, "rekordbox", None)
    )
    run_id = ctx.run.run_id
    offered = {gate: ctx.run.offers[gate] for gate in GATES if gate in ctx.run.offers}
    notes: list[dict[str, str]] = []
    with jobs.open_store() as store:
        every = not getattr(ctx.args, "account", None)
        asked = _asked(wanted, every)
        planned: Plan | None = None
        plan_calls = 0
        if offered:
            # A LATER COMMAND OF A RUN THAT SHOWED A GATE reads its plan back.
            planned, plan_calls, why = _held_plan(run_id, offered, asked)
            if planned is None:
                notes.append(
                    {
                        "code": REPLANNED,
                        "message": (
                            f"{why}, so the pairs were planned again; the gates compare "
                            f"this plan with the one they showed"
                        ),
                    }
                )
        held = planned is not None
        not_held = ""
        if planned is None:
            before = _spent()
            planned = plan(cfg, wanted, store=store, every=every)
            plan_calls = _spent() - before
            if rehearse:
                # A REHEARSAL RECORDS NO PAIR AND HOLDS NO PLAN (U1095).
                return _rehearse(
                    ctx, cfg, planned, payload(planned), [*notes, *_warnings(planned)],
                    requirement(planned, cfg),
                )
            # R-988. WHAT THE ACCOUNT SAID OF A ROW is recorded before the gate,
            # so a plan made again asks it nothing.
            store_of_pairs.remember(planned.misses, forget=planned.matched)
            pair_rename.remember(store_of_pairs, planned.pairs)
            not_held = _hold(run_id, planned, plan_calls, asked)
        elif rehearse:
            # THE PLAN THIS RUN'S GATE SHOWED, rehearsed as it was held (U1095),
            # less what an earlier command of the run landed.
            landed, why = held_plan.load_steps(run_id, planned.digest)
            unread = [
                {
                    "code": STEPS_UNREAD,
                    "message": f"{why}, so every rekordbox write of the plan is rehearsed",
                }
            ] if why else []
            return _rehearse(
                ctx, cfg, planned, payload(planned), [*notes, *unread, *_warnings(planned)],
                requirement(planned, cfg), landed,
            )
        # U1224. AN EARLIER ORDER IS KEPT ITS DAYS AND NO LONGER.
        pair_orders.prune()
        # U210. THE WRITE'S STEPS, read back when an earlier command held this
        # plan, begun fresh when this command planned it, none when not held.
        steps: held_plan.Steps | None = None
        steps_notes: list[dict[str, str]] = []
        steps_unread = ""
        if held:
            steps, steps_why = held_plan.load_steps(run_id, planned.digest)
            steps_unread = steps_why
            if steps_why:
                steps_notes.append(
                    {
                        "code": STEPS_UNREAD,
                        "message": (
                            f"{steps_why}, so every list is read as the plan read it and "
                            f"anything an earlier command of run {run_id} wrote refuses "
                            f"stale rather than being written twice"
                        ),
                    }
                )
        elif not not_held:
            steps = held_plan.Steps(run_id, planned.digest)
        data = payload(planned)
        # U1089. The pairs whose record an applied sync would move, which
        # makes them write even with no track to change.
        moving = pair_screen.unsettled(planned, store_of_pairs)
        shown = facts(planned, moving)
        expected_check, expected_write = _expected(planned, steps)
        line = _ceiling(cfg)
        writing = (expected_check if not not_held else plan_calls) + expected_write
        shown["provider calls"] = (
            f"the plan took {plan_calls}; the command that writes is expected to make "
            f"about {writing}, "
            + (
                f"{expected_check} to check the lists"
                if not not_held
                else f"{plan_calls} to plan the pairs again"
            )
            + f" and {expected_write} to write; one command may make {line}"
        )
        # U1089. THE CEILING A CONTINUE NEEDS, named against the configured
        # one, since a run continued by run decide keeps no root option and
        # runs outside any raised or night scope this command planned in.
        from cratekit.core import provider_gate as _gate  # noqa: PLC0415 - as _ceiling does

        settings = _gate.GateSettings.from_config(cfg)
        needed = pair_calls.named(writing, settings.calls_per_command)
        shown[CALLS_FACT] = {
            "calls": needed,
            "calls_per_hour": _gate.hour_to_name(needed, settings),
        }
        if planned.not_read:
            # U1115. WHAT THE PAIRS LEFT UNREAD ARE EXPECTED TO COST the next run.
            shown[CALLS_FACT].update(
                {"left_out": len(planned.not_read), "left_out_calls": planned.not_read_calls}
            )
            shown["provider calls"] += (
                f"; the {len(planned.not_read)} pair(s) left out unread are expected to "
                f"take about {planned.not_read_calls} calls to read in the next crate "
                f"sync pair, and a lookup for each rekordbox track of theirs not yet linked"
            )
        if writing > line:
            higher = pair_calls.named(writing, line)
            # THE HOUR TOO (U278), when the ceiling named is above it.
            from cratekit.core import provider_gate  # noqa: PLC0415 - as _ceiling does

            hour_words = provider_gate.hour_args(
                higher, provider_gate.GateSettings.from_config(cfg)
            )
            shown["call ceiling"] = (
                f"too low for this write: about {writing} calls are expected and one "
                f"command may make {line}, so the write would stop part way; give the "
                f"command that writes --calls {higher}"
                + (f" and {' '.join(hour_words)}" if hour_words else "")
                + ", for example "
                + shlex.join(
                    ["crate", "--calls", str(higher), *hour_words, "--run", run_id,
                     *_writing(ctx.run.argv)]
                )
                + " once both gates are answered"
            )
        if not_held:
            shown["plan held"] = (
                f"no, {not_held}; an answer given in a later command plans the pairs again"
            )
        for note in notes:
            # SAID ON THE SCREEN AS WELL, since a gate's refusal carries no warning.
            shown["planned again"] = note["message"]
        warnings = [*notes, *steps_notes, *_warnings(planned)]
        calls = {"plan": plan_calls, "check": 0, "write": 0}
        # U1089. NOTHING TO WRITE ASKS NO GATE: no pair, or every pair already
        # the same list. Only a plan this command made, so a continue reads
        # the answers already given as before.
        if not held and not pair_screen.waiting(planned, moving):
            _release(run_id)
            # A RUN THAT SHOWED THE GATES, planned again with nothing to write,
            # waits no more: what it offered is withdrawn, so no window or
            # glance shows a plan that no longer stands.
            for gate in GATES:
                ctx.run.offers.pop(gate, None)
                ctx.run.screens.pop(gate, None)
            if ctx.run.open_gate in GATES:
                ctx.run.open_gate = None
            if planned.stop is not None:
                # U1115. NOTHING TO WRITE AMONG THE PAIRS READ SAYS NOTHING OF
                # THE REST, so the run stops on its park, never a clean no_op.
                raise jobs.Parked(_unread_stop(planned))
            keep_rows_read(cfg, planned.pairs)
            if not planned.pairs and not planned.unpaired and not (
                planned.listed or planned.listed_back or planned.left_out
            ):
                warnings.append(
                    {
                        "code": NOTHING,
                        "message": (
                            "no playlist is paired yet and none of your own was found "
                            "in rekordbox to pair; pair one with crate sync pair "
                            "ACCOUNT_PLAYLIST --rekordbox PLAYLIST_ID"
                        ),
                    }
                )
            elif planned.pairs:
                warnings.append(
                    {
                        "code": NOTHING,
                        "message": _nothing_to_write(planned),
                    }
                )
            waits = [one for one in planned.pairs if one.own_adds_awaited]
            if waits:
                warnings.append(
                    _awaited([(one.name or one.target.account_id, len(one.own_adds_awaited)) for one in waits])
                )
            # The write's totals, each nothing, so a reader finds them as after a write.
            nothing = {
                "rekordbox_added": 0, "rekordbox_removed": 0, "rekordbox_renamed": 0, "account_added": 0,
                "account_removed": 0, "queued_jobs": [], "marked": 0, "unpaired": 0,
                "created_playlists": [], "created_in_rekordbox": [], "finished_before": 0,
                "read_backs": [], "pending": [one.target.account_id for one in waits],
                "rekordbox_moved": 0, "account_moved": 0, "orders_kept": 0,
            }
            return ctx.envelope(
                data=_with_calls({**data, "totals": {**data["totals"], **nothing}}, calls),
                outcome=Outcome.NO_OP,
                warnings=warnings,
            )
        gates = {spec.name: spec for spec in ctx.entry.gates}
        # U1095. THE REKORDBOX HALF ON THE REHEARSAL RULE, read off the plan held.
        verb = _verb(ctx)
        needed = requirement(planned, cfg)
        left = _rekordbox_left(planned, steps)
        found = rehearsal_verbs.verdict(verb, _rehearsal_key(planned, left), needed)
        on_rekordbox = (
            ctx.gate.require(
                gates[REKORDBOX_GATE], plan=data,
                context={**shown, **rehearsal_verbs.facts(needed, found)},
            )
            == APPLY
        )
        if on_rekordbox and left:
            # ANY ANSWER ONLY OVER ONE THE RULE REQUIRES, before the account is
            # asked; a continue whose rekordbox half landed asks none again.
            rehearsal_verbs.assert_may_apply(
                verb, REKORDBOX_GATE, found, needed,
                actor=approving_actor(ctx, gates[REKORDBOX_GATE]),
            )
        # U1145. NOTHING IS WRITTEN UNTIL BOTH GATES ARE ANSWERED, said where
        # the run stops with its rekordbox half approved. Only while the account
        # gate holds no answer, since only then can no command of the run have
        # written; words alone, the write and the digest as they were.
        unwritten = on_rekordbox and ACCOUNT_GATE not in ctx.run.decisions
        if not on_rekordbox:
            # U1224. A SIDE SKIPPED AT ITS GATE MOVES NOTHING, so the next says none moves there.
            shown[pair_screen.PAIRS_FACT] = pair_screen.per_pair(planned, moving, rekordbox=False)
            shown[pair_screen.MOVED_FACT] = pair_screen.moved(planned, rekordbox=False)
        on_account = (
            ctx.gate.require(
                gates[ACCOUNT_GATE], plan=data,
                context={**shown, UNWRITTEN_FACT: UNWRITTEN_LINE} if unwritten else shown,
                waiting=[_unwritten(run_id)] if unwritten else (),
            )
            == APPLY
        )
        if not planned.pairs and not planned.unpaired:
            _release(run_id)
            if planned.listed or planned.listed_back:
                return ctx.envelope(
                    data=_with_calls(data, calls), outcome=Outcome.NO_OP, warnings=warnings
                )
            return ctx.envelope(
                data=_with_calls(data, calls),
                outcome=Outcome.NO_OP,
                warnings=[
                    *warnings,
                    {
                        "code": NOTHING,
                        "message": (
                            "no playlist is paired yet and none of your own was found "
                            "in rekordbox to pair; pair one with crate sync pair "
                            "ACCOUNT_PLAYLIST --rekordbox PLAYLIST_ID"
                        ),
                    },
                ],
            )
        if not (on_rekordbox or on_account):
            _release(run_id)
            return ctx.envelope(
                data=_with_calls(data, calls),
                outcome=Outcome.NO_OP,
                warnings=[
                    *warnings,
                    {"code": SKIPPED, "message": "both sides were skipped, nothing was written"},
                ],
            )
        listed: dict[str, tuple[str, ...]] = {}
        finished = [one for one in planned.pairs if _steps_of(steps, one).has(STEP_DONE)]
        if finished:
            warnings.append(
                {
                    "code": RESUMED,
                    "message": (
                        f"run {run_id} continued: {len(finished)} of {len(planned.pairs)} "
                        f"pair(s) an earlier command of it finished were left as written, "
                        f"and the rest were written from their first unfinished step "
                        f"under the plan and the answers already given"
                    ),
                }
            )
        done: list[Done] = []
        try:
            if held:
                before = _spent()
                try:
                    listed = check(
                        cfg, planned, steps, store=store, unread=steps_unread,
                        continues=shlex.join(
                            ["crate", "--run", run_id, *_writing(ctx.run.argv)]
                        ),
                        planned_at=held_plan.held_at(run_id),
                    )
                except CratekitError as exc:
                    if not refused_stale(exc):
                        raise
                    # U1144. WHAT THE REFUSED WRITE SPENT, said in its refusal.
                    calls["check"] = _spent() - before
                    raise _with_spent(exc, calls) from None
                finally:
                    calls["check"] = _spent() - before
            # U1224. BEFORE THE FIRST MOVE, or the order a person had goes with the held plan.
            orders_kept = pair_orders.keep(
                run_id, planned.pairs, rekordbox=on_rekordbox, account=on_account,
                reason=STEPS_UNWRITTEN, origin=_ORIGIN,
            )
            if steps is not None:
                try:
                    steps.begin()
                except OSError as exc:
                    raise steps_unwritten(run_id, exc) from None
            before = _spent()
            try:
                for one in planned.pairs:
                    if _steps_of(steps, one).has(STEP_DONE):
                        continue
                    done.append(
                        apply_pair(
                            cfg,
                            one,
                            rekordbox=on_rekordbox,
                            account=on_account,
                            store=store,
                            account_listed=listed.get(one.target.account_id),
                            steps=_steps_of(steps, one),
                            adds_only=needed.classified.adds_only,
                        )
                    )
                # U231. EVERY ORDER SENT IS READ ONCE, after the others' writes.
                _settle(cfg, done)
            finally:
                calls["write"] = _spent() - before
        except jobs.Parked as exc:
            # U210. A STOP PART WAY says how far the run got and how to finish it.
            raise jobs.Parked(
                _stopped(exc.cause, planned, steps, run_id=run_id, argv=ctx.run.argv, cfg=cfg)
            ) from None
    # PROVEN ONLY BY A REKORDBOX WRITE THAT READ BACK (U1094, U1095).
    if on_rekordbox and any(d.rekordbox is not None for d in done):
        rehearsal_verbs.prove(verb, run_id, found, needed)
    unconfirmed = [one for one in done if one.pending and one.unconfirmed]
    if unconfirmed:
        warnings.append(
            {
                "code": UNCONFIRMED,
                "message": (
                    f"whether {sum(len(one.unconfirmed) for one in unconfirmed)} track(s) were "
                    f"added on the account is not known for {len(unconfirmed)} pair(s): the "
                    f"provider's answer did not name them and it "
                    + ("may have " if any(one.asked_before for one in unconfirmed) else "")
                    + "served the playlist from "
                    "before the add, so each pair is pending and nothing is recorded as "
                    "synced for it; wait a few minutes, then run crate sync pair again, "
                    "which adds only what is not there"
                    + (
                        f" and sends the order of {held_back} of them, not sent now"
                        if (held_back := sum(one.order_held for one in unconfirmed))
                        else ""
                    )
                    + (
                        f"; an add of {again} of them under six hours ago failed or was "
                        f"answered without them and may have landed, so one the provider "
                        f"will not add is read as "
                        f"refused at the latest once that has passed"
                        if (again := sum(one.asked_before for one in unconfirmed))
                        else ""
                    )
                    + ": "
                    + "; ".join(one.name or one.account_id for one in unconfirmed)
                ),
            }
        )
    awaited = [one for one in done if one.awaited]
    if awaited:
        warnings.append(_awaited([(one.name or one.account_id, len(one.awaited)) for one in awaited]))
    pending = [one for one in done if one.pending and not one.unconfirmed and not one.awaited]
    if pending:
        warnings.append(
            {
                "code": PENDING,
                "message": (
                    f"the account order of {len(pending)} pair(s) was sent and the "
                    f"provider is not yet known to serve it, so each is pending: every track "
                    f"is on the account, rekordbox's order is untouched, and a later "
                    f"crate sync pair finishes it once the provider's readings agree, "
                    f"moving nothing again: "
                    + "; ".join(one.name or one.account_id for one in pending)
                ),
            }
        )
    unordered = [one for one in done if one.order_refused is not None]
    if unordered:
        # U220. EVERY OTHER PAIR WAS WRITTEN; the run stops held, so a continue
        # orders the rest.
        raise CratekitError(
            _unordered(
                unordered, planned, steps, run_id=run_id, argv=ctx.run.argv,
                unconfirmed=[*unconfirmed, *awaited],
            )
        )
    # U1133. A TWIN THAT LOST ITS ACCOUNT PLAYLIST IS RELEASED, NOT ONLY FORGOTTEN:
    # one in its home is an ordinary playlist to discovery, which would put it
    # back on the account under a new title.
    forgotten = [
        one
        for one in planned.unpaired
        if not one.made
        and store_of_pairs.release(one.account_id, one.rekordbox_id, side=ACCOUNT_SIDE)
        is not None
    ]
    # U198. A MADE PAIR THAT LOST A SIDE IS UNPAIRED AND ITS SURVIVOR RELEASED,
    # so a sync of every pair never makes the lost side again.
    # U1220. BUT NOT ONE A RESTORED DATABASE LACKS, which nobody deleted: its account
    # playlist is found again by the next sync and made in rekordbox once more.
    lost = [
        one
        for one in planned.unpaired
        if one.again and store_of_pairs.unmark(one.account_id, one.rekordbox_id) is not None
    ]
    released = [
        one
        for one in planned.unpaired
        if one.made
        and not one.again
        and store_of_pairs.release(one.account_id, one.rekordbox_id, side=one.gone) is not None
    ]
    if lost:
        warnings.append(
            {
                "code": MADE_AGAIN,
                "message": (
                    f"{len(lost)} pair(s) were unpaired since the rekordbox database put back "
                    f"does not hold their playlist; each stays on the account, and the next "
                    f"crate sync pair makes it in rekordbox again: "
                    + "; ".join(one.name or one.account_id for one in lost)
                ),
            }
        )
    if released:
        warnings.append(
            {
                "code": RELEASED,
                "message": (
                    f"{len(released)} pair(s) lost a side and were unpaired; the other "
                    f"side is left as it was and is not made again: "
                    + "; ".join(
                        (
                            f"{one.name or one.account_id} stays on the account (its "
                            f"rekordbox playlist is {one.why or 'gone'})"
                            if one.gone == REKORDBOX_SIDE
                            else f"{one.rekordbox_name or one.rekordbox_id} stays in "
                            f"rekordbox (its account playlist is gone)"
                        )
                        for one in released
                    )
                ),
            }
        )
    if forgotten:
        warnings.append(
            {
                "code": UNPAIRED,
                "message": (
                    f"{len(forgotten)} custom playlist twin(s) lost their account "
                    f"playlist and were unpaired; each is left in rekordbox as it was: "
                    + "; ".join(
                        f"{one.rekordbox_name or one.rekordbox_id} (was paired with "
                        f"{one.name or one.account_id})"
                        for one in forgotten
                    )
                ),
            }
        )
    # U1224. WHAT THE WHOLE RUN MOVED, an earlier command's pairs among it: rekordbox's half of
    # every pair is written by now, and an account order only where its moves were sent and are
    # known to show. A SIDE SKIPPED MOVED NOTHING.
    earlier = {one.target.key for one in finished}
    rest = [one.target.key for one in planned.pairs if one.target.key not in earlier]
    unshown = {key for key, d in zip(rest, done, strict=True) if d.pending}
    ordered = [
        one
        for one in planned.pairs
        if one.target.key not in unshown and _steps_of(steps, one).has(STEP_MOVING)
    ]
    moved = {
        "in rekordbox": sum(map(pair_orders.rekordbox_moves, planned.pairs)) if on_rekordbox else 0,
        "on the account": sum(
            pair_orders.account_moves(one, rekordbox=on_rekordbox) for one in ordered
        ),
    }
    totals = {
        **data["totals"],
        "rekordbox_added": sum(d.rekordbox.added for d in done if d.rekordbox),
        "rekordbox_removed": sum(d.rekordbox.removed for d in done if d.rekordbox),
        "rekordbox_renamed": sum(1 for d in done if d.rekordbox and d.rekordbox.name),
        "account_added": sum(d.account_added for d in done),
        "account_removed": sum(d.account_removed for d in done),
        "rekordbox_moved": moved["in rekordbox"],
        "account_moved": moved["on the account"],
        "orders_kept": orders_kept,
        "queued_jobs": [d.queued for d in done if d.queued],
        "marked": sum(1 for d in done if d.marked),
        "unpaired": len(forgotten) + len(released) + len(lost),
        "created_playlists": [d.created for d in done if d.created],
        "created_in_rekordbox": [d.created_in_rekordbox for d in done if d.created_in_rekordbox],
        # U210. Pairs finished earlier in the run, and the calls the gates expected.
        "finished_before": len(finished),
        "calls_expected": {"check": expected_check, "write": expected_write},
        # U226. Each reading the account's writes were judged by, so a sitting
        # sees how far the provider lagged.
        "read_backs": [record for d in done for record in d.read_backs],
        # U231, R-2941, R-3035. The pairs whose order, or an added track, is not yet shown.
        "pending": [d.account_id for d in done if d.pending],
    }
    answered = {"rekordbox": on_rekordbox, "the account": on_account}
    sides = [side for side, on in answered.items() if on]
    skipped = [side for side, on in answered.items() if not on]
    waiting = len(totals["pending"])
    message = (
        f"{len(done) - waiting} pair(s) synced on {' and '.join(sides)}"
        + (f" and {waiting} pending" if waiting else "")
        + (f" ({len(finished)} more finished earlier in this run)" if finished else "")
        + (
            f", {len(totals['created_playlists'])} account playlist(s) made"
            if totals["created_playlists"]
            else ""
        )
        + (
            f", {len(totals['created_in_rekordbox'])} rekordbox playlist(s) made"
            if totals["created_in_rekordbox"]
            else ""
        )
        + ": "
        f"{totals['rekordbox_added']} added and {totals['rekordbox_removed']} taken off "
        f"in rekordbox, {totals['account_added']} added and "
        f"{totals['account_removed']} taken off on the account, "
        + (
            f"{totals['rekordbox_renamed']} renamed in rekordbox, "
            if totals["rekordbox_renamed"]
            else ""
        )
        + "".join(
            f"{count} moved to another place {where}, "
            for where, count in moved.items()
            if count
        )
        + f"{len(totals['queued_jobs'])} acquisition job(s) queued; no track left the "
        f"collection or the account"
        + (f"; {' and '.join(skipped)} skipped, its snapshot unchanged" if skipped else "")
    )
    if orders_kept:
        message += (
            f"; the order {orders_kept} pair(s) had before is kept for "
            f"{pair_orders.KEEP.days} days in {pair_orders.folder()}, in each file whose "
            f"name starts with {run_id}"
        )
    message += "; " + _calls_said(calls, held=held)
    wrote = (
        any(d.wrote for d in done) or bool(forgotten) or bool(released) or bool(finished)
    )
    _release(run_id)
    return ctx.envelope(
        data={**data, "totals": {**totals, "calls": calls}},
        outcome=Outcome.OK if wrote else Outcome.NO_OP,
        warnings=[*warnings, {"code": WRITTEN if wrote else NOTHING, "message": message}],
    )



__all__ = [
    "ACCOUNT_GATE", "RESUMED", "STEPS_UNREAD", "STEPS_UNWRITTEN", "STEP_ACCOUNT", "STEP_DONE",
    "STEP_MADE", "STEP_MAKING", "STEP_ORDERING", "STEP_ORDER_REFUSED", "STEP_MOVING", "STEP_MOVED",
    "SETTLE_SECONDS", "AGREE_AFTER", "ORDER_FOLDER", "PENDING", "SETTLING", "ORDER_REFUSALS",
    "STEP_QUEUED", "STEP_REKORDBOX", "PairSteps", "steps_unwritten", "BROUGHT_REASONS", "GATES",
    "HELD_KIND", "REPLANNED", "INTAKE_HANDLER", "PAIR_SOURCE", "REKORDBOX_GATE", "LATER_CHANGE",
    "NEW", "NOT_BROUGHT", "NOT_DISCOVERED", "ON_HOLD", "ON_HOLD_ACTION", "LANDING_UNREAD",
    "LANDING_UNREAD_ACTION", "RELEASED", "TIME_UNKNOWN", "Done", "Moved", "PairPlan", "Place",
    "Plan", "Target", "Unpaired", "apply_pair", "build", "check", "facts", "file_identity",
    "generated_tops", "held_for_choice", "landed_inbox_playlists", "landed_isrcs", "payload",
    "plan", "plan_pair", "sync_pair", "targets", "AMBIGUOUS", "AWAITING", "FINISHING",
    "FOLDER_ADOPT", "FOLDER_CREATE", "LEFT_OUT", "NOTHING", "NO_ISRC", "Named", "OWNED_STATE",
    "QUEUED_HERE", "STOPPED_UNREAD", "UNMATCHED", "UNPAIRED", "UNREAD", "WITHHELD", "WRITTEN",
    "pair_jobs", "REHEARSED", "VERB", "classify", "requirement", "UNWRITTEN",
    "UNWRITTEN_FACT", "UNWRITTEN_LINE",
]
