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

A GATE LEFT WAITING IS WITHDRAWN ONCE ITS PLAYLIST IS FINISHED ANOTHER WAY
(R-2669). Every run of exactly ``sync mark --job JOB_ID`` or ``sync twins
--job JOB_ID`` waiting unanswered at its gate that this pass did not plan,
its playlist since marked or twinned by another command, or named no more
once both are done, is planned again in place, so the verb itself, reading
the library now, withdraws its offer when it plans nothing and shows its
gate afresh when it still does. Such an entry reads ``withdrawn`` under its
run. A run holding an answer is never planned again here.

ON THE REHEARSAL RULE (U1093): once the twin's gate waits, the step runs
``sync twins --job --rehearse --if-required`` under the same run, on the plan
its gate showed, and when that rehearsed, shows the gate again so its screen
reads the verdict, as the pair step does for ``sync pair`` (U1095). The mark
writes no database and is on no rehearsal rule.

INBOX IS ROTATED THE SAME WAY (U1119): a pass that ends with no landing
waiting at its gate, so after a landing has landed and never beside one, ends
with ``inbox rotate --if-writes`` dispatched under its own run with no answer,
planned again in place while a run of it waits unanswered, rehearsed under
that run with ``--rehearse`` and shown again, its gate ``inbox.rotate.approve``
left waiting. A plan that writes nothing ends with no gate (``same``), and one
left waiting from an earlier pass is withdrawn so. Whoever answers the pass's
gates answers it; nothing here makes it answerable by the app on rekordbox
quit. ``summary["rotate"]`` says what came of it, under the note ``rotate``.

Without ``--pairs`` nothing is dispatched, so an attended pass still names
the commands, which the crate-sync skill runs on their gates.
"""

from __future__ import annotations

import dataclasses
import os
import shlex
from collections.abc import Collection, Mapping, Sequence
from typing import Any

from cratekit.cli import gates, sync_pair_step, tail
from cratekit.core.exit_codes import ExitCode

#: The pass's row, ``sync.land.owned_gates``, and its summary key.
NOTE = "owned_gates"
SUMMARY_KEY = "owned_gates"

#: What each entry's ``verb`` says, and the verb as a run's record names it.
MARK = "mark"
TWIN = "twins"
#: U1119. INBOX's rotation, for no job: its own note and summary key.
ROTATE = "rotate"
VERBS = {MARK: "sync.mark", TWIN: "sync.twins", ROTATE: "inbox.rotate"}
#: Each verb's one gate and the option that answers it writing nothing.
GATES = {MARK: "sync.mark.confirm", TWIN: "sync.twins.approve", ROTATE: "inbox.rotate.approve"}
ABORT = "abort"
#: The rotation's command line, as a run's record keeps it: no empty gate is left.
ROTATE_ARGV = ("inbox", "rotate", "--if-writes")
ROTATE_NOTE = "rotate"
ROTATE_KEY = "rotate"
#: Each verb rehearsed under its waiting run, the words that rehearse it, and
#: what its messages call what it writes: the twin when the rule requires,
#: the rotation always, since every write of it is a change.
REHEARSED_WITH = {TWIN: ("--rehearse", "--if-required"), ROTATE: ("--rehearse",)}
CALLED = {TWIN: "the twin", ROTATE: "the rotation"}

#: ``summary["owned_gates"][n]["state"]``: its gate waits under ``run``; there
#: was nothing to plan, the playlist already marked or twinned; the run left
#: waiting under ``run`` now plans nothing, so its gate was withdrawn
#: (R-2669); it was not planned, ``reason`` and ``message`` say why.
WAITING = "waiting"
SAME = "same"
WITHDRAWN = "withdrawn"
UNPLANNED = sync_pair_step.PAIRS_UNPLANNED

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
    """The command line of ``verb`` for one job, as a run's record keeps it; the rotation's has none."""
    if verb == ROTATE:
        return ROTATE_ARGV
    return ("sync", verb, "--job", job_id)


def waiting_runs(verb: str, job_id: str) -> tuple[list[Waiting], list[str]]:
    """Every run of ``verb`` for ``job_id`` alone waiting at its gate, and every record not read.

    A run naming other jobs, or other arguments, is a person's own and is
    never taken over. A run folder that cannot be listed is named as unread.
    """
    wanted = argv_of(verb, job_id)
    states, unread = _records()
    found: list[Waiting] = []
    for state in states:
        if state.verb != VERBS[verb] or tuple(state.argv or ()) != wanted:
            continue
        waits = gates.waiting(state)
        if waits is not None and waits.gate == GATES[verb]:
            found.append(Waiting(state.run_id, waits.gate, bool(state.decisions)))
    return found, unread


def _records() -> tuple[list[gates.RunState], list[str]]:
    """Every run record in the run folder, and every one not read.

    LISTED, NEVER GLOBBED: a folder that cannot be listed globs as empty, so
    it is named as unread rather than read as holding no run. A folder not
    made yet holds none.
    """
    try:
        names = sorted(os.listdir(gates.run_dir()))
    except FileNotFoundError:
        return [], []
    except OSError as exc:
        return [], [f"the run folder ({type(exc).__name__})"]
    states: list[gates.RunState] = []
    unread: list[str] = []
    for name in names:
        stem, dot, kind = name.rpartition(".")
        if not dot or kind != "json":
            continue
        try:
            states.append(gates.load(stem))
        except Exception:  # noqa: BLE001 - an unread record is said, never skipped
            unread.append(stem)
    return states, unread


def left_waiting(owed: Collection[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[str]]:
    """Each verb and job with a run of exactly that command waiting unanswered at its gate, besides ``owed``.

    The runs a pass, or a person with the same words, left waiting whose
    playlist this pass did not plan (R-2669). A run holding an answer is
    never among them. A record that cannot be read is named as unread.
    """
    # THE OWNED VERBS ALONE: the rotation is planned by :func:`plan_rotate`, for no job.
    forms = {(VERBS[verb], argv_of(verb, "")[:-1]): verb for verb in (MARK, TWIN)}
    states, unread = _records()
    found: list[tuple[str, str]] = []
    for state in states:
        argv = tuple(state.argv or ())
        verb = forms.get((state.verb, argv[:-1]))
        if verb is None or len(argv) != len(argv_of(verb, "")) or (verb, argv[-1]) in owed:
            continue
        waits = gates.waiting(state)
        if waits is None or waits.gate != GATES[verb] or state.decisions:
            continue
        if (verb, argv[-1]) not in found:
            found.append((verb, argv[-1]))
    return found, unread


def plan_owned(chain: tail.Chain, rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Plan each owned whole playlist's mark and twin under their own runs, answering nothing,
    and plan again in place each run left waiting whose playlist is finished another way."""
    planned: list[dict[str, Any]] = []
    unread: list[str] = []
    owed: list[tuple[str, str]] = []
    named: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        job_id = str(row.get("job") or "")
        if not job_id:
            continue
        named[job_id] = row
        for verb, done in ((MARK, row.get("marked")), (TWIN, row.get("paired"))):
            if done:
                continue
            owed.append((verb, job_id))
            record, missed = _plan(chain, verb, job_id)
            unread.extend(one for one in missed if one not in unread)
            planned.append({"playlist": row.get("playlist"), "name": row.get("name"), **record})
    # R-2669. THE RUNS LEFT WAITING THAT NO ROW OWES, planned again in place alone.
    left, missed = left_waiting(owed)
    unread.extend(one for one in missed if one not in unread)
    for verb, job_id in left:
        row = named.get(job_id, {})
        record, missed = _plan(chain, verb, job_id, fresh=False)
        unread.extend(one for one in missed if one not in unread)
        planned.append({"playlist": row.get("playlist"), "name": row.get("name"), **record})
    if planned or unread:
        _said(chain, planned, unread)
    return planned


def _plan(
    chain: tail.Chain, verb: str, job_id: str, *, fresh: bool = True
) -> tuple[dict[str, Any], list[str]]:
    """One verb for one job planned to its gate, in place when a run of it waits unanswered.

    With ``fresh`` False only a run already waiting is planned again, never a new one.
    """
    found, unread = waiting_runs(verb, job_id)
    stale = [one for one in found if one.answered]
    reuse = next((one for one in found if not one.answered), None)
    if reuse is None and not fresh:
        return _record(
            verb, job_id, SAME, message=f"no run of {_command(verb, job_id)} waits unanswered now"
        ), unread
    argv = [*(["--run", reuse.run_id] if reuse is not None else []), *argv_of(verb, job_id)]
    record = read(verb, job_id, *_dispatch(chain, argv))
    if record["state"] == SAME and reuse is not None:
        # R-2669. THE VERB WITHDREW ITS OFFER: the run waits no more.
        record = {
            **record, "state": WITHDRAWN, "run": reuse.run_id, "gate": reuse.gate,
            "message": (
                f"{_command(verb, job_id)} plans nothing now, so run {reuse.run_id} waits no "
                f"more at {reuse.gate}, its offer withdrawn"
            ),
        }
    if record["state"] == WAITING and verb in REHEARSED_WITH:
        record = rehearse(chain, record)
    if stale:
        record = _stale(record, stale, fresh=reuse is None)
    return record, unread


def plan_rotate(chain: tail.Chain) -> dict[str, Any]:
    """INBOX's rotation planned to its gate, in place when a run of it waits unanswered (U1119).

    Kept on the pass under ``summary["rotate"]`` and said as one row: info
    while all is well, a warn row when it could not be planned, its rehearsal
    failed, or a run record could not be read. Never the pass's failure.
    """
    record, unread = _plan(chain, ROTATE, "")
    failed = record["state"] == UNPLANNED or (record.get("rehearsal") or {}).get("verdict") == FAILED
    said = record["message"]
    if unread:
        # ABSENCE IS NOT READ AS ABSENCE: a waiting run among them was not looked for.
        said += (
            f"; {len(unread)} run record(s) could not be read, so a rotation among them "
            f"waiting at its gate was not looked for: {', '.join(unread)}"
        )
        record = {**record, "unread_runs": list(unread)}
    chain.summary[ROTATE_KEY] = record
    chain.note(ROTATE_NOTE, "warn" if failed or unread else "info", said)
    return record


def _command(verb: str, job_id: str) -> str:
    return "crate " + shlex.join(argv_of(verb, job_id))


def _dispatch(chain: tail.Chain, argv: Sequence[str]) -> tuple[int, dict[str, Any]]:
    """Run one command through the pass's dispatcher, said and kept as the pass's commands are."""
    command = "crate " + shlex.join(argv)
    chain.say(sync_pair_step.PAIR, command, command=command)
    chain.summary["commands"].append(["crate", *argv])
    return tail.dispatch(list(argv))


def read(verb: str, job_id: str, code: int, envelope: Mapping[str, Any]) -> dict[str, Any]:
    """What ``sync mark --job`` or ``sync twins --job`` answered, as one entry of the summary."""
    raw = envelope.get("cause")
    cause = raw if isinstance(raw, dict) else None
    gate = GATES[verb]
    command = _command(verb, job_id)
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
    """Rehearse the waiting twin or rotation under its own run, and show its gate again (U1093, U1119).

    The twin with ``--if-required``, so a plan that only adds is answered
    ``skipped`` and copies nothing; the rotation always. One that rehearsed is
    shown again under the run, so the gate's screen, which the app reads,
    carries the verdict it now answers over. A rehearsal that failed is said,
    and the app's Approve is refused.
    """
    run = str(record["run"])
    job_id = str(record["job"])
    verb = str(record["verb"])
    base = argv_of(verb, job_id)
    called = CALLED[verb]
    said, reason, why = sync_pair_step.rehearsal_of(
        *_dispatch(chain, ["--run", run, *base, *REHEARSED_WITH[verb]])
    )
    if said is None:
        # A FAILED REHEARSAL MAY KEEP ITS AREA UNDER THE RUN, refusing every
        # later one there, so the way out named is the abort, never a rehearsal.
        clears = Waiting(run, str(record["gate"]), answered=False).clears
        return {
            **record,
            "rehearsal": {"verdict": FAILED, "reason": reason, "message": why},
            "message": (
                f"{record['message']}; {called} needs a rehearsal the pass could not make "
                f"({reason}: {why}), so an Approve of {record['gate']} is refused; "
                f"{clears} lets the run go, and the next pass plans {called} afresh"
            ),
        }
    if said.get("verdict") == SKIPPED:
        return {
            **record,
            "rehearsal": {"verdict": SKIPPED, "reason": str(said.get("reason") or "adds only")},
        }
    rehearsed = {"verdict": REHEARSED, "rehearsal_run": run, "plan_digest": said.get("plan_digest")}
    # SHOWN AGAIN, so the gate's own screen reads the verdict the app answers over.
    after = read(verb, job_id, *_dispatch(chain, ["--run", run, *base]))
    if after["state"] != WAITING:
        return {
            **after, "rehearsal": rehearsed,
            "message": f"{called} was rehearsed on a copy; then {after['message']}",
        }
    return {**after, "rehearsal": rehearsed, "message": f"{after['message']}; {called} was rehearsed on a copy"}


def _stale(record: dict[str, Any], stale: list[Waiting], *, fresh: bool) -> dict[str, Any]:
    """``record`` naming each earlier run whose answer no longer binds, and how to clear it.

    ``fresh`` when a new run was planned beside it, else a run already waiting was.
    """
    beside = "so it was planned afresh" if fresh else "and was left as it is"
    named = "; ".join(
        f"run {one.run_id} at {one.gate} holds an answer over a plan that has since moved, "
        f"{beside}; {one.clears} clears it"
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
    said = [f"{one['name'] or 'job ' + one['job']}: {one['message']}" for one in planned]
    if unread:
        # ABSENCE IS NOT READ AS ABSENCE: a waiting run among them was not looked for.
        said.append(
            f"{len(unread)} run record(s) could not be read, so a run among them "
            f"waiting at the same gate was not looked for: {', '.join(unread)}"
        )
    detail = "; ".join(said)
    chain.summary[SUMMARY_KEY] = planned
    if unread:
        chain.summary["owned_gates_unread_runs"] = list(unread)
    chain.note(NOTE, "warn" if failed or unread else "info", detail)


__all__ = [
    "ABORT", "FAILED", "GATES", "MARK", "NOTE", "REHEARSED", "ROTATE", "ROTATE_ARGV", "ROTATE_KEY",
    "ROTATE_NOTE", "SAME", "SKIPPED", "SUMMARY_KEY",
    "TWIN", "UNPLANNED", "VERBS", "WAITING", "WITHDRAWN", "Waiting", "argv_of", "left_waiting",
    "plan_owned", "plan_rotate", "read",
    "rehearse", "waiting_runs",
]
