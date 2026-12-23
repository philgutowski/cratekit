"""U1184: ``crate intake playlist REF --as-pass`` takes one account playlist as a pass of one.

The route is U1167's, ``crate sync land --only REF``, through the verb a person
already types, so it is read against that one: the same jobs, the same step, the
same refusals, with the hand route named beside them where it can take the
playlist. Plain ``crate intake playlist REF`` still queues its hand job and says
what that job holds. Only the providers and the tail stand in, and every
playlist here is made up.
"""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone

import pytest

from cratekit import cli
from cratekit.cli import gates, registry, sync_land
from cratekit.cli.verbs import intake_playlist
from cratekit.core import config, jobs, provider_gate, rb_writer
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.favorites import placeholders
from cratekit.intake import cli as intake_cli
from cratekit.intake import land_cli, missing_cli
from cratekit.label import catalogue
from cratekit.sync import mark_cli, mark_record, playlists
from tests._sync_builders import exited
from tests.cli_drive import drive, drive_human
from tests.intake.test_workers import Track, bind_hearts, bind_playlist
from tests.test_sync_all import _playlist_jobs
from tests.test_sync_all import slim as slim  # noqa: PLC0414 - the fixture
from tests.test_sync_land import _broken, _by_key, _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_land_only import (
    FIVE,
    URL,
    UUID,
    _account,
    _cancel_all,
    _drive_intake,
    _hand_job,
    _payloads,
    _said,
)
from tests.test_sync_mark import _cut_over_intake, _record_landing

#: A playlist somebody else made, which the account does not list as its own.
THEIRS = "https://tidal.com/playlist/9f6c3a52-8d1e-4b7a-9c2d-5e8f1a2b3c4d"


def _as_pass(*typed: str) -> list[str]:
    return ["intake", "playlist", *typed, "--as-pass"]


def _refuses(argv: list[str]) -> dict:
    """The refusal ``argv`` ends on, having queued no new job."""
    before = [job.job_id for job in _playlist_jobs()]
    code, envelope = drive(argv)
    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == playlists.ONLY_REFUSED, envelope
    assert [job.job_id for job in _playlist_jobs()] == before
    return envelope["cause"]


def _steps(cause: dict) -> list[str]:
    return cause["remediation"]["steps"]


def _hand_steps(cause: dict) -> list[str]:
    return [step for step in _steps(cause) if "take its tracks by hand" in step]


# ---------------------------------------------------------------------------
# The pass of one
# ---------------------------------------------------------------------------


def test_as_pass_lands_just_that_playlist_with_the_jobs_an_only_pass_queues(
    machine, monkeypatch, tail
):
    _cfg, script = machine
    _account(monkeypatch, *FIVE[:2], script=script)
    exited(drive(["sync", "all", "--only", "Sunrise Edits"]))
    filtered = _payloads()
    _cancel_all()

    envelope = exited(drive(_as_pass("Sunrise Edits")), ExitCode.PENDING_HUMAN)
    assert _payloads() == filtered, "the route queued another job than --only does"
    assert _payloads()["pl-1"][intake_cli.PLAYLIST_NAME] == "Sunrise Edits"
    # THE ENVELOPE IS SYNC LAND'S OWN, and names what was taken and left.
    assert envelope["verb"] == "sync.land"
    assert envelope["schema"] == registry.entry("sync.land").output_schema
    summary = _summary(envelope)
    assert summary[sync_land.ONLY_KEY] == {
        "taken": ["Sunrise Edits"], "left": ["Basement Tools"],
    }
    assert [argv for argv in tail.calls if argv[:2] == ["sync", "all"]] == [
        ["sync", "all", "--only", "Sunrise Edits"]
    ]
    # THE LANDING IS THE PASS'S, over its own list, which brings the INBOX
    # playlist and the twin and proves the mark.
    land = tail.calls[-1]
    assert land[:2] == ["intake", "land"]
    assert land[land.index("--pass") + 1] == missing_cli.synced_name(summary["pass_run"])
    live = [job for job in _by_key("intake.playlist") if job.state is not jobs.JobState.CANCELLED]
    assert [playlists.playlist_of(job) for job in live] == ["pl-1"]
    assert all((job.payload or {}).get("run_id") for job in live), "a hand job was queued"


@pytest.mark.parametrize("typed", [URL, UUID, "Sunrise Edits"])
def test_the_playlist_is_named_as_only_names_it(machine, monkeypatch, tail, typed):
    _cfg, script = machine
    _account(monkeypatch, (UUID, "Sunrise Edits", ("101",)), script=script)
    exited(drive(["intake", "playlist", "--as-pass", typed]), ExitCode.PENDING_HUMAN)
    assert sorted(_payloads()) == [UUID]


def test_the_run_is_a_sync_land_run_a_later_pass_run_can_name(machine, monkeypatch, tail):
    """Its record is the pass's, so the run it prints continues the pass (U183)."""
    _cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    first = exited(drive(_as_pass("pl-1")), ExitCode.PENDING_HUMAN)
    record = gates.load(first["run_id"])
    assert record.verb == "sync.land"
    assert record.argv == ("sync", "land", "--only", "pl-1")
    again = exited(
        drive(["sync", "land", "--pass-run", first["run_id"]]), ExitCode.PENDING_HUMAN
    )
    assert _summary(again)["pass_run"] == _summary(first)["pass_run"]


def test_a_stopped_pass_of_one_is_continued_still_naming_the_playlist_it_took(
    machine, monkeypatch, tail
):
    """R-2858's taken half: rebuilt from the pass's own jobs, and no left list invented."""
    _cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    tail.work[sync_land.ANALYZE] = _broken
    code, first = drive(_as_pass("Sunrise Edits"))
    assert code != int(ExitCode.OK), first
    run_id = _summary(first)["pass_run"]
    assert _summary(first)[sync_land.ONLY_KEY]["taken"] == ["Sunrise Edits"]
    steps = first["cause"]["remediation"]["steps"]
    assert steps[-1].endswith(f"continue the pass with: crate sync land --pass-run {run_id}")
    del tail.work[sync_land.ANALYZE]
    again = exited(drive(["sync", "land", "--pass-run", run_id]), ExitCode.PENDING_HUMAN)
    assert _summary(again)[sync_land.ONLY_KEY] == {"taken": ["Sunrise Edits"]}
    assert "the run that started it names the ones it left" in _said(again, sync_land.SYNC)
    # And once more, from the run that only continued it.
    third = exited(drive(["sync", "land", "--pass-run", again["run_id"]]), ExitCode.PENDING_HUMAN)
    assert _summary(third)[sync_land.ONLY_KEY] == {"taken": ["Sunrise Edits"]}


def test_a_continued_pass_nothing_filtered_carries_no_only_block(machine, monkeypatch, tail):
    _cfg, script = machine
    _account(monkeypatch, *FIVE[:2], script=script)
    first = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    again = exited(
        drive(["sync", "land", "--pass-run", _summary(first)["pass_run"]]),
        ExitCode.PENDING_HUMAN,
    )
    assert sync_land.ONLY_KEY not in _summary(again)


def test_a_continued_pass_of_one_that_must_start_over_never_names_a_full_pass(
    machine, monkeypatch, tail
):
    """Its jobs cancelled, the new pass it names keeps the one playlist."""
    _cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    first = exited(drive(_as_pass("pl-1")), ExitCode.PENDING_HUMAN)
    run_id = _summary(first)["pass_run"]
    (job,) = _playlist_jobs()
    with jobs.open_store() as store, store.immediate() as conn:
        conn.execute(
            "UPDATE jobs SET state = ? WHERE job_id = ?",
            (str(jobs.JobState.CANCELLED), job.job_id),
        )
    ended = exited(drive(["sync", "land", "--pass-run", run_id]))
    said = _said(ended, sync_land.INTAKE)
    assert "queues their playlists again: crate sync land --only pl-1" in said


def test_a_preflight_stop_names_the_same_pass_of_one(machine, monkeypatch, tail):
    _cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    envelope = exited(drive(_as_pass("Sunrise Edits")), ExitCode.REKORDBOX_OPEN)
    steps = envelope["cause"]["remediation"]["steps"]
    assert "then run it again: crate sync land --only 'Sunrise Edits'" in steps
    assert not any("by hand" in step for step in steps)
    assert tail.calls == [] and _playlist_jobs() == []


# ---------------------------------------------------------------------------
# What it refuses by name, before anything is asked
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("argv", "said", "step"),
    [
        (
            _as_pass("Favorites"),
            "favorites is the account's hearts",
            "queue the hearts by hand: crate intake playlist favorites",
        ),
        (
            _as_pass("pl-1", "--job", "J1"),
            "job J1 is one already queued",
            "or take a playlist as a pass, without --job: crate intake playlist pl-1 --as-pass",
        ),
        (
            _as_pass("--job", "J1"),
            "job J1 is one already queued",
            "continue the job: crate intake playlist --job J1",
        ),
        (
            _as_pass("pl-1", "Basement Tools"),
            "2 were named: 'pl-1', 'Basement Tools'",
            "take them together in one pass: crate sync land --only pl-1 --only 'Basement Tools'",
        ),
        (
            ["intake", "playlist", "pl-1", "--as-pass", "pl-2"],
            "2 were named: 'pl-1', 'pl-2'",
            "take them together in one pass: crate sync land --only pl-1 --only pl-2",
        ),
        (
            _as_pass("Basement", "Tools"),
            "2 were named: 'Basement', 'Tools'",
            "or, if they are one name, quote it: crate intake playlist 'Basement Tools' --as-pass",
        ),
        (_as_pass(), "names no playlist", "name one account playlist by its URL"),
        (_as_pass(" "), "names no playlist", "name one account playlist by its URL"),
    ],
    ids=["favorites", "job", "job-alone", "two", "after-the-flag", "unquoted", "none", "blank"],
)
def test_what_a_pass_of_one_does_not_take_is_refused_by_name(
    machine, monkeypatch, tail, argv, said, step
):
    fake = _account(monkeypatch, *FIVE)
    cause = _refuses(argv)
    assert said in cause["message"] and "nothing was queued" in cause["message"]
    assert any(one.startswith(step) for one in _steps(cause)), _steps(cause)
    assert tail.calls == [] and fake.playlists_asked_for == []


def test_two_playlists_without_the_flag_are_refused_and_neither_is_queued(slim, monkeypatch):
    fake = _account(monkeypatch, *FIVE)
    cause = _refuses(["intake", "playlist", "pl-1", "pl-2"])
    assert "takes one playlist, and 2 were named" in cause["message"]
    assert fake.playlists_asked_for == []
    # Each command it names can be run: the hand route reads no account name.
    steps = _steps(_refuses(["intake", "playlist", THEIRS, "Rooftop Grooves"]))
    assert steps == [
        f"queue {THEIRS!r} on its own: crate intake playlist {THEIRS}",
        "take 'Rooftop Grooves', an account name, as a pass: "
        "crate intake playlist 'Rooftop Grooves' --as-pass",
    ]


# ---------------------------------------------------------------------------
# What the pass's filter refuses: its reason and step, and the hand route
# ---------------------------------------------------------------------------


def _marked(cfg, playlist_id: str, name: str) -> None:
    mark_record.MarkRecord(cfg).take(
        [
            mark_record.Taken(
                playlist_id, name=name, by="probe-pass", how=mark_record.BY_PASS,
                at=datetime(2026, 12, 1, tzinfo=timezone.utc).isoformat(),
            )
        ]
    )


def test_a_playlist_the_account_does_not_list_names_the_hand_route_for_its_url(
    machine, monkeypatch, tail
):
    _account(monkeypatch, *FIVE)
    cause = _refuses(_as_pass(THEIRS))
    assert "is not a playlist the account lists" in cause["message"]
    (hand,) = _hand_steps(cause)
    assert hand.endswith(f"crate intake playlist {catalogue.playlist_id(THEIRS)}")
    # ONE A JOB ALREADY HOLDS is never offered a second.
    _hand_job(machine[0], catalogue.playlist_id(THEIRS))
    assert _hand_steps(_refuses(_as_pass(THEIRS))) == []
    # A NAME NOTHING LISTS is no reference the hand route can read either.
    assert _hand_steps(_refuses(_as_pass("Nowhere Mix"))) == []


def test_a_short_share_link_is_refused_with_no_hand_route(machine, monkeypatch, tail):
    _account(monkeypatch, *FIVE)
    cause = _refuses(_as_pass("https://link.tidal.com/AbCdEf"))
    assert "short share link" in cause["message"]
    assert _hand_steps(cause) == []


def test_a_shared_name_names_each_playlist_by_its_id(machine, monkeypatch, tail):
    _account(monkeypatch, ("pl-6", "Twin Name", ("601",)), ("pl-7", "Twin Name", ("701",)))
    cause = _refuses(_as_pass("Twin Name"))
    assert "'Twin Name' names 2 account playlists" in cause["message"]
    assert (
        "name one by its id: crate intake playlist pl-6 --as-pass, or "
        "crate intake playlist pl-7 --as-pass"
    ) in _steps(cause)
    (hand,) = _hand_steps(cause)
    assert hand.endswith("crate intake playlist pl-6, or crate intake playlist pl-7")


def test_a_shared_name_offers_no_hand_job_over_one_a_job_holds_or_a_pass_took(
    machine, monkeypatch, tail
):
    cfg, _script = machine
    _account(
        monkeypatch, ("pl-6", "Twin Name", ("601",)), ("pl-7", "Twin Name", ("701",)),
        ("pl-8", "Twin Name", ("801",)),
    )
    exited(drive(["sync", "all", "--only", "pl-7"]))
    _drive_intake()
    _hand_job(cfg, "pl-6")
    cause = _refuses(_as_pass("Twin Name"))
    (hand,) = _hand_steps(cause)
    assert hand.endswith("mark of a pass: crate intake playlist pl-8")
    assert "name one by its id: crate intake playlist pl-8 --as-pass" in _steps(cause)


def test_a_marked_playlist_a_pass_took_can_still_be_taken_by_hand(machine, monkeypatch, tail):
    """Marked, that pass is over, so only the hand route reads tracks added since."""
    cfg, _script = machine
    _account(monkeypatch, *FIVE)
    exited(drive(["sync", "all", "--only", "pl-2"]))
    _drive_intake()
    _marked(cfg, "pl-2", "Basement Tools")
    assert len(_hand_steps(_refuses(_as_pass("pl-2")))) == 1


def test_words_split_by_the_flag_are_never_rebuilt_as_a_name(machine, monkeypatch, tail):
    _account(monkeypatch, *FIVE)
    for argv in (["--as-pass", "Basement", "Tools"], [*_as_pass("Basement Tools", "Grooves")[2:]]):
        cause = _refuses(["intake", "playlist", *argv])
        assert "2 were named" in cause["message"]
        assert not any("quote it" in step for step in _steps(cause))


def test_a_marked_playlist_a_hand_job_holds_offers_no_second_one(machine, monkeypatch, tail):
    cfg, _script = machine
    _account(monkeypatch, *FIVE)
    _marked(cfg, "pl-2", "Basement Tools")
    _hand_job(cfg, "pl-2")
    assert _hand_steps(_refuses(_as_pass("Basement Tools"))) == []


def test_a_name_that_starts_with_a_dash_is_a_name(machine, monkeypatch, tail):
    _cfg, script = machine
    _account(monkeypatch, ("pl-9", "-Minus Room", ("901",)), script=script)
    argv = ["intake", "playlist", "--as-pass=-Minus Room"]
    ended = exited(drive(argv), ExitCode.PENDING_HUMAN)
    assert _summary(ended)[sync_land.ONLY_KEY]["taken"] == ["-Minus Room"]


def test_a_marked_playlist_is_refused_with_the_hand_route_by_its_id(machine, monkeypatch, tail):
    cfg, _script = machine
    _account(monkeypatch, *FIVE)
    _marked(cfg, "pl-2", "Basement Tools")
    cause = _refuses(_as_pass("Basement Tools"))
    assert "Basement Tools (pl-2): it is already marked as taken" in cause["message"]
    (hand,) = _hand_steps(cause)
    assert hand.endswith("crate intake playlist pl-2")
    assert _steps(cause)[-1] == (
        "--as-pass runs crate sync land --only, the --only these steps name"
    )


def test_one_whose_pair_was_released_names_the_hand_route_once(machine, monkeypatch, tail):
    from cratekit.modules.outbound import pairs

    _account(monkeypatch, *FIVE)
    monkeypatch.setattr(pairs, "released_account_ids", lambda _cfg: frozenset({"pl-1"}))
    steps = _steps(_refuses(_as_pass("pl-1")))
    assert sum("crate intake playlist pl-1" in step for step in steps) == 1, steps


def test_an_empty_playlist_is_refused_with_no_hand_route(machine, monkeypatch, tail):
    _account(monkeypatch, *FIVE, ("pl-8", "Hollow Set", ()))
    cause = _refuses(_as_pass("Hollow Set"))
    assert "Hollow Set (pl-8): it lists no tracks" in cause["message"]
    assert _hand_steps(cause) == []


def test_one_no_track_of_which_could_be_read_or_a_placeholder_has_no_hand_route(
    machine, monkeypatch, tail
):
    _account(monkeypatch, *FIVE, ("pl-0", placeholders.PLACEHOLDER_PREFIX + placeholders.BACKLOG, ("1",)))
    assert _hand_steps(_refuses(_as_pass("pl-0"))) == []

    def unread(_found, _playlist_id, **_kw):
        raise refuse("label-playlist-unreadable", "the listing would not load", steps=("again",))

    monkeypatch.setattr(intake_cli, "list_playlist_readable", unread)
    cause = _refuses(_as_pass("pl-1"))
    assert "the listing would not load" in cause["message"]
    assert _hand_steps(cause) == []


def test_one_an_open_hand_job_holds_names_its_cancel_and_no_second_hand_job(
    machine, monkeypatch, tail
):
    cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    hand = _hand_job(cfg, "pl-1")
    cause = _refuses(_as_pass("pl-1"))
    assert f"cancel it with crate job cancel {hand.job_id}" in _steps(cause)[0]
    assert _hand_steps(cause) == []
    # THE STEP WORKS: cancelled, the same command takes it as a pass.
    _cancel_all()
    exited(drive(_as_pass("pl-1")), ExitCode.PENDING_HUMAN)


def test_one_a_hand_job_took_names_the_hand_route_again(machine, monkeypatch, tail):
    cfg, _script = machine
    _account(monkeypatch, *FIVE)
    hand = _hand_job(cfg, "pl-1")
    _drive_intake()
    cause = _refuses(_as_pass("pl-1"))
    assert f"taken by intake job {hand.job_id}, queued by hand" in _steps(cause)[0]
    assert len(_hand_steps(cause)) == 1


def test_one_an_earlier_pass_took_names_that_pass_and_no_hand_route(machine, monkeypatch, tail):
    _cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    run_id = _summary(exited(drive(_as_pass("pl-1")), ExitCode.PENDING_HUMAN))["pass_run"]
    cause = _refuses(_as_pass("pl-1"))
    assert f"land it by continuing that pass: crate sync land --pass-run {run_id}" in (
        _steps(cause)[0]
    )
    assert _hand_steps(cause) == []


# ---------------------------------------------------------------------------
# R-2859: a pass that already landed waits for its mark
# ---------------------------------------------------------------------------


def _taken_pass(monkeypatch) -> str:
    """``pl-1`` taken by a pass of one, its intake job run; answers the pass's run."""
    _account(monkeypatch, *FIVE)
    queued = exited(drive(["sync", "all", "--only", "pl-1"]))
    _drive_intake()
    return queued["data"]["summary"]["run_id"]


def test_a_playlist_whose_native_landing_committed_waits_for_its_mark(slim, monkeypatch):
    run_id = _taken_pass(monkeypatch)
    name = missing_cli.synced_name(run_id)
    _cut_over_intake(slim)
    _record_landing(slim, "another pass")
    assert "--pass-run" in _steps(_refuses(["sync", "all", "--only", "pl-1"]))[0]
    _record_landing(slim, name, stamp="130000")
    first = _steps(_refuses(["sync", "all", "--only", "pl-1"]))[0]
    assert "already landed" in first and "waits for its mark" in first
    assert f"crate sync mark --pass {name} (which leaves it alone while a track" in first
    assert "--pass-run" not in first


def test_a_playlist_whose_landing_wrote_its_intake_file_waits_for_its_mark(slim, monkeypatch):
    name = missing_cli.synced_name(_taken_pass(monkeypatch))
    written = slim.library.root / f"{name}{land_cli.INTAKE_SUFFIX}"
    written.write_text("<DJ_PLAYLISTS/>")
    first = _steps(_refuses(["sync", "all", "--only", "pl-1"]))[0]
    assert "waits for its mark: crate sync mark --xml " in first and written.name in first


def test_an_open_job_of_a_landed_pass_is_still_continued(slim, monkeypatch):
    """Its job is not done, so continuing the pass is what finishes it."""
    _account(monkeypatch, *FIVE)
    run_id = exited(drive(["sync", "all", "--only", "pl-1"]))["data"]["summary"]["run_id"]
    written = slim.library.root / f"{missing_cli.synced_name(run_id)}{land_cli.INTAKE_SUFFIX}"
    written.write_text("<DJ_PLAYLISTS/>")
    first = _steps(_refuses(["sync", "all", "--only", "pl-1"]))[0]
    assert first.endswith(f"crate sync land --pass-run {run_id}") and "landed" not in first


def test_a_landing_that_cannot_be_read_is_said_to_be_unread(slim, monkeypatch):
    run_id = _taken_pass(monkeypatch)
    monkeypatch.setattr(
        mark_cli.ingest, "intake_medium",
        lambda cfg: mark_cli.ingest.IntakeMedium(declared=None, registry=None),
    )
    first = _steps(_refuses(["sync", "all", "--only", "pl-1"]))[0]
    assert "whether that pass already landed could not be read" in first
    assert first.endswith(f"crate sync land --pass-run {run_id}")


# ---------------------------------------------------------------------------
# Plain crate intake playlist REF: as before, saying what its job holds
# ---------------------------------------------------------------------------


def _line(envelope: dict) -> list[str]:
    return [w["message"] for w in envelope["warnings"] if w["code"] == intake_playlist.BY_HAND]


def _bound(monkeypatch, name: str | None):
    fake = bind_playlist(monkeypatch, "pl-1", [Track("101", "Artist 101", "Title 101")])
    fake.account = [] if name is None else [catalogue.AccountPlaylist("pl-1", name, 1)]
    return fake


def test_a_playlist_queued_by_hand_names_the_other_route_and_the_hold(slim, monkeypatch):
    _bound(monkeypatch, "Sunrise Edits")
    envelope = exited(drive(["intake", "playlist", "pl-1"]))
    assert envelope["verb"] == "intake.playlist" and envelope["data"]["state"] == "queued"
    (job,) = _playlist_jobs()
    assert job.payload[intake_cli.PLAYLIST_NAME] == "Sunrise Edits"
    assert not job.payload.get("run_id") and not job.payload.get("source_id")
    (line,) = _line(envelope)
    assert "crate intake playlist pl-1 --as-pass" in line
    assert f"Job {job.job_id} now holds this playlist" in line
    assert line.endswith(f"crate job cancel {job.job_id}")
    # Said once, at the queue, and never by the run that drives the job.
    assert _line(exited(drive(["intake", "playlist", "pl-1", "--job", job.job_id]))) == []


def test_the_line_reaches_a_person_beside_the_command_that_drives_the_job(slim, monkeypatch):
    _bound(monkeypatch, "Sunrise Edits")
    code, text = drive_human(["intake", "playlist", "pl-1"])
    assert code == 0, text
    assert "drive it with: crate intake playlist pl-1 --job" in text
    assert "--as-pass" in text


def test_an_account_that_would_not_list_its_names_still_says_what_the_job_holds(
    slim, monkeypatch
):
    """The name unread is not a playlist somebody else made."""
    fake = _bound(monkeypatch, "Sunrise Edits")

    def fails():
        raise RuntimeError("the provider is away")

    monkeypatch.setattr(fake, "account_playlists", fails)
    envelope = exited(drive(["intake", "playlist", "pl-1"]))
    assert intake_cli.PLAYLIST_UNNAMED in [w["code"] for w in envelope["warnings"]]
    assert len(_line(envelope)) == 1


def test_a_playlist_no_pass_would_take_says_nothing_of_one(slim, monkeypatch):
    """Somebody else's, the hearts, and one that lists no tracks."""
    _bound(monkeypatch, None)
    assert _line(exited(drive(["intake", "playlist", "pl-1"]))) == []
    bind_hearts(monkeypatch, [Track("201", "Artist 201", "Title 201")])
    assert _line(exited(drive(["intake", "playlist", "favorites"]))) == []
    bind_playlist(monkeypatch, "pl-1", [])
    assert _line(exited(drive(["intake", "playlist", "pl-1"]))) == []


def _excluded_by(monkeypatch, cfg, how: str) -> None:
    from cratekit.modules.outbound import ledger, pairs

    held = lambda _cfg: frozenset({"pl-1"})  # noqa: E731 - a stand in
    if how == "marked":
        _marked(cfg, "pl-1", "Sunrise Edits")
    elif how in {"taken-by-hand", "held-by-another"}:
        _hand_job(cfg, "pl-1")
        if how == "taken-by-hand":
            _drive_intake()
    elif how in {"paired_ids", "released_account_ids"}:
        monkeypatch.setattr(pairs, how, held)
    else:
        monkeypatch.setattr(ledger, how, held)


@pytest.mark.parametrize(
    "how",
    [
        "marked", "taken-by-hand", "held-by-another", "paired_ids", "released_account_ids", "label_playlist_ids",
        "set_playlist_ids", "mirror_playlist_ids",
    ],
)
def test_a_playlist_something_else_keeps_from_a_pass_is_sent_to_none(slim, monkeypatch, how):
    """Cancelling this job would not let a pass take it, so the line would be a circle."""
    _bound(monkeypatch, "Sunrise Edits")
    _excluded_by(monkeypatch, slim, how)
    envelope = exited(drive(["intake", "playlist", "pl-1"]))
    assert envelope["data"]["state"] == "queued" and _line(envelope) == []


def test_a_label_batchs_playlist_is_sent_to_no_pass(slim, monkeypatch):
    """The name decides it, so the name is what the rule is handed."""
    _bound(monkeypatch, "Sunrise" + playlists.LIBRARY_PLAYLIST_SUFFIX)
    assert _line(exited(drive(["intake", "playlist", "pl-1"]))) == []


@pytest.mark.parametrize(
    "error",
    [OSError("the record is away"), refuse("job-unknown", "the record is torn", steps=("x",))],
    ids=["os", "refused"],
)
def test_a_record_that_cannot_be_read_still_queues_and_says_so(slim, monkeypatch, error):
    _bound(monkeypatch, "Sunrise Edits")

    def fails(_cfg):
        raise error

    monkeypatch.setattr(playlists, "taken_ids", fails)
    envelope = exited(drive(["intake", "playlist", "pl-1"]))
    assert envelope["data"]["state"] == "queued"
    (line,) = _line(envelope)
    assert "whether it is a new playlist on your account could not be read" in line


def test_a_stopped_or_refused_pass_of_one_answers_as_the_pass(machine, monkeypatch, tail):
    """Its envelope and its events, the refusal's as much as the answer's."""
    _cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    assert drive(_as_pass("Nowhere Mix"))[1]["verb"] == "sync.land"
    # A refusal before the hand off is this verb's own.
    assert drive(_as_pass("favorites"))[1]["verb"] == "intake.playlist"
    out, err = io.StringIO(), io.StringIO()
    tail.work[sync_land.ANALYZE] = _broken
    cli.run(
        ["--output", "json", "--progress", "json", *_as_pass("pl-1")], stdout=out, stderr=err
    )
    envelope = json.loads(out.getvalue())
    assert envelope["cause"] and envelope["verb"] == "sync.land"
    events = [json.loads(one) for one in err.getvalue().splitlines() if one.startswith("{")]
    assert events[-1]["kind"] == "end"
    assert {(one["verb"], one["run_id"]) for one in events} == {("sync.land", envelope["run_id"])}


@pytest.mark.parametrize(
    "error", [config.ConfigError("no config"), SystemExit(3), RuntimeError("a defect")],
    ids=["config", "exit", "crash"],
)
def test_whatever_ends_the_pass_it_is_answered_as_the_pass(machine, monkeypatch, error):
    def fails(_ctx):
        raise error

    monkeypatch.setattr(sync_land, "sync_land", fails)
    assert drive(_as_pass("pl-1"))[1]["verb"] == "sync.land"


def test_a_pass_sync_all_only_queued_by_hand_is_a_filtered_one_too(machine, monkeypatch, tail):
    _cfg, script = machine
    _account(monkeypatch, *FIVE, script=script)
    run_id = exited(drive(["sync", "all", "--only", "pl-1"]))["data"]["summary"]["run_id"]
    ended = exited(drive(["sync", "land", "--pass-run", run_id]), ExitCode.PENDING_HUMAN)
    assert _summary(ended)[sync_land.ONLY_KEY] == {"taken": ["Sunrise Edits"]}


def test_only_beside_pass_run_never_makes_a_full_pass_a_filtered_one(machine, monkeypatch, tail):
    _cfg, script = machine
    _account(monkeypatch, FIVE[0], script=script)
    run_id = _summary(exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN))["pass_run"]
    argv = ["sync", "land", "--pass-run", run_id]
    for typed in ([*argv, "--only", "pl-1"], argv):
        again = exited(drive(typed), ExitCode.PENDING_HUMAN)
        assert sync_land.ONLY_KEY not in _summary(again)


def test_the_flag_spends_what_the_pass_it_runs_spends(slim):
    """The verb's own declaration decides the hour's reserve, so it must match the pass's."""

    ours, theirs = registry.entry("intake.playlist"), registry.entry("sync.land")
    assert ours.module == "cratekit.cli.verbs.intake_playlist"
    assert theirs.writes <= ours.writes
    assert cli.RESERVE_WRITES & ours.writes == cli.RESERVE_WRITES & theirs.writes
    assert provider_gate.CEILING
