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

A TWIN'S MOVE IS PLANNED THE SAME WAY (U1204), just before the rotation and
only while ``outbound.twin_homes`` maps a folder or ``outbound.twin_name_homes`` a
word (U1219): ``sync twins --moves`` under
its own run, rehearsed under it and left waiting at ``sync.twins.approve``, or
no gate when no twin's home changed. Beside a landing waiting at its gate none
is planned, since that landing may make the same folders. ``summary["twin_moves"]``
says what came of it, under the note ``twin_moves``.

THE SETS ARE ARCHIVED THE SAME WAY (U1202): after the rotation, ``organize
--only sets --if-writes`` is dispatched under its own run with no answer and
left waiting at ``organize.account.apply``, so a set playlist whose tracks the
library holds leaves the account's root with no step to remember. It asks no
rehearsal, writing the account alone. Never beside a waiting landing, whose
tracks are what a set waits for. ``summary["sets"]`` says what came of it, with
each set still waiting and what it lacks, under the note ``sets``.

THE ACCOUNT MIRROR IS PLANNED LAST (U1159): after the rotation, so after
every database write the pass itself makes, ``organize --only mirror
--if-writes`` is dispatched under its own run with no answer and left waiting
at ``organize.account.apply``, so the account's INBOX, genre tree, Favorites
and WIP folders follow rekordbox's with no step to remember. A run of it
waiting unanswered is planned again in place, withdrawn when it plans nothing;
while any other run of ``organize`` but the pass's own set archive waits at
that gate, or one of the pass's own mirrors holds an answer, none is planned beside it, so two waiting mirror runs
never stand at once. It is an account step alone, so nothing is rehearsed.
Its call spend is named on the row. It is dispatched under a ceiling scope of
its own beside the pass's (R-2813), with a count of its own, since a nested
command spends the scope it runs in and a whole mirror plan would otherwise
have only what the pass left. Its ceiling is ``[provider] mirror_calls``,
or ``[provider] calls_per_command`` when that is configured higher, held to
the hour's budget, or the pass's ``--calls`` when one was given (R-2817),
named on the row; the hour's line and the night's budget are the
pass's and still bound it. Under a night pass the pass's own work is held to
one command's ceiling, but the mirror's own scope runs under what was left of
the night's budget as the firing began (R-2826), so it reaches its own
ceiling and never the night's remainder. A plan the hour's line, the night's
budget or its own ceiling stops is a warn row naming when it can run; one its
own ceiling stopped is recorded (``sync_mirror_stop``), and the next pass at a
ceiling no higher plans nothing and says so, until a plan reaches its gate or
has nothing to write. The calls of the last whole plan are recorded beside
it, and under a night line too small for them, its own ceiling held to the
night's hour or the night's remainder below them, the mirror is not planned
and spends nothing, a warn row saying when it runs. ``summary["mirror"]`` says what
came of it, with each planned folder's counts, under the note ``mirror``.
Answering it after the rotation or another write applies the plan its gate
showed (R-1031); the next pass's mirror plans what moved since.

Without ``--pairs`` nothing is dispatched, so an attended pass still names
the commands, which the crate-sync skill runs on their gates.
"""

from __future__ import annotations

import dataclasses
import os
import shlex
import time
from collections.abc import Collection, Mapping, Sequence
from typing import Any

from cratekit.cli import gates, sync_mirror_stop, sync_pair_step, tail
from cratekit.core import provider_gate
from cratekit.core.exit_codes import ExitCode

#: The pass's row, ``sync.land.owned_gates``, and its summary key.
NOTE = "owned_gates"
SUMMARY_KEY = "owned_gates"

#: What each entry's ``verb`` says, and the verb as a run's record names it.
MARK = "mark"
TWIN = "twins"
#: U1119. INBOX's rotation, for no job: its own note and summary key.
ROTATE = "rotate"
#: U1159. The account mirror, for no job: its own note and summary key.
MIRROR = "mirror"
#: U1204. The twins whose home changed, for no job: its own note and summary key.
MOVES = "twin_moves"
#: U1202. The set archive, for no job: its own note and summary key.
SETS = "sets"
VERBS = {
    MARK: "sync.mark", TWIN: "sync.twins", MOVES: "sync.twins", ROTATE: "inbox.rotate",
    MIRROR: "organize", SETS: "organize",
}
#: Each verb's one gate and the option that answers it writing nothing.
GATES = {
    MARK: "sync.mark.confirm", TWIN: "sync.twins.approve", MOVES: "sync.twins.approve",
    ROTATE: "inbox.rotate.approve",
    # ``organize_cli.ACCOUNT_GATE``, named here so this layer imports no module's verb.
    MIRROR: "organize.account.apply", SETS: "organize.account.apply",
}
ABORT = "abort"
#: U1172. The warning ``sync twins`` names each twin it leaves unmade by, why
#: beside it (``twins_cli.LEFT``, named here so this layer imports no module's verb).
TWINS_LEFT = "sync-twins-left"
#: U1204. The warnings ``sync twins --moves`` names what it did not move by: a
#: twin it left, and a mapped folder the account does not hold.
MOVES_LEFT = ("sync-twins-not-moved", "sync-twins-folder-absent")
#: The moves' command line, as a run's record keeps it.
MOVES_ARGV = ("sync", "twins", "--moves")
MOVES_NOTE = "twin_moves"
MOVES_KEY = "twin_moves"
#: The rotation's command line, as a run's record keeps it: no empty gate is left.
ROTATE_ARGV = ("inbox", "rotate", "--if-writes")
ROTATE_NOTE = "rotate"
ROTATE_KEY = "rotate"
#: The mirror's command line, as a run's record keeps it: no empty gate is left.
MIRROR_ARGV = ("organize", "--only", "mirror", "--if-writes")
MIRROR_NOTE = "mirror"
MIRROR_KEY = "mirror"
#: The set archive's command line, as a run's record keeps it: no empty gate is left.
SETS_ARGV = ("organize", "--only", "sets", "--if-writes")
SETS_NOTE = "sets"
SETS_KEY = "sets"
#: The kinds its steps' keys start with: one per set, or the one that says why there is none.
SETS_KINDS = ("archive", "sets")
#: ``reason`` of a mirror not planned since another run of it waits at its gate.
MIRROR_HELD = "mirror-run-waiting"
#: R-2817. ``reason`` of a mirror not planned since its last plan stopped at a
#: ceiling no lower than the one it would run under now.
MIRROR_STOPPED = "mirror-stopped-at-ceiling"
#: R-2826. ``reason`` of a mirror not planned since the night's line has fewer
#: calls left than its last whole plan spent.
MIRROR_NIGHT_SHORT = "mirror-night-too-small"
#: R-2817. The configuration key naming the mirror's own ceiling, and one
#: command's, which holds it when configured higher.
MIRROR_CALLS_KEY = "[provider] mirror_calls"
COMMAND_CALLS_KEY = "[provider] calls_per_command"
#: The account area and the mirror's step kind, as ``organize``'s summary names them.
ACCOUNT_AREA = "account"
MIRROR_KIND = "mirror"
#: The step the mirror lists INBOX under when INBOX cannot be read
#: (``organize_cli.INBOX_UNREAD_STEP``), and the reason the row gives it.
INBOX_UNREAD_STEP = "mirror:inbox"
INBOX_UNREAD = "inbox-unread"
#: Each verb rehearsed under its waiting run, the words that rehearse it, and
#: what its messages call what it writes: the twin when the rule requires,
#: the rotation always, since every write of it is a change.
REHEARSED_WITH = {
    TWIN: ("--rehearse", "--if-required"), MOVES: ("--rehearse", "--if-required"),
    ROTATE: ("--rehearse",),
}
CALLED = {TWIN: "the twin", MOVES: "the move", ROTATE: "the rotation"}

#: ``summary["owned_gates"][n]["state"]``: its gate waits under ``run``; there
#: was nothing to plan, the playlist already marked or twinned; the run left
#: waiting under ``run`` now plans nothing, so its gate was withdrawn
#: (R-2669); it was not planned, ``reason`` and ``message`` say why.
WAITING = "waiting"
SAME = "same"
WITHDRAWN = "withdrawn"
UNPLANNED = sync_pair_step.PAIRS_UNPLANNED
#: U1204. The twins' moves alone: put off while an owned playlist's twin waits.
HELD = "held"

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
    if verb == MOVES:
        return MOVES_ARGV
    if verb == MIRROR:
        return MIRROR_ARGV
    if verb == SETS:
        return SETS_ARGV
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
    chain: tail.Chain, verb: str, job_id: str, *, fresh: bool = True, reader: Any = None
) -> tuple[dict[str, Any], list[str]]:
    """One verb for one job planned to its gate, in place when a run of it waits unanswered.

    With ``fresh`` False only a run already waiting is planned again, never a
    new one. ``reader`` reads the verb's answer, :func:`read` by default.
    """
    found, unread = waiting_runs(verb, job_id)
    stale = [one for one in found if one.answered]
    reuse = next((one for one in found if not one.answered), None)
    if reuse is None and not fresh:
        return _record(
            verb, job_id, SAME, message=f"no run of {_command(verb, job_id)} waits unanswered now"
        ), unread
    argv = [*(["--run", reuse.run_id] if reuse is not None else []), *argv_of(verb, job_id)]
    record = (reader or read)(verb, job_id, *_dispatch(chain, argv))
    if record["state"] == SAME and reuse is not None:
        # R-2669. THE VERB WITHDREW ITS OFFER: the run waits no more.
        record = {
            **record, "state": WITHDRAWN, "run": reuse.run_id, "gate": reuse.gate,
            "message": (
                f"{_command(verb, job_id)} plans nothing now, so run {reuse.run_id} waits no "
                f"more at {reuse.gate}, its offer withdrawn"
                # U1172. A TWIN LEFT UNMADE SAYS WHY, as the line it replaces did.
                + (f": {record['left']}" if record.get("left") else "")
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
    return _plan_alone(chain, ROTATE, ROTATE_NOTE, ROTATE_KEY, "a rotation")


def plan_twin_moves(chain: tail.Chain) -> dict[str, Any]:
    """The twins whose home changed planned to their gate, as :func:`plan_rotate` plans INBOX's rotation (U1204).

    A warn row too while a twin could not move or a mapped folder is not on
    the account, which the row names. None is planned while a twin of an owned
    whole playlist waits, as beside a landing: it may make the same folders, so
    the second of the two answered would refuse as stale. The next pass plans it.
    """
    twins_waiting = [
        str(one.get("run")) for one in chain.summary.get(SUMMARY_KEY) or ()
        if one.get("verb") == TWIN and one.get("state") == WAITING
    ]
    if twins_waiting:
        record = _record(
            MOVES, "", HELD, message=(
                f"no move of twins is planned while {len(twins_waiting)} twin(s) wait to be "
                f"made under run {', '.join(twins_waiting)}, which may make the same folders; "
                f"the next pass plans it once they are answered"
            ),
        )
        chain.summary[MOVES_KEY] = record
        chain.note(MOVES_NOTE, "info", record["message"])
        return record
    return _plan_alone(chain, MOVES, MOVES_NOTE, MOVES_KEY, "a move of twins")


def plan_sets(chain: tail.Chain) -> dict[str, Any]:
    """The set archive planned to its gate, in place when a run of it waits unanswered (U1202).

    Kept on the pass under ``summary["sets"]`` and said as one row: info while
    all is well, a warn row when it could not be planned, a set could not be
    read, or a run record could not be. Never the pass's failure.
    """
    return _plan_alone(chain, SETS, SETS_NOTE, SETS_KEY, "a set archive", reader=read_sets)


def _plan_alone(
    chain: tail.Chain, verb: str, note: str, key: str, called: str, *, reader: Any = None
) -> dict[str, Any]:
    """One verb of no job planned to its gate, kept under ``key`` and said as one row."""
    record, unread = _plan(chain, verb, "", reader=reader)
    if verb == SETS and record["state"] == UNPLANNED:
        # A PLAN THAT COULD NOT READ WITHDREW NOTHING, so its run is named, never a second made.
        record = _still_waiting(record, verb)
    failed = record["state"] == UNPLANNED or (record.get("rehearsal") or {}).get("verdict") == FAILED
    said = record["message"]
    if unread:
        # ABSENCE IS NOT READ AS ABSENCE: a waiting run among them was not looked for.
        said += (
            f"; {len(unread)} run record(s) could not be read, so {called} among them "
            f"waiting at its gate was not looked for: {', '.join(unread)}"
        )
        record = {**record, "unread_runs": list(unread)}
    chain.summary[key] = record
    # A TWIN LEFT IS A WARNING; a set left is one still waiting for its tracks.
    left = record.get("refused") or (verb == MOVES and record.get("left"))
    chain.note(note, "warn" if failed or unread or left else "info", said)
    return record


def mirror_held() -> tuple[list[tuple[Waiting, str]], list[str]]:
    """Every run of ``organize`` waiting at the account gate the pass may not plan in place (U1159).

    A run of any other command line, a person's own; one of the pass's own
    holding an answer that no longer binds its offer; or every run of the
    pass's own when more than one waits, which planning one in place would
    leave beside it. The pass plans no mirror while any is held, so it never
    stands a second waiting run beside one. The pass's own set archive waits at
    the same gate (U1202) and is no mirror, so it holds nothing back. A run whose answer still binds
    its offer waits no more by :func:`gates.waiting`, whether or not its
    continue ran, and is not seen here (U1159's record names it a residual).
    """
    states, unread = _records()
    held: list[tuple[Waiting, str]] = []
    ours: list[Waiting] = []
    for state in states:
        if state.verb != VERBS[MIRROR]:
            continue
        waits = gates.waiting(state)
        if waits is None or waits.gate != GATES[MIRROR] or tuple(state.argv or ()) == SETS_ARGV:
            continue
        one = Waiting(state.run_id, waits.gate, bool(state.decisions))
        if one.answered:
            held.append((one, "holding an answer over a plan that has since moved"))
        elif tuple(state.argv or ()) != MIRROR_ARGV:
            held.append((one, "another command's"))
        else:
            ours.append(one)
    if len(ours) > 1:
        held.extend((one, "one of several of the pass's own") for one in ours)
    return held, unread


def plan_mirror(
    chain: tail.Chain, settings: provider_gate.GateSettings | None = None
) -> dict[str, Any]:
    """The account mirror planned to its gate, in place when a run of it waits unanswered (U1159).

    Kept on the pass under ``summary["mirror"]`` and said as one row: info
    while all is well, a warn row when it could not be planned, a folder of it
    was refused, another run of the mirror waits, or a run record could not be
    read. The calls its plan spent are named on the row. Never the pass's failure.
    Dispatched under a ceiling scope of its own (R-2813) at the higher of
    ``[provider] mirror_calls`` and ``calls_per_command``, held to the hour's
    budget, or at the pass's ``--calls`` (R-2817), named on the row, never what the pass left of its own;
    ``settings`` are the gate's, off the configuration. A plan its last pass
    saw stop at a ceiling no lower is not planned again, nor one under a night
    line too small for its last whole plan, its ceiling held to the night's hour
    or the night's remainder below that plan's calls (R-2826).
    """
    settings = settings or provider_gate.GateSettings()
    before = provider_gate.process_spend()
    ceiling: dict[str, Any] = {}
    notes: list[str] = []
    held, unread = mirror_held()
    if held:
        named = "; ".join(
            f"run {one.run_id} waits at {one.gate}, {why}, which {one.clears} clears"
            for one, why in held
        )
        record = _record(
            MIRROR, "", UNPLANNED, reason=MIRROR_HELD,
            message=f"{_command(MIRROR, '')} was not planned, so no second mirror stands beside: {named}",
        )
    else:
        # R-2813. A SCOPE OF ITS OWN: nested in the pass's, the plan would have
        # only what the pass's download and steps left of one ceiling. R-2817:
        # at the mirror's own number, never under one command's configured
        # ceiling, which it had before, and NEVER PAST THE HOUR'S BUDGET.
        wanted, key = max(
            (settings.mirror_calls, MIRROR_CALLS_KEY),
            (settings.calls_per_command, COMMAND_CALLS_KEY),
            key=lambda one: one[0],
        )
        own = min(wanted, provider_gate.hourly(settings))
        with provider_gate.own_scope(own, key=key) as scope:
            ceiling = {
                "ceiling": provider_gate.ceiling(settings),
                "ceiling_raised": scope.raised is not None,
                # None when a --calls the pass was run with set it.
                "ceiling_key": None if scope.raised is not None else key,
                "ceiling_held_to_hour": scope.raised is None and own < wanted,
            }
            stop, why = sync_mirror_stop.read()
            if why:
                # ABSENCE IS NOT READ AS ABSENCE: planned, and said.
                notes.append(f"its last stop could not be read, so it was planned: {why}")
            short, unread_night = _night_short(scope.night, ceiling)
            notes.extend(unread_night)
            if stop is not None and stop.blocks(ceiling["ceiling"]):
                record, missed = _stopped_before(stop, ceiling["ceiling"]), []
            elif short is not None:
                record, missed = short, []
            else:
                record, missed = _plan(chain, MIRROR, "", reader=read_mirror)
        unread.extend(one for one in missed if one not in unread)
        if record["state"] == UNPLANNED:
            record = _still_waiting(record)
    spent = provider_gate.process_spend().since(before)
    record = {**record, **ceiling, "calls": spent.calls, "rate_limited": spent.rate_limited}
    if ceiling:
        notes.extend(_keep_stop(record, ceiling["ceiling"], spent.calls))
    said = f"{record['message']}; {spent.calls} call(s) to the streaming provider"
    if ceiling:
        said += f", under {_ceiling_said(ceiling)}"
    for note in notes:
        said += f"; {note}"
    if unread:
        # ABSENCE IS NOT READ AS ABSENCE: a waiting run among them was not looked for.
        said += (
            f"; {len(unread)} run record(s) could not be read, so a mirror among them "
            f"waiting at its gate was not looked for: {', '.join(unread)}"
        )
        record = {**record, "unread_runs": list(unread)}
    warn = record["state"] == UNPLANNED or bool(record.get("refused")) or bool(unread) or bool(notes)
    chain.summary[MIRROR_KEY] = record
    chain.note(MIRROR_NOTE, "warn" if warn else "info", said)
    return record


def _reasons(record: Mapping[str, Any]) -> set[str]:
    """Every reason a mirror record names, its own and each refused folder's."""
    return {str(record.get("reason"))} | {str(one.get("reason")) for one in record.get("refused") or ()}


def _night_short(
    line: provider_gate.Night | None, ceiling: Mapping[str, Any]
) -> tuple[dict[str, Any] | None, list[str]]:
    """The mirror not planned under a night ``line`` too small for its last whole
    plan (R-2826), else None; and what could not be read.

    Too small is either of two: its own ``ceiling`` under the night, held to the
    night's hour, below the plan's calls, which no firing can then finish; or
    fewer calls left of the night's line than the plan's. Outside a night
    nothing is asked. A record or a gate total that cannot be read is said and
    the mirror is planned, the night's line still bounding it.
    """
    if line is None:
        return None, []
    whole, why = sync_mirror_stop.read_whole()
    if why:
        # ABSENCE IS NOT READ AS ABSENCE: planned, and said.
        return None, [f"its last whole plan could not be read, so it was planned: {why}"]
    if whole is None:
        return None, []
    last = {"calls": whole.calls, "at": whole.at}
    if ceiling["ceiling"] < whole.calls:
        return _record(
            MIRROR, "", UNPLANNED, reason=MIRROR_NIGHT_SHORT, last_whole=last,
            message=(
                f"{_command(MIRROR, '')} was not planned: under the night pass it runs under "
                f"{_ceiling_said(ceiling)}, fewer than the {whole.calls} its last whole plan "
                f"spent at {whole.at}, so no night firing can finish it; the attended pass or "
                f"the menu bar app's Sync plans it, or a night firing once [provider] "
                f"night_calls_per_hour, [provider] calls_per_hour and its own ceiling are "
                f"all at least {whole.calls}"
            ),
        ), []
    total = provider_gate.read_spend()
    if total is None:
        return None, [
            "the provider gate's running total could not be read, so whether the night's "
            "line holds a whole plan is not known and it was planned"
        ]
    left = max(0, line.start + line.budget - total.calls)
    if left >= whole.calls:
        return None, []
    return _record(
        MIRROR, "", UNPLANNED, reason=MIRROR_NIGHT_SHORT, night_left=left, last_whole=last,
        message=(
            f"{_command(MIRROR, '')} was not planned: the night's line has {left} call(s) left "
            f"of [provider] night_calls, fewer than the {whole.calls} its last whole plan spent "
            f"at {whole.at}, so it would spend them and stop with nothing kept; the next night "
            f"firing with room plans it, or the attended pass, or the menu bar app's Sync"
        ),
    ), []


def _stopped_before(stop: sync_mirror_stop.Stop, ceiling: int) -> dict[str, Any]:
    """The mirror not planned, since its last plan stopped at a ceiling no lower (R-2817)."""
    return _record(
        MIRROR, "", UNPLANNED, reason=MIRROR_STOPPED,
        last_stop={"ceiling": stop.ceiling, "calls": stop.calls, "at": stop.at},
        message=(
            f"{_command(MIRROR, '')} was not planned: its last plan, at {stop.at}, stopped at "
            f"its own call ceiling of {stop.ceiling} call(s) after {stop.calls}, and its ceiling "
            f"now is {ceiling}, so it would spend them again and stop with nothing kept; "
            f"{_past(stop.ceiling)}"
        ),
    )


def _past(stopped: int) -> str:
    """How a ceiling is raised past ``stopped``, whichever key sets it (R-2817 round two)."""
    return (
        f"the next pass plans it once its ceiling is above {stopped}: raise {MIRROR_CALLS_KEY} "
        f"above {stopped}, and [provider] calls_per_hour above it where the hour's budget "
        f"holds it, or run the pass with a --calls above {stopped}"
    )


def _keep_stop(record: Mapping[str, Any], ceiling: int, calls: int) -> list[str]:
    """Record a plan its own ceiling stopped, clear one a plan finished; what went wrong (R-2817).

    A plan with a folder its ceiling refused did not finish, even if the rest
    waits at its gate, so it is recorded. A plan skipped, or one the hour's
    line or the night's stopped, says nothing of whether the ceiling holds a
    whole plan, so it leaves the record as it was. A finished plan with no
    folder refused is the last whole plan, its calls kept (R-2826).
    """
    stamp = provider_gate.iso(time.time())
    if provider_gate.CEILING in _reasons(record):
        trouble = sync_mirror_stop.record(sync_mirror_stop.Stop(ceiling=ceiling, calls=calls, at=stamp))
        what = "so the next pass plans it again"
    elif record.get("state") in (WAITING, SAME, WITHDRAWN):
        trouble = sync_mirror_stop.clear()
        what = "so the next pass at the same ceiling plans nothing"
        if not record.get("refused"):
            kept = sync_mirror_stop.record_whole(sync_mirror_stop.Whole(calls=calls, at=stamp))
            if kept:
                said = f"its last whole plan was not kept, so a night line too small for it plans it: {kept}"
                return [*_kept(trouble, what), said]
    else:
        return []
    return _kept(trouble, what)


def _kept(trouble: str | None, what: str) -> list[str]:
    return [f"its stop was not kept, {what}: {trouble}"] if trouble else []


def _still_waiting(record: dict[str, Any], verb: str = MIRROR) -> dict[str, Any]:
    """``record`` naming the pass's own run of ``verb`` still waiting with the plan it showed before."""
    found, _unread = waiting_runs(verb, "")
    left = [one for one in found if not one.answered]
    if not left:
        return record
    named = ", ".join(one.run_id for one in left)
    # THE MIRROR'S PLAN IS FROZEN ON ITS RUN (R-1031); any other is planned again by its continue.
    then = (
        "which an answer applies as shown" if verb == MIRROR
        else "so plan it again under that run once it can be read, before answering it"
    )
    return {
        **record, "run": left[0].run_id, "gate": left[0].gate,
        "message": (
            f"{record['message']}; run {named} still waits at {left[0].gate} with the plan it "
            f"showed before, {then}"
        ),
    }


def read_mirror(verb: str, job_id: str, code: int, envelope: Mapping[str, Any]) -> dict[str, Any]:
    """What ``organize --only mirror --if-writes`` answered, as the pass's mirror entry (U1159)."""
    raw = envelope.get("cause")
    cause = raw if isinstance(raw, dict) else None
    command = _command(verb, job_id)
    steps = _mirror_steps(envelope, cause)
    refused = [
        {"step": str(one.get("step")), "reason": str(one.get("reason") or "unknown"),
         "message": str(one.get("detail") or "")}
        for one in steps if one.get("state") == "refused"
    ]
    # INBOX UNREAD IS LISTED, NEVER REFUSED, by the mirror: not nothing to write.
    refused.extend(
        {"step": INBOX_UNREAD_STEP, "reason": INBOX_UNREAD, "message": str(one.get("detail") or "")}
        for one in steps if one.get("step") == INBOX_UNREAD_STEP and one.get("state") == "listed"
    )
    if cause is None and code == int(ExitCode.OK) and envelope.get("outcome") in ("ok", "no_op"):
        if not refused:
            return _record(verb, job_id, SAME, message=f"{command} had nothing to write, so no gate waits")
        first = refused[0]
        return _record(
            verb, job_id, UNPLANNED, reason=first["reason"], refused=refused,
            message=f"{command} was not planned: " + "; ".join(_refusal(one) for one in refused),
        )
    if cause is None:
        return _record(
            verb, job_id, UNPLANNED, reason="unreadable",
            message=f"{command} exited {code} with no envelope the pass could read",
        )
    detail = cause.get("detail") if isinstance(cause.get("detail"), dict) else {}
    if cause.get("reason") == tail.GATE_STOP and detail.get("gate") == GATES[verb]:
        run_id = str(detail.get("run_id") or "") or None
        folders = [one for one in (_counted(step) for step in steps) if one is not None]
        said = "; ".join(_counts_said(one) for one in folders) or "no folder counted"
        if refused:
            said += "; refused, so not on the gate: " + "; ".join(_refusal(one) for one in refused)
        return _record(
            verb, job_id, WAITING, run=run_id, gate=GATES[verb], folders=folders, refused=refused,
            message=(
                f"{command} waits at {GATES[verb]} under run {run_id}, nothing answered: {said}; "
                f"Approve it in the menu bar app's approval window, or answer it as the "
                f"crate-sync skill says"
            ),
        )
    reason = str(cause.get("reason") or "unknown")
    return _record(
        verb, job_id, UNPLANNED, reason=reason,
        message=f"{command} was not planned: " + _refusal(
            {"step": "", "reason": reason, "message": str(cause.get("message") or "")}),
    )


def read_sets(verb: str, job_id: str, code: int, envelope: Mapping[str, Any]) -> dict[str, Any]:
    """What ``organize --only sets --if-writes`` answered, as the pass's sets entry (U1202)."""
    raw = envelope.get("cause")
    steps = _mirror_steps(envelope, raw if isinstance(raw, dict) else None, SETS_KINDS)
    record = read(verb, job_id, code, envelope)
    # A STEP THAT CARRIES A REASON WAS NOT READ, waiting or refused alike.
    refused = [
        {"step": str(one.get("step")), "reason": str(one["reason"]), "message": str(one.get("detail") or "")}
        for one in steps if one.get("reason")
    ]
    left = [
        {"step": str(one.get("step")), "counts": dict(one.get("counts") or {}),
         "message": str(one.get("detail") or "")}
        for one in steps if one.get("state") == "listed" and not one.get("reason")
    ]
    said = record["message"]
    if refused and record["state"] == SAME:
        # NOT NOTHING TO WRITE, and the verb withdrew no offer over it.
        record = {**record, "state": UNPLANNED, "reason": refused[0]["reason"]}
        said = f"{_command(verb, job_id)} could not read every set, so it asked no question"
    planned = [str(one.get("step")).partition(":")[2] for one in steps if one.get("state") == "planned"]
    if planned and record["state"] == WAITING:
        said += f"; to file: {', '.join(planned)}"
    if left:
        said += "; not filed yet: " + "; ".join(_set_left(one) for one in left)
    if refused:
        named = ", ".join(one["step"].partition(":")[2] or one["step"] for one in refused)
        said += f"; not read whole: {named}: {refused[0]['message']}"
    return {**record, "sets": planned, "left": left, "refused": refused, "message": said}


def _set_left(one: Mapping[str, Any]) -> str:
    """One waiting set in a few words; the entry's ``message`` names each track it lacks."""
    name = one["step"].partition(":")[2] or one["step"]
    counts = one["counts"]
    if not counts:
        return name
    return f"{name} (the library holds {counts.get('held')} of {counts.get('listed')}, lacks {counts.get('lacks')})"


def _mirror_steps(
    envelope: Mapping[str, Any], cause: Mapping[str, Any] | None, kinds: Sequence[str] = (MIRROR_KIND,)
) -> list[Mapping[str, Any]]:
    """The account area's steps of ``kinds``, the mirror's by default, off the gate's screen or the summary."""
    if cause is not None:
        detail = cause.get("detail") if isinstance(cause.get("detail"), dict) else {}
        shown = detail.get("shown") if isinstance(detail.get("shown"), dict) else {}
        items = shown.get("items")
    else:
        data = envelope.get("data") if isinstance(envelope.get("data"), dict) else {}
        summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
        areas = summary.get("areas") if isinstance(summary.get("areas"), dict) else {}
        area = areas.get(ACCOUNT_AREA) if isinstance(areas.get(ACCOUNT_AREA), dict) else {}
        items = area.get("steps")
    return [
        one for one in (items if isinstance(items, list) else ())
        if isinstance(one, dict) and str(one.get("step") or "").split(":")[0] in kinds
    ]


def _counted(step: Mapping[str, Any]) -> dict[str, Any] | None:
    """One planned folder's counts as the row names them, None for a folder with nothing to write."""
    if step.get("state") != "planned":
        return None
    counts = step.get("counts") if isinstance(step.get("counts"), dict) else {}

    def count(key: str) -> int:
        value = counts.get(key)
        return value if isinstance(value, int) else 0

    return {
        "folder": str(step.get("step") or "").partition(":")[2],
        "created": count("create playlist"), "removed": count("remove playlist"),
        "renamed": count("rename"),
        "added": count("add"), "taken_off": count("remove"), "unmatched": count("unmatched"),
    }


def _counts_said(folder: Mapping[str, Any]) -> str:
    return (
        f"{folder['folder']}: {folder['created']} playlist(s) made, {folder['removed']} removed, "
        f"{folder['renamed']} renamed, "
        f"{folder['added']} track(s) added, {folder['taken_off']} taken off, "
        f"{folder['unmatched']} row(s) unmatched"
    )


def _refusal(one: Mapping[str, Any]) -> str:
    """One refusal, the hour's line and the pass's ceiling said as what they are."""
    lead = {
        provider_gate.BUDGET: "the hour's line stopped it, and it can run once the line frees",
        provider_gate.CEILING: (
            f"the mirror's own call ceiling stopped it, so no pass plans it again until its "
            f"ceiling is above this one: raise {MIRROR_CALLS_KEY} above it, or run the pass "
            f"with a higher --calls, or run it by hand with a higher --calls"
        ),
        provider_gate.NIGHT: "the night's budget stopped it, so the next pass plans it",
    }.get(str(one["reason"]))
    where = f"{one['step']}, " if one["step"] else ""
    said = f"{where}{one['reason']}"
    if lead:
        said += f" ({lead})"
    return said + (f": {one['message']}" if one["message"] else "")


def _ceiling_said(ceiling: Mapping[str, Any]) -> str:
    """The mirror's own ceiling as its row names it (R-2813, R-2817)."""
    if ceiling["ceiling_raised"]:
        where = "raised with --calls"
    elif ceiling["ceiling_held_to_hour"]:
        where = f"{ceiling['ceiling_key']} held to the hour's budget"
    else:
        where = ceiling["ceiling_key"]
    return f"a call ceiling of its own beside the pass's, {ceiling['ceiling']} call(s), {where}"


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
            left = _left_said(envelope, _LEFT_CODES.get(verb, ()))
            if left:
                did = "moved" if verb == MOVES else "made"
                return _record(
                    verb, job_id, SAME, left=left,
                    message=f"{command} {did} no twin, so no gate waits: {left}",
                )
            return _record(
                verb, job_id, SAME, message=f"{command} had nothing to plan, so no gate waits",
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


#: The warnings that say why each verb left a twin as it was.
_LEFT_CODES = {TWIN: (TWINS_LEFT,), MOVES: MOVES_LEFT}


def _left_said(envelope: Mapping[str, Any], codes: Collection[str]) -> str:
    """Why ``sync twins`` left a twin unmade or unmoved, as its warnings say it, or empty (U1172).

    Two folders of the year's name at the top leave it no folder to make it in,
    which the pass's line says rather than that there was nothing to plan.
    """
    said = [
        str(one.get("message") or "")
        for one in envelope.get("warnings") or ()
        if isinstance(one, Mapping) and one.get("code") in codes
    ]
    return "; ".join(one for one in said if one)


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
    "ABORT", "FAILED", "GATES", "HELD", "MARK", "MIRROR", "MIRROR_ARGV", "MIRROR_HELD", "MIRROR_KEY",
    "MIRROR_NOTE", "MOVES", "MOVES_ARGV", "MOVES_KEY", "MOVES_NOTE", "NOTE", "REHEARSED", "ROTATE", "ROTATE_ARGV", "ROTATE_KEY",
    "ROTATE_NOTE", "SAME", "SETS", "SETS_ARGV", "SETS_KEY", "SETS_NOTE", "SKIPPED", "SUMMARY_KEY",
    "TWIN", "UNPLANNED", "VERBS", "WAITING", "WITHDRAWN", "Waiting", "argv_of", "left_waiting",
    "mirror_held", "plan_mirror", "plan_owned", "plan_rotate", "plan_sets", "plan_twin_moves", "read", "read_mirror", "read_sets",
    "rehearse", "waiting_runs",
]
