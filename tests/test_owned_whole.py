"""U1116: a playlist whose every track is already owned still gets its twin, its mark and its filing.

Nothing of such a playlist downloads, so no landing writes its twin, and only
a pass that landed something else marks it. ``crate sync land`` names it, of
any pass, until it is both marked and twinned; ``crate sync mark --job`` marks it by its job, a pass's included;
``crate sync twins --job`` makes its twin (tests/test_owned_whole_twins.py).
A playlist one owned track short stays on the landing's path,
and a twinned one is counted, never planned again.
"""

from __future__ import annotations

from cratekit.cli import jobs as cli_jobs
from cratekit.core import jobs
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import missing_cli
from cratekit.modules.outbound import pairs
from cratekit.sync import mark_cli, mark_record
from tests._sync_builders import exited
from tests.acquire_fakes import Landing
from tests.cli_drive import drive
from tests.test_sync_all import _playlist, _playlist_jobs, bind_playlists
from tests.test_sync_held_back import _answered_job, _by_job, _owned, _tracks
from tests.test_sync_land import _check, _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_mark import _bare
from tests.test_sync_mark import fresh_cache as fresh_cache  # noqa: PLC0414 - autouse
from tests.test_sync_mark import slim as slim  # noqa: PLC0414 - the fixture

INSTRUMENTAL = "Instrumental Tracks"


# ---------------------------------------------------------------------------
# The pass names it, and the mark takes it by its job
# ---------------------------------------------------------------------------


def _owned_pass(cfg, monkeypatch, *, owned=("701", "702")) -> tuple[str, dict]:
    """``crate sync land`` over Instrumental Tracks, ``owned`` already in the library."""
    _owned(cfg, *owned)
    bind_playlists(monkeypatch, (_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702")))
    code, envelope = drive(["sync", "land"])
    return code, envelope


def _owed_warned(envelope: dict) -> list[str]:
    """Any warning naming a playlist owed its twin, which the pass says as info alone."""
    return [
        one["message"] for one in envelope.get("warnings") or ()
        if "already owned" in one["message"]
    ]


def test_a_pass_whose_only_playlist_is_owned_whole_names_its_mark_and_twin(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    code, envelope = _owned_pass(cfg, monkeypatch)
    assert code == int(ExitCode.OK), envelope
    (job,) = _playlist_jobs()
    summary = _summary(envelope)
    assert summary["owned_whole"] == [
        {
            "playlist": "pl-z",
            "name": INSTRUMENTAL,
            "job": job.job_id,
            "pass": missing_cli.synced_name(job.payload["run_id"]),
            "tracks": 2,
            "marked": False,
            "paired": False,
            "commands": [
                f"crate sync mark --job {job.job_id}",
                f"crate sync twins --job {job.job_id}",
            ],
        }
    ]
    said = _check(envelope, "owned")
    assert said["status"] == "info"
    assert f"{INSTRUMENTAL}: every track already owned (2)" in said["detail"]
    assert _owed_warned(envelope) == [], "said as a warning"
    assert "nothing is downloaded or landed" in _check(envelope, "missing")["detail"]
    assert ("intake", "land") not in tail.verbs(), "a pass with nothing to land landed"

    # Marked by its job, though a pass queued it, and named again with its twin alone.
    _bare(monkeypatch)
    done = exited(_answered_job(job.job_id))
    assert [one["action"] for one in done["data"]["items"]] == ["marked"]
    taken = mark_record.MarkRecord(cfg).taken()["pl-z"]
    assert taken.by == f"{mark_cli.JOB_PREFIX}{job.job_id}"
    bind_playlists(monkeypatch, (_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702")))
    again = exited(drive(["sync", "land"]))
    (row,) = _summary(again)["owned_whole"]
    assert (row["marked"], row["commands"]) == (True, [f"crate sync twins --job {job.job_id}"])


def test_a_pass_one_owned_track_short_is_left_to_the_landing_and_names_nothing(
    machine, monkeypatch, tail
):
    cfg, script = machine
    script.landings["702"] = Landing(kind="lossless")
    envelope = exited(_owned_pass(cfg, monkeypatch, owned=("701",)), ExitCode.PENDING_HUMAN)
    assert ("intake", "land") in tail.verbs()
    assert "owned_whole" not in _summary(envelope)
    assert _owed_warned(envelope) == []
    (job,) = _playlist_jobs()
    _bare(monkeypatch)
    refused = exited(_by_job(job.job_id), ExitCode.PRECONDITION)
    assert missing_cli.synced_name(job.payload["run_id"]) in refused["cause"]["message"]


def test_a_quiet_pass_with_no_owned_playlist_says_nothing_new(machine, monkeypatch, tail):
    bind_playlists(monkeypatch)
    envelope = exited(drive(["sync", "land"]))
    assert "owned_whole" not in _summary(envelope)
    assert _owed_warned(envelope) == []
    assert all(c["key"] != "sync.land.owned" for c in envelope["data"]["checks"])


def test_a_pass_run_given_as_the_job_is_refused_naming_the_jobs_it_queued(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _owned_pass(cfg, monkeypatch)
    (job,) = _playlist_jobs()
    _bare(monkeypatch)
    refused = exited(_by_job(job.payload["run_id"]), ExitCode.PRECONDITION)
    message = refused["cause"]["message"]
    assert "is the run of a sync pass, not an intake job" in message
    assert f"{job.job_id} ({INSTRUMENTAL})" in message
    assert refused["cause"]["detail"]["queued"] == [job.job_id]
    assert mark_record.MarkRecord(cfg).taken_ids() == frozenset()


def test_owned_whole_skips_a_paired_playlist_and_reads_none_short(slim, monkeypatch):
    _owned(slim, "701", "702", "101")
    bind_playlists(
        monkeypatch,
        (_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702")),
        (_playlist("pl-a", "Warmup"), _tracks("101", "102")),
    )
    exited(drive(["sync", "all"]))
    for job in _playlist_jobs():
        exited(drive(cli_jobs.argv_for(job)))
    with jobs.open_store() as store:
        found = mark_cli.owned_whole(store, slim)
        assert [(one.identity, one.tracks) for one in found.whole] == [("pl-z", 2)]
        assert mark_cli.owned_whole(store, slim, skip={"pl-z"}).whole == ()


def test_a_pass_names_a_marked_and_twinned_playlist_no_more(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_pass(cfg, monkeypatch)
    (job,) = _playlist_jobs()
    _bare(monkeypatch)
    exited(_answered_job(job.job_id))
    pairs.PairStore(cfg).mark("pl-z", "99", name=INSTRUMENTAL, twin=True, on_hold={})
    bind_playlists(monkeypatch, (_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702")))
    again = exited(drive(["sync", "land"]))
    assert "owned_whole" not in _summary(again)
    assert _owed_warned(again) == []


def test_a_pass_keeps_naming_the_mark_of_a_playlist_twinned_before_it_was_marked(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _owned_pass(cfg, monkeypatch)
    (job,) = _playlist_jobs()
    pairs.PairStore(cfg).mark("pl-z", "99", name=INSTRUMENTAL, twin=True, on_hold={})
    bind_playlists(monkeypatch, (_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702")))
    (row,) = _summary(exited(drive(["sync", "land"])))["owned_whole"]
    assert (row["paired"], row["commands"]) == (True, [f"crate sync mark --job {job.job_id}"])


def test_a_playlist_the_account_no_longer_lists_is_named_no_more(machine, monkeypatch, tail):
    cfg, _script = machine
    _owned_pass(cfg, monkeypatch)
    bind_playlists(monkeypatch, (_playlist("pl-other", "Other"), _tracks("701")))
    again = exited(drive(["sync", "land"]))
    assert all(row["playlist"] != "pl-z" for row in _summary(again).get("owned_whole", ()))


def test_a_playlist_a_set_keeps_is_named_no_more(machine, monkeypatch, tail):
    from cratekit.modules.outbound import ledger

    cfg, _script = machine
    first = exited(_owned_pass(cfg, monkeypatch))
    assert _summary(first)["owned_whole"], "not named before a set kept it"
    # Kept by a set AFTER its pass, so the pass's naming is what leaves it out.
    monkeypatch.setattr(ledger, "set_playlist_ids", lambda cfg: frozenset({"pl-z"}))
    bind_playlists(monkeypatch, (_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702")))
    again = exited(drive(["sync", "land"]))
    assert "owned_whole" not in _summary(again)


def test_a_job_whose_reports_cannot_be_read_is_said_unread_never_named_or_dropped_silently(
    machine, monkeypatch, tail
):
    from cratekit.core.cause import refuse

    cfg, _script = machine
    _owned_pass(cfg, monkeypatch)
    (job,) = _playlist_jobs()

    def unreadable(store, found):
        raise refuse("intake-list-unusable", "the reports are damaged", origin=("test",))

    monkeypatch.setattr(missing_cli, "job_reports", unreadable)
    bind_playlists(monkeypatch, (_playlist("pl-z", INSTRUMENTAL), _tracks("701", "702")))
    again = exited(drive(["sync", "land"]))
    said = _check(again, "owned")
    assert said["status"] == "warn" and job.job_id in said["detail"], said
    assert "owned_whole" not in _summary(again)
    # And the mark by its job says unread, not a landing owed.
    _bare(monkeypatch)
    refused = exited(_by_job(job.job_id), ExitCode.PRECONDITION)
    assert "could not be read" in refused["cause"]["message"]
    assert "once it landed" not in refused["cause"]["message"]
