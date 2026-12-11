"""U1116: ``crate sync twins --job``, the twin of a playlist taken owned whole, on a disposable database.

Its twin goes into the year filing reads, whether or not the playlist is filed
yet; a job one track short plans none, and a twinned playlist is counted. The
pass and the mark are in tests/test_owned_whole.py.
"""

from __future__ import annotations

import pytest

from cratekit.cli import registry
from cratekit.core import jobs
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import batch_name, missing_cli
from cratekit.intake import cli as intake_cli
from cratekit.modules.outbound import pairs
from cratekit.sync import mark_record, playlists, twins_cli
from tests._sync_builders import exited, pair_decide
from tests.cli_drive import drive
from tests.test_sync_twins import World, backfill
from tests.test_sync_twins import _less_work as _less_work  # noqa: PLC0414 - autouse
from tests.test_sync_twins import _platform_seams as _platform_seams  # noqa: PLC0414 - autouse
from tests.test_sync_twins import (  # noqa: PLC0414 - autouse
    _release_process_locks as _release_process_locks,
)
from tests.test_sync_twins import cfg as cfg  # noqa: PLC0414 - the fixture
from tests.test_sync_twins import db as db  # noqa: PLC0414 - the fixture
from tests.test_sync_twins import gates_pass as gates_pass  # noqa: PLC0414 - the fixture
from tests.test_sync_twins import library as library  # noqa: PLC0414 - the fixture
from tests.test_sync_twins import world as world  # noqa: PLC0414 - the fixture

INSTRUMENTAL = "Instrumental Tracks"
#: The run a pass's jobs carry, as ``sync all`` spells it.
PASS_RUN = "2026-12-01T15:52:00Z-0000000000000001"


def _warned(envelope: dict, code: str) -> list[str]:
    return [one["message"] for one in envelope.get("warnings") or () if one["code"] == code]


# ---------------------------------------------------------------------------


def _job(cfg, playlist_id: str, states: dict[str, str], monkeypatch, *, run: str = PASS_RUN):
    """A succeeded pass job over ``playlist_id`` whose reports say ``states`` by track."""
    key = registry.entry("intake.playlist").handler_key
    with jobs.open_store() as store:
        job = intake_cli.queue_playlist(
            store, cfg, handler_key=key, reference=playlist_id,
            tracks={ref: {"ref": ref} for ref in states}, run_id=run,
            source_id=playlists.SOURCE_ID, name=INSTRUMENTAL,
        )
        jobs.transition(store, job.job_id, jobs.JobState.SUCCEEDED)
    real = missing_cli.job_reports

    def reports(store, found):
        if found.job_id != job.job_id:
            return real(store, found)
        return tuple({"item_id": ref, "state": state} for ref, state in states.items())

    monkeypatch.setattr(missing_cli, "job_reports", reports)
    return job


def _year() -> str:
    return str(batch_name.today().year)


def _instrumental(world: World) -> None:
    """Instrumental Tracks at the account's root, filed into no year folder, all owned."""
    world.playlist("acc-inst", INSTRUMENTAL, ["t3", "t1", "t2"], folder="")


def _by_twin_job(*job_ids: str, answer: str = "approve"):
    argv = ["sync", "twins", *(arg for one in job_ids for arg in ("--job", one))]
    code, envelope = drive(argv)
    if code != int(ExitCode.DECISION_REQUIRED):
        return code, envelope
    run_id = envelope["run_id"]
    assert envelope["cause"]["detail"]["gate"] == twins_cli.APPROVE_GATE, envelope
    exited(pair_decide([run_id, twins_cli.APPROVE_GATE, answer, "--actor", "a-person"]))
    return drive(["--run", run_id, *argv])


def test_a_job_owned_whole_gets_its_twin_in_this_years_folder_unfiled_and_paired(
    world, cfg, monkeypatch
):
    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned", "t1": "owned", "t2": "owned"}, monkeypatch)
    done = exited(_by_twin_job(job.job_id))
    assert done["data"]["totals"]["made"] == 1
    twin = world.twin(INSTRUMENTAL, _year())
    assert world.held(twin) == ["3", "1", "2"], "not in the account's order"
    assert pairs.PairStore(cfg).all().get("acc-inst") is not None
    # A second run counts it and plans nothing.
    code, again = _by_twin_job(job.job_id)
    assert code == int(ExitCode.OK) and again["outcome"] == "no_op", again
    assert again["data"]["totals"]["already_paired"] == 1
    assert "has its twin already" in " ".join(_warned(again, twins_cli.NOTHING))


def test_a_job_one_track_short_plans_no_twin_and_writes_nothing(world, cfg, monkeypatch):
    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned", "t1": "missing", "t2": "owned"}, monkeypatch)
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    assert "did not find every track already owned" in refused["cause"]["message"]
    assert "no twin was planned" in refused["cause"]["message"]
    assert world.folder(_year()) == []


def test_the_plain_backfill_still_reads_year_folders_alone(world, cfg, monkeypatch):
    _instrumental(world)
    _job(cfg, "acc-inst", {"t3": "owned", "t1": "owned", "t2": "owned"}, monkeypatch)
    code, envelope = backfill()
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    assert world.folder(_year()) == []


@pytest.mark.parametrize("given", ["run", "unknown"])
def test_a_twin_job_naming_no_job_is_refused_and_a_run_names_its_jobs(
    world, cfg, monkeypatch, given
):
    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned"}, monkeypatch)
    refused = exited(
        _by_twin_job(PASS_RUN if given == "run" else "no-such-job"), ExitCode.PRECONDITION
    )
    message = refused["cause"]["message"]
    assert "no twin was planned" in message
    if given == "run":
        assert f"{job.job_id} ({INSTRUMENTAL})" in message
        assert "crate sync twins --job" in str(refused["cause"]["remediation"])
    assert world.folder(_year()) == []


def test_a_playlist_marked_in_an_earlier_year_gets_its_twin_in_that_years_folder(
    world, cfg, monkeypatch
):
    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned", "t1": "owned", "t2": "owned"}, monkeypatch)
    mark_record.MarkRecord(cfg).take([
        mark_record.Taken(
            playlist_id="acc-inst", name=INSTRUMENTAL, by=f"intake-{job.job_id}",
            how=mark_record.BY_PASS, at="2025-12-30T10:00:00Z",
        )
    ])
    exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, "2025")) == ["3", "1", "2"]
    assert world.folder(_year()) == [] or _year() == "2025"
