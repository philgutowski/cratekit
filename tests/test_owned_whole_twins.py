"""U1116: ``crate sync twins --job``, the twin of a playlist taken owned whole, on a disposable database.

Its twin goes into the year filing reads, whether or not the playlist is filed
yet; a pass's job one track short plans none, and a twinned playlist is
counted. A job by hand is read against the library as it stands (U1168), so
the tracks it lacked, landed since, are owned and its twin is made. The pass
and the mark are in tests/test_owned_whole.py.
"""

from __future__ import annotations

import pytest

from cratekit.acquire import match, match_cli
from cratekit.cli import registry
from cratekit.core import jobs, review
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


#: Each account track's words, the library's file and the job's report spelled alike,
#: one word each so no two titles read as close (U1168).
WORDS = {"t1": "Amber", "t2": "Basalt", "t3": "Cobalt", "t20": "Fjord", "t21": "Garnet"}


def _wanted(ref: str) -> match.Wanted:
    word = WORDS.get(ref, ref)
    return match.Wanted(artist=f"The {word}s", title=word, ref=ref, origin=match.TIDAL)


def _job(
    cfg, playlist_id: str, states: dict[str, str], monkeypatch, *, run: str | None = PASS_RUN,
    done: bool = True,
):
    """A pass job over ``playlist_id`` whose reports say ``states`` by track; by hand
    with ``run=None``, and left queued with ``done=False``. Each report carries
    its track as a real one does."""
    key = registry.entry("intake.playlist").handler_key
    with jobs.open_store() as store:
        job = intake_cli.queue_playlist(
            store, cfg, handler_key=key, reference=playlist_id,
            tracks={ref: {"ref": ref} for ref in states}, run_id=run,
            source_id=playlists.SOURCE_ID if run else None, name=INSTRUMENTAL,
        )
        if done:
            jobs.transition(store, job.job_id, jobs.JobState.SUCCEEDED)
    real = missing_cli.job_reports

    def reports(store, found):
        if found.job_id != job.job_id:
            return real(store, found)
        return tuple(
            {"item_id": ref, "state": state, "track": intake_cli.frozen(_wanted(ref))}
            for ref, state in states.items()
        )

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


def test_a_hand_job_one_track_short_plans_no_twin(world, cfg, monkeypatch):
    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned", "t1": "missing"}, monkeypatch, run=None)
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    message = refused["cause"]["message"]
    assert "1 track(s) it did not find are still not in the library: The Ambers - Amber" in message
    assert "no twin was planned" in message
    assert world.folder(_year()) == []


# U1168: a job by hand read against the library as it stands


def _land(cfg, *refs: str, version: str = "") -> None:
    """``refs`` landed into the library's music folder since the job ran."""
    for ref in refs:
        word = WORDS[ref]
        said = f" ({version})" if version else ""
        (cfg.library.root / cfg.library.music_dir / f"The {word}s - {word}{said}.flac").write_bytes(b"")


def _two_lacked(world, cfg, monkeypatch):
    _instrumental(world)
    return _job(
        cfg, "acc-inst", {"t3": "owned", "t1": "missing", "t2": "missing"}, monkeypatch, run=None
    )


def test_a_hand_job_whose_two_missing_tracks_landed_since_gets_its_twin(world, cfg, monkeypatch):
    job = _two_lacked(world, cfg, monkeypatch)
    _land(cfg, "t1", "t2")
    code, asked = drive(["sync", "twins", "--job", job.job_id])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    shown = asked["cause"]["detail"]["shown"]
    # The rehearsal rule is as it was: a plan of adds alone goes straight to its gate.
    assert shown["plan writes"] == {"adds": 5, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    exited(pair_decide([asked["run_id"], twins_cli.APPROVE_GATE, "approve", "--actor", "a-person"]))
    done = exited(drive(["--run", asked["run_id"], "sync", "twins", "--job", job.job_id]))
    assert done["data"]["totals"]["made"] == 1
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "1", "2"]
    assert pairs.PairStore(cfg).all().get("acc-inst") is not None


def test_a_hand_job_with_one_track_still_missing_refuses_naming_it_and_how_to_land_it(
    world, cfg, monkeypatch
):
    job = _two_lacked(world, cfg, monkeypatch)
    _land(cfg, "t1")
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    message = refused["cause"]["message"]
    assert "1 track(s) it did not find are still not in the library: The Basalts - Basalt" in message
    assert "The Ambers" not in message, "a landed track named as missing"
    assert "lacks lands" not in message, "a landing that never comes promised"
    steps = " ".join(refused["cause"]["remediation"]["steps"])
    assert f"crate intake missing --job {job.job_id}" in steps
    assert "crate intake land FOLDER" in steps
    assert f"crate sync twins --job {job.job_id} again" in steps
    assert refused["cause"]["detail"]["missing"] == ["t2"]
    assert world.folder(_year()) == []


def _asked(cfg, ref: str) -> str:
    """The version question the library raises for ``ref``, put to the queue: its item."""
    index, suppresses, identify = match_cli.library_view(cfg)
    found = match.resolve_one(_wanted(ref), index, suppresses=suppresses, suppression_id=identify)
    assert found.state is match.MatchState.NEEDS_REVIEW, found
    with review.open_store(cfg) as items:
        match_cli.adjudicate(
            items, match.MatchResult(matches=(found,)),
            handler_key=registry.entry("intake.playlist").handler_key,
            suppresses=suppresses, suppression_id=identify,
        )
    return review.item_id_for(match_cli.QUEUE, match.QUESTION_KIND, found.question_identity)


def test_a_rejected_version_question_leaves_its_track_off_the_twin_and_names_it(
    world, cfg, monkeypatch
):
    world.names["t20"], world.artists["t20"] = WORDS["t20"], f"The {WORDS['t20']}s"
    world.playlist("acc-inst", INSTRUMENTAL, ["t3", "t1", "t20"], folder="")
    job = _job(
        cfg, "acc-inst", {"t3": "owned", "t1": "missing", "t20": "missing"}, monkeypatch, run=None
    )
    _land(cfg, "t1")
    _land(cfg, "t20", version="Someone Remix")
    item = _asked(cfg, "t20")
    # Open, the question waits and settles the track as it does for a pass.
    code, waiting = drive(["sync", "twins", "--job", job.job_id])
    assert code == int(ExitCode.DECISION_REQUIRED), waiting
    exited(drive(["review", "resolve", item, "--verdict", "rejected", "--actor", "a-person"]))
    done = exited(_by_twin_job(job.job_id))
    assert done["data"]["totals"]["made"] == 1
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "1"], "the rejected one held"
    assert "The Fjords - Fjord" in " ".join(_warned(done, twins_cli.MISSING))


def test_a_track_its_own_download_refused_for_good_is_left_off_the_twin_and_named(
    world, cfg, monkeypatch
):
    from cratekit.acquire import cli as acquire_cli
    from cratekit.intake import beside
    from tests.test_sync_leftovers import LOSSY, _cause

    world.names["t20"], world.artists["t20"] = WORDS["t20"], f"The {WORDS['t20']}s"
    world.playlist("acc-inst", INSTRUMENTAL, ["t3", "t1", "t20"], folder="")
    job = _job(
        cfg, "acc-inst", {"t3": "owned", "t1": "missing", "t20": "missing"}, monkeypatch, run=None
    )
    _land(cfg, "t1")
    listed = cfg.paths.download_staging / missing_cli.LISTS_DIR / f"intake-{job.job_id}.list.json"
    with jobs.open_store() as store:
        download = jobs.enqueue(
            store, handler_key=beside.DOWNLOAD_KEY, payload={acquire_cli.LIST: str(listed)},
            cfg=cfg, item_ids=("t20",),
        )
        jobs.decline_item(store, download.job_id, "t20", _cause(*LOSSY))
    done = exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "1"]
    assert "The Fjords - Fjord" in " ".join(_warned(done, twins_cli.MISSING))


def test_a_hand_job_not_succeeded_plans_no_twin(world, cfg, monkeypatch):
    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned"}, monkeypatch, run=None, done=False)
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    assert "not succeeded" in refused["cause"]["message"]
    assert world.folder(_year()) == []


def test_a_hand_job_read_with_the_music_folder_gone_refuses_rather_than_reads_it_missing(
    world, cfg, monkeypatch
):
    job = _two_lacked(world, cfg, monkeypatch)
    (cfg.library.root / cfg.library.music_dir).rmdir()
    refused = exited(_by_twin_job(job.job_id), ExitCode.LIBRARY_UNAVAILABLE)
    assert refused["cause"]["reason"] == "library-volume-unmounted"
    assert "still not in the library" not in refused["cause"]["message"]


def test_a_hand_job_owned_whole_gets_its_twin(world, cfg, monkeypatch):
    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned", "t1": "owned"}, monkeypatch, run=None)
    exited(_by_twin_job(job.job_id))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "1", "2"]


def test_a_pass_job_not_yet_succeeded_plans_no_twin(world, cfg, monkeypatch):
    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned"}, monkeypatch, done=False)
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    assert "its twin comes with that pass's landing" in refused["cause"]["message"]
    assert world.folder(_year()) == []


def test_a_playlist_the_account_no_longer_lists_plans_no_twin(world, cfg, monkeypatch):
    job = _job(cfg, "acc-gone", {"t3": "owned"}, monkeypatch)
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    assert "the account no longer lists playlist" in refused["cause"]["message"]


def test_a_playlist_a_set_keeps_plans_no_twin(world, cfg, monkeypatch):
    from cratekit.modules.outbound import ledger

    _instrumental(world)
    monkeypatch.setattr(ledger, "set_playlist_ids", lambda cfg: frozenset({"acc-inst"}))
    job = _job(cfg, "acc-inst", {"t3": "owned"}, monkeypatch)
    refused = exited(_by_twin_job(job.job_id), ExitCode.PRECONDITION)
    assert "kept by a label, a set or the account mirror" in refused["cause"]["message"]
    assert world.folder(_year()) == []


def test_the_twins_year_is_the_marks_in_local_time_as_filing_reads_it(world, cfg, monkeypatch):
    import time

    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned"}, monkeypatch)
    mark_record.MarkRecord(cfg).take([
        mark_record.Taken(
            playlist_id="acc-inst", name=INSTRUMENTAL, by=f"intake-{job.job_id}",
            how=mark_record.BY_PASS, at="2026-01-01T03:00:00Z",
        )
    ])
    with monkeypatch.context() as west:
        west.setenv("TZ", "America/Los_Angeles")
        time.tzset()
        try:
            exited(_by_twin_job(job.job_id))
        finally:
            west.delenv("TZ", raising=False)
    time.tzset()
    assert world.held(world.twin(INSTRUMENTAL, "2025")) == ["3", "1", "2"]


def test_a_rehearsal_by_job_names_the_job_in_the_command_that_makes_it(world, cfg, monkeypatch):
    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned"}, monkeypatch)
    done = exited(drive(["sync", "twins", "--job", job.job_id, "--rehearse"]))
    (said,) = _warned(done, twins_cli.REHEARSED)
    assert f"crate sync twins --job {job.job_id} to make them" in said


def test_the_passs_owned_step_leaves_the_real_twin_waiting_at_its_gate_and_an_answer_makes_it(
    world, cfg, monkeypatch
):
    """R-2667: what ``sync land --pairs`` dispatches plans the twin to its gate, answering nothing."""
    from cratekit.cli import sync_land, sync_owned_step

    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned", "t1": "owned", "t2": "owned"}, monkeypatch)
    row = {"playlist": "acc-inst", "name": INSTRUMENTAL, "job": job.job_id, "marked": True, "paired": False}
    chain = sync_land._report(None, pairs=True)
    (twin,) = sync_owned_step.plan_owned(chain, [row])
    assert (twin["state"], twin["gate"]) == (sync_owned_step.WAITING, twins_cli.APPROVE_GATE), twin
    assert twin["rehearsal"]["verdict"] == sync_owned_step.SKIPPED, "an add only twin was copied"
    assert world.folder(_year()) == [], "written before an answer"
    found, unread = sync_owned_step.waiting_runs(sync_owned_step.TWIN, job.job_id)
    assert [one.run_id for one in found] == [twin["run"]] and unread == []
    # PLANNED AGAIN IN PLACE, never a second waiting run.
    (again,) = sync_owned_step.plan_owned(chain, [row])
    assert again["run"] == twin["run"]
    # THE APP'S APPROVE: actor app, bound to the digest its window showed, continued.
    from cratekit.cli import gates

    digest = gates.load(twin["run"]).offers[twins_cli.APPROVE_GATE]
    exited(drive([
        "run", "decide", twin["run"], twins_cli.APPROVE_GATE, "approve", "--actor", "app",
        "--expect-digest", digest, "--continue",
    ]))
    assert world.held(world.twin(INSTRUMENTAL, _year())) == ["3", "1", "2"]
    assert pairs.PairStore(cfg).all().get("acc-inst") is not None


# ---------------------------------------------------------------------------
# R-2669: a twin gate the pass left waiting is withdrawn once the twin is made another way.


def _left_waiting_then_made_by_hand(world, cfg, monkeypatch):
    """The pass's twin run left at its gate, then the twin made by hand in a new run."""
    from cratekit.cli import sync_land, sync_owned_step

    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned", "t1": "owned", "t2": "owned"}, monkeypatch)
    row = {"playlist": "acc-inst", "name": INSTRUMENTAL, "job": job.job_id, "marked": True, "paired": False}
    chain = sync_land._report(None, pairs=True)
    (twin,) = sync_owned_step.plan_owned(chain, [row])
    assert twin["state"] == sync_owned_step.WAITING, twin
    exited(_by_twin_job(job.job_id))
    assert pairs.PairStore(cfg).all().get("acc-inst") is not None
    return job, twin["run"], {**row, "paired": True}


@pytest.mark.parametrize("named", [True, False], ids=["row-still-named", "row-gone"])
def test_a_twin_made_by_hand_withdraws_the_gate_the_pass_left_waiting(world, cfg, monkeypatch, named):
    from cratekit.cli import gates, sync_land, sync_owned_step

    job, run, row = _left_waiting_then_made_by_hand(world, cfg, monkeypatch)
    chain = sync_land._report(None, pairs=True)
    (entry,) = sync_owned_step.plan_owned(chain, [row] if named else [])
    assert (entry["verb"], entry["state"], entry["run"], entry["gate"]) == (
        sync_owned_step.TWIN, sync_owned_step.WITHDRAWN, run, twins_cli.APPROVE_GATE), entry
    assert ["crate", "--run", run, "sync", "twins", "--job", job.job_id] in chain.summary["commands"]
    state = gates.load(run)
    assert gates.waiting(state) is None, "the twin's gate is still offered"
    assert twins_cli.APPROVE_GATE not in state.offers and twins_cli.APPROVE_GATE not in state.screens
    assert state.open_gate is None and state.decisions == {}
    # Withdrawn once: the next pass finds no run waiting and plans nothing.
    assert sync_owned_step.plan_owned(sync_land._report(None, pairs=True), [row] if named else []) == []


def test_the_twin_verb_in_place_with_nothing_to_make_withdraws_its_offer_and_says_so(
    world, cfg, monkeypatch
):
    from cratekit.cli import gates

    job, run, _row = _left_waiting_then_made_by_hand(world, cfg, monkeypatch)
    code, envelope = drive(["--run", run, "sync", "twins", "--job", job.job_id])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    (said,) = _warned(envelope, twins_cli.NOTHING)
    assert f"run {run} waits no more at {twins_cli.APPROVE_GATE}, its offer withdrawn" in said
    assert gates.waiting(gates.load(run)) is None
    # A fresh run with nothing to make withdraws nothing and says none.
    code, fresh = drive(["sync", "twins", "--job", job.job_id])
    assert code == int(ExitCode.OK) and "waits no more" not in " ".join(_warned(fresh, twins_cli.NOTHING))


def test_a_twin_run_a_person_answered_is_never_rewritten(world, cfg, monkeypatch):
    from cratekit.cli import gates, sync_land, sync_owned_step

    _instrumental(world)
    job = _job(cfg, "acc-inst", {"t3": "owned", "t1": "owned", "t2": "owned"}, monkeypatch)
    row = {"playlist": "acc-inst", "name": INSTRUMENTAL, "job": job.job_id, "marked": True, "paired": False}
    (twin,) = sync_owned_step.plan_owned(sync_land._report(None, pairs=True), [row])
    run = twin["run"]
    exited(pair_decide([run, twins_cli.APPROVE_GATE, "approve", "--actor", "a-person"]))
    exited(_by_twin_job(job.job_id))
    before = gates.load(run).to_json()
    # Neither the pass nor the verb in place rewrites the answered run.
    chain = sync_land._report(None, pairs=True)
    assert sync_owned_step.plan_owned(chain, [{**row, "paired": True}]) == []
    assert not [argv for argv in chain.summary["commands"] if run in argv]
    code, envelope = drive(["--run", run, "sync", "twins", "--job", job.job_id])
    assert code == int(ExitCode.OK) and envelope["outcome"] == "no_op", envelope
    assert "waits no more" not in " ".join(_warned(envelope, twins_cli.NOTHING))
    after = gates.load(run).to_json()
    assert after["decisions"] == before["decisions"] and after["offers"] == before["offers"]
