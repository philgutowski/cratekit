"""The pass's owned step (R-2667): an owned whole playlist's mark and twin planned last, their gates left waiting.

A playlist a pass took whose every track the library already owned lands
nothing, so no landing writes its twin and no landed pass marks it (U1116).
``crate sync land --pairs``, which the night pass and the menu bar app's Sync
give, ends after its pair step with this one: for each playlist the pass
names under ``summary["owned_whole"]``, ``sync mark --job`` while it is
unmarked and ``sync twins --job`` while it has no twin are dispatched, each
under its own run with no answer, and stop at their gates,
``sync.mark.confirm`` and ``sync.twins.approve``. Nothing is answered here,
and how the pass ends is unchanged; the menu bar app's approval window lists
every run waiting at a gate, so a person answers them there, or a session as
the crate-sync skill says. ``summary["owned_gates"]`` says what came of each,
and one that could not be planned is a warn row, never the pass's failure.

A run already waiting unanswered at that gate for the same job is planned
again in place under ``--run``, so passes never stack a second waiting run.
One holding an answer that no longer binds its offer (U1107's settled run,
whose next resume refuses the answer as stale) is left, named with the
command that clears it, and a fresh run is planned.

ON THE REHEARSAL RULE (U1093): once the twin's gate waits, the step runs
``sync twins --job --rehearse --if-required`` under the same run, on the plan
its gate showed, and when that rehearsed, shows the gate again so its screen
reads the verdict, as the pair step does for ``sync pair`` (U1095). The mark
writes no database and is on no rehearsal rule.

Without ``--pairs`` nothing is dispatched, so an attended pass still names
the commands, which the crate-sync skill runs on their gates.
"""

from __future__ import annotations

import dataclasses
import shlex
from collections.abc import Mapping, Sequence
from typing import Any

from cratekit.cli import gates, tail
from cratekit.core.exit_codes import ExitCode

#: The pass's row, ``sync.land.owned_gates``, and its summary key.
NOTE = "owned_gates"
SUMMARY_KEY = "owned_gates"

#: What each entry's ``verb`` says, and the verb as a run's record names it.
MARK = "mark"
TWIN = "twins"
VERBS = {MARK: "sync.mark", TWIN: "sync.twins"}
#: Each verb's one gate and the option that answers it writing nothing.
GATES = {MARK: "sync.mark.confirm", TWIN: "sync.twins.approve"}
ABORT = "abort"

#: ``summary["owned_gates"][n]["state"]``: its gate waits under ``run``; there
#: was nothing to plan, the playlist already marked or twinned; it was not
#: planned, ``reason`` and ``message`` say why.
WAITING = "waiting"
SAME = "same"
UNPLANNED = "not-planned"

#: ``rehearsal["verdict"]``, as the pair step spells them (U1095).
REHEARSED = "rehearsed"
SKIPPED = "skipped"
FAILED = "failed"


@dataclasses.dataclass(frozen=True)
class Waiting:
    """A run of one verb for one job waiting at its gate."""

    run_id: str
    gate: str
    #: Whether it holds an answer, which then binds an offer that has since moved.
    answered: bool

    @property
    def clears(self) -> str:
        """The one command that clears the run where it waits, answering it ``abort``."""
        return "crate " + shlex.join(["run", "decide", self.run_id, self.gate, ABORT])


def argv_of(verb: str, job_id: str) -> tuple[str, ...]:
    """The command line of ``verb`` for one job, as a run's record keeps it."""
    return ("sync", verb, "--job", job_id)


def waiting_runs(verb: str, job_id: str) -> tuple[list[Waiting], list[str]]:
    """Every run of ``verb`` for ``job_id`` alone waiting at its gate, and every record not read.

    A run naming other jobs, or other arguments, is a person's own and is
    never taken over. A run folder that cannot be listed is named as unread.
    """
    wanted = argv_of(verb, job_id)
    unread: list[str] = []
    try:
        paths = sorted(gates.run_dir().glob("*.json"))
    except OSError as exc:
        return [], [f"the run folder ({type(exc).__name__})"]
    found: list[Waiting] = []
    for path in paths:
        try:
            state = gates.load(path.stem)
        except Exception:  # noqa: BLE001 - an unread record is said, never skipped
            unread.append(path.stem)
            continue
        if state.verb != VERBS[verb] or tuple(state.argv or ()) != wanted:
            continue
        waits = gates.waiting(state)
        if waits is not None and waits.gate == GATES[verb]:
            found.append(Waiting(state.run_id, waits.gate, bool(state.decisions)))
    return found, unread


def plan_owned(chain: tail.Chain, rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Plan each owned whole playlist's mark and twin under their own runs, answering nothing."""
    planned: list[dict[str, Any]] = []
    unread: list[str] = []
    for row in rows:
        job_id = str(row.get("job") or "")
        if not job_id:
            continue
        for verb, done in ((MARK, row.get("marked")), (TWIN, row.get("paired"))):
            if done:
                continue
            record, missed = _plan(chain, verb, job_id)
            unread.extend(one for one in missed if one not in unread)
            planned.append({"playlist": row.get("playlist"), "name": row.get("name"), **record})
    if planned:
        _said(chain, planned, unread)
    return planned


def _plan(chain: tail.Chain, verb: str, job_id: str) -> tuple[dict[str, Any], list[str]]:
    """One verb for one job planned to its gate, in place when a run of it waits unanswered."""
    found, unread = waiting_runs(verb, job_id)
    stale = [one for one in found if one.answered]
    reuse = next((one for one in found if not one.answered), None)
    argv = [*(["--run", reuse.run_id] if reuse is not None else []), *argv_of(verb, job_id)]
    record = read(verb, job_id, *_dispatch(chain, argv))
    if record["state"] == WAITING and verb == TWIN:
        record = rehearse(chain, record)
    if stale:
        record = _stale(record, stale)
    return record, unread


def _dispatch(chain: tail.Chain, argv: Sequence[str]) -> tuple[int, dict[str, Any]]:
    """Run one command through the pass's dispatcher, said and kept as the pass's commands are."""
    from cratekit.cli import sync_pair_step  # noqa: PLC0415 - the pass's step name, as the pair step's

    command = "crate " + shlex.join(argv)
    chain.say(sync_pair_step.PAIR, command, command=command)
    chain.summary["commands"].append(["crate", *argv])
    return tail.dispatch(list(argv))


def read(verb: str, job_id: str, code: int, envelope: Mapping[str, Any]) -> dict[str, Any]:
    """What ``sync mark --job`` or ``sync twins --job`` answered, as one entry of the summary."""
    raw = envelope.get("cause")
    cause = raw if isinstance(raw, dict) else None
    gate = GATES[verb]
    command = "crate " + shlex.join(argv_of(verb, job_id))
    if cause is None:
        if code == int(ExitCode.OK) and envelope.get("outcome") in ("ok", "no_op"):
            return _record(
                verb, job_id, SAME,
                message=f"{command} had nothing to plan, so no gate waits",
            )
        return _record(
            verb, job_id, UNPLANNED, reason="unreadable",
            message=f"{command} exited {code} with no envelope the pass could read",
        )
    detail = cause.get("detail") if isinstance(cause.get("detail"), dict) else {}
    if cause.get("reason") == tail.GATE_STOP and detail.get("gate") == gate:
        run_id = str(detail.get("run_id") or "") or None
        return _record(
            verb, job_id, WAITING, run=run_id, gate=gate,
            message=(
                f"{command} waits at {gate} under run {run_id}, nothing answered; Approve it "
                f"in the menu bar app's approval window, or answer it as the crate-sync skill says"
            ),
        )
    reason = str(cause.get("reason") or "unknown")
    said = str(cause.get("message") or "")
    return _record(
        verb, job_id, UNPLANNED, reason=reason,
        message=f"{command} was not planned, {reason}" + (f": {said}" if said else ""),
    )


def rehearse(chain: tail.Chain, record: dict[str, Any]) -> dict[str, Any]:
    """Rehearse the waiting twin under its own run when the rule requires, and show its gate again (U1093).

    ``--if-required``, so a plan that only adds is answered ``skipped`` and
    copies nothing. One that rehearsed is shown again under the run, so the
    gate's screen, which the app reads, carries the verdict it now answers
    over. A rehearsal that failed is said, and the app's Approve is refused.
    """
    run = str(record["run"])
    job_id = str(record["job"])
    base = argv_of(TWIN, job_id)
    by_hand = "crate " + shlex.join(["--run", run, *base, tail.REHEARSE_FLAG])
    code, envelope = _dispatch(chain, ["--run", run, *base, tail.REHEARSE_FLAG, tail.IF_REQUIRED_FLAG])
    raw = envelope.get("cause")
    data = envelope.get("data") if isinstance(envelope.get("data"), dict) else {}
    totals = data.get("totals") if isinstance(data.get("totals"), dict) else {}
    said = totals.get("rehearsal") if isinstance(totals.get("rehearsal"), dict) else None
    if isinstance(raw, dict) or code != int(ExitCode.OK) or said is None:
        cause = raw if isinstance(raw, dict) else {}
        reason = str(cause.get("reason") or "unreadable")
        why = str(cause.get("message") or f"it exited {code} with no rehearsal the pass could read")
        return {
            **record,
            "rehearsal": {"verdict": FAILED, "reason": reason, "message": why},
            "message": (
                f"{record['message']}; the twin needs a rehearsal the pass could not make "
                f"({reason}: {why}), so an Approve of {record['gate']} is refused until "
                f"{by_hand} rehearses it"
            ),
        }
    if said.get("verdict") == SKIPPED:
        return {
            **record,
            "rehearsal": {"verdict": SKIPPED, "reason": str(said.get("reason") or "adds only")},
        }
    rehearsed = {"verdict": REHEARSED, "rehearsal_run": run, "plan_digest": said.get("plan_digest")}
    # SHOWN AGAIN, so the gate's own screen reads the verdict the app answers over.
    after = read(TWIN, job_id, *_dispatch(chain, ["--run", run, *base]))
    if after["state"] != WAITING:
        return {
            **after, "rehearsal": rehearsed,
            "message": f"the twin was rehearsed on a copy; then {after['message']}",
        }
    return {**after, "rehearsal": rehearsed, "message": f"{after['message']}; the twin was rehearsed on a copy"}


def _stale(record: dict[str, Any], stale: list[Waiting]) -> dict[str, Any]:
    """``record`` naming each earlier run whose answer no longer binds, and how to clear it."""
    named = "; ".join(
        f"run {one.run_id} at {one.gate} holds an answer over a plan that has since moved, "
        f"so it was planned afresh; {one.clears} clears it"
        for one in stale
    )
    return {
        **record,
        "stale_runs": [{"run": one.run_id, "gate": one.gate, "clears": one.clears} for one in stale],
        "message": f"{record['message']}; {named}",
    }


def _record(verb: str, job_id: str, state: str, **more: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "verb": verb,
        "job": job_id,
        "state": state,
        "run": None,
        "gate": None,
        "reason": None,
        "rehearsal": None,
        "stale_runs": [],
        "message": "",
    }
    record.update(more)
    return record


def _said(chain: tail.Chain, planned: list[dict[str, Any]], unread: list[str]) -> None:
    """Keep the entries on the pass and say them as one row: info while all is well, else warn."""
    failed = [
        one for one in planned
        if one["state"] == UNPLANNED or (one.get("rehearsal") or {}).get("verdict") == FAILED
    ]
    detail = "; ".join(f"{one['name']}: {one['message']}" for one in planned)
    if unread:
        # ABSENCE IS NOT READ AS ABSENCE: a waiting run among them was not looked for.
        detail += (
            f"; {len(unread)} run record(s) could not be read, so a run among them "
            f"waiting at the same gate was not looked for: {', '.join(unread)}"
        )
    chain.summary[SUMMARY_KEY] = planned
    if unread:
        chain.summary["owned_gates_unread_runs"] = list(unread)
    chain.note(NOTE, "warn" if failed or unread else "info", detail)


__all__ = [
    "ABORT", "FAILED", "GATES", "MARK", "NOTE", "REHEARSED", "SAME", "SKIPPED", "SUMMARY_KEY",
    "TWIN", "UNPLANNED", "VERBS", "WAITING", "Waiting", "argv_of", "plan_owned", "read",
    "rehearse", "waiting_runs",
]
