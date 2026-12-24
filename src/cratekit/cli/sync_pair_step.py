"""The pass's pair step (U1089): every marked pair planned last, its gates left waiting.

``crate sync land --pairs``, which the night pass and the menu bar app's Sync
give, ends with this step once the pass has reached its end, nothing to land
or the landing's gate: ``sync pair`` for every marked pair is dispatched under
its own run with no answer and stops at ``sync.pair.rekordbox``. Nothing is
answered here, no hold is released (``sync release`` is never run), and how
the pass ends is unchanged; ``summary["pairs"]`` says what came of it, and a
pair step that could not plan is a row of its own, never the pass's failure.

A pair run already waiting at a pair gate with no answer is planned again in
place: its held plan is let go first, so ``--run`` plans the lists as they
stand rather than reading the old plan back, and a pass never stacks a
second waiting run. Planned again with nothing to write, it ends and waits no
more. One answered in part is left as it is and named, since its other answer
is a person's to give; ``summary["pairs"]["openable"]`` says whether it has a
gate open, which the menu bar app's approval window lists, and ``clears`` the
one command that clears it when it has none (U1107).

A pair run whose every pair gate it reached holds an answer, one of them
binding an offer that has since moved, is SETTLED (U1107): its answers were
given, the plan they bind is gone, and its next resume refuses them as stale.
It is read as finished, never as answered in part, so the pairs are planned
afresh under a new run and the old one is named in
``summary["pairs"]["settled_runs"]`` with the command that clears it. The
pass rewrites nothing on it. Before U1107 such a run, left with no gate open,
blocked every pass's pair step while no approval window offered it.

A fresh pass also takes the downloads ``sync pair`` queued, an ``intake
playlist`` job from :data:`cratekit.sync.pair_model.PAIR_SOURCE` under no run,
as it takes the account mirror's (U227): :func:`pair_download` says which.

ON THE REHEARSAL RULE (U1095): once the rekordbox gate waits, the step runs
``sync pair --rehearse --if-required`` under the same run, on the plan its
gate showed, and when that rehearsed, shows the gate again so its screen
reads the verdict; the menu bar app's Approve then reads ``equal`` or
``skipped``. ``summary["pairs"]["rehearsal"]`` says which, and a rehearsal
the pass could not make is said there, so the app's Approve is refused.
"""

from __future__ import annotations

import dataclasses
import shlex
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from cratekit.cli import gates, tail
from cratekit.core import jobs
from cratekit.core.exit_codes import ExitCode

#: The pass's step, after the landing's, in ``sync_land.PAIRED_STEPS``.
PAIR = "pair"
#: The flag that asks for it.
FLAG = "--pairs"
#: The pass's summary key, and the one its fresh pass names the pair downloads it took under.
SUMMARY_KEY = "pairs"
TAKEN_KEY = "pair_downloads_taken"

#: The step a pass with nothing to land ended at, kept in its summary when its
#: pairs then stop it at the acknowledgment, so a reader tells that stop from
#: a landing's.
ENDED_AT = "ended_at"
#: ``summary["pairs"]["state"]``: a pair gate waits under ``run``; an earlier
#: pair run waits answered in part; every pair is already the same list or waits
#: with nothing to write (R-3035), or none is paired; the pairs were not planned, ``reason`` and ``message`` say why.
PAIRS_WAITING = "waiting"
PAIRS_ANSWERED = "answered-in-part"
PAIRS_SAME = "same"
PAIRS_UNPLANNED = "not-planned"

#: The verb the step runs, as a run's record names it.
PAIR_VERB = "sync.pair"
PAIR_ARGV = ("sync", "pair")
#: ``pair_model.REKORDBOX_GATE`` and ``ACCOUNT_GATE``, spelled here so a
#: status read that imports this module loads no part of the pair verb;
#: ``tests/test_sync_land_pairs.py`` holds the two spellings equal.
GATES = ("sync.pair.rekordbox", "sync.pair.account")
#: ``pair_model.INTAKE_HANDLER`` and ``PAIR_SOURCE``, held the same way.
INTAKE_HANDLER = "intake.playlist"
PAIR_SOURCE = "playlist-pair"
#: The backup acknowledgment's refusal, which the night never mints.
_ACK = tail.ACK_STOP

#: ``summary["pairs"]["rehearsal"]["verdict"]`` (U1095): the rekordbox half was
#: rehearsed on a copy, no rehearsal was required, or one could not be made.
REHEARSAL_REHEARSED = "rehearsed"
REHEARSAL_SKIPPED = "skipped"
REHEARSAL_FAILED = "failed"


#: How a waiting pair run stands (U1107): nothing answered; answered in part,
#: an answer still to give; or settled, every pair gate it reached answered and
#: one answer binding an offer that has since moved.
RUN_UNANSWERED = "unanswered"
RUN_IN_PART = "partial"
RUN_SETTLED = "settled"
#: Each in words, as a line names it.
RUN_WORDS = {
    RUN_UNANSWERED: "nothing answered",
    RUN_IN_PART: "answered in part",
    RUN_SETTLED: "answered over a plan that has since moved",
}
#: The option the command that clears a stuck run answers with, which
#: ``sync pair`` offers on both of its gates and which writes nothing.
SKIP = "skip"


@dataclasses.dataclass(frozen=True)
class OpenRun:
    """A pair run waiting at one of the pair gates."""

    run_id: str
    gate: str
    answered: bool
    #: :data:`RUN_UNANSWERED`, :data:`RUN_IN_PART` or :data:`RUN_SETTLED` (U1107).
    kind: str = RUN_UNANSWERED
    #: Whether the run has a gate open, which ``crate status`` lists and so the
    #: menu bar app's approval window offers; a run with none shows in no window.
    openable: bool = True
    #: When it was last touched, :func:`gates.idle_since`.
    since: datetime | None = None

    @property
    def clears(self) -> str:
        """The one command that clears the run where it waits, answering it ``skip``."""
        return "crate " + shlex.join(["run", "decide", self.run_id, self.gate, SKIP])


def kind_of(state: gates.RunState) -> str:
    """How a pair run waiting at a pair gate stands (U1107), by the gate's own moved offer rule.

    The pair gates it reached are those it offered, kept a screen for, holds
    an answer on, or holds open. Settled when every one holds an answer and
    one of them binds a moved offer (:func:`gates.answer_moved`); answered in
    part when it holds any other answer, as before U1107; else unanswered.
    """
    reached = {name for name in (*state.offers, *state.screens, *state.decisions) if name in GATES}
    if state.open_gate in GATES:
        reached.add(state.open_gate)
    if not state.decisions:
        return RUN_UNANSWERED
    if reached and all(name in state.decisions for name in reached) and any(
        gates.answer_moved(state, name) for name in reached
    ):
        return RUN_SETTLED
    return RUN_IN_PART


def pair_runs() -> tuple[list[OpenRun], list[str]]:
    """Every pair run waiting at a pair gate, newest first, and every run record that could not be read.

    A run folder that cannot be listed is named as unread too, under its own
    name, since none found there is no evidence that none waits.
    """
    unreadable: list[str] = []
    try:
        paths = sorted(gates.run_dir().glob("*.json"))
    except OSError as exc:
        return [], [f"the run folder ({type(exc).__name__})"]
    found: list[OpenRun] = []
    for path, state in ((path, _state_of(path, unreadable)) for path in paths):
        # A run of every pair alone: a person's own pairing of one playlist is theirs.
        ours = state is not None and state.verb == PAIR_VERB and tuple(state.argv or ()) == PAIR_ARGV
        waits = gates.waiting(state) if ours else None
        if waits is not None and waits.gate in GATES:
            found.append(
                OpenRun(
                    state.run_id, waits.gate, bool(state.decisions), kind=kind_of(state),
                    openable=state.open_gate is not None, since=gates.idle_since(state, path),
                )
            )
    found.sort(key=lambda one: (one.since, one.run_id), reverse=True)
    return found, unreadable


def open_pair_run() -> tuple[OpenRun | None, list[str]]:
    """The newest pair run waiting at a pair gate and not settled, and every run record that could not be read."""
    found, unreadable = pair_runs()
    return next((one for one in found if one.kind != RUN_SETTLED), None), unreadable


def _state_of(path: Any, unreadable: list[str]) -> Any:
    """``path``'s run record, or None with its name kept as unread."""
    try:
        return gates.load(path.stem)
    except Exception:  # noqa: BLE001 - an unread record is said, never skipped
        unreadable.append(path.stem)
        return None


def pair_download(job: jobs.Job) -> bool:
    """Whether ``job`` is a download ``sync pair`` queued (its ``intake playlist`` job)."""
    return job.handler_key == INTAKE_HANDLER and (job.payload or {}).get("source_id") == PAIR_SOURCE


def plan_pairs(chain: tail.Chain) -> dict[str, Any]:
    """Plan every marked pair under its own run, answering nothing; record and answer what came of it."""
    runs, unreadable = pair_runs()
    # SETTLED RUNS ARE FINISHED (U1107): never the run left, never the run planned in place.
    settled = [one for one in runs if one.kind == RUN_SETTLED]
    found = next((one for one in runs if one.kind != RUN_SETTLED), None)
    if found is not None and found.kind == RUN_IN_PART:
        where = (
            "Approve or Skip it in the menu bar app's approval window"
            if found.openable
            else f"no gate of it is open, so no approval window shows it, and {found.clears} clears it"
        )
        record = _record(
            PAIRS_ANSWERED,
            None,
            run=found.run_id,
            gate=found.gate,
            openable=found.openable,
            clears=found.clears,
            message=(
                f"pair run {found.run_id} waits at {found.gate}, answered in part, so it is "
                f"left as it is and no pair is planned again; {where}, and the next pass "
                f"plans the pairs afresh"
            ),
        )
        return _said(chain, _settled(record, settled), "info", unreadable)
    if found is not None:
        from cratekit.sync import held_plan  # noqa: PLC0415 - the pair verb's own, loaded late

        # PLANNED AFRESH, never read back (U209 holds a plan by run): with no
        # answer recorded, nothing it held binds anything.
        held_plan.release(found.run_id)
    argv = [*(["--run", found.run_id] if found is not None else []), *PAIR_ARGV]
    command = "crate " + shlex.join(argv)
    chain.say(PAIR, command, command=command)
    chain.summary["commands"].append(["crate", *argv])
    code, envelope = tail.dispatch(argv)
    record = read(code, envelope)
    status = "warn" if record["state"] == PAIRS_UNPLANNED and record["reason"] != _ACK else "info"
    if record["state"] == PAIRS_WAITING and record["run"] and record["gate"] == GATES[0]:
        record = rehearse(chain, record)
        # A FAILED REHEARSAL, OR A GATE SHOWN AGAIN THAT NO LONGER WAITS, warns.
        if record["rehearsal"]["verdict"] == REHEARSAL_FAILED or (
            record["state"] == PAIRS_UNPLANNED and record["reason"] != _ACK
        ):
            status = "warn"
    return _said(chain, _settled(record, settled), status, unreadable)


def _settled(record: dict[str, Any], settled: list[OpenRun]) -> dict[str, Any]:
    """``record`` naming each settled pair run the pass read as finished (U1107), and how to clear it."""
    if not settled:
        return record
    named = "; ".join(
        f"pair run {one.run_id} at {one.gate} was {RUN_WORDS[RUN_SETTLED]}, so it is read as "
        f"finished and the pairs are planned afresh; {one.clears} clears it"
        for one in settled
    )
    return {
        **record,
        "settled_runs": [{"run": one.run_id, "gate": one.gate, "clears": one.clears} for one in settled],
        "message": f"{record['message']}; {named}" if record["message"] else named,
    }


def rehearse(chain: tail.Chain, record: dict[str, Any]) -> dict[str, Any]:
    """Rehearse the waiting rekordbox half under its own run, and show its gate again (U1095).

    ``--if-required``, so a plan that only adds is answered ``skipped`` and
    copies nothing. One that rehearsed is shown again under the run, so the
    gate's screen, which the app reads, carries the verdict it now answers
    over. A rehearsal that failed is said, and the app's Approve is refused.
    """
    run = str(record["run"])
    argv = ["--run", run, *PAIR_ARGV, tail.REHEARSE_FLAG, tail.IF_REQUIRED_FLAG]
    command = "crate " + shlex.join(argv)
    # What a person runs to rehearse it, as the gate's own refusal names it.
    by_hand = "crate " + shlex.join(["--run", run, *PAIR_ARGV, tail.REHEARSE_FLAG])
    chain.say(PAIR, command, command=command)
    chain.summary["commands"].append(["crate", *argv])
    said, reason, why = rehearsal_of(*tail.dispatch(argv))
    if said is None:
        return {
            **record,
            "rehearsal": {"verdict": REHEARSAL_FAILED, "reason": reason, "message": why},
            "message": (
                f"{record['message']}; the rekordbox half needs a rehearsal the pass could not "
                f"make ({reason}: {why}), so an Approve of {record['gate']} is refused until "
                f"{by_hand} rehearses it"
            ),
        }
    if said.get("verdict") == REHEARSAL_SKIPPED:
        return {
            **record,
            "rehearsal": {
                "verdict": REHEARSAL_SKIPPED, "reason": str(said.get("reason") or "adds only"),
            },
        }
    rehearsed = {
        "verdict": REHEARSAL_REHEARSED, "rehearsal_run": run,
        "plan_digest": said.get("plan_digest"),
    }
    # SHOWN AGAIN, so the gate's own screen reads the verdict the app answers over.
    again = ["--run", run, *PAIR_ARGV]
    shown = "crate " + shlex.join(again)
    chain.say(PAIR, shown, command=shown)
    chain.summary["commands"].append(["crate", *again])
    after = read(*tail.dispatch(again))
    if after["state"] != PAIRS_WAITING:
        return {
            **after, "rehearsal": rehearsed,
            "message": f"the rekordbox half was rehearsed on a copy; then {after['message']}",
        }
    return {
        **after,
        "rehearsal": rehearsed,
        "message": f"{after['message']}; the rekordbox half was rehearsed on a copy",
    }


def rehearsal_of(code: int, envelope: Mapping[str, Any]) -> tuple[dict[str, Any] | None, str, str]:
    """What a ``--rehearse --if-required`` answered: its ``totals.rehearsal``, or None with the reason and why.

    The pair step's and the owned step's one reading (R-2667): a refusal, a
    code other than OK or no rehearsal in the totals is a rehearsal not made.
    """
    raw = envelope.get("cause")
    data = envelope.get("data") if isinstance(envelope.get("data"), dict) else {}
    totals = data.get("totals") if isinstance(data.get("totals"), dict) else {}
    said = totals.get("rehearsal") if isinstance(totals.get("rehearsal"), dict) else None
    if isinstance(raw, dict) or code != int(ExitCode.OK) or said is None:
        cause = raw if isinstance(raw, dict) else {}
        reason = str(cause.get("reason") or "unreadable")
        why = str(cause.get("message") or f"it exited {code} with no rehearsal the pass could read")
        return None, reason, why
    return said, "", ""


def read(code: int, envelope: Mapping[str, Any]) -> dict[str, Any]:
    """What ``sync pair`` answered, as the pass's ``summary["pairs"]``."""
    from cratekit.sync import pair_cli, pair_screen  # noqa: PLC0415 - loaded late, as above

    raw = envelope.get("cause")
    cause = raw if isinstance(raw, dict) else None
    if cause is None:
        if code == int(ExitCode.OK) and envelope.get("outcome") in ("ok", "no_op"):
            warned = [w for w in envelope.get("warnings") or () if isinstance(w, dict)]
            said = [
                str(w.get("message"))
                for w in warned
                if w.get("code") == pair_cli.NOTHING
            ]
            # The pairs left for the next sync, and the holds by name, are said in
            # the verb's own warnings; the holds are counted off its items.
            left = [str(w.get("message")) for w in warned if w.get("code") == pair_cli.LEFT_OUT]
            holds = [str(w.get("message")) for w in warned if w.get("code") == pair_cli.ON_HOLD]
            return _record(
                PAIRS_SAME,
                0,
                left_out=left,
                on_hold=_holds_of(envelope.get("data")),
                message="; ".join([said[0] if said else "no pair has anything to write", *holds]),
            )
        return _record(
            PAIRS_UNPLANNED,
            None,
            reason="unreadable",
            message=f"crate sync pair exited {code} with no envelope the pass could read",
        )
    detail = cause.get("detail") if isinstance(cause.get("detail"), dict) else {}
    gate = detail.get("gate")
    if cause.get("reason") == tail.GATE_STOP and gate in GATES:
        shown = detail.get("shown") if isinstance(detail.get("shown"), dict) else {}
        rows = [
            row for row in shown.get(pair_screen.PAIRS_FACT) or () if isinstance(row, dict)
        ]
        counted = shown.get(pair_screen.WAITING_FACT)
        waiting = counted if isinstance(counted, int) else sum(1 for row in rows if row.get("writes"))
        run_id = str(detail.get("run_id") or "") or None
        held = [
            {"pair": str(row.get("twin") or row.get("account") or row.get("pair")),
             "count": row["on_hold"]}
            for row in rows
            if isinstance(row.get("on_hold"), int) and row["on_hold"] > 0
        ]
        left = shown.get(pair_screen.LEFT_OUT_FACT)
        calls = shown.get(pair_screen.CALLS_FACT)
        return _record(
            PAIRS_WAITING,
            waiting,
            run=run_id,
            gate=str(gate),
            on_hold=held,
            left_out=[str(one) for one in left] if isinstance(left, list) else [],
            calls=dict(calls) if isinstance(calls, dict) else None,
            message=(
                f"{waiting} pair(s) wait at {gate} under run {run_id}, nothing answered; "
                f"the crate-sync skill's pair step answers it, or Approve it in the "
                f"menu bar app's approval window"
            ),
        )
    reason = str(cause.get("reason") or "unknown")
    return _record(
        PAIRS_UNPLANNED,
        None,
        reason=reason,
        message=f"the pairs were not planned, {reason}: {cause.get('message') or ''}".rstrip(": "),
    )


def needs_acknowledgment(record: Mapping[str, Any]) -> bool:
    """Whether the pairs were not planned for want of the backup acknowledgment alone."""
    return record.get("state") == PAIRS_UNPLANNED and record.get("reason") == _ACK


def _holds_of(data: Any) -> list[dict[str, Any]]:
    """Each pair holding tracks for the author's choice and its count, off a plan's items."""
    from cratekit.sync.pair_model import ON_HOLD_ACTION  # noqa: PLC0415 - loaded late

    items = data.get("items") if isinstance(data, dict) else None
    counted: dict[str, int] = {}
    for item in items if isinstance(items, list) else ():
        if isinstance(item, dict) and item.get("side") == "library" and item.get("action") == ON_HOLD_ACTION:
            key = str(item.get("pair") or "")
            counted[key] = counted.get(key, 0) + 1
    return [{"pair": key, "count": count} for key, count in counted.items()]


def _record(state: str, waiting: int | None, **more: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "state": state,
        "waiting": waiting,
        "run": None,
        "gate": None,
        "on_hold": [],
        "left_out": [],
        "calls": None,
        "reason": None,
        "rehearsal": None,
        "openable": None,
        "clears": None,
        "settled_runs": [],
        "message": "",
    }
    record.update(more)
    return record


def _said(chain: tail.Chain, record: dict[str, Any], status: str, unreadable: list[str]) -> dict[str, Any]:
    """Keep ``record`` on the pass and say it as the step's row, its holds and left out named."""
    detail = record["message"]
    if record["on_hold"]:
        detail += "; held for your choice and not queued: " + ", ".join(
            f"{one['pair']} ({one['count']})" for one in record["on_hold"]
        )
    if record["left_out"]:
        detail += "; left for the next sync: " + "; ".join(record["left_out"])
    if unreadable:
        # ABSENCE IS NOT READ AS ABSENCE: a pair run among them was not looked for.
        record["unreadable_runs"] = list(unreadable)
        detail += (
            f"; {len(unreadable)} run record(s) could not be read, so a pair run among "
            f"them waiting was not looked for: {', '.join(unreadable)}"
        )
    chain.summary[SUMMARY_KEY] = record
    chain.check(PAIR, status, detail)
    return record


__all__ = [
    "ENDED_AT", "FLAG", "GATES", "PAIR", "PAIRS_ANSWERED", "PAIRS_SAME", "PAIRS_UNPLANNED", "PAIRS_WAITING",
    "PAIR_ARGV", "PAIR_VERB", "REHEARSAL_FAILED", "REHEARSAL_REHEARSED", "REHEARSAL_SKIPPED",
    "RUN_IN_PART", "RUN_SETTLED", "RUN_UNANSWERED", "RUN_WORDS", "SKIP",
    "SUMMARY_KEY", "TAKEN_KEY", "OpenRun", "kind_of", "needs_acknowledgment", "open_pair_run",
    "pair_download", "pair_runs", "plan_pairs", "read", "rehearsal_of", "rehearse",
]
