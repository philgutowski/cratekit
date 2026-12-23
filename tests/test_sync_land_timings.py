"""U1127: a sync pass records where its time went, step by step.

``crate sync land`` times each step where it runs, start, end and seconds,
into ``data.summary.timings``, kept through a refusal. The pass's timing
record keeps them in the installation state, so a pass continued under
``--pass-run`` appends, the verbs an attended pass drives after it append
their own through the dispatcher, the night pass's record keeps the list and
``crate sync land --timings`` prints it. Driven over the sync land suite's
machine and stand ins; the stopwatch is a ticker, so a second is a count.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest

from cratekit import cli
from cratekit.cli import sync_land, sync_night
from cratekit.cli import tail as tail_chain
from cratekit.core import pass_timings
from cratekit.core.exit_codes import ExitCode
from tests import test_sync_land as land
from tests import test_sync_land_pairs as paired
from tests import test_sync_night as night
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_sync_land import _broken, _ok, _ready, _summary

machine = land.machine
tail = land.tail
pairs = paired.pairs
plain = night.plain
at_night = night.at_night

#: Every reading of the stopwatch is this much later than the one before.
TICK = 1.5


@pytest.fixture(autouse=True)
def ticking(monkeypatch):
    """A stopwatch that advances one tick a reading, so no second here is the machine's."""
    count = itertools.count()
    monkeypatch.setattr(pass_timings, "_monotonic", lambda: next(count) * TICK)


def _steps(timings: list[dict]) -> list[str]:
    return [entry["step"] for entry in timings if "step" in entry]


def _record() -> dict:
    return json.loads(pass_timings.path_for().read_text(encoding="utf-8"))


# The pass's summary


def test_a_pass_times_every_step_it_ran_once_in_its_order(machine, monkeypatch, tail):
    _ready(machine, monkeypatch, "101", "102")

    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)

    timings = _summary(envelope)["timings"]
    steps = _steps(timings)
    assert steps == [
        sync_land.PREFLIGHT, sync_land.SYNC, sync_land.INTAKE, sync_land.MISSING,
        sync_land.DOWNLOAD, sync_land.TAG, sync_land.GUESS, sync_land.ANALYZE,
        sync_land.RESTAMP, sync_land.NAME, sync_land.LAND,
    ]
    assert [step for step in sync_land.STEPS if step in steps] == steps, "out of the verb's order"
    for entry in timings:
        assert set(entry) == {"step", "started", "ended", "seconds", "run"}
        assert entry["run"] == envelope["run_id"]
        assert entry["started"] <= entry["ended"]
        assert entry["seconds"] >= TICK
    # A step that dispatched nothing through the real dispatcher read the
    # stopwatch twice, at its start and its end.
    by_step = {entry["step"]: entry["seconds"] for entry in timings}
    assert by_step[sync_land.NAME] == TICK
    assert by_step[sync_land.TAG] == TICK


def test_a_pass_refused_part_way_keeps_the_timings_up_to_the_step_that_refused(
    machine, monkeypatch, tail
):
    _ready(machine, monkeypatch, "101", "102")
    tail.work[sync_land.ANALYZE] = _broken

    envelope = exited(drive(["sync", "land"]), ExitCode.MODULE_UNAVAILABLE)

    steps = _steps(_summary(envelope)["timings"])
    assert steps[-3:] == [sync_land.TAG, sync_land.GUESS, sync_land.ANALYZE]
    assert sync_land.RESTAMP not in steps and sync_land.LAND not in steps
    assert _steps(_record()["timings"]) == steps, "the record lost what the refusal carried"


def test_a_continued_pass_appends_to_what_the_earlier_invocation_recorded(
    machine, monkeypatch, tail
):
    _ready(machine, monkeypatch, "101", "102")
    first = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    earlier = _summary(first)["timings"]
    run_id = _summary(first)["pass_run"]

    again = exited(drive(["sync", "land", "--pass-run", run_id]), ExitCode.PENDING_HUMAN)

    timings = _summary(again)["timings"]
    assert timings[: len(earlier)] == earlier, "the earlier invocation's timings were overwritten"
    later = timings[len(earlier):]
    assert later and {entry["run"] for entry in later} == {again["run_id"]}
    assert _steps(later)[0] == sync_land.PREFLIGHT
    record = _record()
    assert record["pass_run"] == run_id
    assert record["timings"] == timings


def test_the_pair_step_is_timed_last_as_one_row_at_the_gate_and_with_nothing_to_land(
    machine, monkeypatch, tail, pairs
):
    _ready(machine, monkeypatch, "101")
    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.PENDING_HUMAN)
    steps = _steps(_summary(envelope)["timings"])
    assert steps[-2:] == [sync_land.LAND, sync_land.PAIR] and steps.count(sync_land.PAIR) == 1

    without = exited(drive(["sync", "land", "--pass-run", _summary(envelope)["pass_run"]]),
                     ExitCode.PENDING_HUMAN)
    later = [e for e in _summary(without)["timings"] if e["run"] == without["run_id"]]
    assert sync_land.PAIR not in _steps(later), "a pass without --pairs timed a pair step"


def test_a_step_timed_in_two_stretches_is_one_row():
    chain = tail_chain.Chain(
        progress=None, namespace="n", title="t", steps=("a", "b"), origin=("o",), again="again"
    )
    with chain.timed("a"):
        pass
    with chain.timed("b"):
        pass
    with chain.timed("b"):
        pass

    timings = chain.data()["summary"]["timings"]
    assert [(entry["step"], entry["seconds"]) for entry in timings] == [("a", TICK), ("b", 2 * TICK)]
    assert not pass_timings.path_for().exists(), "a chain kept under no run wrote the record"


def test_the_timings_flag_prints_the_record_and_runs_nothing(machine, monkeypatch, tail):
    _ready(machine, monkeypatch, "101", "102")
    nothing = exited(drive(["sync", "land", "--timings"]), ExitCode.OK)
    assert nothing["data"]["summary"]["record"] is None
    assert "no pass has kept" in nothing["data"]["checks"][0]["detail"]
    assert tail.calls == []

    first = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    ran = len(tail.calls)
    shown = exited(drive(["sync", "land", "--timings"]), ExitCode.OK)

    assert len(tail.calls) == ran, "--timings ran a step"
    assert shown["data"]["summary"]["record"]["timings"] == _summary(first)["timings"]
    assert [row["title"] for row in shown["data"]["checks"]] == _steps(_summary(first)["timings"])


# The verbs an attended pass drives after it


def test_a_verb_of_the_pass_run_on_its_own_appends_its_time_to_the_record(
    machine, monkeypatch, tail
):
    _ready(machine, monkeypatch, "101", "102")
    first = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    held = len(_summary(first)["timings"])
    monkeypatch.setattr(cli, "PASS_VERBS", frozenset({"job.list"}))

    listed = exited(drive(["job", "list"]), ExitCode.OK)
    exited(drive(["job", "list"]), ExitCode.OK)

    timings = _record()["timings"]
    assert len(timings) == held + 2
    entry = timings[held]
    assert entry == {
        "verb": "job list", "run": listed["run_id"], "outcome": listed["outcome"],
        "started": entry["started"], "ended": entry["ended"], "seconds": TICK,
    }
    assert entry["started"] <= entry["ended"]


def test_a_verb_outside_the_named_set_and_a_verb_with_no_pass_leave_no_timing(
    machine, monkeypatch, tail
):
    _ready(machine, monkeypatch, "101", "102")
    monkeypatch.setattr(cli, "PASS_VERBS", frozenset({"job.list"}))
    exited(drive(["job", "list"]), ExitCode.OK)
    assert not pass_timings.path_for().exists(), "a verb with no pass before it opened a record"

    first = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    monkeypatch.setattr(cli, "PASS_VERBS", frozenset({"sync.removed"}))
    exited(drive(["job", "list"]), ExitCode.OK)

    assert _record()["timings"] == _summary(first)["timings"]


def test_a_verb_the_pass_itself_dispatched_is_timed_by_its_step_alone(machine, monkeypatch, tail):
    _ready(machine, monkeypatch, "101", "102")
    # ``sync all`` runs through the real dispatcher inside the pass's sync step.
    monkeypatch.setattr(cli, "PASS_VERBS", frozenset({"sync.all", "intake.missing"}))

    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)

    assert ["sync", "all"] in [argv[:2] for argv in tail.calls]
    assert all("verb" not in entry for entry in _record()["timings"])
    assert _record()["timings"] == _summary(envelope)["timings"]


#: Every verb the pass's two skills name that leaves no row on the pass's
#: record, and why. A verb a skill gains fails the test below until it is
#: timed or listed here with its reason.
NOT_TIMED = {
    "sync.land": "the pass itself, which keeps its own steps",
    "intake.playlist": "named with --as-pass, which is the pass itself",
    "sync.night": "the pass run unattended, whose record keeps the pass's steps",
    "backup.run": "run before the pass; its own outcome says where its time went",
    "run.decide": "answers a gate; the verb it continues is timed",
    "run.show": "reads a gate",
    "session.ack": "mints the acknowledgment, in a second",
    "inbox.split": "splits a batch landed by hand, once, outside the pass's steps",
    "doctor": "a read",
    "status": "a read",
    "job.list": "a read",
    "login": "setup, before a pass",
    "report.tag-writes": "a read",
    "sync.leftovers": "a read",
    "review.show": "a read",
    "review.list": "a read",
    "audit.vocals": "a read, named in the visit for a level that reads wrong",
    "schedule.show": "a read, named beside the night pass",
    "schedule.remove": "setup, named beside the night pass",
    "sync.release": "named as never run by the pass",
    "review.resolve": "one answer to one question",
    "intake.missing": "dispatched by the pass, inside its missing step",
    "delete.review": "named as what a removal waits for, not driven by the pass",
    "swipe.apply": "the phone's verb, named and not driven by the pass",
    "tag.rows": "follows an answer of Phillip's, after the report",
    "taxonomy.alias": "follows an answer of Phillip's, after the report",
    "taxonomy.folder": "follows an answer of Phillip's, after the report",
    "schedule.install": "setup, named beside the night pass",
}


#: The root options a command line in a skill may carry before its verb, each
#: with a value, which ``--option=value`` carries in the same word.
_ROOT_OPTIONS = (
    "--output", "--run", "-d", "--decision", "--progress", "--calls", "--calls-per-hour",
)


def _verbs_the_skills_name() -> set[str]:
    """Every registered verb a ``crate ...`` in the two skills spells, read past
    the root options and across a line break, so ``crate --output json sync
    removed`` is ``sync.removed`` wherever the prose wraps it."""
    import re

    from cratekit.cli import registry

    root = Path(__file__).resolve().parent.parent / ".claude" / "skills"
    text = "".join(
        (root / skill / "SKILL.md").read_text(encoding="utf-8")
        for skill in ("crate-sync", "rekordbox-visit")
    )
    names = {entry.name for entry in registry.entries()}
    found = set()
    for rest in re.findall(r"\bcrate((?:\s+[^\s`]+){1,6})", text):
        words = [word.strip("*") for word in rest.split()]
        while words and words[0].startswith("-"):
            words = words[1:] if "=" in words[0] else words[2 if words[0] in _ROOT_OPTIONS else 1:]
        first, second = (words + ["", ""])[:2]
        if f"{first}.{second}" in names:
            found.add(f"{first}.{second}")
        elif first in names:
            found.add(first)
    return found


def test_every_verb_the_pass_skills_name_is_timed_or_listed_with_why_not():
    found = _verbs_the_skills_name()
    assert found - cli.PASS_VERBS == set(NOT_TIMED), (
        "a verb the skills name is neither timed nor listed, or one listed is no longer named"
    )
    assert cli.PASS_VERBS <= found, "a timed verb no skill drives"
    assert not cli.PASS_VERBS & set(NOT_TIMED)
    assert all(NOT_TIMED.values())


def test_a_verb_a_continued_pass_dispatches_adds_no_row_of_its_own(machine, monkeypatch, tail):
    """The pass's record exists from its first invocation on, so the verbs a
    continued pass dispatches meet it open, and only their step is a row."""
    _ready(machine, monkeypatch, "101", "102")
    first = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    monkeypatch.setattr(cli, "PASS_VERBS", frozenset({"intake.missing"}))
    tail.calls.clear()

    again = exited(
        drive(["sync", "land", "--pass-run", _summary(first)["pass_run"]]), ExitCode.PENDING_HUMAN
    )

    assert ["intake", "missing"] in [argv[:2] for argv in tail.calls]
    assert all("verb" not in entry for entry in _record()["timings"])
    assert _record()["timings"] == _summary(again)["timings"]


def test_a_lock_that_cannot_be_taken_costs_the_record_and_never_the_pass(
    machine, monkeypatch, tail
):
    _ready(machine, monkeypatch, "101", "102")
    target = pass_timings.path_for()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.with_name(target.name + ".lock").mkdir()

    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)

    assert _summary(envelope)["gate_run"] == "land-run", "the pass lost its gate with the record"
    assert sync_land.LAND in _steps(_summary(envelope)["timings"])
    assert tail_chain.TIMINGS_WARNING in [w["code"] for w in envelope["warnings"]]
    assert not target.exists()


# The record itself


def _entry(step: str, seconds: float = 1.0) -> dict:
    return {"step": step, "started": "a", "ended": "b", "seconds": seconds}


def test_the_same_pass_appends_and_the_same_invocation_asked_twice_keeps_once(tmp_path):
    whole, trouble = pass_timings.keep_steps("pass-1", "land-1", [_entry("sync")])
    assert trouble is None and _steps(whole) == ["sync"]

    again, _ = pass_timings.keep_steps("pass-1", "land-1", [_entry("sync"), _entry("intake")])
    assert _steps(again) == ["sync", "intake"], "asked twice, an invocation was kept twice"

    continued, _ = pass_timings.keep_steps("pass-1", "land-2", [_entry("preflight")])
    assert [(e["step"], e["run"]) for e in continued] == [
        ("sync", "land-1"), ("intake", "land-1"), ("preflight", "land-2"),
    ]


def test_another_pass_starts_the_record_afresh_and_a_quiet_pass_is_known_by_its_own_run():
    pass_timings.keep_steps("pass-1", "land-1", [_entry("sync")])

    fresh, _ = pass_timings.keep_steps("pass-2", "land-2", [_entry("preflight")])
    assert [(e["step"], e["run"]) for e in fresh] == [("preflight", "land-2")]

    quiet, _ = pass_timings.keep_steps(None, "land-3", [_entry("sync")])
    assert [(e["step"], e["run"]) for e in quiet] == [("sync", "land-3")]
    assert _record()["pass_run"] is None and _record()["land_run"] == "land-3"
    # No pass run is no pass in common: a second quiet pass does not append to the first.
    other, _ = pass_timings.keep_steps(None, "land-4", [_entry("sync")])
    assert [e["run"] for e in other] == ["land-4"]


def test_a_record_this_build_cannot_read_is_started_afresh_and_never_raises():
    target = pass_timings.path_for()
    target.parent.mkdir(parents=True, exist_ok=True)
    for damaged in ("not json", json.dumps({"schema": 99, "timings": []}),
                    json.dumps({"schema": pass_timings.SCHEMA, "timings": ["x"]}), "[]"):
        target.write_text(damaged, encoding="utf-8")
        assert pass_timings.read() is None
        whole, trouble = pass_timings.keep_steps("pass-1", "land-1", [_entry("sync")])
        assert trouble is None and _steps(whole) == ["sync"]


def test_a_record_that_cannot_be_written_costs_the_record_and_says_so(monkeypatch):
    def refuse(_record):
        raise OSError("read only")

    monkeypatch.setattr(pass_timings, "_write", refuse)
    whole, trouble = pass_timings.keep_steps("pass-1", "land-1", [_entry("sync")])
    assert _steps(whole) == ["sync"] and "could not be kept" in trouble

    chain = tail_chain.Chain(
        progress=None, namespace="n", title="t", steps=("a",), origin=("o",), again="again",
        kept_under="land-1",
    )
    with chain.timed("a"):
        pass
    assert _steps(chain.data()["summary"]["timings"]) == ["a"]
    chain.data()
    assert [w["code"] for w in chain.warnings] == [tail_chain.TIMINGS_WARNING], "warned once"


def test_a_verbs_time_that_cannot_be_kept_never_fails_the_verb(monkeypatch):
    pass_timings.keep_steps("pass-1", "land-1", [_entry("sync")])

    def refuse(_record):
        raise RuntimeError("anything at all")

    monkeypatch.setattr(pass_timings, "_write", refuse)
    with pass_timings.dispatching("sync.removed") as stretch:
        pass
    pass_timings.record_verb(
            stretch, verb="sync.removed", run_id="r", outcome="ok", named=cli.PASS_VERBS
        )
    assert _steps(_record()["timings"]) == ["sync"]


def test_a_record_holds_one_pass_and_counts_what_is_past_its_bound(monkeypatch):
    monkeypatch.setattr(pass_timings, "MAX_ENTRIES", 3)
    pass_timings.keep_steps("pass-1", "land-1", [_entry("sync"), _entry("intake")])
    for _ in range(3):
        with pass_timings.dispatching("sync.removed") as stretch:
            pass
        pass_timings.record_verb(
            stretch, verb="sync.removed", run_id="r", outcome="ok", named=cli.PASS_VERBS
        )

    record = _record()
    assert len(record["timings"]) == 3 and record["dropped"] == 2


def test_a_verb_inside_another_is_not_the_outermost_unless_run_decide_continued_it():
    with pass_timings.dispatching("sync.land") as outer:
        with pass_timings.dispatching("intake.land") as inner:
            pass
    with pass_timings.dispatching("run.decide", cli.HANDS_ON) as deciding:
        with pass_timings.dispatching("intake.land", cli.HANDS_ON) as continued:
            with pass_timings.dispatching("tag.folder", cli.HANDS_ON) as deeper:
                pass
    with pass_timings.dispatching("sync.removed") as after:
        pass
    assert (outer.outermost, inner.outermost) == (True, False)
    assert (deciding.outermost, continued.outermost, deeper.outermost) == (True, True, False)
    assert after.outermost, "the verbs running were not put back"


def test_a_landing_run_decide_continued_leaves_its_time_on_the_record():
    pass_timings.keep_steps("pass-1", "land-1", [_entry("land")])
    with pass_timings.dispatching("run.decide", cli.HANDS_ON) as deciding:
        with pass_timings.dispatching("intake.land", cli.HANDS_ON) as landing:
            pass
        pass_timings.record_verb(
            landing, verb="intake.land", run_id="gate-run", outcome="ok", named=cli.PASS_VERBS
        )
    pass_timings.record_verb(
        deciding, verb="run.decide", run_id="d", outcome="ok", named=cli.PASS_VERBS
    )

    assert [e.get("verb") for e in _record()["timings"]] == [None, "intake land"]
    assert _record()["timings"][1]["run"] == "gate-run"


# The night pass's record


def test_the_night_record_keeps_the_passes_timings(plain, monkeypatch):
    timings = [{"step": "preflight", "started": "a", "ended": "b", "seconds": 2.0, "run": "r"}]
    night._standing(
        monkeypatch,
        _ok({"checks": [], "summary": {"stopped_at": "sync", "timings": timings}}, "no_op"),
    )

    drive(["sync", "night"])

    assert night._status()["timings"] == timings


def test_a_pass_that_gave_no_timings_leaves_the_night_record_saying_none(plain, monkeypatch):
    night._standing(monkeypatch)
    drive(["sync", "night"])
    assert night._status()["timings"] is None
    assert sync_night._timings({"timings": "soon"}) is None
