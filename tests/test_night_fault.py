"""U1226: a night that fails keeps its pass and says where it failed.

A fault out of the sync pass, or out of the night around it, ends as any stop
does: the record names the pass, the step, the cause and one private file with
the traceback, credentials cut. The record is written as the pass begins, so a
killed night reads as never ended, and doctor says when a night that is on is
late or never ended. The pass is the real ``crate sync land`` over
``tests/test_sync_land.py``'s stand ins, or stood in whole; launchd stands in as
the schedule's suite has it. Every credential here is made up.
"""

# ruff: noqa: F811 - the fixtures imported by name

from __future__ import annotations

import json
import os
import stat
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from cratekit.cli import faults, gates, schedule, sync_land, sync_night
from cratekit.cli import status as status_verb
from cratekit.cli import tail as tail_chain
from cratekit.core import config, staging_lock
from cratekit.core.cause import ProviderNoAnswer, refuse
from cratekit.core.exit_codes import ExitCode
from tests import test_sync_land as land
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_night_retry import scheduled  # noqa: F401 - a fixture
from tests.test_schedule import agents, crate, mac  # noqa: F401 - fixtures
from tests.test_sync_night import (  # noqa: F401 - fixtures
    NIGHT_AT,
    _doctor_row,
    _staging,
    _standing,
    _status,
    _write_status,
    at_night,
    foreign,
    net,
    one_pass,
    plain,
)

machine = land.machine
tail = land.tail

SECRET = "zq81hunter2"
KEY = "c0ffee00c0ffee00c0ffee00c0ffee00"


def _raises(exc: BaseException):
    def stand_in(*_args, **_kwargs):
        raise exc

    return stand_in


def _files() -> list[Path]:
    return sorted(faults.folder().glob("*.txt")) if faults.folder().exists() else []


def _rows(argv=("sync", "night", "--last")) -> dict[str, str]:
    return {row["key"]: row["detail"] for row in exited(drive(list(argv)))["data"]["checks"]}


# A fault inside the pass


def test_a_fault_in_a_step_is_found_from_last_alone(machine, monkeypatch, tail):
    """The pass, the step, the cause and the line it was raised on, and a file only the owner reads."""
    land._ready(machine, monkeypatch, "101")
    monkeypatch.setattr(sync_land, "_missing", _raises(KeyError("id")))

    envelope = exited(drive(["sync", "night"]), ExitCode.INTERNAL)

    record = _status()
    assert record["outcome"] == sync_night.STOPPED and record["pass_run"]
    rows = _rows()
    assert rows["sync.night.step"] == sync_land.MISSING
    assert rows["sync.night.cause"] == "internal-error: KeyError: 'id'"
    assert rows["sync.night.pass_run"] == record["pass_run"]
    assert f"--pass-run {record['pass_run']}" in rows["sync.night.next"]
    kept = Path(rows["sync.night.fault_file"])
    assert _files() == [kept]
    text = kept.read_text()
    assert "in _to_its_gate" in text and text.rstrip().endswith("KeyError: 'id'")
    assert stat.S_IMODE(kept.stat().st_mode) == 0o600
    assert stat.S_IMODE(kept.parent.stat().st_mode) == 0o700
    # THE CAUSE NAMES THE FILE; the line the app shows does not, and neither holds the trace.
    assert any(str(kept) in step for step in envelope["cause"]["remediation"]["steps"])
    assert str(kept) not in record["line"]
    assert "Traceback" not in json.dumps(envelope) + json.dumps(record)


def test_a_fault_inside_a_steps_own_verb_keeps_that_verbs_traceback(plain, monkeypatch):
    """A step's verb is dispatched whole, so its boundary keeps the file the night then names."""
    from cratekit.sync import cli as sync_cli

    monkeypatch.setattr(sync_land, "preflight", lambda report, cfg: None)
    broken = _raises(LookupError("no such crate"))
    monkeypatch.setattr(sync_cli, "all_sources", broken)

    exited(drive(["sync", "night"]), ExitCode.INTERNAL)

    record = _status()
    assert record["step"] == sync_land.SYNC
    text = Path(record["fault_file"]).read_text()
    assert "LookupError: no such crate" in text and "stand_in" in text


@pytest.mark.parametrize("raised", ["refusal", "silence", "exit"])
def test_every_other_ending_out_of_the_pass_keeps_it_too(machine, monkeypatch, tail, raised):
    """A plain refusal, and a provider that never answered, keep their own reason and no
    file, being no fault; a process exit is one."""
    land._ready(machine, monkeypatch, "101")
    exc, reason = {
        "refusal": (refuse("staging-held", "another pass is staging", origin=("a",)), "staging-held"),
        "silence": (ProviderNoAnswer("Tidal did not answer in time"), "provider-no-answer"),
        "exit": (SystemExit(2), "internal-error"),
    }[raised]
    monkeypatch.setattr(sync_land, "_missing", _raises(exc))

    drive(["sync", "night"])

    record = _status()
    assert record["outcome"] == sync_night.STOPPED and record["pass_run"]
    assert record["step"] == sync_land.MISSING
    assert record["reason"] == reason
    assert bool(record["fault_file"]) is (raised == "exit") is bool(_files())


def test_a_pass_with_no_configuration_names_no_step_of_one(at_night):
    cause = drive(["sync", "land"])[1]["cause"]
    assert (cause["reason"], cause["detail"]) == ("config-unusable", {"kind": "ConfigMissing"})


def test_a_fault_before_the_pass_has_an_id_names_none_and_ends_the_same_way(
    machine, monkeypatch, tail
):
    land._ready(machine, monkeypatch, "101")
    monkeypatch.setattr(sync_land, "_sync", _raises(ValueError("no pass yet")))

    exited(drive(["sync", "night"]), ExitCode.INTERNAL)

    record = _status()
    assert (record["outcome"], record["step"], record["pass_run"]) == (
        sync_night.STOPPED, sync_land.SYNC, None,
    )
    assert Path(record["fault_file"]).is_file()


def test_a_fault_after_a_sync_that_queued_nothing_names_no_pass_to_continue(
    machine, monkeypatch, tail
):
    """``sync all`` names its own run though it queued nothing, and no ``--pass-run`` takes it."""
    land.bind_playlists(monkeypatch)
    monkeypatch.setattr(sync_land, "_owned", _raises(KeyError("name")))

    envelope = exited(drive(["sync", "land"]), ExitCode.INTERNAL)

    assert envelope["cause"]["detail"]["sync_land"]["summary"]["pass_run"] is None
    assert not any("--pass-run" in step for step in envelope["cause"]["remediation"]["steps"])


def test_an_interrupt_still_stops_at_once_and_reads_as_never_ended(machine, monkeypatch, tail):
    land._ready(machine, monkeypatch, "101")
    monkeypatch.setattr(sync_land, "_missing", _raises(KeyboardInterrupt()))

    with pytest.raises(KeyboardInterrupt):
        drive(["sync", "night"])

    assert _files() == []
    assert "never ended" in _rows()["sync.night.pass"]


# What the file may hold


def _credentials() -> dict[str, str]:
    address = f"https://api.example.com/v1/tracks?page=2&sessionId={SECRET}"
    return {
        "an address's query": f"GET {address} failed",
        "an unknown name in an address": f"GET https://cdn.example.com/a.flac?zz={SECRET}",
        "a login in an address": f"https://someone:{SECRET}@api.example.com/v1",
        "a key in a signed path": f"https://cdn.example.com/{KEY}/0.flac",
        "a header": f"Authorization: Bearer {SECRET}",
        "a header of several values": f"Cookie: theme=dark; plain={SECRET}",
        "a header of another scheme": f"Authorization: OAuth {SECRET}",
        "a header in a mapping": f"{{'Cookie': 'a=1; b={SECRET}'}}",
        "a bearer alone": f"sent Bearer {SECRET}",
        "a mapping": f"{{'sessionId': '{SECRET}', 'page': 2}}",
        "a named value": f"access_token={SECRET}&page=2",
        "an escaped one": f"client_secret%3D{SECRET}",
        "a long key with no name": f"rejected {KEY}",
        "a quoted value cut short": f'{{"access_token": "{SECRET} ',
        "a pair": f"('X-Made-Token', '{SECRET}')",
        "quotes escaped once more": f'{{\\"sessionId\\": \\"{SECRET}\\"}}',
        "an object's own form": f"Session(id='{SECRET}')",
        "a device's code": f"device_code={SECRET}",
        "a pair of a name and a value": f'{{"name": "token", "value": "{SECRET}"}}',
        "a header folded": f"Cookie: a=1;\n  b={SECRET}",
    }


@pytest.mark.parametrize("shape", sorted(_credentials()))
def test_no_credential_reaches_the_file_from_any_exception_in_the_chain(plain, shape):
    text = _credentials()[shape]
    try:
        try:
            raise OSError(text)
        except OSError as first:
            raise RuntimeError(f"again: {text}") from first
    except RuntimeError as exc:
        exc.add_note(f"noted: {text}")
        exc.__cause__.__context__ = ExceptionGroup("several", [ValueError(text)])
        path, unwritten = faults.keep(exc, "run-a")

    assert unwritten is None
    kept = path.read_text()
    assert SECRET not in kept and KEY not in kept
    assert faults.CUT in kept or "example.com" in kept
    for said in ("OSError", "RuntimeError", "again:", "noted:", "ValueError", "Within it"):
        assert said in kept, said
    assert "test_no_credential_reaches_the_file" in kept, "the place it was raised was cut"


@pytest.mark.parametrize("access", [False, True])
@pytest.mark.parametrize("shape", [
    "an address's query", "a header", "a mapping", "a named value", "a key in a signed path",
    "a long key with no name",
])
def test_no_named_credential_reaches_the_record_the_run_or_the_envelope(
    machine, monkeypatch, tail, shape, access
):
    """A refused path under it is said by its access, and its words are cut the same."""
    land._ready(machine, monkeypatch, "101")
    exc = RuntimeError(_credentials()[shape])
    exc.__cause__ = PermissionError(13, "Permission denied", "/made/up") if access else None
    monkeypatch.setattr(sync_land, "_missing", _raises(exc))

    _code, envelope = drive(["sync", "night"])

    assert _status()["reason"] == ("path-permission-denied" if access else "internal-error")

    state = "".join(
        path.read_text(errors="replace")
        for path in config.state_path("run_state").parent.rglob("*")
        if path.is_file() and path.suffix in (".json", ".txt")
    )
    assert SECRET not in json.dumps(envelope) + state and KEY not in json.dumps(envelope) + state
    assert "RuntimeError" in state


@pytest.mark.parametrize("said", [
    "KeyError: 'token'",
    "cannot import name 'load_config' from 'cratekit.cli.output'",
    "no file at '/music/2024/Night Track (Extended Mix).flac'",
    "run 2026-12-19T04:16:06Z-288b122d74b73f06 stopped",
    "KeyError: ('session', 'title')",
    "no such columns 'session_id', 'title', 'artist'",
    "open_session(path, mode) failed",
])
def test_an_ordinary_sentence_is_kept_as_it_is(said):
    assert faults.cut(said) == said


def test_a_message_quoting_a_whole_answer_is_bounded(plain):
    path, _ = faults.keep(RuntimeError("word " * 100_000), "run-a")
    assert path.stat().st_size < 2 * faults.MAX_MESSAGE
    assert "more characters" in path.read_text()


@pytest.mark.parametrize("before", ['{"access_token": "', "rejected "])
def test_a_message_is_never_bounded_inside_a_credential(plain, before):
    """Half a key has no longer a key's shape, so the bound falls before it."""
    lead = "word " * (faults.MAX_MESSAGE // 5)
    lead = lead[: faults.MAX_MESSAGE - len(before) - 12 - len("RuntimeError: ")] + " " + before
    path, _ = faults.keep(RuntimeError(lead + KEY + "00 and more"), "run-a")
    assert KEY[:6] not in path.read_text()


def test_a_long_traceback_keeps_its_end(plain, monkeypatch):
    monkeypatch.setattr(faults, "MAX_CHARS", 100)
    path, _ = faults.keep(KeyError("id"), "run-a")
    assert "left out" not in path.read_text()
    path, _ = faults.keep(RuntimeError("word " * 100 + "end"), "run-a")
    text = path.read_text()
    assert text.startswith("[the first ") and text.rstrip().endswith("end")


def test_an_exception_that_cannot_say_itself_is_still_the_fault(machine, monkeypatch, tail):
    class Mute(Exception):
        def __str__(self):
            raise ValueError("no words")

    land._ready(machine, monkeypatch, "101")
    monkeypatch.setattr(sync_land, "_missing", _raises(Mute()))
    exited(drive(["sync", "night"]), ExitCode.INTERNAL)
    record = _status()
    assert record["step"] == sync_land.MISSING and record["pass_run"]
    assert "Mute: its own words could not be read" in record["cause"]


def test_only_the_newest_files_are_kept_and_nothing_else_is_removed(plain):
    folder = faults.folder()
    folder.mkdir(parents=True)
    for number in range(faults.KEPT + 5):
        old = folder / f"run-{number:03}.txt"
        old.write_text("old")
        os.utime(old, (1_000_000 + number, 1_000_000 + number))
    (folder / "notes.md").write_text("a person's own")

    path, _ = faults.keep(KeyError("id"), "run-000")

    names = [one.name for one in _files()]
    assert len(names) == faults.KEPT and path.name in names
    assert "run-005.txt" not in names and "run-006.txt" in names
    assert (folder / "notes.md").exists()


# A record that cannot be written


def test_a_traceback_that_cannot_be_written_leaves_the_fault_the_one_reported(
    machine, monkeypatch, tail
):
    land._ready(machine, monkeypatch, "101")
    monkeypatch.setattr(sync_land, "_missing", _raises(KeyError("id")))
    faults.folder().parent.mkdir(parents=True, exist_ok=True)
    faults.folder().write_text("a file where the folder goes")

    envelope = exited(drive(["sync", "night"]), ExitCode.INTERNAL)

    assert envelope["cause"]["message"] == "KeyError: 'id'"
    assert envelope["cause"]["detail"][faults.UNWRITTEN_KEY]
    record = _status()
    assert record["pass_run"] and record["fault_file"] is None
    assert record["cause"] == "internal-error: KeyError: 'id'"


def test_a_night_record_that_cannot_be_written_leaves_the_fault_reported(
    plain, monkeypatch
):
    def full(target, record, what):
        return f"{what} could not be written"

    monkeypatch.setattr(tail_chain, "dispatch", _raises(KeyError("id")))
    monkeypatch.setattr(sync_night.night_retry, "save_json", full)

    envelope = exited(drive(["sync", "night"]), ExitCode.INTERNAL)

    assert envelope["cause"]["message"] == "KeyError: 'id'"
    assert "could not be written" in envelope["cause"]["detail"]["status_unwritten"]


def test_a_run_record_that_cannot_be_written_is_a_warning_beside_the_fault(
    machine, monkeypatch, tail
):
    land._ready(machine, monkeypatch, "101")
    monkeypatch.setattr(sync_land, "_missing", _raises(KeyError("id")))
    monkeypatch.setattr(gates, "save_failed", _raises(OSError("no room")))

    envelope = exited(drive(["sync", "land"]), ExitCode.INTERNAL)

    assert envelope["cause"]["message"] == "KeyError: 'id'"
    assert "run-unrecorded" in {one["code"] for one in envelope["warnings"]}


@pytest.mark.parametrize("record", ["kept", "unwritten"])
def test_a_night_whose_calls_cannot_be_closed_still_reports_its_pass(
    machine, monkeypatch, tail, record
):
    """A full disk raises again after the pass, and the pass's own fault is the one reported."""
    land._ready(machine, monkeypatch, "101")
    monkeypatch.setattr(sync_land, "_missing", _raises(KeyError("id")))
    monkeypatch.setattr(sync_night.night_budget, "close_night", _raises(OSError(28, "No space left")))
    if record == "unwritten":
        monkeypatch.setattr(sync_night, "_ended", _raises(OSError(28, "No space left")))

    envelope = exited(drive(["sync", "night"]), ExitCode.INTERNAL)

    assert envelope["cause"]["message"] == "KeyError: 'id'"
    written = _status()
    if record == "kept":
        assert written["step"] == sync_land.MISSING and written["pass_run"]
        assert "provider calls not read" in written["line"]
    else:
        assert written["outcome"] == sync_night.STARTED, "a refusal was written over the pass"


def test_a_fault_after_a_quiet_pass_is_reported_and_leaves_its_record(plain, one_pass, monkeypatch):
    monkeypatch.setattr(sync_night, "_cut_clips", _raises(KeyError("clip")))
    envelope = exited(drive(["sync", "night"]), ExitCode.INTERNAL)
    assert envelope["cause"]["message"] == "KeyError: 'clip'"
    assert _status()["outcome"] == sync_night.NOTHING


# A failed run is a run


def test_a_failed_pass_is_kept_as_a_run_and_run_show_says_why(machine, monkeypatch, tail):
    land._ready(machine, monkeypatch, "101")
    monkeypatch.setattr(sync_land, "_missing", _raises(KeyError("id")))

    run_id = exited(drive(["sync", "land"]), ExitCode.INTERNAL)["run_id"]

    state = gates.load(run_id)
    assert state.failed["reason"] == "internal-error"
    assert Path(state.failed["fault_file"]).stem == run_id
    assert state.related_runs[sync_land.PASS_ROLE]
    shown = exited(drive(["run", "show", run_id]))["data"]
    assert "KeyError" in {row["key"]: row["detail"] for row in shown["checks"]}["run.failed"]
    assert shown["summary"]["failed"] == state.failed


def test_a_run_that_goes_on_after_its_failure_reads_as_failed_no_longer(
    machine, monkeypatch, tail
):
    land._ready(machine, monkeypatch, "101")
    with monkeypatch.context() as broken:
        broken.setattr(sync_land, "_missing", _raises(KeyError("id")))
        run_id = exited(drive(["sync", "land"]), ExitCode.INTERNAL)["run_id"]
    pass_run = gates.load(run_id).related_runs[sync_land.PASS_ROLE]
    drive(["--run", run_id, "sync", "land", "--pass-run", pass_run])
    assert gates.load(run_id).failed is None


def test_another_verbs_refusal_is_not_kept_and_a_plain_read_keeps_no_traceback(plain, monkeypatch):
    refused = drive(["run", "show", "no-such-run"])[1]
    assert refused["cause"] and gates.load(refused["run_id"]).failed is None
    kept = set(gates.run_dir().glob("*"))
    monkeypatch.setattr(status_verb, "status", _raises(KeyError("id")))
    exited(drive(["status"]), ExitCode.INTERNAL)
    assert set(gates.run_dir().glob("*")) == kept and _files() == []


def test_a_night_refused_before_its_pass_is_kept_as_a_run(plain, one_pass):
    _staging(plain, "a.flac")
    run_id = exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)["run_id"]
    assert gates.load(run_id).failed["reason"] == "refused-by-policy"


def test_a_failure_keeps_no_answer_and_no_offer_the_failing_run_took():
    fresh = gates.RunState(run_id="run-new", verb="sync.land", created="then", argv=("sync", "land"))
    fresh.offers, fresh.open_gate = {"a.gate": "digest"}, "a.gate"
    gates.save_failed(fresh, {"reason": "internal-error"})
    kept = gates.load("run-new")
    assert (kept.offers, kept.open_gate, kept.argv) == ({}, None, ("sync", "land"))

    waiting = gates.RunState(run_id="run-old", verb="sync.land", created="then")
    waiting.offers, waiting.open_gate = {"a.gate": "digest"}, "a.gate"
    gates.save(waiting)
    waiting.offers, waiting.open_gate = {}, None
    gates.save_failed(waiting, {"reason": "internal-error"})
    kept = gates.load("run-old")
    assert (kept.offers, kept.open_gate) == ({"a.gate": "digest"}, "a.gate")
    assert kept.failed == {"reason": "internal-error"}


def test_a_run_record_from_before_reads_as_it_did():
    old = {"version": gates.RUN_SCHEMA_VERSION, "run_id": "r", "verb": "sync.land", "created": "c"}
    state = gates.RunState.from_json(old)
    assert state.failed is None and "failed" not in state.to_json()


# Started, killed, running


class _Killed(BaseException):
    """The process gone: nothing below the kernel answers it."""


def test_a_night_killed_in_its_pass_reads_as_never_ended_and_names_the_pass(
    machine, monkeypatch, tail
):
    land._ready(machine, monkeypatch, "101")
    monkeypatch.setattr(sync_land, "_missing", _raises(_Killed()))
    with pytest.raises(_Killed):
        drive(["sync", "night"])

    written = json.loads(sync_night.status_path().read_text())
    assert (written["outcome"], written["ended"]) == (sync_night.STARTED, None)

    rows = _rows()
    assert "started and never ended" in rows["sync.night.pass"]
    taken = rows["sync.night.pass_run"]
    assert sync_land._land_record(
        next(p.stem for p in gates.run_dir().glob("*.json")
             if gates.load(p.stem).related_runs.get(sync_land.NIGHT_ROLE) == written["run_id"])
    ).related_runs[sync_land.PASS_ROLE] == taken
    assert f"--pass-run {taken}" in rows["sync.night.next"]


def test_a_night_reads_as_running_while_its_pass_runs(plain, monkeypatch):
    seen: list[str] = []

    def during(argv):
        seen.append(sync_night.settle(sync_night.read_status())["line"])
        return land._ok({"checks": [], "summary": {"stopped_at": "sync"}}, "no_op")

    monkeypatch.setattr(tail_chain, "dispatch", during)
    exited(drive(["sync", "night"]))
    assert seen[0].endswith("started, running now")
    assert _status()["outcome"] == sync_night.NOTHING and _status()["ended"]


def test_the_lock_tells_another_processs_running_night_from_one_that_died(plain, foreign):
    lock = foreign(verb="crate sync night", run_id="night-1")
    assert staging_lock.held_by("night-1") is True
    assert staging_lock.held_by("night-2") is False
    lock.release()
    assert staging_lock.held_by("night-1") is False
    staging_lock.lock_path().unlink()
    assert staging_lock.held_by("night-1") is False
    staging_lock.lock_path().mkdir()
    assert staging_lock.held_by("night-1") is None


def test_a_killed_night_that_was_continuing_a_pass_is_continued_by_the_next(plain, monkeypatch):
    _write_status(outcome=sync_night.STOPPED, continue_pass="pass-7", pass_run="pass-7")
    monkeypatch.setattr(tail_chain, "dispatch", _raises(_Killed()))
    with pytest.raises(_Killed):
        drive(["sync", "night"])
    after = _standing(monkeypatch)

    exited(drive(["sync", "night"]))

    assert after.calls == [[*sync_night.LAND_ARGV, "--pass-run", "pass-7"]]


# The next night after each


@pytest.mark.parametrize("ending", ["fault", "access", "kill"])
def test_the_next_night_refused_beside_what_it_left_still_names_the_pass(
    machine, monkeypatch, tail, ending
):
    cfg, _script = land._ready(machine, monkeypatch, "101")
    denied = PermissionError(13, "Permission denied", "/made/up")
    exc = {"fault": KeyError("id"), "access": denied, "kill": _Killed()}[ending]
    monkeypatch.setattr(sync_land, "_keep", _raises(exc))
    if ending == "kill":
        with pytest.raises(_Killed):
            drive(["sync", "night"])
    else:
        drive(["sync", "night"])
    before = _rows()

    envelope = exited(drive(["sync", "night"]), ExitCode.REFUSED_BY_POLICY)

    assert envelope["cause"]["detail"][sync_night.REFUSAL_KEY] == sync_night.OCCUPIED
    assert any(before["sync.night.pass_run"] in one for one in envelope["cause"]["remediation"]["steps"])
    rows = _rows()
    for key in ("sync.night.pass_run", "sync.night.next", "sync.night.outcome"):
        assert rows[key] == before[key], key
    if ending != "kill":
        assert rows["sync.night.fault_file"] == before["sync.night.fault_file"]
    assert "refused" in rows["sync.night.pass"] and "still owed" in rows["sync.night.pass"]


def test_a_night_after_a_fault_with_nothing_staged_runs_a_new_pass(plain, monkeypatch):
    monkeypatch.setattr(tail_chain, "dispatch", _raises(KeyError("id")))
    exited(drive(["sync", "night"]), ExitCode.INTERNAL)
    after = _standing(monkeypatch)
    exited(drive(["sync", "night"]))
    assert after.calls == [list(sync_night.LAND_ARGV)]
    assert _status()["outcome"] == sync_night.NOTHING and _status()["fault_file"] is None


def test_what_a_fault_left_reads_as_settled_once_its_pass_has_landed(plain, monkeypatch):
    record = {"outcome": sync_night.STOPPED, "reason": "internal-error", "pass_run": "p",
              "land_name": "p", "line": "stopped"}
    monkeypatch.setattr(sync_night, "_landed", lambda cfg, name: False)
    assert sync_night.settle(record, plain) == record
    monkeypatch.setattr(sync_night, "_landed", lambda cfg, name: name == "p")
    assert sync_night.settle(record, plain)["outcome"] == sync_night.SETTLED


def test_a_fault_is_known_without_its_file_and_a_running_night_is_never_settled(
    plain, foreign, monkeypatch
):
    """An access refusal whose traceback could not be written is still a pass left behind."""
    monkeypatch.setattr(sync_night, "_landed", lambda cfg, name: True)
    denied = {"outcome": sync_night.STOPPED, "reason": "path-permission-denied", "pass_run": "p",
              "line": "x"}
    assert sync_night.settle(denied, plain)["outcome"] == sync_night.STOPPED
    denied["fault_unwritten"] = "no room"
    assert sync_night.settle(denied, plain)["outcome"] == sync_night.SETTLED
    foreign(verb="crate sync night", run_id="night-1")
    running = {"outcome": sync_night.STARTED, "run_id": "night-1", "pass_run": "p", "begun": "x"}
    assert sync_night.settle(running, plain)["outcome"] == sync_night.STARTED


@pytest.mark.parametrize("after", ["_cut_clips", "refused first"])
def test_the_passs_own_fault_is_reported_over_one_met_beside_it(plain, monkeypatch, after):
    """One raised after the pass, and a budget that would not open, over a night gone before."""
    _write_status(line="night w: nothing new to land")
    if after == "_cut_clips":
        monkeypatch.setattr(tail_chain, "dispatch", _raises(KeyError("id")))
        monkeypatch.setattr(sync_night, "_cut_clips", _raises(KeyError("clip")))
        envelope = exited(drive(["sync", "night"]), ExitCode.INTERNAL)
        assert envelope["cause"]["message"] == "KeyError: 'id'"
        assert _status()["outcome"] == sync_night.STOPPED
    else:
        # Its own start is on the record, and its refusal is what replaces it.
        monkeypatch.setattr(sync_night.provider_gate, "night", _raises(KeyError("budget")))
        envelope = exited(drive(["sync", "night"]), ExitCode.INTERNAL)
        assert envelope["cause"]["message"] == "KeyError: 'budget'"
        assert _status()["run_id"] == envelope["run_id"] and _status()["ended"]


@pytest.mark.parametrize("written", [
    {"outcome": sync_night.STARTED, "run_id": "gone", "begun": "night x: started"},
    {"outcome": sync_night.STOPPED, "reason": "internal-error"},
])
def test_a_pass_ended_before_its_listing_named_it_settles_by_its_run(plain, monkeypatch, written):
    record = {"pass_run": "2026-01-01T00:00:00Z-made", "land_name": None, "line": "x", **written}
    monkeypatch.setattr(
        sync_night, "_landed", lambda cfg, name: name == "2026-01-01T000000Z-made_synced"
    )
    settled = sync_night.settle(record, plain)
    assert settled["outcome"] == sync_night.SETTLED and settled["next"] is None


def test_a_fault_in_the_nights_own_checks_leaves_a_record_with_its_file(plain, one_pass, monkeypatch):
    monkeypatch.setattr(sync_night, "_no_live_job", _raises(KeyError("id")))
    exited(drive(["sync", "night"]), ExitCode.INTERNAL)
    record = _status()
    assert record["outcome"] == sync_night.REFUSED and one_pass.calls == []
    assert record["step"] == sync_night.BEFORE_PASS
    assert Path(record["fault_file"]).is_file()


def test_a_refused_firing_never_writes_a_night_that_ended_since_over_with_its_start(
    plain, one_pass, monkeypatch
):
    """The other night was running when this one read the record, and ended while it looked."""
    _write_status(outcome=sync_night.STARTED, line="night x: started", begun="night x: started",
                  run_id="other", ended=None)

    def ends_meanwhile(cfg):
        _write_status(line="night x: nothing new to land")
        raise refuse("staging-held", "held", origin=("a",))

    monkeypatch.setattr(sync_night, "_drives_mounted", ends_meanwhile)
    drive(["sync", "night"])
    assert "never ended" not in _status()["line"]
    assert _status()["outcome"] == sync_night.REFUSED


def test_a_refused_firing_never_writes_over_a_night_that_began_since(plain, one_pass, monkeypatch):
    _write_status(line="night w: nothing new to land")

    def begins_meanwhile(cfg):
        _write_status(outcome=sync_night.STARTED, begun="night x: started", run_id="other", ended=None)
        raise refuse("staging-held", "held", origin=("a",))

    monkeypatch.setattr(sync_night, "_drives_mounted", begins_meanwhile)
    drive(["sync", "night"])
    assert json.loads(sync_night.status_path().read_text())["outcome"] == sync_night.STARTED


def test_last_names_the_traceback_of_a_firing_refused_over_an_owed_pass(plain, one_pass, monkeypatch):
    _write_status(outcome=sync_night.WAITING_GATE, line="waits", pass_run="p")
    monkeypatch.setattr(sync_night, "_no_live_job", _raises(KeyError("id")))
    exited(drive(["sync", "night"]), ExitCode.INTERNAL)
    assert Path(_rows()["sync.night.firing.fault_file"]) in _files()


# doctor


def _at_the_mac(monkeypatch, moment: datetime) -> None:
    monkeypatch.setattr(schedule, "now", lambda: moment.astimezone())


def _installed_long_ago(agents) -> None:  # noqa: F811
    stamp = (NIGHT_AT - timedelta(days=30)).timestamp()
    os.utime(agents / schedule.PLIST_NAME, (stamp, stamp))


def _due_after(moment: datetime) -> datetime:
    return schedule.next_run(schedule.read_agent().at, moment.astimezone())


@pytest.fixture
def on(scheduled, agents, one_pass):  # noqa: F811
    """The night on for a month, its last firing at ``NIGHT_AT``."""
    _installed_long_ago(agents)
    exited(drive(["sync", "night"]))
    return scheduled


def test_doctor_says_nothing_of_a_night_on_time_and_warns_once_it_is_a_day_late(
    on, plain, monkeypatch
):
    due = _due_after(NIGHT_AT)
    _at_the_mac(monkeypatch, due + schedule.LATE)
    assert "warn:" not in _doctor_row(plain).detail
    _at_the_mac(monkeypatch, due + schedule.LATE + timedelta(minutes=1))
    row = _doctor_row(plain)
    assert row.detail.startswith("warn: the night is on and has not run since ")
    assert row.status.value == "info", "doctor never fails over a night"


@pytest.mark.parametrize("off", ["removed", "unloaded"])
@pytest.mark.parametrize("ending", ["late", "killed"])
def test_doctor_says_nothing_while_the_night_is_off(on, plain, agents, monkeypatch, off, ending):
    if ending == "killed":
        _write_status(outcome=sync_night.STARTED, begun="night x: started", run_id="gone", ended=None)
    _at_the_mac(monkeypatch, NIGHT_AT + timedelta(days=9))
    assert "warn:" in _doctor_row(plain).detail
    if off == "removed":
        exited(drive(["schedule", "remove"]))
    else:
        on.loaded.clear()
    assert "warn:" not in _doctor_row(plain).detail


def test_doctor_warns_of_a_night_that_never_ended_and_not_of_one_running(
    on, plain, foreign, monkeypatch
):
    _at_the_mac(monkeypatch, NIGHT_AT + timedelta(hours=1))
    _write_status(outcome=sync_night.STARTED, begun="night x: started", run_id="night-1", ended=None)
    lock = foreign(verb="crate sync night", run_id="night-1")
    assert "running now" in _doctor_row(plain).detail
    assert "warn:" not in _doctor_row(plain).detail
    lock.release()
    assert _doctor_row(plain).detail.startswith("warn: the last night started and never ended")


def test_doctor_counts_from_the_day_the_night_was_turned_on(scheduled, agents, plain, monkeypatch):
    """A record of long ago says nothing of a night turned on today; none in a month does."""
    _write_status(started="2026-01-01T03:17:00+00:00", ended="2026-01-01T03:20:00+00:00")
    stamp = NIGHT_AT.timestamp()
    os.utime(agents / schedule.PLIST_NAME, (stamp, stamp))
    _at_the_mac(monkeypatch, NIGHT_AT + timedelta(hours=20))
    assert "warn:" not in _doctor_row(plain).detail
    sync_night.status_path().unlink()
    _at_the_mac(monkeypatch, NIGHT_AT + timedelta(days=9))
    assert "has not run since it was installed" in _doctor_row(plain).detail


def test_a_firing_refused_over_an_owed_pass_counts_as_the_night_having_run(
    on, plain, monkeypatch
):
    _write_status(
        outcome=sync_night.WAITING_GATE, started="2026-11-01T03:17:00+00:00",
        ended="2026-11-01T03:20:00+00:00", firing={"ended": NIGHT_AT.isoformat(), "line": "refused"},
    )
    _at_the_mac(monkeypatch, _due_after(NIGHT_AT))
    assert "warn:" not in _doctor_row(plain).detail


def test_a_night_record_from_before_reads_as_it_did(plain):
    _write_status(outcome=sync_night.STOPPED, reason="rekordbox-open", pass_run="p", line="as it was")
    rows = _rows()
    assert rows["sync.night.pass"] == "as it was"
    assert not {"sync.night.step", "sync.night.cause", "sync.night.fault_file"} & set(rows)
    assert not sync_night._owed(_status())


def test_doctor_says_a_night_that_cannot_run_is_late_too(on, plain, crate, monkeypatch):
    """Its program is gone, so launchd fires it and nothing runs."""
    _at_the_mac(monkeypatch, NIGHT_AT + timedelta(days=9))
    monkeypatch.setattr(schedule, "crate_runs", lambda path: False)
    assert "has not run since" in _doctor_row(plain).detail


def test_doctor_reads_the_nights_record_and_lock_from_the_agents_own_state(on, plain, monkeypatch):
    seen: list = []
    monkeypatch.setattr(
        sync_night, "settle", lambda record, cfg=None, *, lock=None: seen.append(lock) or record
    )
    schedule.night_trouble()
    state = Path(schedule.read_agent().environment[config.ENV_STATE_DIR])
    assert seen == [state / config.state_file(staging_lock.STATE_KEY).relative]


def test_doctor_says_when_launchd_will_not_say_whether_the_night_is_on(on, plain, monkeypatch):
    monkeypatch.setattr(schedule, "loaded", lambda: ("unknown", "no answer"))
    assert "could not be read from launchd" in _doctor_row(plain).detail
