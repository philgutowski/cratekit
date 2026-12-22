"""``crate sync land`` downloads and runs its tail with rekordbox open, and stops before
it reads the library again (U1149).

The sync, the intake and the missing list sit behind the preflight as before.
Once the list is made the download and the tail over staging run whether
rekordbox is open or not, and the pass checks again, before its rehearsal or,
unrehearsed, its landing: rekordbox, its agent or a backup up stops it there,
every step before kept, and ``--pass-run`` continues it once they are gone.
Before the download starts the pass says which kind it is: over
:data:`cratekit.cli.sync_land.OPEN_TRACKS` tracks rekordbox may be opened, at
or under it is kept closed. The tail and the landing stand in as in
:mod:`tests.test_sync_land`.
"""

# ruff: noqa: F811, the fixtures below are imported from the sync land suites by name
from __future__ import annotations

import contextlib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from cratekit.cli import sync_land
from cratekit.core import jobs, rb_writer
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_sync_land import (  # noqa: F401 - fixtures by name
    _by_key,
    _check,
    _enqueue,
    _ready,
    _summary,
    machine,
    tail,
)
from tests.test_sync_land_rehearsal import Landing, landing, native  # noqa: F401

REHEARSAL_ROW = f"sync.land.{sync_land.CLOSED_AGAIN}"
SAID_ROW = f"sync.land.{sync_land.REKORDBOX}"


class Host:
    """rekordbox and its agent as the probes read them, opened when the list is made."""

    def __init__(self, monkeypatch, tail, *, process: str = "rekordbox") -> None:
        self.open = False
        self.opened = 0
        probe = "rekordbox_running" if process == "rekordbox" else "rekordbox_agent_running"
        monkeypatch.setattr(rb_writer, probe, lambda: self.open)
        real = tail.__call__

        def calling(argv: list[str]) -> tuple[int, dict[str, Any]]:
            answer = real(argv)
            if argv[:2] == ["intake", "missing"] and not self.opened:
                # THE LIST IS MADE: the person opens rekordbox for the download, once.
                self.open = True
                self.opened += 1
            return answer

        monkeypatch.setattr(sync_land.tail, "dispatch", calling)


def _rows(envelope: dict[str, Any]) -> dict[str, dict[str, Any]]:
    cause = envelope.get("cause") or {}
    data = (cause.get("detail") or {}).get("sync_land") or envelope["data"]
    return {row["key"]: row for row in data["checks"]}


def _stopped_naming(
    envelope: dict[str, Any], process: str, step: str, *, flags: str = ""
) -> None:
    assert envelope["cause"]["reason"] == "rekordbox-running", envelope["cause"]
    assert process in envelope["cause"]["message"]
    summary = _summary(envelope)
    assert summary["stopped_at"] == step
    steps = envelope["cause"]["remediation"]["steps"]
    assert steps[-1].endswith(f"crate sync land --pass-run {summary['pass_run']}{flags}"), steps
    assert f"every step before {step} is kept" in steps[-1]


# 1. Opened after the list is made: downloaded and tagged, then stopped before the rehearsal


def test_a_pass_opened_after_its_list_downloads_and_tags_then_stops_at_its_rehearsal(
    machine, monkeypatch, tail, native, landing
):
    _ready(machine, monkeypatch, "101", "102")
    host = Host(monkeypatch, tail)

    envelope = exited(drive(["sync", "land"]), ExitCode.REKORDBOX_OPEN)

    _stopped_naming(envelope, "rekordbox", sync_land.REHEARSE)
    verbs = tail.verbs()
    for words in (("acquire", "download"), ("tag", "folder"), ("analyze", "run"), ("name", "apply")):
        assert words in verbs, f"{words} did not run with rekordbox open: {verbs}"
    (download,) = _by_key("acquire.download")
    assert download.state is jobs.JobState.SUCCEEDED
    # NOTHING READ THE LIBRARY AGAIN: no rehearsal copy, no landing planned.
    assert landing.rehearsed == [] and landing.landed == []
    assert _check(envelope, sync_land.REHEARSE)["status"] == "fail"
    assert REHEARSAL_ROW not in _rows(envelope)

    # CLOSED AGAIN, the pass continues under its run without downloading twice.
    host.open = False
    tail.calls.clear()
    again = exited(
        drive(["sync", "land", "--pass-run", _summary(envelope)["pass_run"]]),
        ExitCode.PENDING_HUMAN,
    )
    assert _summary(again)["stopped_at"] == sync_land.LAND_GATE
    assert len(_by_key("acquire.download")) == 1, "the continued pass downloaded again"
    assert len(landing.rehearsed) == 1 and len(landing.landed) == 1
    assert _rows(again)[REHEARSAL_ROW]["status"] == "ok"
    # ITS DOWNLOAD ENDED, so the continued pass invites no reopening (round one).
    assert SAID_ROW not in _rows(again)
    assert sync_land.REKORDBOX_KEY not in _summary(again)


def test_a_continued_long_pass_whose_download_ended_says_nothing_of_rekordbox(
    machine, monkeypatch, tail, native, landing
):
    """Over the threshold, the stop and the continuation: the wait is gone, so no row."""
    _ready(machine, monkeypatch, "101", "102")
    monkeypatch.setattr(sync_land, "OPEN_TRACKS", 1)
    host = Host(monkeypatch, tail)
    first = exited(drive(["sync", "land"]), ExitCode.REKORDBOX_OPEN)
    assert _summary(first)[sync_land.REKORDBOX_KEY] == {"tracks": 2, "may_open": True}
    host.open = False
    again = exited(
        drive(["sync", "land", "--pass-run", _summary(first)["pass_run"]]),
        ExitCode.PENDING_HUMAN,
    )
    assert SAID_ROW not in _rows(again)
    assert sync_land.REKORDBOX_KEY not in _summary(again)
    assert len(_by_key("acquire.download")) == 1


@pytest.mark.parametrize(
    ("state", "retryable", "fetched"),
    [
        (None, None, False),
        (jobs.JobState.RUNNING, None, False),
        (jobs.JobState.SUCCEEDED, None, True),
        (jobs.JobState.FAILED, True, False),
        (jobs.JobState.FAILED, False, True),
    ],
    ids=["none", "running", "succeeded", "failed-retryable", "failed-for-good"],
)
def test_a_download_a_continued_pass_fetches_again_is_a_wait_said_again(
    machine, monkeypatch, state, retryable, fetched
):
    """Only a download that ended for good is passed over: one it retries is a wait again."""
    cfg, _script = machine
    job = None
    if state is not None:
        cause = None
        if retryable is not None:
            cause = refuse("adapter-broken", "the provider broke", retryable=retryable,
                           origin=("test",)).cause
        job = SimpleNamespace(state=state, cause=cause)
    monkeypatch.setattr(sync_land, "_download_job", lambda _store, _listed, _cfg: job)
    assert sync_land._fetched(Path("list.json"), cfg) is fetched


def test_the_agent_alone_stops_the_pass_before_its_rehearsal(
    machine, monkeypatch, tail, native, landing
):
    _ready(machine, monkeypatch, "101")
    Host(monkeypatch, tail, process="rekordboxAgent")

    envelope = exited(drive(["sync", "land"]), ExitCode.REKORDBOX_OPEN)

    _stopped_naming(envelope, "rekordboxAgent", sync_land.REHEARSE)
    assert landing.rehearsed == [] and landing.landed == []


def test_a_landing_that_is_not_rehearsed_is_stopped_before_it_is_planned(
    machine, monkeypatch, tail
):
    """On the bridge the landing is the first step to read the library again."""
    _ready(machine, monkeypatch, "101")
    Host(monkeypatch, tail)

    envelope = exited(drive(["sync", "land"]), ExitCode.REKORDBOX_OPEN)

    _stopped_naming(envelope, "rekordbox", sync_land.LAND)
    assert not [argv for argv in tail.calls if argv[:2] == ["intake", "land"]]


def test_a_backup_started_during_the_download_stops_the_pass_before_its_rehearsal(
    machine, monkeypatch, tail, native, landing
):
    cfg, _script = _ready(machine, monkeypatch, "101")
    held = contextlib.ExitStack()
    real = tail.__call__

    def calling(argv: list[str]) -> tuple[int, dict[str, Any]]:
        answer = real(argv)
        if argv[:2] == ["intake", "missing"]:
            backup = _enqueue(cfg, "backup.run", {}, "mirror")
            held.enter_context(jobs.driver_lock(backup.job_id))
        return answer

    monkeypatch.setattr(sync_land.tail, "dispatch", calling)
    with held:
        code, envelope = drive(["sync", "land"])

    assert code == int(ExitCode.LIBRARY_BUSY), envelope
    assert envelope["cause"]["reason"] == "job-driver-held"
    assert _summary(envelope)["stopped_at"] == sync_land.REHEARSE
    assert landing.rehearsed == [] and landing.landed == []


def test_a_pass_with_rekordbox_closed_throughout_says_so_and_reaches_its_gate(
    machine, monkeypatch, tail, native, landing
):
    _ready(machine, monkeypatch, "101")
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    row = _rows(envelope)[REHEARSAL_ROW]
    assert row["status"] == "ok" and "rehearsal" in row["detail"]
    assert len(landing.rehearsed) == 1


# 2. Said before the download starts: which kind of pass this is


@pytest.mark.parametrize(
    ("threshold", "may_open"),
    [(1, True), (2, False), (30, False)],
    ids=["over", "at", "under"],
)
def test_the_pass_says_before_its_download_whether_rekordbox_may_be_open(
    machine, monkeypatch, tail, threshold, may_open
):
    _ready(machine, monkeypatch, "101", "102")
    monkeypatch.setattr(sync_land, "OPEN_TRACKS", threshold)
    seen: list[list[str]] = []
    real = tail.__call__

    def calling(argv: list[str]) -> tuple[int, dict[str, Any]]:
        if argv[:2] == ["acquire", "download"] and "--job" not in argv:
            # SAID BEFORE THE DOWNLOAD STARTS, so a person reads it first.
            seen.append(list(argv))
            assert sync_land.REKORDBOX in captured, "the download started before the pass said"
        return real(argv)

    captured: dict[str, Any] = {}
    say = sync_land._say_rekordbox

    def saying(report, listed, cfg) -> None:
        say(report, listed, cfg)
        captured[sync_land.REKORDBOX] = True

    monkeypatch.setattr(sync_land, "_say_rekordbox", saying)
    monkeypatch.setattr(sync_land.tail, "dispatch", calling)

    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)

    assert seen, "no download ran"
    summary = _summary(envelope)
    assert summary[sync_land.REKORDBOX_KEY] == {"tracks": 2, "may_open": may_open}
    detail = _rows(envelope)[SAID_ROW]["detail"]
    assert detail.startswith("2 track(s) to download")
    if may_open:
        assert "rekordbox may be opened now" in detail
        assert f"crate sync land --pass-run {summary['pass_run']}" in detail
    else:
        assert "keep rekordbox closed" in detail and "may be opened" not in detail
    assert "rekordboxAgent" in detail


def test_a_pass_with_nothing_to_download_says_nothing_of_rekordbox(machine, monkeypatch, tail):
    """Every track owned: no download, so no wait to keep rekordbox open through."""
    from tests.intake.test_workers import owned

    cfg, _script = _ready(machine, monkeypatch, "101")
    owned(cfg.library.root, "Artist 101 - Title 101.flac")
    envelope = exited(drive(["sync", "land"]))
    assert SAID_ROW not in _rows(envelope)
    assert sync_land.REKORDBOX_KEY not in _summary(envelope)


# 3. The pair step reads the library too (round one)


def test_a_pairs_pass_ending_before_its_landing_checks_again_before_planning_pairs(
    machine, monkeypatch, tail
):
    """Every track refused by the download: nothing lands, and the pair step is
    the first since the list to read the library, so it is checked again."""
    _ready(machine, monkeypatch, "101", "102", lossy=("101", "102"))
    monkeypatch.setattr(sync_land, "OPEN_TRACKS", 1)
    Host(monkeypatch, tail)

    envelope = exited(drive(["sync", "land", "--pairs"]), ExitCode.REKORDBOX_OPEN)

    # THE WAY ON KEEPS --pairs (round two), or continuing it plans no pair.
    _stopped_naming(envelope, "rekordbox", sync_land.PAIR, flags=" --pairs")
    summary = _summary(envelope)
    assert summary["download_job"] and summary[sync_land.REKORDBOX_KEY]["may_open"] is True
    read = [argv for argv in tail.calls if argv[:2] in (["sync", "pair"], ["inbox", "rotate"])]
    assert read == [], f"the pass read the library with rekordbox open: {read}"


def test_the_pair_stop_continued_as_printed_plans_the_pairs(machine, monkeypatch, tail):
    """Round two: the printed way on, run as printed once rekordbox is closed,
    reaches the pair step it stopped before."""
    import shlex

    _ready(machine, monkeypatch, "101", "102", lossy=("101", "102"))
    host = Host(monkeypatch, tail)
    first = exited(drive(["sync", "land", "--pairs"]), ExitCode.REKORDBOX_OPEN)
    printed = first["cause"]["remediation"]["steps"][-1].split("continue the pass with: ")[1]
    host.open = False
    tail.calls.clear()
    drive(shlex.split(printed)[1:])
    assert any(argv[:2] == ["sync", "pair"] for argv in tail.calls), tail.calls


# 4. One row for the check again, whichever steps check (U1189, R-2776)


def test_a_pairs_pass_whose_rehearsal_found_nothing_carries_one_closed_again_row(
    machine, monkeypatch, tail, native, landing
):
    """The rehearsal checks again and finds nothing to land, so the pass ends there and
    the pair step checks again: the pass carries the latest check's row alone."""
    _ready(machine, monkeypatch, "101", "102")
    landing.rehearsal = (int(ExitCode.OK), {"outcome": "no_op", "data": {}, "warnings": []})

    code, envelope = drive(["sync", "land", "--pairs"])

    assert len(landing.rehearsed) == 1 and landing.landed == [], envelope
    assert any(argv[:2] == ["sync", "pair"] for argv in tail.calls), "the pair step ran"
    cause = envelope.get("cause") or {}
    data = (cause.get("detail") or {}).get("sync_land") or envelope["data"]
    rows = [row for row in data["checks"] if row["key"] == REHEARSAL_ROW]
    assert len(rows) == 1, rows
    assert "pair" in rows[0]["detail"], "the row is the pair step's, the latest check"
