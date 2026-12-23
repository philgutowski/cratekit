"""U1167: ``crate sync land --only`` lands just the named account playlists, as a full pass would.

The one seam is the source filter ``sync all`` applies before queuing: the
named playlists are queued by the same call a full pass makes, so their jobs,
and the claims a landing reads for its INBOX playlists, twins and marks, are a
full pass's; every other new playlist is left unqueued, unlisted and named. A
playlist the account does not list, or one the pass would not take, refuses by
name before anything is queued. Only the providers and the tail stand in, and
every playlist here is made up.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest

from cratekit.cli import sync_land
from cratekit.core import jobs, rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import cli as intake_cli
from cratekit.intake import missing_cli
from cratekit.modules.outbound import pairs
from cratekit.organize import mirror_downloads
from cratekit.sync import cli as sync_cli
from cratekit.sync import mark_record, playlists
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.intake.test_workers import owned
from tests.test_sync_all import _playlist, _playlist_jobs, _tracks, bind_playlists
from tests.test_sync_all import slim as slim  # noqa: PLC0414 - the fixture
from tests.test_sync_land import _by_key, _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture

#: Five new account playlists, identifier, name and tracks, every name made up.
FIVE = (
    ("pl-1", "Sunrise Edits", ("101", "102")),
    ("pl-2", "Basement Tools", ("201",)),
    ("pl-3", "Afterhours Pool", ("301",)),
    ("pl-4", "Rooftop Grooves", ("401",)),
    ("pl-5", "Late Bloomers", ("501",)),
)
#: An identifier the provider's URLs carry, for the URL form of a reference.
UUID = "0f6c3a52-8d1e-4b7a-9c2d-5e8f1a2b3c4d"
URL = f"https://tidal.com/browse/playlist/{UUID}"


def _account(monkeypatch, *listed, script=None):
    """The account listing ``listed``, each track downloadable when ``script`` is given."""
    if script is not None:
        for _pid, _name, ids in listed:
            for track_id in ids:
                script.landings[track_id] = _landing()
    return bind_playlists(
        monkeypatch, *((_playlist(pid, name), _tracks(*ids)) for pid, name, ids in listed)
    )


def _landing():
    from tests.acquire_fakes import Landing

    return Landing(kind="lossless")


def _payloads() -> dict[str, dict[str, Any]]:
    """Each queued playlist job's payload by playlist, less the run it was queued under."""
    return {
        playlists.playlist_of(job): {k: v for k, v in job.payload.items() if k != "run_id"}
        for job in _playlist_jobs()
    }


def _said(envelope: dict, step: str) -> str:
    """Every row ``step`` of the pass said, joined, since a step says several."""
    cause = envelope.get("cause") or {}
    data = (cause.get("detail") or {}).get("sync_land") or envelope["data"]
    return " | ".join(
        c["detail"] for c in data["checks"] if c["key"] == f"sync.land.{step}"
    )


def _cancel_all() -> None:
    with jobs.open_store() as store:
        for job in jobs.list_jobs(store):
            if job.is_open():
                jobs.cancel(store, job.job_id)


def _drive_intake() -> None:
    from cratekit.cli import jobs as cli_jobs

    for job in _playlist_jobs():
        if job.is_open():
            exited(drive(cli_jobs.argv_for(job)))


# ---------------------------------------------------------------------------
# sync all: the one filter, before queuing
# ---------------------------------------------------------------------------


def test_two_named_among_five_are_queued_as_a_full_pass_queues_them_and_three_are_left(
    slim, monkeypatch
):
    fake = _account(monkeypatch, *FIVE)
    envelope = exited(drive(["sync", "all", "--only", "Sunrise Edits", "--only", "pl-4"]))
    only = _payloads()
    assert sorted(only) == ["pl-1", "pl-4"]
    block = envelope["data"]["summary"]["playlists"]
    assert block["only"] == ["pl-1", "pl-4"]
    assert block["left"] == [
        {"playlist_id": "pl-2", "name": "Basement Tools"},
        {"playlist_id": "pl-3", "name": "Afterhours Pool"},
        {"playlist_id": "pl-5", "name": "Late Bloomers"},
    ]
    # LEFT, NOT LISTED: the provider was asked for the named playlists' tracks alone.
    assert sorted(set(fake.playlists_asked_for)) == ["pl-1", "pl-4"]
    (check,) = [c for c in envelope["data"]["checks"] if c["key"] == "sync.playlists"]
    assert "3 new playlist(s) --only did not name are left for the next pass" in check["detail"]
    assert "Basement Tools, Afterhours Pool, Late Bloomers" in check["detail"]

    # THE SAME JOBS A FULL PASS QUEUES for those two, the claims a landing reads.
    _cancel_all()
    exited(drive(["sync", "all"]))
    full = {pid: one for pid, one in _payloads().items()}
    assert set(full) == {"pl-1", "pl-2", "pl-3", "pl-4", "pl-5"}
    assert only == {pid: full[pid] for pid in ("pl-1", "pl-4")}
    assert only["pl-1"][intake_cli.PLAYLIST_NAME] == "Sunrise Edits"


def test_a_full_pass_after_an_only_pass_takes_just_the_playlists_it_left(slim, monkeypatch):
    _account(monkeypatch, *FIVE)
    exited(drive(["sync", "all", "--only", "pl-1", "--only", "pl-2"]))
    _drive_intake()
    exited(drive(["sync", "all"]))
    queued = [playlists.playlist_of(job) for job in _playlist_jobs() if job.is_open()]
    assert sorted(queued) == ["pl-3", "pl-4", "pl-5"]


def test_a_full_pass_report_carries_no_only_block(slim, monkeypatch):
    _account(monkeypatch, *FIVE)
    envelope = exited(drive(["sync", "all"]))
    block = envelope["data"]["summary"]["playlists"]
    assert "only" not in block and "left" not in block


def test_a_playlist_named_by_its_url_is_the_one_the_account_lists(slim, monkeypatch):
    _account(monkeypatch, (UUID, "Sunrise Edits", ("101",)), ("pl-2", "Basement Tools", ("201",)))
    exited(drive(["sync", "all", "--only", URL]))
    assert sorted(_payloads()) == [UUID]


def test_only_plans_no_other_source(tmp_path, monkeypatch):
    from tests.test_sync_all import _install

    _install(tmp_path, monkeypatch, "full")
    _account(monkeypatch, *FIVE)
    envelope = exited(drive(["sync", "all", "--only", "pl-1"]))
    summary = envelope["data"]["summary"]
    assert summary["not_queued"].get("favorites") == sync_cli.ONLY_NAMED
    assert [job["source"] for job in summary["jobs"]] == ["playlists"]
    (check,) = [c for c in envelope["data"]["checks"] if c["key"] == "sync.favorites"]
    assert check["detail"].startswith("not planned: --only names")


@pytest.mark.parametrize(
    ("named", "said"),
    [
        (["Nowhere Mix"], "'Nowhere Mix' is not a playlist the account lists"),
        (["pl-1", "Nowhere Mix"], "'Nowhere Mix' is not a playlist the account lists"),
        (["Twin Name"], "'Twin Name' names 2 account playlists (pl-6, new; pl-7, new)"),
    ],
)
def test_an_unknown_or_shared_name_refuses_by_name_and_queues_nothing(
    slim, monkeypatch, named, said
):
    fake = _account(
        monkeypatch, *FIVE, ("pl-6", "Twin Name", ("601",)), ("pl-7", "Twin Name", ("701",))
    )
    argv = ["sync", "all"]
    for one in named:
        argv += ["--only", one]
    code, envelope = drive(argv)
    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == playlists.ONLY_REFUSED
    assert said in envelope["cause"]["message"]
    assert _playlist_jobs() == []
    assert fake.playlists_asked_for == [], "a track was listed before the refusal"


def test_a_marked_playlist_refuses_by_name_before_any_track_is_listed(slim, monkeypatch):
    fake = _account(monkeypatch, *FIVE)
    mark_record.MarkRecord(slim).take(
        [
            mark_record.Taken(
                "pl-2", name="Basement Tools", by="probe-pass", how=mark_record.BY_PASS,
                at=datetime(2026, 12, 1, tzinfo=timezone.utc).isoformat(),
            )
        ]
    )
    code, envelope = drive(["sync", "all", "--only", "pl-1", "--only", "Basement Tools"])
    assert code == int(ExitCode.PRECONDITION), envelope
    cause = envelope["cause"]
    assert cause["reason"] == playlists.ONLY_REFUSED
    assert "Basement Tools (pl-2): it is already marked as taken" in cause["message"]
    assert cause["detail"]["refused"]["pl-2"]["reason"] == str(playlists.Excluded.SWEPT)
    assert _playlist_jobs() == []
    assert fake.playlists_asked_for == []


def test_a_playlist_an_open_job_holds_refuses_by_name(slim, monkeypatch):
    _account(monkeypatch, *FIVE)
    exited(drive(["sync", "all", "--only", "pl-3"]))
    code, envelope = drive(["sync", "all", "--only", "pl-3"])
    assert code == int(ExitCode.PRECONDITION), envelope
    assert "Afterhours Pool (pl-3): an open intake job already holds it" in (
        envelope["cause"]["message"]
    )
    assert len(_playlist_jobs()) == 1


def test_a_named_playlist_listed_empty_refuses_and_queues_none_of_the_others(slim, monkeypatch):
    _account(monkeypatch, *FIVE, ("pl-8", "Hollow Set", ()))
    code, envelope = drive(["sync", "all", "--only", "pl-1", "--only", "Hollow Set"])
    assert code == int(ExitCode.PRECONDITION), envelope
    assert "Hollow Set (pl-8): it lists no tracks" in envelope["cause"]["message"]
    assert _playlist_jobs() == []


# ---------------------------------------------------------------------------
# U1211: a playlist whose pair was released
# ---------------------------------------------------------------------------


def _released(cfg, playlist_id: str) -> None:
    """``playlist_id`` as the account side of a made pair whose rekordbox side is gone."""
    store = pairs.PairStore(cfg)
    store.reserve_made_rekordbox(playlist_id, name="Left", folder="F", create=lambda: "rb-1")
    assert store.release(playlist_id, "rb-1", side=pairs.REKORDBOX_SIDE) is not None


def test_a_released_playlist_is_neither_queued_nor_left_as_new(slim, monkeypatch):
    _account(monkeypatch, *FIVE)
    _released(slim, "pl-2")
    only = exited(drive(["sync", "all", "--only", "pl-1"]))["data"]["summary"]["playlists"]
    assert [one["playlist_id"] for one in only["left"]] == ["pl-3", "pl-4", "pl-5"]
    assert only["excluded"]["pl-2"] == {"reason": "pair-released", "name": "Basement Tools"}
    exited(drive(["sync", "all"]))
    assert sorted(_payloads()) == ["pl-1", "pl-3", "pl-4", "pl-5"]


def test_a_pass_with_nothing_else_says_a_pair_was_released(slim, monkeypatch):
    _account(monkeypatch, FIVE[1])
    _released(slim, "pl-2")
    envelope = exited(drive(["sync", "all"]))
    (check,) = [c for c in envelope["data"]["checks"] if c["key"] == "sync.playlists"]
    assert "1 playlist(s) listed and none queued (1 pair-released)" in check["detail"]


#: Both ways to take a released playlist, as its refusal names them.
WAYS = (
    "to take Basement Tools, pair it again by hand with crate sync pair pl-2 --rekordbox "
    "PLAYLIST_ID, or bring its tracks in with crate intake playlist pl-2"
)


def test_naming_a_released_playlist_refuses_by_name_and_says_both_ways(slim, monkeypatch):
    fake = _account(monkeypatch, *FIVE)
    _released(slim, "pl-2")
    code, envelope = drive(["sync", "all", "--only", "pl-1", "--only", "Basement Tools"])
    assert code == int(ExitCode.PRECONDITION), envelope
    cause = envelope["cause"]
    assert cause["reason"] == playlists.ONLY_REFUSED
    assert (
        "Basement Tools (pl-2): crate sync pair released its pair, since the rekordbox "
        "playlist it was paired with was deleted or moved where no pair is kept"
    ) in cause["message"]
    assert cause["detail"]["refused"]["pl-2"]["reason"] == "pair-released"
    assert cause["remediation"]["steps"] == [
        WAYS, "or run this --only again for the rest alone: 'pl-1'"
    ]
    assert _playlist_jobs() == [] and fake.playlists_asked_for == []


def test_a_released_playlist_an_open_job_holds_names_that_job_too(slim, monkeypatch):
    _account(monkeypatch, *FIVE)
    queued = exited(drive(["sync", "all", "--only", "pl-2"]))
    run_id = queued["data"]["summary"]["run_id"]
    (held,) = _playlist_jobs()
    _released(slim, "pl-2")

    def step() -> str:
        code, envelope = drive(["sync", "all", "--only", "pl-2"])
        assert code == int(ExitCode.PRECONDITION), envelope
        return envelope["cause"]["remediation"]["steps"][0]

    already = "; intake job {} already holds it, so finish that one first with {}"
    assert step() == WAYS + already.format(held.job_id, f"crate sync land --pass-run {run_id}")
    _cancel_all()
    assert step() == WAYS
    hand = _hand_job(slim, "pl-2")
    assert step() == WAYS + already.format(hand.job_id, f"crate job resume {hand.job_id}")
    # ONCE IT FINISHED, the way it took is not offered again as if untried.
    _drive_intake()
    assert step() == WAYS + (
        f"; intake job {hand.job_id} already listed its tracks, so queue it again only for "
        f"tracks added since (crate intake missing --job {hand.job_id} names what that one "
        f"lacked)"
    )


# ---------------------------------------------------------------------------
# sync land: the pass end to end, with the one filter
# ---------------------------------------------------------------------------


def _only_pass(machine, monkeypatch, *named: str) -> dict:
    cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    argv = ["sync", "land"]
    for one in named:
        argv += ["--only", one]
    return exited(drive(argv), ExitCode.PENDING_HUMAN)


def test_an_only_pass_lands_its_two_playlists_and_names_the_three_it_left(
    machine, monkeypatch, tail
):
    envelope = _only_pass(machine, monkeypatch, "Sunrise Edits", "Rooftop Grooves")
    summary = _summary(envelope)
    assert summary[sync_land.ONLY_KEY] == {
        "taken": ["Sunrise Edits", "Rooftop Grooves"],
        "left": ["Basement Tools", "Afterhours Pool", "Late Bloomers"],
    }
    said = _said(envelope, sync_land.SYNC)
    assert "--only takes 2 account playlist(s): Sunrise Edits, Rooftop Grooves" in said
    assert "the 3 other new playlist(s) are left for the next pass" in said
    sync_all = [argv for argv in tail.calls if argv[:2] == ["sync", "all"]]
    assert sync_all == [
        ["sync", "all", "--only", "Sunrise Edits", "--only", "Rooftop Grooves"]
    ]
    intake = _by_key("intake.playlist")
    assert sorted(playlists.playlist_of(job) for job in intake) == ["pl-1", "pl-4"]
    assert all(job.state is jobs.JobState.SUCCEEDED for job in intake)
    # THE LANDING IS A FULL PASS'S: the pass's own name, over the pass's own jobs.
    land = tail.calls[-1]
    assert land[:2] == ["intake", "land"]
    run_id = summary["pass_run"]
    assert land[land.index("--pass") + 1] == missing_cli.synced_name(run_id)
    (download,) = _by_key("acquire.download")
    assert sorted(item.item_id for item in _items(download)) == ["101", "102", "401"]


def _items(job: jobs.Job) -> list[jobs.Item]:
    with jobs.open_store() as store:
        return list(jobs.items(store, job.job_id))


def test_a_named_playlist_with_every_track_owned_is_owned_whole_as_now(machine, monkeypatch, tail):
    cfg, _script = machine
    _account(monkeypatch, *FIVE)
    owned(cfg.library.root, "Artist 201 - Title 201.flac")
    envelope = exited(drive(["sync", "land", "--only", "Basement Tools"]))
    summary = _summary(envelope)
    assert [one["playlist"] for one in summary[sync_land.OWNED_KEY]] == ["pl-2"]
    assert summary[sync_land.ONLY_KEY]["taken"] == ["Basement Tools"]
    assert ("intake", "land") not in tail.verbs()


def test_an_unknown_playlist_refuses_the_pass_before_any_job(machine, monkeypatch, tail):
    cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    code, envelope = drive(["sync", "land", "--only", "Sunrise Edits", "--only", "Nowhere Mix"])
    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == playlists.ONLY_REFUSED
    assert "'Nowhere Mix' is not a playlist the account lists" in envelope["cause"]["message"]
    assert _summary(envelope)["stopped_at"] == sync_land.SYNC
    assert jobs_of_any_kind() == []


def test_sync_land_naming_a_released_playlist_refuses_the_pass(machine, monkeypatch, tail):
    cfg, _script = machine
    _account(monkeypatch, *FIVE)
    _released(cfg, "pl-2")
    code, envelope = drive(["sync", "land", "--only", "pl-2"])
    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == playlists.ONLY_REFUSED
    assert "Basement Tools (pl-2): crate sync pair released its pair" in (
        envelope["cause"]["message"]
    )
    assert WAYS in envelope["cause"]["remediation"]["steps"]
    assert jobs_of_any_kind() == [] and _summary(envelope)["stopped_at"] == sync_land.SYNC


def jobs_of_any_kind() -> list[jobs.Job]:
    with jobs.open_store() as store:
        return list(jobs.list_jobs(store))


def test_pass_run_continues_an_only_pass_with_its_own_playlists(machine, monkeypatch, tail):
    envelope = _only_pass(machine, monkeypatch, "pl-1", "pl-4")
    run_id = _summary(envelope)["pass_run"]
    before = {job.job_id for job in _by_key("intake.playlist")}
    again = exited(drive(["sync", "land", "--pass-run", run_id]), ExitCode.PENDING_HUMAN)
    assert {job.job_id for job in _by_key("intake.playlist")} == before
    assert _summary(again)["pass_run"] == run_id
    said = exited(
        drive(["sync", "land", "--pass-run", run_id, "--only", "Sunrise Edits", "--only", "pl-4"]),
        ExitCode.PENDING_HUMAN,
    )
    assert "--only names the playlist(s) pass" in _said(said, sync_land.SYNC)
    assert {job.job_id for job in _by_key("intake.playlist")} == before


@pytest.mark.parametrize("named", [["pl-1"], ["pl-1", "pl-4", "pl-2"], ["Nowhere Mix"]])
def test_pass_run_with_another_only_refuses_before_any_step(machine, monkeypatch, tail, named):
    envelope = _only_pass(machine, monkeypatch, "pl-1", "pl-4")
    run_id = _summary(envelope)["pass_run"]
    calls = len(tail.calls)
    argv = ["sync", "land", "--pass-run", run_id]
    for one in named:
        argv += ["--only", one]
    code, refused = drive(argv)
    assert code == int(ExitCode.PRECONDITION), refused
    assert refused["cause"]["reason"] == playlists.ONLY_REFUSED
    assert "Sunrise Edits (pl-1), Rooftop Grooves (pl-4)" in refused["cause"]["message"]
    assert len(tail.calls) == calls, "a step ran before the refusal"


def test_an_only_pass_leaves_the_accounts_queued_downloads_for_a_full_pass(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    with jobs.open_store() as store:
        mirrored = intake_cli.queue_playlist(
            store, cfg, handler_key=mirror_downloads.HANDLER, reference="pl-edit",
            tracks={"r3": {"isrc": "ISRC00000003"}}, source_id=mirror_downloads.SOURCE_ID,
        )
    envelope = _only_pass(machine, monkeypatch, "pl-1")
    with jobs.open_store() as store:
        left = jobs.get(store, mirrored.job_id)
    assert left.state is jobs.JobState.QUEUED
    assert not (left.payload or {}).get("run_id")
    assert mirrored.job_id in _said(envelope, sync_land.SYNC)
    assert "wait for the next full pass" in _said(envelope, sync_land.SYNC)


# ---------------------------------------------------------------------------
# Round one's fixes: the way on a refusal names, and what it says
# ---------------------------------------------------------------------------


def test_running_an_only_pass_again_names_its_own_continuation_never_a_full_pass(
    machine, monkeypatch, tail
):
    envelope = _only_pass(machine, monkeypatch, "Sunrise Edits")
    run_id = _summary(envelope)["pass_run"]
    code, again = drive(["sync", "land", "--only", "Sunrise Edits"])
    assert code == int(ExitCode.PRECONDITION), again
    steps = again["cause"]["remediation"]["steps"]
    assert f"land it by continuing that pass: crate sync land --pass-run {run_id}" in steps[0]
    assert not any("without it" in step for step in steps), "the step sends it to a full pass"
    assert [playlists.playlist_of(job) for job in _playlist_jobs()] == ["pl-1"]


def test_a_playlist_a_hand_run_holds_open_names_that_pass(slim, monkeypatch):
    _account(monkeypatch, *FIVE)
    queued = exited(drive(["sync", "all", "--only", "pl-1"]))
    run_id = queued["data"]["summary"]["run_id"]
    code, envelope = drive(["sync", "all", "--only", "pl-1"])
    assert code == int(ExitCode.PRECONDITION), envelope
    (first, _last) = envelope["cause"]["remediation"]["steps"]
    assert first.endswith(f"crate sync land --pass-run {run_id}")


def test_a_short_share_link_says_it_is_one(slim, monkeypatch):
    _account(monkeypatch, *FIVE)
    code, envelope = drive(["sync", "all", "--only", "https://link.tidal.com/AbCdEf"])
    assert code == int(ExitCode.PRECONDITION), envelope
    message = envelope["cause"]["message"]
    assert "short share link" in message
    assert "is not a playlist the account lists" not in message


def test_a_shared_name_says_which_playlist_is_new(slim, monkeypatch):
    _account(monkeypatch, ("pl-6", "Twin Name", ("601",)), ("pl-7", "Twin Name", ("701",)))
    mark_record.MarkRecord(slim).take(
        [
            mark_record.Taken(
                "pl-6", name="Twin Name", by="probe-pass", how=mark_record.BY_PASS,
                at=datetime(2026, 12, 1, tzinfo=timezone.utc).isoformat(),
            )
        ]
    )
    code, envelope = drive(["sync", "all", "--only", "Twin Name"])
    assert code == int(ExitCode.PRECONDITION), envelope
    assert "(pl-6, it is already marked as taken; pl-7, new)" in envelope["cause"]["message"]


# ---------------------------------------------------------------------------
# Round two's fixes: no way on names a full pass, and a hand job is said to be one
# ---------------------------------------------------------------------------


def test_a_preflight_stop_names_the_same_only_pass_to_run_again(machine, monkeypatch, tail):
    cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    envelope = exited(
        drive(["sync", "land", "--only", "Sunrise Edits", "--only", "pl-4"]),
        ExitCode.REKORDBOX_OPEN,
    )
    steps = envelope["cause"]["remediation"]["steps"]
    assert "then run it again: crate sync land --only 'Sunrise Edits' --only pl-4" in steps
    assert tail.calls == []


def _hand_job(cfg, playlist_id: str) -> jobs.Job:
    """One intake job for ``playlist_id`` as a person queues it by hand, under no pass."""
    with jobs.open_store() as store:
        return intake_cli.queue_playlist(
            store, cfg, handler_key="intake.playlist", reference=playlist_id,
            tracks={"tid-1": {"artist": "Probe", "title": "One", "ref": "tid-1"}},
        )


def test_a_playlist_a_hand_queued_job_holds_is_said_to_be_one_and_cancelled(slim, monkeypatch):
    _account(monkeypatch, *FIVE)
    hand = _hand_job(slim, "pl-1")
    code, envelope = drive(["sync", "all", "--only", "pl-1", "--only", "pl-2"])
    assert code == int(ExitCode.PRECONDITION), envelope
    first, rest = envelope["cause"]["remediation"]["steps"]
    assert f"intake job {hand.job_id}, queued by hand under no pass" in first
    assert f"crate job cancel {hand.job_id}" in first
    assert "pass under run" not in first and "job resume" not in first
    assert rest == "or run this --only again for the rest alone: 'pl-2'"


def test_a_playlist_taken_by_a_pass_under_a_later_hand_job_names_that_pass(slim, monkeypatch):
    _account(monkeypatch, *FIVE)
    queued = exited(drive(["sync", "all", "--only", "pl-1"]))
    run_id = queued["data"]["summary"]["run_id"]
    _drive_intake()
    hand = _hand_job(slim, "pl-1")
    with jobs.open_store() as store:
        jobs.cancel(store, hand.job_id)
    code, envelope = drive(["sync", "all", "--only", "pl-1"])
    assert code == int(ExitCode.PRECONDITION), envelope
    first, last = envelope["cause"]["remediation"]["steps"]
    assert first.endswith(f"crate sync land --pass-run {run_id}")
    assert last.startswith("no playlist --only named is one this pass would take")


# ---------------------------------------------------------------------------
# The mutation table's two zeros, M18 and M21, each pinned by its input
# ---------------------------------------------------------------------------


def test_a_download_another_pass_already_holds_is_not_named_as_waiting(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    with jobs.open_store() as store:
        held = intake_cli.queue_playlist(
            store, cfg, handler_key=mirror_downloads.HANDLER, reference="pl-edit",
            tracks={"r3": {"isrc": "ISRC00000003"}}, source_id=mirror_downloads.SOURCE_ID,
        )
        jobs.join_run(store, held.job_id, "run-of-another-pass")
    envelope = _only_pass(machine, monkeypatch, "pl-1")
    assert held.job_id not in _said(envelope, sync_land.SYNC), "another pass's download named"


def test_a_held_playlist_names_its_open_job_not_a_newer_cancelled_one(slim, monkeypatch):
    _account(monkeypatch, *FIVE)
    queued = exited(drive(["sync", "all", "--only", "pl-1"]))
    run_id = queued["data"]["summary"]["run_id"]
    hand = _hand_job(slim, "pl-1")
    with jobs.open_store() as store:
        jobs.cancel(store, hand.job_id)
    code, envelope = drive(["sync", "all", "--only", "pl-1"])
    assert code == int(ExitCode.PRECONDITION), envelope
    assert "an open intake job already holds it" in envelope["cause"]["message"]
    first, _last = envelope["cause"]["remediation"]["steps"]
    assert first.endswith(f"crate sync land --pass-run {run_id}")
