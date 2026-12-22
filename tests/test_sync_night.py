"""U293: ``crate sync night`` runs the sync pass unattended, up to its landing gate.

The night never approves a gate, writes the database, opens or runs beside
rekordbox, a live job or another pass, spends past its budget or stages over a
pass by hand; whatever it meets, it stops with one line. The pass to its gate is
the real ``crate sync land`` with ``tests/test_sync_land.py``'s stand ins; the
rest stand ``sync land`` in whole at the night's one seam.
"""

from __future__ import annotations

import ast
import fcntl
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from cratekit.cli import doctor, gates, label_sync, registry, sync_night
from cratekit.cli import tail as tail_chain
from cratekit.core import (
    config,
    jobs,
    night_budget,
    preflight,
    provider_gate,
    rb_writer,
    staging_lock,
)
from cratekit.core.cause import Cause, Remediation, refuse
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.intake import native
from tests import test_sync_land as land
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_sync_land import (
    Tail,
    _backup_missing,
    _enqueue,
    _no_model,
    _ok,
    _ready,
    _refused,
)

#: The sync land suite's own machine and stand ins, bound here as this module's fixtures.
machine = land.machine
full = land.full
tail = land.tail

ENTRY = registry.entry("sync.night")
SOURCE = Path(sync_night.__file__)

#: 03:00 UTC on 2026-11-22 is a firing of the night of 2026-11-21 in any zone
#: within nine hours of UTC either side, the zones a test runner sits in.
NIGHT_AT = datetime(2026, 11, 22, 3, 0, tzinfo=timezone.utc)


#: The real power probe, kept before the stand in below replaces it.
REAL_ON_BATTERY = preflight.on_battery


@pytest.fixture(autouse=True)
def at_night(monkeypatch):
    monkeypatch.setattr(sync_night, "_clock", lambda: NIGHT_AT)
    # No firing here asks the machine's power source, which a test cannot hold still.
    monkeypatch.setattr(preflight, "on_battery", lambda: None)


def _night() -> str:
    return night_budget.night_of(NIGHT_AT)


def _status() -> dict[str, Any]:
    record = sync_night.read_status()
    assert record is not None, "the night pass left no record"
    return record


class Pass:
    """``crate sync land`` standing in whole, recording each command, line and hour it saw."""

    def __init__(self, answer: tuple[int, dict[str, Any]] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.lines: list[provider_gate.Night | None] = []
        self.hours: list[int] = []
        self.env: list[str | None] = []
        self.answer = answer or _ok({"checks": [], "summary": {"stopped_at": "sync"}}, "no_op")

    def __call__(self, argv: list[str]) -> tuple[int, dict[str, Any]]:
        self.calls.append(list(argv))
        scope = provider_gate._COMMAND
        self.lines.append(scope.night if scope is not None else None)
        self.hours.append(provider_gate.hourly(provider_gate.GateSettings()))
        self.env.append(os.environ.get(provider_gate.NIGHT_ENV))
        return self.answer


def _standing(monkeypatch, answer: tuple[int, dict[str, Any]] | None = None) -> Pass:
    """A ``Pass`` bound as the chain's dispatch."""
    stand_in = Pass(answer)
    monkeypatch.setattr(tail_chain, "dispatch", stand_in)
    return stand_in


@pytest.fixture
def one_pass(monkeypatch) -> Pass:
    return _standing(monkeypatch)


@pytest.fixture
def plain(tmp_path, monkeypatch) -> config.Config:
    """A configured library, for the tests that stand ``sync land`` in whole."""
    from tests.test_config import valid_data

    root = tmp_path / "library"
    (root / "Music").mkdir(parents=True)
    (root / "db").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    built = config.from_dict(valid_data(root, profile={"name": "slim"}))
    config.save(built)
    config.reset_cache()
    return built


def _staging(cfg: config.Config, *files: str) -> Path:
    """The staging folder, made, holding each of ``files``."""
    staging = cfg.paths.download_staging.expanduser().absolute()
    if files:
        staging.mkdir(parents=True, exist_ok=True)
        for name in files:
            (staging / name).write_bytes(b"x")
    return staging


def _spent(cfg: config.Config, **ledger: Any) -> None:
    """The night's ledger written as ``ledger``, every call spent unless told otherwise."""
    ledger.setdefault("spent", cfg.provider.night_calls)
    night_budget._write(night_budget.Ledger(night=_night(), **ledger), night_budget.ledger_path())


def _status_text(text: str) -> None:
    path = sync_night.status_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _gate_total(calls: int) -> None:
    """The provider gate's running total set to ``calls``, as other processes leave it."""
    path = config.state_path(provider_gate.STATE_KEY)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        data = {}
    data["calls"] = calls
    path.write_text(json.dumps(data))


def _write_status(**fields: Any) -> None:
    record = {
        "schema": sync_night.STATUS_SCHEMA,
        "night": "2026-11-20",
        "line": "an earlier night's line",
        "outcome": sync_night.NOTHING,
        **fields,
    }
    _status_text(json.dumps(record))


class _Foreign:
    """The staging lock held on a descriptor of its own, as another process holds it."""

    def __init__(self, verb: str = "crate sync land", run_id: str = "manual-run") -> None:
        path = staging_lock.lock_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = open(path, "a+")  # noqa: SIM115 - held across the test
        fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.handle.seek(0)
        self.handle.truncate()
        json.dump({"pid": 424242, "verb": verb, "run_id": run_id, "started": "then"}, self.handle)
        self.handle.flush()

    def release(self) -> None:
        self.handle.close()


@pytest.fixture
def foreign():
    held: list[_Foreign] = []

    def hold(**kwargs: Any) -> _Foreign:
        lock = _Foreign(**kwargs)
        held.append(lock)
        return lock

    yield hold
    for lock in held:
        lock.release()


# 1. The declaration


def test_the_verb_declares_no_gate_and_writes_only_files():
    """No gate of its own to answer, no database surface, and never a job of its own."""
    assert ENTRY.gates == ()
    assert ENTRY.writes == frozenset({"files"}) and ENTRY.destructive
    assert not ENTRY.long_running and ENTRY.argv_builder is None
    assert ENTRY.module == "cratekit.cli.sync_night"
    assert "rekordbox.closed" in ENTRY.doctor_checks


def _imports(source: Path) -> set[str]:
    tree = ast.parse(source.read_text())
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def test_the_night_module_reaches_no_launcher_no_decide_and_no_acknowledgment():
    """Read off the module's imports and words; the session is banned with its parts (R-1890)."""
    from tests._split_modules import names_of

    imported = _imports(SOURCE)
    for banned in ("subprocess", "os.system", *names_of("cratekit.core.session"),
                   "cratekit.session", "cratekit.session.cli", "cratekit.cli.verbs.runs",
                   "cratekit.cli.prompt"):
        assert not any(name == banned or name.startswith(banned + ".") for name in imported), banned
    text = SOURCE.read_text()
    for word in ("Popen", "os.system", "execv", "record_acknowledgment", "launchctl",
                 '"decide"', '"-d"', "--decision", "--actor"):
        assert word not in text, word
    # THE ONE COMMAND IT RUNS is the pass with its pairs planned (U1089), and its one
    # optional argument.
    assert sync_night.LAND_ARGV == ("sync", "land", "--pairs")


# 2. The pass, driven to its gate


def test_a_night_pass_reaches_the_landing_gate_and_answers_nothing_but_the_name_confirm(
    machine, monkeypatch, tail
):
    cfg, script = _ready(machine, monkeypatch, "101", "102")
    envelope = exited(drive(["sync", "night"]), ExitCode.PENDING_HUMAN)
    assert envelope["outcome"] == "pending"
    record = _status()
    assert record["outcome"] == sync_night.WAITING_GATE
    assert record["gate"] == tail_chain.LAND_GATE
    assert record["gate_run"] == "land-run"
    assert record["staging"] == str(_staging(cfg))
    assert record["land_name"] and record["pass_run"]
    assert record["night"] == _night()
    assert "waits at the landing gate under run land-run" in record["line"]
    assert envelope["data"]["summary"]["night"] == record
    # EVERY ANSWER IN THE CHAIN, read off the commands it ran: the tail's name confirm alone.
    answered = [argv for argv in tail.calls if "-d" in argv or "--decision" in argv]
    assert answered and all(
        argv[:2] == ["-d", f"{tail_chain.NAME_GATE}={tail_chain.NAME_OPTION}"] for argv in answered
    ), answered
    words = [" ".join(argv) for argv in tail.calls]
    assert not any("run decide" in w or "session ack" in w or "--actor" in w for w in words)
    # THE LANDING WAS PLANNED AND LEFT AT ITS GATE, never applied.
    assert [argv for argv in tail.calls if argv[:2] == ["intake", "land"]]
    assert not any("--run" in argv for argv in tail.calls if argv[:2] == ["intake", "land"])
    # THE NIGHT WAS CHARGED, before and after.
    ledger = night_budget.read()
    assert ledger.night == _night() and ledger.open_start is None
    assert record["budget"] == cfg.provider.night_calls


def test_a_night_pass_that_needs_the_acknowledgment_stops_there_and_mints_none(
    machine, monkeypatch, tail
):
    cfg, script = _ready(machine, monkeypatch, "101")
    tail.landing = _backup_missing
    exited(drive(["sync", "night"]), ExitCode.PENDING_HUMAN)
    record = _status()
    assert record["outcome"] == sync_night.WAITING_ACK
    assert "crate session ack --as session" in record["line"]
    assert f"crate sync land --pass-run {record['pass_run']}" in record["next"]
    assert not (cfg.library.root / "ack").exists()
    from cratekit.core import session

    assert session.read_acknowledgment(cfg) is None, "the night minted an acknowledgment"


def test_a_night_pass_with_no_vocal_model_reaches_the_landing_gate(full, monkeypatch, tail):
    """U974: a machine with no ``vocals`` extra is asked nothing and lands as any other."""
    cfg, script = _ready(full, monkeypatch, "101")
    _no_model(monkeypatch)
    code, envelope = drive(["sync", "night"])
    record = _status()
    assert record["outcome"] == sync_night.WAITING_GATE, (code, envelope)
    assert record["gate"] == tail_chain.LAND_GATE
    assert ("analyze", "vocals") not in tail.verbs()


# 3. The refusals before any call


@pytest.mark.parametrize(
    "argv",
    [
        ["-d", "intake.land.native=apply", "sync", "night"],
        ["-d", "name.apply.confirm=apply", "sync", "night"],
        ["--calls", "50", "sync", "night"],
        ["--calls-per-hour", "5000", "sync", "night"],
    ],
)
def test_an_answer_or_a_raised_line_given_to_the_night_refuses_before_anything(
    plain, one_pass, argv
):
    envelope = exited(drive(argv), ExitCode.REFUSED_BY_POLICY)
    cause = envelope["cause"]
    assert cause["reason"] == "refused-by-policy"
    assert cause["detail"][sync_night.REFUSAL_KEY] == sync_night.NO_ANSWER
    assert one_pass.calls == []
    assert _status()["outcome"] == sync_night.REFUSED


@pytest.mark.parametrize("running", [("rekordbox",), ("rekordboxAgent",)])
def test_rekordbox_or_its_agent_up_refuses_before_any_call(plain, one_pass, monkeypatch, running):
    monkeypatch.setattr(rb_writer, "rekordbox_processes_running", lambda: running)

    envelope = exited(drive(["sync", "night"]), ExitCode.REKORDBOX_OPEN)
    assert envelope["cause"]["reason"] == "rekordbox-running"
    assert running[0] in envelope["cause"]["message"]
    assert one_pass.calls == []
    assert not night_budget.ledger_path().exists(), "the night was charged over a refusal"
    assert _status()["reason"] == "rekordbox-running"


def test_a_job_with_a_live_driver_refuses_before_any_call(plain, one_pass):
    job = _enqueue(plain, "tag.folder", {"folder": "x"}, "a")
    with jobs.driver_lock(job.job_id):
        code, envelope = drive(["sync", "night"])
    assert code == int(ExitCode.LIBRARY_BUSY), envelope
    assert envelope["cause"]["reason"] == "job-driver-held"
    assert job.job_id in envelope["cause"]["message"]
    assert one_pass.calls == []


def test_a_job_whose_driver_died_does_not_hold_the_night(plain, one_pass):
    _enqueue(plain, "tag.folder", {"folder": "x"}, "a")
    exited(drive(["sync", "night"]))
    assert one_pass.calls == [["sync", "land", "--pairs"]]


def test_another_pass_holding_the_staging_lock_refuses_the_night_naming_it(
    plain, one_pass, foreign
):
    foreign(verb="crate label sync --go", run_id="go-run")

    envelope = exited(drive(["sync", "night"]), ExitCode.LIBRARY_BUSY)
    cause = envelope["cause"]
    assert cause["reason"] == staging_lock.HELD
    assert "crate label sync --go" in cause["message"] and "go-run" in cause["message"]
    assert one_pass.calls == []
    assert _status()["outcome"] == sync_night.REFUSED
    assert "another pass is staging" in _status()["line"]


def test_a_staging_folder_holding_what_a_landing_takes_refuses_a_new_pass(plain, one_pass):
    _staging(plain, "Waiting - Track.flac")
    _write_status(
        outcome=sync_night.WAITING_GATE, night="2026-11-20",
        line="night of 2026-11-20: waiting at the landing gate under run G",
    )

    envelope = exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    cause = envelope["cause"]
    assert cause["detail"][sync_night.REFUSAL_KEY] == sync_night.OCCUPIED
    assert cause["detail"]["files"] == ["Waiting - Track.flac"]
    steps = cause["remediation"]["steps"]
    assert any("night pass of 2026-11-20 waits" in step for step in steps), steps
    assert one_pass.calls == []
    assert not night_budget.ledger_path().exists()


def test_a_staging_folder_with_nothing_a_landing_takes_lets_the_night_run(plain, one_pass):
    _staging(plain, ".DS_Store")
    exited(drive(["sync", "night"]))
    assert one_pass.calls == [["sync", "land", "--pairs"]]


# 4. The night's budget around the pass


def test_the_pass_runs_under_the_nights_line_and_hour(plain, one_pass):
    _gate_total(40)

    drive(["sync", "night"])

    (line,) = one_pass.lines
    assert line is not None
    # THE LOWER OF THE NIGHT'S BUDGET AND ONE COMMAND'S CEILING (review round one).
    assert line.start == 40
    assert line.budget == min(plain.provider.night_calls, plain.provider.calls_per_command)
    assert line.night == _night()
    assert one_pass.hours == [min(plain.provider.night_calls_per_hour, plain.provider.calls_per_hour)]
    assert one_pass.env == [line.to_env()]
    assert os.environ.get(provider_gate.NIGHT_ENV) is None, "the line outlived the pass"


def test_the_pass_runs_under_the_shipped_night_hour_of_1000(plain, one_pass):
    """R-2828: room for a whole account mirror plan, under the night's 1,200."""
    drive(["sync", "night"])
    assert one_pass.hours == [1000]


def test_an_installation_that_sets_the_night_hour_keeps_its_own_under_sync_night(plain, one_pass):
    from tests.test_config import valid_data

    data = valid_data(plain.library.root, profile={"name": "slim"})
    data["provider"] = {"night_calls_per_hour": 600}
    config.save(config.from_dict(data))
    config.reset_cache()
    drive(["sync", "night"])
    assert one_pass.hours == [600]


def test_a_night_already_spent_refuses_before_any_call(plain, one_pass):
    _gate_total(0)
    _spent(plain)
    envelope = exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    assert envelope["cause"]["reason"] == provider_gate.NIGHT
    assert str(plain.provider.night_calls) in envelope["cause"]["message"]
    assert one_pass.calls == []
    assert "the night's provider budget" in _status()["line"]


def test_a_firing_that_died_is_charged_to_the_next_of_the_same_night(plain, one_pass):
    _gate_total(500)
    _spent(plain, spent=100, open_start=300)
    drive(["sync", "night"])

    (line,) = one_pass.lines
    # 100 finished, and 200 the dead firing moved the total by since its mark.
    assert line.budget == min(plain.provider.night_calls - 300, plain.provider.calls_per_command)
    assert night_budget.read().spent >= 300
    assert line.start == 500


def test_what_the_pass_spent_is_added_to_the_night(plain, monkeypatch):
    _gate_total(10)

    def spending(argv):
        _gate_total(10 + 37)
        return _ok({"checks": [], "summary": {"stopped_at": "sync"}}, "no_op")

    monkeypatch.setattr(tail_chain, "dispatch", spending)

    drive(["sync", "night"])

    ledger = night_budget.read()
    assert ledger.spent == 37 and ledger.open_start is None
    record = _status()
    assert record["calls"] == 37 and record["spent_tonight"] == 37
    assert "37 provider call(s), 37 of the night's" in record["line"]


# 5. How the pass ended, and the next firing


def _stopped_by(reason: str, pass_run: str = "pass-1") -> tuple[int, dict[str, Any]]:
    cause = Cause(
        reason=reason,
        message=f"stopped by {reason}",
        remediation=Remediation(remedy=Remedy.RETRY_LATER, steps=("wait",)),
        origin=("test",),
        detail={"sync_land": {"checks": [], "summary": {"pass_run": pass_run}}},
    )
    return _refused(cause)


def test_a_pass_the_nights_budget_stopped_is_continued_by_the_next_firing(plain, monkeypatch):
    _standing(monkeypatch, _stopped_by(provider_gate.NIGHT))
    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    record = _status()
    assert record["outcome"] == sync_night.STOPPED
    assert record["continue_pass"] == "pass-1"
    assert "the next firing continues pass pass-1" in record["line"]
    # ITS OWN FILES ARE STAGED, which a new pass would refuse beside; the continue does not ask.
    _staging(plain, "101.wav")
    second = _standing(monkeypatch)
    exited(drive(["sync", "night"]))
    assert second.calls == [["sync", "land", "--pairs", "--pass-run", "pass-1"]]


@pytest.mark.parametrize("reason", ["unavailable-transient", "intake-list-unusable"])
def test_a_pass_stopped_for_any_other_reason_is_not_continued(plain, monkeypatch, reason):
    _standing(monkeypatch, _stopped_by(reason))
    drive(["sync", "night"])
    record = _status()
    assert record["outcome"] == sync_night.STOPPED and record["continue_pass"] is None
    second = _standing(monkeypatch)
    drive(["sync", "night"])
    assert second.calls == [["sync", "land", "--pairs"]]


def test_a_pass_with_nothing_new_says_so(plain, one_pass):
    code, envelope = drive(["sync", "night"])

    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    record = _status()
    assert record["outcome"] == sync_night.NOTHING
    assert "nothing new to land" in record["line"]


def test_a_night_with_nothing_new_beside_the_unasked_favourites_write_says_so(
    tmp_path, monkeypatch, tail
):
    """U1014: the favourites write half's refusal never makes a night with nothing new a stop."""
    land._nothing_new(tmp_path, monkeypatch)

    code, envelope = drive(["sync", "night"])

    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    record = _status()
    assert record["outcome"] == sync_night.NOTHING
    assert "nothing new to land" in record["line"]
    assert land.EXPORT_STEP not in json.dumps(record)


def test_a_record_that_cannot_be_read_continues_nothing(plain, monkeypatch):
    _status_text("{not json")
    stand_in = _standing(monkeypatch)
    drive(["sync", "night"])
    assert stand_in.calls == [["sync", "land", "--pairs"]]


# 6. The line: --last and doctor


def test_last_prints_the_record_and_runs_nothing(plain, one_pass):
    _write_status(outcome=sync_night.WAITING_GATE, gate_run="G", land_name="P", staging="/s")

    envelope = exited(drive(["sync", "night", "--last"]))
    night = envelope["data"]["summary"]["night"]
    assert night["gate_run"] == "G" and night["land_name"] == "P"
    assert one_pass.calls == []
    assert not night_budget.ledger_path().exists()


def test_last_with_no_night_says_so(plain, one_pass):
    envelope = exited(drive(["sync", "night", "--last"]))
    assert envelope["data"]["summary"]["night"] is None
    assert "no night pass has run" in envelope["data"]["checks"][0]["detail"]


def _doctor_row(cfg) -> doctor.Finding:
    (check,) = [c for c in doctor.CHECKS if c.key == doctor.NIGHT_CHECK]
    return check.run(SimpleNamespace(cfg=cfg))


def test_doctor_shows_the_last_line_as_a_note(plain):
    _write_status(line="night of 2026-11-20: nothing new to land", ended="2026-11-21T03:10:00+00:00")

    row = _doctor_row(plain)

    assert row.status is doctor.Status.INFO
    assert row.detail.startswith("night of 2026-11-20: nothing new to land")


def test_doctor_with_no_night_and_with_a_record_it_cannot_read(plain):
    assert "no night pass has run" in _doctor_row(plain).detail
    _status_text("[]")
    row = _doctor_row(plain)
    assert row.status is doctor.Status.INFO
    assert "could not be read" in row.detail


def test_doctor_runs_the_night_check_beside_the_hours_budget():
    keys = list(doctor.CHECK_KEYS)
    assert keys.index(doctor.NIGHT_CHECK) == keys.index(doctor.BUDGET_CHECK) + 1


# 7. The staging lock on a pass by hand and a label go


def test_a_pass_by_hand_refuses_while_the_night_holds_the_lock(machine, monkeypatch, tail, foreign):
    cfg, script = _ready(machine, monkeypatch, "101")
    foreign(verb="crate sync night", run_id="night-run")

    envelope = exited(drive(["sync", "land"]), ExitCode.LIBRARY_BUSY)
    assert envelope["cause"]["reason"] == staging_lock.HELD
    assert "crate sync night" in envelope["cause"]["message"]
    assert tail.calls == []
    with jobs.open_store() as store:
        assert jobs.list_jobs(store) == ()


def _go_ctx(go: bool) -> SimpleNamespace:
    return SimpleNamespace(args=SimpleNamespace(go=go), run=SimpleNamespace(run_id="go-run"))


def test_a_label_go_refuses_while_another_pass_holds_the_lock(monkeypatch, foreign):
    ran: list[bool] = []
    monkeypatch.setattr(label_sync, "_label_sync", lambda ctx: ran.append(True))
    foreign(verb="crate sync night", run_id="night-run")

    with pytest.raises(Exception) as caught:
        label_sync.label_sync(_go_ctx(True))

    assert caught.value.cause.reason == staging_lock.HELD
    assert ran == []


def test_a_label_go_holds_the_lock_and_a_walk_does_not(monkeypatch):
    seen: list[bool] = []
    monkeypatch.setattr(
        label_sync, "_label_sync", lambda ctx: seen.append(staging_lock._HANDLE is not None)
    )
    label_sync.label_sync(_go_ctx(True))
    label_sync.label_sync(_go_ctx(False))

    assert seen == [True, False]
    assert staging_lock._HANDLE is None


def test_the_night_holds_the_lock_for_the_whole_of_its_pass(plain, monkeypatch):
    seen: list[dict[str, Any] | None] = []

    def during(argv):
        seen.append(dict(staging_lock._HOLDER or {}))
        return _ok({"checks": [], "summary": {"stopped_at": "sync"}}, "no_op")

    monkeypatch.setattr(tail_chain, "dispatch", during)

    drive(["sync", "night"])

    (holder,) = seen
    assert holder["verb"] == "crate sync night" and holder["pid"] == os.getpid()
    assert staging_lock._HANDLE is None, "the lock outlived the night"


def test_a_refused_night_writes_its_record_even_when_its_line_cannot_be_kept(
    plain, one_pass, monkeypatch
):
    monkeypatch.setattr(rb_writer, "rekordbox_processes_running", lambda: ("rekordbox",))
    monkeypatch.setattr(sync_night, "_write_status", lambda record: "no room")

    code, envelope = drive(["sync", "night"])

    assert envelope["cause"]["detail"]["status_unwritten"] == "no room"
    assert envelope["cause"]["detail"]["sync_night"]["outcome"] == sync_night.REFUSED


def test_the_night_never_reaches_tail_names_it_does_not_own():
    """Every name the night module reads off the chain is the chain's own."""
    for name in ("LAND_GATE", "ACK_STOP", "NAME_GATE", "NAME_OPTION", "dispatch", "load_config"):
        assert hasattr(tail_chain, name), name
    assert Tail  # the stand in this file shares with the sync land suite


# 8. Review round one: the record is what is owed, not the last snapshot


def test_a_refused_firing_keeps_the_pass_waiting_at_its_gate(machine, monkeypatch, tail):
    """Finding 1: the firing after a waiting pass refuses on the occupied folder,
    and once erased every field the landing needs."""
    cfg, script = _ready(machine, monkeypatch, "101", "102")
    drive(["sync", "night"])
    waiting = _status()
    assert waiting["outcome"] == sync_night.WAITING_GATE

    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    exited(drive(["-d", "x=y", "sync", "night"]), ExitCode.REFUSED_BY_POLICY)

    kept = _status()
    for name in ("outcome", "gate_run", "pass_run", "staging", "land_name", "gate"):
        assert kept[name] == waiting[name], name
    assert kept["firing"]["outcome"] == sync_night.REFUSED
    assert kept["firing"]["reason"] == "refused-by-policy"
    assert kept["pass_line"] == waiting["line"]
    assert kept["line"].endswith(f"still owed: {waiting['line']}")
    code, envelope = drive(["sync", "night", "--last"])
    assert envelope["data"]["summary"]["night"]["gate_run"] == "land-run"
    assert envelope["data"]["summary"]["night"]["outcome"] == sync_night.WAITING_GATE


def test_a_refused_firing_keeps_the_pass_the_next_night_continues(plain, monkeypatch):
    """Finding 2: a budget stop, a refusal the same night, then the next night."""
    _standing(monkeypatch, _stopped_by(provider_gate.NIGHT))
    drive(["sync", "night"])
    _staging(plain, "101.wav")
    monkeypatch.setattr(rb_writer, "rekordbox_processes_running", lambda: ("rekordbox",))
    drive(["sync", "night"])
    monkeypatch.setattr(rb_writer, "rekordbox_processes_running", lambda: ())
    _spent(plain)
    drive(["sync", "night"])
    assert _status()["continue_pass"] == "pass-1"

    later = datetime(2026, 11, 23, 3, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(sync_night, "_clock", lambda: later)
    nxt = _standing(monkeypatch)
    exited(drive(["sync", "night"]))
    assert nxt.calls == [["sync", "land", "--pairs", "--pass-run", "pass-1"]]


def _run_with_gate(run_id: str, *, open_: bool) -> None:
    state = gates.RunState(run_id=run_id, verb="intake.land", created="then")
    state.open_gate = tail_chain.LAND_GATE if open_ else None
    gates.save(state)


def _landed_passes(monkeypatch, *names: str) -> None:
    monkeypatch.setattr(
        native, "landings_of_pass", lambda cfg, name: ("session-1",) if name in names else ()
    )


def _waiting_at(staging: Path, gate_run: str = "2026-11-22T030000Z-land") -> None:
    _write_status(
        outcome=sync_night.WAITING_GATE, gate_run=gate_run, staging=str(staging),
        land_name="P", pass_run="R", next="land it",
        line=f"night of 2026-11-21: waits at the landing gate under run {gate_run}",
    )


def test_an_answered_gate_over_tracks_still_staged_stays_owed(plain, one_pass, monkeypatch):
    """Round two, finding 1: an apply refused beside rekordbox, or an abort,
    answers the gate and leaves every track staged."""
    _waiting_at(_staging(plain, "101.wav"))
    _landed_passes(monkeypatch)
    _run_with_gate("2026-11-22T030000Z-land", open_=False)
    view = sync_night.settle(sync_night.read_status(), plain)
    assert view["outcome"] == sync_night.WAITING_GATE
    assert "has been answered and no landing of pass P is recorded" in view["line"]
    drive(["sync", "night"])
    kept = _status()
    assert kept["outcome"] == sync_night.WAITING_GATE and kept["gate_run"]
    assert "still owed" in kept["line"]


def test_a_landed_pass_reads_settled_everywhere_whatever_is_staged_since(
    plain, one_pass, monkeypatch
):
    """Round one, finding 3, and round two, finding 2: the landing's own proof
    ends the wait, and another pass's tracks staged later do not revive it."""
    staging = _staging(plain)
    staging.mkdir(parents=True, exist_ok=True)
    _waiting_at(staging)
    _landed_passes(monkeypatch, "P")
    (staging / "103.wav").write_bytes(b"x")  # another pass's, staged since

    settled = sync_night.settle(sync_night.read_status(), plain)
    assert settled["outcome"] == sync_night.SETTLED and settled["was"] == sync_night.WAITING_GATE
    assert "since then pass P has landed" in settled["line"]
    assert settled["next"] is None
    code, envelope = drive(["sync", "night", "--last"])
    assert envelope["data"]["summary"]["night"]["outcome"] == sync_night.SETTLED
    assert "nothing waits" in _doctor_row(plain).detail
    # THE NEXT FIRING READS IT SETTLED TOO: its refusal beside 103.wav keeps no landed pass.
    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    fresh = _status()
    assert fresh["outcome"] == sync_night.REFUSED and fresh["gate_run"] is None


def test_an_emptied_staging_folder_alone_never_settles_a_wait(plain, one_pass, monkeypatch):
    staging = _staging(plain)
    staging.mkdir(parents=True, exist_ok=True)
    _waiting_at(staging)
    _landed_passes(monkeypatch)

    assert sync_night.settle(sync_night.read_status(), plain)["outcome"] == sync_night.WAITING_GATE
    # AND THE NIGHT STILL RUNS over an empty folder.
    exited(drive(["sync", "night"]))
    assert one_pass.calls == [["sync", "land", "--pairs"]]


def test_a_landing_that_cannot_be_read_settles_nothing(plain, monkeypatch):
    def unreadable(cfg, name):
        raise refuse("refused-by-policy", "the log cannot be listed", origin=("test",))

    _waiting_at(_staging(plain))
    monkeypatch.setattr(native, "landings_of_pass", unreadable)

    assert sync_night.settle(sync_night.read_status(), plain)["outcome"] == sync_night.WAITING_GATE


def test_a_wait_whose_gate_and_folder_cannot_be_read_stays_as_written(plain):
    _write_status(outcome=sync_night.WAITING_GATE, gate_run="no-such-run", staging=None,
                  line="waits")
    assert sync_night.settle(sync_night.read_status())["outcome"] == sync_night.WAITING_GATE


@pytest.mark.parametrize("reason", sorted(sync_night.CONTINUES))
def test_every_stop_waiting_mends_is_continued(plain, monkeypatch, reason):
    """Review round one's zero row: each reason in the set, not only the night's."""
    monkeypatch.setattr(tail_chain, "dispatch", Pass(_stopped_by(reason)))
    drive(["sync", "night"])
    assert _status()["continue_pass"] == "pass-1"


def test_the_night_record_carries_the_rehearsal_verdict_beside_the_gate_run(
    machine, monkeypatch, tail
):
    """U964: the pass's rehearsal verdict, lifted from the landing's gate, is in the record."""
    _ready(machine, monkeypatch, "101")
    verdict = {"verdict": "differs-in-paths", "rehearsal_run": "r", "rehearsal_digest": "a",
               "plan_digest": "b", "at": None, "lines": [], "fields": ["folder"]}
    tail.landing = lambda _argv: _refused(
        land._gate("land-run", shown={"rehearsal_verdict": verdict}), outcome="blocked"
    )
    drive(["sync", "night"])
    record = _status()
    assert record["gate_run"] == "land-run"
    assert record["rehearsal_verdict"] == "differs-in-paths"
    code, envelope = drive(["sync", "night", "--last"])
    rows = {row["key"]: row["detail"] for row in envelope["data"]["checks"]}
    assert rows["sync.night.rehearsal_verdict"] == "differs-in-paths"


def test_a_copy_the_pass_set_aside_is_named_in_the_record_and_its_last_reading(
    machine, monkeypatch, tail
):
    """U1198: a night pass that kept one of two copies says where the other went."""
    _ready(machine, monkeypatch, "101")
    real = sync_night._summary
    aside = [
        {"kept": {"file": "9001.flac"}, "aside": [{"file": "1002.flac", "moved_to": "/x/1002.flac"}]},
        {"kept": None, "aside": [{"file": "52.flac", "moved_to": "/x/52.flac"}]},
    ]
    monkeypatch.setattr(sync_night, "_summary", lambda env: {**real(env), "set_aside": aside})
    drive(["sync", "night"])
    assert "2 second copy(s) of one recording set aside" in _status()["line"]
    _code, envelope = drive(["sync", "night", "--last"])
    rows = {row["key"]: row["detail"] for row in envelope["data"]["checks"]}
    assert rows["sync.night.set_aside"] == (
        "1002.flac is now /x/1002.flac, 9001.flac kept; 52.flac is now /x/52.flac"
    )


def test_a_track_the_download_refused_is_named_in_the_record(machine, monkeypatch, tail):
    """Finding 7: a pass that waits at its gate is landed without its own run."""
    cfg, script = _ready(machine, monkeypatch, "101", "107", lossy=("107",))
    drive(["sync", "night"])
    record = _status()
    assert record["download_refused"] == [{"item_id": "107", "reason": "lossy-refused"}]
    assert "107 (lossy-refused)" in record["line"]
    code, envelope = drive(["sync", "night", "--last"])
    rows = {row["key"]: row["detail"] for row in envelope["data"]["checks"]}
    assert rows["sync.night.download_refused"] == "107 (lossy-refused)"
    assert rows["sync.night.gate_run"] == "land-run"
    # U1088: the refusal is a track left behind, with the log that names it.
    assert record["leftovers"] == 1
    assert record["leftovers_log"] == str(config.state_path("sync_leftovers", cfg))
    assert rows["sync.night.leftovers"].startswith("1 track(s), named by crate sync leftovers")


def test_a_gate_unreadable_at_the_close_is_said_not_read_as_nothing(plain, monkeypatch):
    _gate_total(5)

    def breaking(argv):
        config.state_path(provider_gate.STATE_KEY).write_text("{")
        return _ok({"checks": [], "summary": {"stopped_at": "sync"}}, "no_op")

    monkeypatch.setattr(tail_chain, "dispatch", breaking)

    drive(["sync", "night"])

    record = _status()
    assert record["calls"] is None and record["spent_tonight"] is None
    assert "provider calls not read at the close" in record["line"]


# 9. U982: a drive that is away, and the power the pass started on


def _away(plain: config.Config, monkeypatch, *, leftover: bool = False) -> Path:
    """The library root's drive away: its slot under a declared volumes directory, empty.

    ``tmp_path`` stands in as the volumes directory, so the library root is a
    slot there; with ``leftover`` the slot is a directory on the boot disk,
    otherwise it is gone, as macOS leaves ``/Volumes`` when a drive unmounts.
    """
    root = plain.library.root
    volumes = root.parent.resolve()
    monkeypatch.setattr(preflight, "volume_mount_locations", lambda: ((volumes, 1),))
    monkeypatch.setattr(preflight, "is_mount_point", lambda _path: False)
    if not leftover:
        shutil.rmtree(root)
    return root


def _tree(top: Path) -> set[Path]:
    return set(top.rglob("*")) if top.exists() else set()


@pytest.mark.parametrize("leftover", [False, True], ids=["absent", "leftover"])
def test_a_night_with_the_library_drive_away_says_so_and_spends_nothing(
    plain, one_pass, monkeypatch, leftover
):
    root = _away(plain, monkeypatch, leftover=leftover)
    before = _tree(root.parent)

    envelope = exited(drive(["sync", "night"]), ExitCode.LIBRARY_UNAVAILABLE)

    cause = envelope["cause"]
    assert cause["reason"] == "library-volume-not-mounted"
    assert cause["remediation"]["remedy"] == Remedy.MOUNT_LIBRARY_VOLUME.value
    assert str(root) in cause["message"]
    assert one_pass.calls == [], "the pass ran with the drive away"
    assert not night_budget.ledger_path().exists(), "the night was charged with the drive away"
    assert _tree(root.parent) == before, "something was made where the drive mounts"
    record = _status()
    assert record["outcome"] == sync_night.REFUSED
    assert record["reason"] == "library-volume-not-mounted"
    assert "asleep on battery" in record["next"]
    assert "crate schedule install --at" in record["next"]
    assert "Full Disk Access" not in json.dumps(record)


def test_a_night_with_only_the_staging_drive_away_says_so_naming_the_folder(
    plain, one_pass, monkeypatch
):
    volumes = (plain.library.root.parent / "Volumes").resolve()
    volumes.mkdir()
    staging = volumes / "INBOX" / "staging"
    monkeypatch.setenv(config.ENV_DOWNLOAD_STAGING, str(staging))
    config.reset_cache()
    monkeypatch.setattr(preflight, "volume_mount_locations", lambda: ((volumes, 1),))
    monkeypatch.setattr(preflight, "is_mount_point", lambda _path: False)

    envelope = exited(drive(["sync", "night"]), ExitCode.LIBRARY_UNAVAILABLE)

    assert envelope["cause"]["reason"] == "library-volume-not-mounted"
    assert f"the staging folder {staging}" in envelope["cause"]["message"]
    # Its drive is not known to be the library's, so the act is the step alone.
    assert envelope["cause"]["remediation"]["remedy"] is None
    assert envelope["cause"]["remediation"]["steps"][0].startswith(
        f"attach the drive that mounts at {volumes / 'INBOX'}"
    )
    assert one_pass.calls == []
    assert list(volumes.iterdir()) == [], "the staging folder was made where its drive mounts"


def test_a_permission_refusal_on_a_mounted_library_still_reads_as_one(
    plain, one_pass, monkeypatch
):
    """Not every refusal near the drive is the drive: a real one keeps its own words."""

    real = preflight.unmounted_slot
    root = plain.library.root.expanduser().absolute()

    def refused(path):
        if Path(path) == root:
            raise PermissionError(13, "Permission denied", str(root))
        return real(path)

    monkeypatch.setattr(preflight, "unmounted_slot", refused)

    envelope = exited(drive(["sync", "night"]), ExitCode.PRECONDITION)

    assert envelope["cause"]["reason"] == "path-permission-denied"
    assert envelope["cause"]["remediation"]["remedy"] == Remedy.GRANT_PATH_ACCESS.value
    assert one_pass.calls == []
    assert _status()["reason"] == "path-permission-denied"


def test_doctor_reads_a_night_the_drive_was_away_with_its_remedy_and_no_full_disk_access(
    plain, one_pass, monkeypatch
):
    _away(plain, monkeypatch)
    exited(drive(["sync", "night"]), ExitCode.LIBRARY_UNAVAILABLE)

    row = _doctor_row(plain)

    assert row.status is doctor.Status.INFO
    assert "no drive was mounted there" in row.detail
    assert "asleep on battery" in row.detail and "crate schedule install --at" in row.detail
    assert "Full Disk Access" not in row.detail


def test_doctor_reads_a_drive_away_firing_over_a_pass_still_owed(plain, one_pass, monkeypatch):
    """The remedy follows the latest firing, kept under ``firing`` beside an owed wait."""
    _write_status(outcome=sync_night.WAITING_GATE, gate_run="G", land_name="P",
                  staging="/s", next="answer the landing gate")
    _away(plain, monkeypatch)
    exited(drive(["sync", "night"]), ExitCode.LIBRARY_UNAVAILABLE)

    record = _status()
    assert record["outcome"] == sync_night.WAITING_GATE, "a refusal erased what is owed"
    row = _doctor_row(plain)
    assert "asleep on battery" in row.detail
    assert record["next"] == "answer the landing gate"


@pytest.mark.parametrize("power", [True, False])
def test_the_record_says_whether_the_pass_started_on_battery(plain, one_pass, monkeypatch, power):
    monkeypatch.setattr(preflight, "on_battery", lambda: power)
    exited(drive(["sync", "night"]))
    assert _status()["on_battery"] is power


def test_a_refused_firing_records_the_power_it_started_on(plain, one_pass, monkeypatch):
    monkeypatch.setattr(preflight, "on_battery", lambda: True)
    _away(plain, monkeypatch)
    exited(drive(["sync", "night"]), ExitCode.LIBRARY_UNAVAILABLE)
    record = _status()
    assert record["on_battery"] is True
    assert record["firing"]["on_battery"] is True


def test_an_unread_power_source_leaves_the_field_out_and_fails_nothing(plain, one_pass):
    # The autouse stand in answers None, as a machine with no pmset does.
    exited(drive(["sync", "night"]))
    assert "on_battery" not in _status()


@pytest.mark.parametrize(
    ("stdout", "code", "expected"),
    [
        ("Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t80%; discharging\n", 0, True),
        ("Now drawing from 'AC Power'\n -InternalBattery-0 (id=1)\t100%; charged\n", 0, False),
        ("Now drawing from 'UPS Power'\n", 0, None),
        ("", 0, None),
        ("Now drawing from 'Battery Power'\n", 1, None),
    ],
    ids=["battery", "ac", "ups", "empty", "failed"],
)
def test_the_power_probe_reads_pmset_and_answers_none_when_it_cannot(
    monkeypatch, stdout, code, expected
):
    import subprocess

    seen: list[list[str]] = []

    def run(argv, **kwargs):
        seen.append(list(argv))
        assert kwargs.get("timeout"), "the probe could hang the night"
        return subprocess.CompletedProcess(argv, code, stdout=stdout, stderr="")

    monkeypatch.setattr(subprocess, "run", run)
    assert REAL_ON_BATTERY() is expected
    assert seen == [list(preflight.PMSET)]


@pytest.mark.parametrize(
    "error",
    [FileNotFoundError(2, "No such file"), PermissionError(13, "denied"),
     __import__("subprocess").TimeoutExpired(["pmset"], 5)],
    ids=["absent", "refused", "timed-out"],
)
def test_the_power_probe_never_fails_the_night(monkeypatch, error):
    import subprocess

    def run(argv, **kwargs):
        raise error

    monkeypatch.setattr(subprocess, "run", run)
    assert REAL_ON_BATTERY() is None


def test_the_drive_away_is_said_first_even_beside_a_held_staging_lock(
    plain, one_pass, monkeypatch, foreign
):
    """The drive is asked before the lock is taken, so the lock is never its first word."""
    foreign(verb="crate sync land")
    _away(plain, monkeypatch)

    envelope = exited(drive(["sync", "night"]), ExitCode.LIBRARY_UNAVAILABLE)

    assert envelope["cause"]["reason"] == "library-volume-not-mounted"
    assert one_pass.calls == []


def test_doctor_appends_no_act_to_a_refusal_that_is_not_a_drive_away(plain, one_pass):
    """Only the drive away gains its act; another refusal's next stays in --last."""
    _staging(plain, "waiting.flac")
    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    step = _status()["next"]
    assert step

    row = _doctor_row(plain)

    assert step not in row.detail


@pytest.mark.parametrize(("power", "words"), [(True, "on battery"), (False, "on mains power")])
def test_last_shows_the_power_the_firing_started_on(plain, one_pass, monkeypatch, power, words):
    monkeypatch.setattr(preflight, "on_battery", lambda: power)
    exited(drive(["sync", "night"]))

    envelope = exited(drive(["sync", "night", "--last"]))

    rows = {row["key"]: row["detail"] for row in envelope["data"]["checks"]}
    assert rows[f"sync.night.{sync_night.POWER_KEY}"] == words


def test_last_has_no_power_row_when_the_power_was_not_read(plain, one_pass):
    exited(drive(["sync", "night"]))
    envelope = exited(drive(["sync", "night", "--last"]))
    assert f"sync.night.{sync_night.POWER_KEY}" not in {
        row["key"] for row in envelope["data"]["checks"]
    }


def test_last_shows_the_refused_firings_power_over_a_pass_still_owed(plain, one_pass, monkeypatch):
    """Round two's drive: the owed pass ran on mains, the refused firing on battery."""
    _write_status(outcome=sync_night.WAITING_GATE, gate_run="G", land_name="P",
                  staging="/s", on_battery=False)
    monkeypatch.setattr(preflight, "on_battery", lambda: True)
    _away(plain, monkeypatch)
    exited(drive(["sync", "night"]), ExitCode.LIBRARY_UNAVAILABLE)
    assert _status()[sync_night.POWER_KEY] is False, "the owed pass's own power was rewritten"

    envelope = exited(drive(["sync", "night", "--last"]))

    rows = {row["key"]: row["detail"] for row in envelope["data"]["checks"]}
    assert rows[f"sync.night.{sync_night.POWER_KEY}"] == "on battery"


def test_last_has_no_power_row_over_an_owed_pass_when_the_refused_firing_read_none(
    plain, one_pass, monkeypatch
):
    _write_status(outcome=sync_night.WAITING_GATE, gate_run="G", land_name="P",
                  staging="/s", on_battery=False)
    _away(plain, monkeypatch)
    exited(drive(["sync", "night"]), ExitCode.LIBRARY_UNAVAILABLE)

    envelope = exited(drive(["sync", "night", "--last"]))

    assert f"sync.night.{sync_night.POWER_KEY}" not in {
        row["key"] for row in envelope["data"]["checks"]
    }


# U1069: the connection is checked first, after a short wait


class _Net:
    """The provider's hosts as the check sees them, on a clock only its pauses move."""

    def __init__(self, down: set[str] | None = None, *, back_at: float | None = None) -> None:
        self.now = 0.0
        self.down = set(sync_night.provider_hosts()) if down is None else down
        self.back_at = back_at
        self.pauses: list[float] = []
        self.probed: list[str] = []

    def connects(self, host: str, *args: Any, **kwargs: Any) -> bool:
        self.probed.append(host)
        if self.back_at is not None and self.now >= self.back_at:
            return True
        return host not in self.down

    def pause(self, seconds: float) -> None:
        self.pauses.append(seconds)
        self.now += seconds


@pytest.fixture
def net(monkeypatch):
    def bind(down: set[str] | None = None, *, back_at: float | None = None) -> _Net:
        stand_in = _Net(down, back_at=back_at)
        monkeypatch.setattr(preflight, "connects", stand_in.connects)
        monkeypatch.setattr(sync_night, "_pause", stand_in.pause)
        monkeypatch.setattr(sync_night, "_monotonic", lambda: stand_in.now)
        return stand_in

    return bind


def test_the_provider_hosts_are_the_clients_own_auth_and_api_hosts():
    assert set(sync_night.provider_hosts()) == {"auth.tidal.com", "api.tidal.com"}


def test_offline_throughout_refuses_after_the_wait_and_opens_and_holds_nothing(
    plain, one_pass, net
):
    offline = net()

    envelope = exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)

    cause = envelope["cause"]
    assert cause["detail"][sync_night.REFUSAL_KEY] == sync_night.OFFLINE
    assert set(cause["detail"]["hosts"]) == set(sync_night.provider_hosts())
    assert offline.now >= preflight.REACH_WAIT_SECONDS, "it gave up before the wait"
    assert offline.now < preflight.REACH_WAIT_SECONDS + preflight.REACH_EVERY_SECONDS
    assert one_pass.calls == []
    assert not night_budget.ledger_path().exists(), "the night was charged offline"
    record = _status()
    assert record["outcome"] == sync_night.REFUSED
    at = NIGHT_AT.astimezone().strftime("%H:%M")
    assert f"no internet at {at}, no calls" in record["line"]
    assert "no connection to the provider" in record["line"]


def test_an_offline_night_is_said_first_beside_a_held_staging_lock(
    plain, one_pass, net, foreign
):
    """Checked before the lock is taken, so an offline firing never holds or meets it."""
    foreign(verb="crate sync land")
    net()

    envelope = exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)

    assert envelope["cause"]["detail"][sync_night.REFUSAL_KEY] == sync_night.OFFLINE


def test_a_connection_back_inside_the_wait_runs_the_pass(plain, one_pass, net):
    waking = net(back_at=30.0)

    exited(drive(["sync", "night"]))

    assert one_pass.calls == [list(sync_night.LAND_ARGV)]
    assert 30.0 <= waking.now < preflight.REACH_WAIT_SECONDS
    assert _status()["outcome"] != sync_night.REFUSED


def test_online_at_once_runs_with_no_pause_and_no_added_field(plain, one_pass, net):
    online = net(down=set())

    exited(drive(["sync", "night"]))

    assert online.pauses == []
    assert set(online.probed) == set(sync_night.provider_hosts())
    assert one_pass.calls == [list(sync_night.LAND_ARGV)]
    assert not {"hosts", "checked", sync_night.OFFLINE} & set(_status())


@pytest.mark.parametrize("host", ["auth.tidal.com", "api.tidal.com"])
def test_one_host_down_and_the_others_up_refuses(plain, one_pass, net, host):
    net(down={host})

    envelope = exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)

    assert envelope["cause"]["detail"]["hosts"] == [host]
    assert one_pass.calls == []


def test_a_probe_that_raises_reads_as_offline_never_a_crash(plain, one_pass, net, monkeypatch):
    net()

    def broken(host, *args, **kwargs):
        raise RuntimeError("resolver gone")

    monkeypatch.setattr(preflight, "connects", broken)

    envelope = exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)

    assert envelope["cause"]["detail"][sync_night.REFUSAL_KEY] == sync_night.OFFLINE
    assert one_pass.calls == []


def test_last_and_doctor_say_an_offline_night_in_plain_words(plain, one_pass, net):
    net()
    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    words = f"no internet at {NIGHT_AT.astimezone().strftime('%H:%M')}, no calls"

    last = exited(drive(["sync", "night", "--last"]))

    assert words in last["data"]["checks"][0]["detail"]
    assert words in _doctor_row(plain).detail


def test_the_next_firing_after_an_offline_refusal_runs_as_normal(plain, net, monkeypatch):
    offline = net()
    refused = _standing(monkeypatch)
    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    assert refused.calls == []

    offline.down = set()
    later = datetime(2026, 11, 23, 3, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(sync_night, "_clock", lambda: later)
    nxt = _standing(monkeypatch)
    exited(drive(["sync", "night"]))
    assert nxt.calls == [list(sync_night.LAND_ARGV)]


def test_an_offline_firing_keeps_the_pass_the_next_night_continues(plain, net, monkeypatch):
    _standing(monkeypatch, _stopped_by(provider_gate.NIGHT))
    drive(["sync", "night"])
    assert _status()["continue_pass"] == "pass-1"

    offline = net()
    drive(["sync", "night"])
    record = _status()
    assert record["continue_pass"] == "pass-1"
    assert record["firing"]["outcome"] == sync_night.REFUSED
    assert "still owed" in record["line"] and "no internet" in record["line"]

    offline.down = set()
    later = datetime(2026, 11, 23, 3, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(sync_night, "_clock", lambda: later)
    nxt = _standing(monkeypatch)
    exited(drive(["sync", "night"]))
    assert nxt.calls == [["sync", "land", "--pairs", "--pass-run", "pass-1"]]


def test_an_offline_lines_first_clause_ends_in_the_plain_words_the_menu_shows(
    plain, one_pass, net
):
    """The app's ``MenuSummary.plainNight`` shows the first clause's last ``": "`` part."""
    net()
    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    words = f"no internet at {NIGHT_AT.astimezone().strftime('%H:%M')}, no calls"

    clause = _status()["line"].split(";", 1)[0]

    assert clause.split(": ")[-1] == words
    assert not set("()'\"`[]{}=") & set(words) and "crate " not in words


def test_the_menu_titles_an_offline_night_whole(plain, one_pass, net):
    """``MenuSummary.nightAction`` clips ``Night pass was refused: `` and the cause at 56."""
    net()
    exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
    cause = _status()["line"].split(";", 1)[0].split(": ")[-1]

    assert len(f"Night pass was refused: {cause}") <= 56


def test_the_offline_words_name_the_macs_own_clock(plain, one_pass, net):
    import time

    net()
    with pytest.MonkeyPatch.context() as zone:
        zone.setenv("TZ", "America/Los_Angeles")
        time.tzset()
        try:
            exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)
            line = _status()["line"]
        finally:
            zone.undo()
            time.tzset()
    # 03:00 UTC on 2026-11-22 is 19:00 the evening before on the Pacific coast.
    assert "no internet at 19:00, no calls" in line


# U1074: a schedule at any hour, daytime included


@pytest.fixture
def utc():
    """The process's local zone held at UTC, so a clock time is the hour the test names."""
    import time

    with pytest.MonkeyPatch.context() as zone:
        zone.setenv("TZ", "UTC")
        time.tzset()
        try:
            yield
        finally:
            zone.undo()
            time.tzset()


def _fired_at(monkeypatch, moment: datetime, *, expect: int = 0) -> dict[str, Any]:
    monkeypatch.setattr(sync_night, "_clock", lambda: moment)
    code, envelope = drive(["sync", "night"])
    assert code == expect, envelope
    return _status()


def test_a_firing_just_after_noon_and_one_just_before_count_against_the_windows_the_guide_names(
    plain, one_pass, monkeypatch, utc
):
    after = _fired_at(monkeypatch, datetime(2026, 12, 7, 12, 5, tzinfo=timezone.utc))
    before = _fired_at(monkeypatch, datetime(2026, 12, 8, 11, 55, tzinfo=timezone.utc))
    next_day = _fired_at(monkeypatch, datetime(2026, 12, 8, 12, 5, tzinfo=timezone.utc))

    # Noon to noon: 12:05 opens the window 11:55 the next day still spends from.
    window = {"from": "2026-12-07T12:00+00:00", "until": "2026-12-08T12:00+00:00"}
    assert after["night"] == before["night"] == "2026-12-07"
    assert after[sync_night.BUDGET_WINDOW_KEY] == before[sync_night.BUDGET_WINDOW_KEY] == window
    assert next_day["night"] == "2026-12-08"
    assert next_day[sync_night.BUDGET_WINDOW_KEY] == {
        "from": "2026-12-08T12:00+00:00", "until": "2026-12-09T12:00+00:00"}
    assert night_budget.read().night == "2026-12-08"


def test_the_line_at_a_daytime_hour_names_the_time_it_ran(plain, one_pass, monkeypatch, utc):
    record = _fired_at(monkeypatch, datetime(2026, 12, 7, 13, 30, tzinfo=timezone.utc))

    assert record["line"].startswith("night of 2026-12-07, run at 13:30: "), record["line"]
    for false_time in ("03:17", "overnight", "tonight", "next night"):
        assert false_time not in record["line"], record["line"]


def test_a_refusal_with_rekordbox_up_reads_the_same_at_14_00_as_at_03_17(
    plain, one_pass, monkeypatch, utc
):
    monkeypatch.setattr(rb_writer, "rekordbox_processes_running", lambda: ("rekordbox",))
    refused = int(ExitCode.REKORDBOX_OPEN)

    night = _fired_at(monkeypatch, datetime(2026, 12, 8, 3, 17, tzinfo=timezone.utc), expect=refused)
    day = _fired_at(monkeypatch, datetime(2026, 12, 8, 14, 0, tzinfo=timezone.utc), expect=refused)

    assert night["line"].startswith("night of 2026-12-07, run at 03:17: ")
    assert day["line"].startswith("night of 2026-12-08, run at 14:00: ")
    assert night["line"].split(": ", 1)[1] == day["line"].split(": ", 1)[1]
    assert (night["reason"], night["next"]) == (day["reason"], day["next"]) == (
        "rekordbox-running", night["next"])
    assert one_pass.calls == []


def test_a_budget_refusal_at_a_daytime_hour_says_no_false_time(plain, one_pass, monkeypatch, utc):
    """Review round one: the budget's words held true for a run at 13:30."""
    moment = datetime(2026, 12, 7, 13, 30, tzinfo=timezone.utc)
    _gate_total(0)
    night_budget._write(
        night_budget.Ledger(night=night_budget.night_of(moment), spent=plain.provider.night_calls),
        night_budget.ledger_path())

    record = _fired_at(monkeypatch, moment, expect=int(ExitCode.REFUSED_BY_POLICY))

    assert record["line"].startswith("night of 2026-12-07, run at 13:30: refused: the night's provider budget")
    assert "noon to noon" in record["line"]
    for false_time in ("tonight", "overnight", "next night"):
        assert false_time not in record["line"], record["line"]
        assert false_time not in (record["next"] or ""), record["next"]


def test_an_unreadable_spend_at_a_daytime_hour_says_no_false_time(plain, one_pass, monkeypatch, utc):
    """Review round two: a mark above the gate's total, read at 13:30."""
    moment = datetime(2026, 12, 7, 13, 30, tzinfo=timezone.utc)
    _gate_total(3)
    night_budget._write(
        night_budget.Ledger(night=night_budget.night_of(moment), spent=0, open_start=10),
        night_budget.ledger_path())

    record = _fired_at(monkeypatch, moment, expect=int(ExitCode.REFUSED_BY_POLICY))

    assert "noon to noon window" in record["line"], record["line"]
    assert "tonight" not in record["line"], record["line"]


# U1089. The night plans the pairs and answers neither of their gates.


def test_a_night_pass_at_the_landing_gate_names_the_pairs_waiting_beside_it(
    machine, monkeypatch, tail
):
    from tests.test_sync_land_pairs import PAIR_RUN, Pairs, _waiting

    _ready(machine, monkeypatch, "101")
    pairs = Pairs(_waiting())
    pairs.bind(monkeypatch, tail)
    envelope = exited(drive(["sync", "night"]), ExitCode.PENDING_HUMAN)
    record = _status()
    # THE LANDING'S GATE IS UNCHANGED.
    assert record["outcome"] == sync_night.WAITING_GATE and record["gate_run"] == "land-run"
    assert (record["pairs_waiting"], record["pair_run"], record["pair_gate"]) == (
        2, PAIR_RUN, "sync.pair.rekordbox")
    assert record["pair_state"] == "waiting"
    assert f"2 playlist pair(s) wait at sync.pair.rekordbox under run {PAIR_RUN}" in record["line"]
    # U1095. ITS REKORDBOX HALF REHEARSED UNDER ITS RUN, here skipped as adds only.
    assert pairs.calls == [
        ["sync", "pair"], ["--run", PAIR_RUN, "sync", "pair", "--rehearse", "--if-required"],
    ]
    words = [" ".join(argv) for argv in tail.calls]
    assert not any("run decide" in w or "session ack" in w or "--actor" in w for w in words)
    assert envelope["data"]["summary"]["night"] == record


def test_a_night_with_nothing_new_and_pairs_waiting_names_the_run_to_answer(plain, monkeypatch):
    waiting = {"state": "waiting", "waiting": 1, "run": "run-p", "gate": "sync.pair.rekordbox"}
    stand_in = _standing(
        monkeypatch, _ok({"checks": [], "summary": {"stopped_at": "sync", "pairs": waiting}}, "no_op")
    )
    code, envelope = drive(["sync", "night"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    record = _status()
    assert record["outcome"] == sync_night.NOTHING
    assert (record["pairs_waiting"], record["pair_run"]) == (1, "run-p")
    assert "1 playlist pair(s) wait at sync.pair.rekordbox under run run-p" in record["line"]
    assert "run-p" in record["next"]
    assert stand_in.calls == [["sync", "land", "--pairs"]]


def test_a_night_whose_pass_planned_no_pairs_keeps_the_fields_empty(plain, one_pass):
    drive(["sync", "night"])
    record = _status()
    assert record["outcome"] == sync_night.NOTHING
    assert (record["pairs_waiting"], record["pair_run"], record["pair_gate"]) == (None, None, None)
    assert record["next"] is None and "playlist pair" not in record["line"]


def test_a_night_whose_pairs_alone_want_the_acknowledgment_is_nothing_new_and_says_so(
    plain, monkeypatch
):
    """The night never mints it, so it is said on the line, never a wait the next firing owes."""
    pairs = {"state": "not-planned", "waiting": None, "run": None, "gate": None,
             "reason": "backup-acknowledgment-missing"}
    answer = (
        int(ExitCode.PENDING_HUMAN),
        {"outcome": "pending", "warnings": [],
         "data": {"checks": [], "summary": {"stopped_at": "backup-acknowledgment-missing",
                                            "ended_at": "sync", "pairs": pairs}}},
    )
    _standing(monkeypatch, answer)
    code, envelope = drive(["sync", "night"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    record = _status()
    assert record["outcome"] == sync_night.NOTHING
    assert record["pair_state"] == "not-planned"
    assert "the playlist pairs were not planned" in record["line"]


def test_a_night_whose_download_landed_nothing_and_whose_pairs_want_the_ack_is_nothing_new(
    machine, monkeypatch, tail
):
    """Round two: a pass that named its list and landed nothing records no landing wait."""
    from tests.test_sync_land_pairs import Pairs

    _ready(machine, monkeypatch, "101", "102", lossy=("101", "102"))
    Pairs(_backup_missing([])).bind(monkeypatch, tail)
    code, envelope = drive(["sync", "night"])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    record = _status()
    assert record["outcome"] == sync_night.NOTHING
    assert "the pass ended at its download step" in record["line"]
    assert "the playlist pairs were not planned" in record["line"]
    assert "landing waits" not in record["line"]
