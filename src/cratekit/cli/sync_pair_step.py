"""The pass's pair step (U1089): every marked pair planned last, its gates left waiting.

``crate sync land --pairs``, which the night pass and the menu bar app's Sync
give, ends with this step once the pass has reached its end, nothing to land
or the landing's gate: ``sync pair`` for every marked pair is dispatched under
its own run with no answer and stops at ``sync.pair.rekordbox``. Nothing is
answered here, no hold is released (``sync release`` is never run), and how
the pass ends is unchanged; ``summary["pairs"]`` says what came of it, and a
pair step that could not plan is a row of its own, never the pass's failure.

A pair run already waiting at a pair gate with no answer is planned again in
place, by ``--run``, so a pass never stacks a second waiting run and its
screen is the lists as they stand. One answered in part is left as it is and
named, since its other answer is a person's to give.

A fresh pass also takes the downloads ``sync pair`` queued, an ``intake
playlist`` job from :data:`cratekit.sync.pair_model.PAIR_SOURCE` under no run,
as it takes the account mirror's (U227): :func:`pair_download` says which.
"""

from __future__ import annotations

import dataclasses
import shlex
from collections.abc import Mapping
from typing import Any

from cratekit.cli import gates, tail
from cratekit.core import jobs
from cratekit.core.exit_codes import ExitCode
from cratekit.sync.pair_model import (
    ACCOUNT_GATE,
    INTAKE_HANDLER,
    LEFT_OUT,
    ON_HOLD,
    ON_HOLD_ACTION,
    PAIR_SOURCE,
    REKORDBOX_GATE,
)
from cratekit.sync.pair_screen import CALLS_FACT, LEFT_OUT_FACT, PAIRS_FACT, WAITING_FACT

#: The pass's step, after the landing's, in ``sync_land.PAIRED_STEPS``.
PAIR = "pair"
#: The flag that asks for it.
FLAG = "--pairs"
#: The pass's summary key, and the one its fresh pass names the pair downloads it took under.
SUMMARY_KEY = "pairs"
TAKEN_KEY = "pair_downloads_taken"

#: ``summary["pairs"]["state"]``: a pair gate waits under ``run``; an earlier
#: pair run waits answered in part; every pair is already the same list (or
#: none is paired); the pairs were not planned, ``reason`` and ``message`` say why.
PAIRS_WAITING = "waiting"
PAIRS_ANSWERED = "answered-in-part"
PAIRS_SAME = "same"
PAIRS_UNPLANNED = "not-planned"

#: The verb the step runs, as a run's record names it.
PAIR_VERB = "sync.pair"
PAIR_ARGV = ("sync", "pair")
GATES = (REKORDBOX_GATE, ACCOUNT_GATE)
#: The warnings of a plan with nothing to write, whose message the step keeps.
_SAID = ("sync-pair-same", "sync-pair-nothing")
_LEFT_OUT = LEFT_OUT
_ON_HOLD = ON_HOLD
#: The backup acknowledgment's refusal, which the night never mints.
_ACK = "backup-acknowledgment-missing"


@dataclasses.dataclass(frozen=True)
class OpenRun:
    """A pair run waiting at one of the pair gates."""

    run_id: str
    gate: str
    answered: bool


def open_pair_run() -> tuple[OpenRun | None, list[str]]:
    """The newest pair run waiting at a pair gate, and every run record that could not be read."""
    try:
        records = sorted(gates.run_dir().glob("*.json"))
    except OSError:
        records = []
    found: list[tuple[Any, str, str, bool]] = []
    unreadable: list[str] = []
    for path in records:
        try:
            state = gates.load(path.stem)
        except Exception:  # noqa: BLE001 - an unread record is said, never skipped
            unreadable.append(path.stem)
            continue
        if state.verb != PAIR_VERB:
            continue
        waits = gates.waiting(state)
        if waits is None or waits.gate not in GATES:
            continue
        found.append((gates.idle_since(state, path), state.run_id, waits.gate, bool(state.decisions)))
    if not found:
        return None, unreadable
    _when, run_id, gate, answered = max(found)
    return OpenRun(run_id, gate, answered), unreadable


def pair_download(job: jobs.Job) -> bool:
    """Whether ``job`` is a download ``sync pair`` queued (its ``intake playlist`` job)."""
    return job.handler_key == INTAKE_HANDLER and (job.payload or {}).get("source_id") == PAIR_SOURCE


def plan_pairs(chain: tail.Chain) -> dict[str, Any]:
    """Plan every marked pair under its own run, answering nothing; record and answer what came of it."""
    found, unreadable = open_pair_run()
    if found is not None and found.answered:
        record = _record(
            PAIRS_ANSWERED,
            None,
            run=found.run_id,
            gate=found.gate,
            message=(
                f"pair run {found.run_id} waits at {found.gate}, answered in part, so it is "
                f"left as it is and no pair is planned again; answer its other gate, "
                f"or retire the run, and the next pass plans the pairs afresh"
            ),
        )
        return _said(chain, record, "info", unreadable)
    argv = [*(["--run", found.run_id] if found is not None else []), *PAIR_ARGV]
    command = "crate " + shlex.join(argv)
    chain.say(PAIR, command, command=command)
    chain.summary["commands"].append(["crate", *argv])
    code, envelope = tail.dispatch(argv)
    record = read(code, envelope)
    status = "warn" if record["state"] == PAIRS_UNPLANNED and record["reason"] != _ACK else "info"
    return _said(chain, record, status, unreadable)


def read(code: int, envelope: Mapping[str, Any]) -> dict[str, Any]:
    """What ``sync pair`` answered, as the pass's ``summary["pairs"]``."""
    raw = envelope.get("cause")
    cause = raw if isinstance(raw, dict) else None
    if cause is None:
        if code == int(ExitCode.OK) and envelope.get("outcome") in ("ok", "no_op"):
            warned = [w for w in envelope.get("warnings") or () if isinstance(w, dict)]
            said = [str(w.get("message")) for w in warned if w.get("code") in _SAID]
            # The pairs left for the next sync, and the holds by name, are said in
            # the verb's own warnings; the holds are counted off its items.
            left = [str(w.get("message")) for w in warned if w.get("code") == _LEFT_OUT]
            holds = [str(w.get("message")) for w in warned if w.get("code") == _ON_HOLD]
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
    if cause.get("reason") == "decision-required" and gate in GATES:
        shown = detail.get("shown") if isinstance(detail.get("shown"), dict) else {}
        rows = [row for row in shown.get(PAIRS_FACT) or () if isinstance(row, dict)]
        counted = shown.get(WAITING_FACT)
        waiting = counted if isinstance(counted, int) else sum(1 for row in rows if row.get("writes"))
        run_id = str(detail.get("run_id") or "") or None
        held = [
            {"pair": str(row.get("rekordbox") or row.get("account") or row.get("pair")),
             "count": row["on_hold"]}
            for row in rows
            if isinstance(row.get("on_hold"), int) and row["on_hold"] > 0
        ]
        left = shown.get(LEFT_OUT_FACT)
        calls = shown.get(CALLS_FACT)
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


def _holds_of(data: Any) -> list[dict[str, Any]]:
    """Each pair holding tracks for the author's choice and its count, off a plan's items."""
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
    "FLAG", "GATES", "PAIR", "PAIRS_ANSWERED", "PAIRS_SAME", "PAIRS_UNPLANNED", "PAIRS_WAITING",
    "PAIR_ARGV", "PAIR_VERB", "SUMMARY_KEY", "TAKEN_KEY", "OpenRun", "open_pair_run",
    "pair_download", "plan_pairs", "read",
]
