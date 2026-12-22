"""A taken playlist held back for an outstanding track is downloaded whole and filed (U1113).

A playlist a sync pass took and could not mark, since a track it did not find
is still not in the library, is joined to the next pass's listing beside the
leftovers log's tracks (R-2577), asked of the library again, so the pass's
download and landing bring the track in and the next mark of the old pass
finds the playlist whole. A pass with nothing new still lists them. A playlist
an intake run took outside any pass is marked by its job with
``crate sync mark --job``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cratekit.cli import jobs as cli_jobs
from cratekit.core import config, jobs, review
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import missing_cli
from cratekit.sync import leftovers, mark_cli, mark_record, marks
from tests._sync_builders import exited
from tests.acquire_fakes import Landing
from tests.cli_drive import drive
from tests.intake.test_workers import Track
from tests.test_sync_all import _playlist, _playlist_jobs, bind_playlists
from tests.test_sync_land import _check, _summary
from tests.test_sync_land import machine as machine  # noqa: PLC0414 - the fixture
from tests.test_sync_land import tail as tail  # noqa: PLC0414 - the fixture
from tests.test_sync_leftovers import LOSSY, _downloaded
from tests.test_sync_mark import (
    CONFIRM,
    _answered,
    _bare,
    _by_id,
    _land,
    _swept_pass,
    fresh_cache,  # noqa: F401 - the autouse fixture, so this module resets the cache too
)
from tests.test_sync_mark import slim as slim  # noqa: PLC0414 - the fixture, re-exported

#: Each track's one word, so no two titles read as close and no question is raised
#: between them, which the shared ``Artist N - Title N`` spelling would.
WORD = {
    "101": "Amber", "102": "Basalt", "103": "Cobalt", "201": "Dune", "301": "Quartz",
    "701": "Fjord", "702": "Garnet",
}

REMIX = "The Basalts - Basalt (Someone Remix).flac"


def _tracks(*ids: str) -> list[Track]:
    return [Track(track_id, f"The {WORD[track_id]}s", WORD[track_id]) for track_id in ids]


def _music(cfg: config.Config) -> Path:
    return Path(cfg.library.root) / cfg.library.music_dir


def _owned(cfg: config.Config, *ids: str) -> None:
    for track_id in ids:
        (_music(cfg) / f"The {WORD[track_id]}s - {WORD[track_id]}.flac").write_bytes(b"")


def _landed(cfg: config.Config, name: str, *ids: str) -> Path:
    """``ids`` brought into the library and the pass's intake file written: the file."""
    _owned(cfg, *ids)
    return _land(cfg, name)


def _held(cfg: config.Config, monkeypatch, *ids: str, landed: tuple[str, ...] = ("101",)) -> Path:
    """Pass A over ``pl-a`` holding ``ids``, ``landed`` brought in and the rest not: its xml."""
    _fake, name = _swept_pass(monkeypatch, (_playlist("pl-a", "Warmup"), _tracks(*ids)))
    _bare(monkeypatch)
    return _landed(cfg, name, *landed)


def _next_pass(monkeypatch, *listed) -> tuple[str, str]:
    """A later ``sync all`` over ``listed`` beside ``pl-a``, every job it queued finished."""
    bind_playlists(monkeypatch, (_playlist("pl-a", "Warmup"), _tracks("101", "102")), *listed)
    run_id = exited(drive(["sync", "all"]))["run_id"]
    for job in _playlist_jobs():
        if job.state is not jobs.JobState.SUCCEEDED:
            exited(drive(cli_jobs.argv_for(job)))
    return run_id, missing_cli.synced_name(run_id)


def _peak(monkeypatch) -> tuple[str, str]:
    return _next_pass(monkeypatch, (_playlist("pl-b", "Peak"), _tracks("201")))


def _listing(run_id: str) -> dict:
    return exited(drive(["intake", "missing", "--run", run_id]))["data"]


def _ids(summary: dict) -> list[str]:
    if summary["list"] is None:
        return []
    return [one["id"] for one in json.loads(Path(summary["list"]).read_text())["tracks"]]


def _rejected() -> review.Item:
    with review.open_store() as store:
        (item,) = [
            one
            for one in review.list_items(
                store, queue=str(review.Queue.VERSION_MATCH), include_resolved=True
            ).items
            if "basalt" in str(review.identity_of(store, one.item_id)["recording"]).lower()
        ]
    exited(drive([
        "review", "resolve", item.item_id, "--verdict", "rejected", "--actor", "a-person",
    ]))
    return item


def _open_items() -> int:
    with review.open_store() as store:
        return len(review.list_items(store, queue=str(review.Queue.VERSION_MATCH)).items)


# 1. The brief's scenario: answered for the other version, listed, landed, marked


def test_an_unmarked_playlist_answered_rejected_is_listed_by_the_next_pass_and_marked_after(
    slim, monkeypatch
):
    (_music(slim) / REMIX).write_bytes(b"")
    xml = _held(slim, monkeypatch, "101", "102")
    _rejected()
    done = exited(_answered(xml))
    assert _by_id(done)["pl-a"]["reason"] == mark_cli.ROWS_OUTSTANDING
    run_id, name = _peak(monkeypatch)
    data = _listing(run_id)
    summary = data["summary"]
    assert "102" in _ids(summary), "the outstanding track is not in the pass's list"
    # ``101`` too was not found by pass A's job, and is in the library now.
    assert (summary["held_back"], summary["held_back_listed"]) == (2, 1)
    manifest = json.loads(Path(summary["manifest"]).read_text())
    assert (manifest["rows"]["102"]["source"], manifest["rows"]["102"]["source_ref"]) == (
        "playlist", "pl-a",
    )
    detail = {row["key"]: row["detail"] for row in data["checks"]}
    assert "1 still missing and joined to this pass" in detail["intake.missing.held-back"]
    # The pass lands it, and the old pass's mark now takes the playlist.
    _landed(slim, name, "102", "201")
    again = exited(_answered(xml))
    item = _by_id(again)["pl-a"]
    assert item["action"] == "marked", item.get("why")
    assert "pl-a" in mark_record.MarkRecord(slim).taken_ids()


def test_a_plain_missing_track_is_listed_and_neither_a_taken_nor_an_unlanded_one_is(slim, monkeypatch):
    """Missing with no question and no refusal, a download settles it; once taken, nothing is owed."""
    xml = _held(slim, monkeypatch, "101", "102")
    exited(_answered(xml))
    run_id, _name = _peak(monkeypatch)
    assert "102" in _ids(_listing(run_id)["summary"])
    mark_record.MarkRecord(slim).take([
        mark_record.Taken("pl-a", "Warmup", "by-hand", mark_record.BY_PASS, "2026-12-01T00:00:00Z")
    ])
    run_two, _two = _next_pass(monkeypatch, (_playlist("pl-c", "Closing"), _tracks("301")))
    summary = _listing(run_two)["summary"]
    # ``201`` is the Peak pass's own, and that pass never landed: its own
    # continuation owes it, so no other pass lists it.
    assert "102" not in _ids(summary) and "201" not in _ids(summary)
    assert summary["held_back"] == 0


# 2. A pass with nothing new still lists them


def test_a_run_that_queued_nothing_new_lists_what_a_held_playlist_owes(slim, monkeypatch):
    xml = _held(slim, monkeypatch, "101", "102")
    exited(_answered(xml))
    run_id, _name = _next_pass(monkeypatch)
    assert [job for job in _playlist_jobs() if job.payload.get("run_id") == run_id] == []
    data = _listing(run_id)
    assert _ids(data["summary"]) == ["102"]
    assert data["summary"]["jobs"] == []
    detail = {row["key"]: row["detail"] for row in data["checks"]}
    assert "no intake job of its own" in detail["intake.missing.jobs"]


def test_a_run_that_queued_nothing_with_nothing_owed_is_still_refused(slim, monkeypatch):
    xml = _held(slim, monkeypatch, "101", "102", landed=("101", "102"))
    exited(_answered(xml))
    run_id, _name = _next_pass(monkeypatch)
    refused = exited(drive(["intake", "missing", "--run", run_id]), ExitCode.PRECONDITION)
    assert refused["cause"]["reason"] == "job-unknown"


# 3. What is not listed


def test_an_owned_track_is_not_listed(slim, monkeypatch):
    xml = _held(slim, monkeypatch, "101", "102")
    exited(_answered(xml))
    _owned(slim, "102")
    run_id, _name = _peak(monkeypatch)
    summary = _listing(run_id)["summary"]
    assert "102" not in _ids(summary)
    assert (summary["held_back"], summary["held_back_listed"]) == (2, 0)


def test_a_question_still_open_is_not_listed_or_asked_again(slim, monkeypatch):
    (_music(slim) / REMIX).write_bytes(b"")
    xml = _held(slim, monkeypatch, "101", "102", "103")
    exited(_answered(xml))
    before = _open_items()
    run_id, _name = _peak(monkeypatch)
    summary = _listing(run_id)["summary"]
    assert "103" in _ids(summary) and "102" not in _ids(summary)
    # ``101`` and ``103``, pass A's job found neither; ``102``'s question is open.
    assert summary["held_back"] == 2, "an open question was joined"
    assert _open_items() == before, "the listing offered a question again"


def test_a_track_refused_for_good_by_the_joined_download_never_holds_the_mark(slim, monkeypatch):
    xml = _held(slim, monkeypatch, "101", "102")
    exited(_answered(xml))
    run_id, name = _peak(monkeypatch)
    assert "102" in _ids(_listing(run_id)["summary"])
    _downloaded(slim, name, **{"102": LOSSY, "201": None})
    done = exited(_answered(xml))
    item = _by_id(done)["pl-a"]
    assert item["action"] == "marked", item.get("why")
    assert item[mark_cli.REFUSED] == 1
    (entry,) = leftovers.LeftoversLog(slim).read().values()
    assert (entry.playlist_id, entry.track_id, entry.kind) == ("pl-a", "102", "refused")


def test_a_refusal_for_good_is_not_listed_again(slim, monkeypatch):
    xml = _held(slim, monkeypatch, "101", "102", "103")
    exited(_answered(xml))
    run_id, name = _peak(monkeypatch)
    _listing(run_id)
    _downloaded(slim, name, **{"102": LOSSY, "103": None, "201": None})
    run_two, _two = _next_pass(monkeypatch, (_playlist("pl-c", "Closing"), _tracks("301")))
    summary = _listing(run_two)["summary"]
    assert "102" not in _ids(summary) and "103" in _ids(summary)


# 4. Listed once


def test_a_track_in_the_leftovers_log_and_an_outstanding_row_is_listed_once(slim, monkeypatch):
    (_music(slim) / REMIX).write_bytes(b"")
    _fake, name = _swept_pass(
        monkeypatch,
        (_playlist("pl-a", "Warmup"), _tracks("101", "102")),
        (_playlist("pl-c", "Closing"), _tracks("102", "301")),
    )
    _bare(monkeypatch)
    done = exited(_answered(_landed(slim, name, "101")))
    assert _by_id(done)["pl-a"]["action"] == "marked"
    assert _by_id(done)["pl-c"]["reason"] == mark_cli.ROWS_OUTSTANDING
    _rejected()
    run_id, _next = _peak(monkeypatch)
    summary = _listing(run_id)["summary"]
    ids = _ids(summary)
    assert ids.count("102") == 1 and "301" in ids
    assert summary["leftovers"] == 1 and summary["held_back"] == 2
    manifest = json.loads(Path(summary["manifest"]).read_text())
    assert manifest["rows"]["102"]["source_refs"] == ["pl-a", "pl-c"]


# 5. A playlist an intake run took outside any pass, marked by its job


def _lone(slim, monkeypatch, *ids: str, owned: tuple[str, ...]) -> str:
    """``crate intake playlist pl-z`` run by hand over ``ids``, ``owned`` in the library."""
    _owned(slim, *owned)
    LONE.clear()
    LONE.append(
        bind_playlists(monkeypatch, (_playlist("pl-z", "Instrumental Tracks"), _tracks(*ids)))
    )
    queued = exited(drive(["intake", "playlist", "pl-z"]))["data"]["job_id"]
    with jobs.open_store() as store:
        job = jobs.get(store, queued)
    if job.state is not jobs.JobState.SUCCEEDED:
        exited(drive(cli_jobs.argv_for(job)))
    _bare(monkeypatch)
    return queued


#: The account ``_lone`` bound, for the filing that follows the mark.
LONE: list = []


def _by_job(job_id: str) -> tuple[int, dict]:
    return drive(["sync", "mark", "--job", job_id])


def _answered_job(job_id: str) -> tuple[int, dict]:
    refused = exited(_by_job(job_id), ExitCode.DECISION_REQUIRED)
    run_id = refused["run_id"]
    exited(drive(["run", "decide", run_id, CONFIRM, "apply", "--actor", "a-person"]))
    return drive(["--run", run_id, "sync", "mark", "--job", job_id])


def test_a_lone_intake_run_s_playlist_every_track_owned_is_marked_by_its_job(slim, monkeypatch):
    job_id = _lone(slim, monkeypatch, "701", "702", owned=("701", "702"))
    refused = exited(_by_job(job_id), ExitCode.DECISION_REQUIRED)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["intake job"].startswith(job_id)
    assert mark_record.MarkRecord(slim).taken_ids() == frozenset(), "taken before the answer"
    done = exited(_answered_job(job_id))
    item = _by_id(done)["pl-z"]
    # The job found both owned, so nothing was left to settle.
    assert (item["action"], item["owned"], item["landed"]) == ("marked", 0, 0)
    record = mark_record.MarkRecord(slim)
    taken = record.taken()["pl-z"]
    assert (taken.by, taken.how, taken.dated) == (f"intake-{job_id}", mark_record.BY_PASS, True)
    # Filed by organize --only file's plan, into the year it was taken.
    from cratekit.favorites import placeholders
    from cratekit.organize import filing

    (fake,) = LONE
    planned = filing.plan(
        slim, listed=fake.account, remote=_bare(monkeypatch), labels=(), marks=record.all(),
        working=placeholders.is_placeholder, taken=tuple(record.taken().values()),
    )
    (row,) = [row for row in planned.rows if row.playlist_id == "pl-z"]
    assert row.year == taken.at[:4], (row.action, row.why)
    # And let go by the name it was taken under.
    exited(drive(["sync", "unmark", "--pass", f"intake-{job_id}"]), ExitCode.DECISION_REQUIRED)


def test_a_lone_intake_run_s_playlist_with_a_track_missing_is_refused_by_name(slim, monkeypatch):
    job_id = _lone(slim, monkeypatch, "701", "702", owned=("701",))
    refused = exited(_by_job(job_id), ExitCode.PRECONDITION)
    assert "Instrumental Tracks" in refused["cause"]["message"]
    assert "The Garnets - Garnet" in refused["cause"]["message"]
    assert mark_record.MarkRecord(slim).taken_ids() == frozenset()


def test_a_lone_job_s_two_missing_tracks_landed_since_are_read_owned_and_it_is_marked(
    slim, monkeypatch
):
    """U1168: the job's tracks are read against the library as it stands now."""
    job_id = _lone(slim, monkeypatch, "701", "702", owned=())
    _owned(slim, "701", "702")
    done = exited(_answered_job(job_id))
    item = _by_id(done)["pl-z"]
    assert (item["action"], item["owned"]) == ("marked", 2), item.get("why")
    assert "pl-z" in mark_record.MarkRecord(slim).taken_ids()


def test_a_lone_job_s_refusal_for_a_track_still_missing_names_the_commands_that_land_it(
    slim, monkeypatch
):
    job_id = _lone(slim, monkeypatch, "701", "702", owned=())
    _owned(slim, "701")
    refused = exited(_by_job(job_id), ExitCode.PRECONDITION)
    assert "The Garnets - Garnet" in refused["cause"]["message"]
    assert "The Fjords - Fjord" not in refused["cause"]["message"]
    steps = " ".join(refused["cause"]["remediation"]["steps"])
    assert f"crate intake missing --job {job_id}" in steps
    assert "crate intake land FOLDER" in steps
    assert f"crate sync mark --job {job_id} again" in steps
    assert mark_record.MarkRecord(slim).taken_ids() == frozenset()


def test_a_lone_job_not_succeeded_is_told_to_finish_never_to_land(slim, monkeypatch):
    """Review round one: ``intake missing --job`` refuses an unfinished job, so
    the refusal never names it."""
    _owned(slim, "701", "702")
    bind_playlists(monkeypatch, (_playlist("pl-z", "Instrumental Tracks"), _tracks("701", "702")))
    job_id = exited(drive(["intake", "playlist", "pl-z"]))["data"]["job_id"]
    with jobs.open_store() as store:
        assert jobs.get(store, job_id).state is not jobs.JobState.SUCCEEDED
    _bare(monkeypatch)
    refused = exited(_by_job(job_id), ExitCode.PRECONDITION)
    steps = " ".join(refused["cause"]["remediation"]["steps"])
    assert "finish the playlist first" in steps
    assert "crate intake missing" not in steps


def test_a_lone_job_read_with_the_music_folder_gone_refuses_rather_than_reads_it_missing(
    slim, monkeypatch
):
    job_id = _lone(slim, monkeypatch, "701", "702", owned=())
    _music(slim).rmdir()
    refused = exited(_by_job(job_id), ExitCode.LIBRARY_UNAVAILABLE)
    assert refused["cause"]["reason"] == "library-volume-unmounted"
    assert mark_record.MarkRecord(slim).taken_ids() == frozenset()


def test_a_job_of_a_sync_pass_is_refused_naming_its_pass(slim, monkeypatch):
    _held(slim, monkeypatch, "101", "102", landed=("101", "102"))
    (job,) = _playlist_jobs()
    refused = exited(_by_job(job.job_id), ExitCode.PRECONDITION)
    assert missing_cli.synced_name(job.payload["run_id"]) in refused["cause"]["message"]


def test_an_unknown_job_is_refused(slim, monkeypatch):
    _bare(monkeypatch)
    refused = exited(_by_job("no-such-job"), ExitCode.PRECONDITION)
    assert "no-such-job" in refused["cause"]["message"]


# 6. A quiet night still takes them, through crate sync land


def test_a_sync_land_with_nothing_new_lists_downloads_and_lands_what_a_held_playlist_owes(
    machine, monkeypatch, tail
):
    cfg, script = machine
    for track_id in ("101", "102"):
        script.landings[track_id] = Landing(kind="lossless")
    bind_playlists(monkeypatch, (_playlist("pl-a", "Warmup"), _tracks("101", "102")))
    first = exited(drive(["sync", "all"]))["run_id"]
    for job in _playlist_jobs():
        exited(drive(cli_jobs.argv_for(job)))
    _landed(cfg, missing_cli.synced_name(first), "101")

    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    summary = _summary(envelope)
    pass_run = summary["pass_run"]
    assert pass_run == summary["sync_run"] and pass_run != first
    assert [one.key for one in script.fetched] == ["102"]
    assert json.loads(Path(summary["list"]).read_text())["tracks"][0]["id"] == "102"
    assert "earlier playlists still owe" in _check(envelope, "sync")["detail"]
    assert "no intake job of its own" in _check(envelope, "intake")["detail"]
    assert ("intake", "land") in tail.verbs()
    from cratekit.cli import gates, sync_land

    recorded = gates.load(envelope["run_id"]).related_runs
    assert recorded.get(sync_land.OWED_ROLE) == pass_run, "the quiet pass is not recorded"

    # The pass it stopped in is continued by its run, known by its download.
    again = exited(drive(["sync", "land", "--pass-run", pass_run]), ExitCode.PENDING_HUMAN)
    assert _summary(again)["pass_run"] == pass_run
    assert [one.key for one in script.fetched] == ["102"], "the continued pass downloaded twice"


# 7. Round one's findings, driven


def test_a_job_sync_pair_queued_is_refused_not_marked(slim, monkeypatch):
    """A pair's job asks for its playlist's lacking tracks alone, so it proves nothing whole."""
    from cratekit.cli import registry
    from cratekit.intake import cli as intake_cli

    _owned(slim, "701")
    bind_playlists(monkeypatch, (_playlist("pl-p", "My Paired WIP"), _tracks("701", "702")))
    _bare(monkeypatch)
    with jobs.open_store() as store:
        job = intake_cli.queue_playlist(
            store, slim, handler_key=registry.entry("intake.playlist").handler_key,
            reference="pl-p", tracks=intake_cli.frozen_rows(tuple(
                intake_cli.thawed({"ref": "701", "artist": "The Fjords", "title": "Fjord",
                                   "origin": "tidal"}) for _ in (1,)
            )), source_id="playlist-pair",
        )
    exited(drive(cli_jobs.argv_for(job)))
    refused = exited(_by_job(job.job_id), ExitCode.PRECONDITION)
    assert "playlist-pair" in refused["cause"]["message"]
    assert mark_record.MarkRecord(slim).taken_ids() == frozenset()


def _job_download(cfg: config.Config, job_id: str, **settled) -> None:
    """The download of ``intake missing --job``'s own list, each item settled."""
    from cratekit.acquire import cli as acquire_cli
    from cratekit.intake import beside
    from tests.test_sync_leftovers import _cause

    exited(drive(["intake", "missing", "--job", job_id]))
    listed = Path(cfg.paths.download_staging) / missing_cli.LISTS_DIR / f"intake-{job_id}.list.json"
    assert listed.is_file()
    with jobs.open_store() as store:
        job = jobs.enqueue(store, handler_key=beside.DOWNLOAD_KEY,
                           payload={acquire_cli.LIST: str(listed)}, cfg=cfg,
                           item_ids=tuple(settled))
        for item_id, how in settled.items():
            if how is None:
                jobs.complete_item(store, job.job_id, item_id)
            else:
                jobs.decline_item(store, job.job_id, item_id, _cause(*how))


def test_a_lone_job_s_own_download_refusal_for_good_settles_its_track(slim, monkeypatch):
    job_id = _lone(slim, monkeypatch, "701", "702", owned=("701",))
    _job_download(slim, job_id, **{"702": LOSSY})
    done = exited(_answered_job(job_id))
    item = _by_id(done)["pl-z"]
    assert (item["action"], item[mark_cli.REFUSED]) == ("marked", 1), item.get("why")


def test_a_lone_job_of_another_library_is_refused(slim, monkeypatch):
    job_id = _lone(slim, monkeypatch, "701", owned=("701",))
    with jobs.open_store() as store:
        store.conn.execute("UPDATE jobs SET library_id = ? WHERE job_id = ?",
                           ("another-volume", job_id))
        store.conn.commit()
    refused = exited(_by_job(job_id), ExitCode.PRECONDITION)
    assert "not a playlist intake job of this library" in refused["cause"]["message"]


def test_a_lone_job_retried_after_the_answer_is_not_marked(slim, monkeypatch):
    job_id = _lone(slim, monkeypatch, "701", owned=("701",))
    refused = exited(_by_job(job_id), ExitCode.DECISION_REQUIRED)
    run_id = refused["run_id"]
    exited(drive(["run", "decide", run_id, CONFIRM, "apply", "--actor", "a-person"]))
    real = mark_cli.plan_job

    def replanned(cfg, given, **kwargs):
        planned = real(cfg, given, **kwargs)
        with jobs.open_store() as store:
            store.conn.execute("UPDATE jobs SET state = ? WHERE job_id = ?",
                               (str(jobs.JobState.FAILED), given))
            store.conn.commit()
        return planned

    monkeypatch.setattr(mark_cli, "plan_job", replanned)
    stopped = exited(drive(["--run", run_id, "sync", "mark", "--job", job_id]),
                     ExitCode.PRECONDITION)
    assert "since the plan was shown" in stopped["cause"]["message"]
    assert mark_record.MarkRecord(slim).taken_ids() == frozenset()


def test_a_held_playlist_whose_latest_job_failed_is_not_listed(slim, monkeypatch):
    xml = _held(slim, monkeypatch, "101", "102")
    exited(_answered(xml))
    (job,) = _playlist_jobs()
    with jobs.open_store() as store:
        store.conn.execute("UPDATE jobs SET state = ? WHERE job_id = ?",
                           (str(jobs.JobState.FAILED), job.job_id))
        store.conn.commit()
    run_id, _name = _peak(monkeypatch)
    summary = _listing(run_id)["summary"]
    # The pass queues pl-a again, its job not having succeeded, so 102 is its own.
    assert summary["held_back"] == 0


def test_another_list_s_refusal_of_a_track_named_for_another_playlist_settles_nothing(
    slim, monkeypatch
):
    """The manifest names the playlist a row was listed for; another playlist's is not this one's."""
    xml = _held(slim, monkeypatch, "101", "102")
    exited(_answered(xml))
    run_id, name = _peak(monkeypatch)
    summary = _listing(run_id)["summary"]
    manifest = Path(summary["manifest"])
    body = json.loads(manifest.read_text())
    body["rows"]["102"]["source_ref"] = "pl-elsewhere"
    body["rows"]["102"].pop("source_refs", None)
    manifest.write_text(json.dumps(body))
    _downloaded(slim, name, **{"102": LOSSY, "201": None})
    done = exited(_answered(xml))
    assert _by_id(done)["pl-a"]["reason"] == mark_cli.ROWS_OUTSTANDING


def test_a_quiet_pass_beside_a_staged_pass_ends_as_before_saying_why(
    machine, monkeypatch, tail
):
    cfg, script = machine
    bind_playlists(monkeypatch, (_playlist("pl-a", "Warmup"), _tracks("101", "102")))
    first = exited(drive(["sync", "all"]))["run_id"]
    for job in _playlist_jobs():
        exited(drive(cli_jobs.argv_for(job)))
    _landed(cfg, missing_cli.synced_name(first), "101")
    staging = cfg.paths.download_staging.expanduser().absolute()
    staging.mkdir(parents=True, exist_ok=True)
    (staging / "Waiting - Track.flac").write_bytes(b"fLaC")

    envelope = exited(drive(["sync", "land"]))
    assert envelope["outcome"] == "no_op"
    assert script.fetched == []
    details = [c["detail"] for c in envelope["data"]["checks"] if c["key"] == "sync.land.sync"]
    assert any("so they alone start no pass" in one for one in details), details


def test_a_quiet_pass_a_land_run_recorded_is_known_without_a_job_or_a_download(machine):
    """A quiet pass that stopped before its download is still continued by its run."""
    from cratekit.cli import gates, registry, sync_land

    cfg, _script = machine
    quiet, gone = "2026-12-11T00:00:00Z-quiet", "2026-12-11T00:00:00Z-gone"
    land_run = gates.new_run(registry.entry("sync.land"))
    land_run.related_runs[sync_land.PASS_ROLE] = quiet
    land_run.related_runs[sync_land.OWED_ROLE] = quiet
    gates.save(land_run)
    other = gates.new_run(registry.entry("sync.land"))
    other.related_runs[sync_land.PASS_ROLE] = gone
    gates.save(other)
    with jobs.open_store() as store:
        assert sync_land._known_pass(store, quiet, cfg)
        assert not sync_land._known_pass(store, gone, cfg), "a pass recorded only as a pass"


def test_the_hearts_queued_by_hand_are_refused_as_no_playlist(slim, monkeypatch):
    """Round two: whoever queued the hearts, the refusal says they are no playlist."""
    from tests.label_fakes import FakeCatalogue, catalogue_factory
    from tests.test_sync_all import catalogue

    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(FakeCatalogue(hearts=_tracks("701"))))
    queued = exited(drive(["intake", "playlist", "favorites"]))["data"]["job_id"]
    _bare(monkeypatch)
    refused = exited(_by_job(queued), ExitCode.PRECONDITION)
    assert "the hearts are not one" in refused["cause"]["message"]


# 6. The mutation table's zeros (U1113): the guards no driven test reached


def test_a_pass_never_holds_back_its_own_playlists(slim, monkeypatch):
    """Its own job's tracks are its own listing's, never a second time as held back."""
    xml = _held(slim, monkeypatch, "101", "102")
    exited(_answered(xml))
    (job,) = _playlist_jobs()
    with jobs.open_store() as store:
        assert [one.identity for one in mark_cli.held_back(store, slim).owed] == ["pl-a"]
        own = mark_cli.held_back(store, slim, besides=str(job.payload["run_id"]))
    assert own.owed == ()


def test_a_held_playlist_whose_only_job_failed_owes_nothing(slim, monkeypatch):
    xml = _held(slim, monkeypatch, "101", "102")
    exited(_answered(xml))
    (job,) = _playlist_jobs()
    with jobs.open_store() as store:
        store.conn.execute("UPDATE jobs SET state = ? WHERE job_id = ?",
                           (str(jobs.JobState.FAILED), job.job_id))
        store.conn.commit()
        assert mark_cli.held_back(store, slim).owed == ()


def test_the_latest_job_of_a_playlist_speaks_for_it_not_an_older_one(slim, monkeypatch):
    """A newer job of the same playlist that failed is the one read, so nothing is owed."""
    xml = _held(slim, monkeypatch, "101", "102")
    exited(_answered(xml))
    (job,) = _playlist_jobs()
    with jobs.open_store() as store:
        store.conn.execute(
            "INSERT INTO jobs SELECT ?, handler_key, payload, config_fingerprint, config_toml,"
            " library_id, ?, stage, cause, attempts, pid, ?, updated FROM jobs WHERE job_id = ?",
            (f"{job.job_id}-again", str(jobs.JobState.FAILED), "9999-12-31T00:00:00Z", job.job_id),
        )
        store.conn.commit()
        assert mark_cli.held_back(store, slim).owed == ()


def test_a_pass_landed_natively_with_no_intake_file_is_held_back(slim, monkeypatch):
    _fake, name = _swept_pass(monkeypatch, (_playlist("pl-a", "Warmup"), _tracks("101", "102")))
    _bare(monkeypatch)
    _owned(slim, "101")
    with jobs.open_store() as store:
        assert mark_cli.held_back(store, slim).owed == (), "a pass not landed holds nothing"
        monkeypatch.setattr(mark_cli, "native_passes", lambda _cfg: (name,))
        (owed,) = mark_cli.held_back(store, slim).owed
    assert (owed.identity, owed.pass_name) == ("pl-a", name)


def test_a_job_mark_naming_a_playlist_too_is_refused(slim, monkeypatch):
    job_id = _lone(slim, monkeypatch, "701", owned=("701",))
    refused = exited(
        drive(["sync", "mark", "--job", job_id, "--playlist", "pl-z"]), ExitCode.PRECONDITION
    )
    assert "--playlist narrows a pass" in refused["cause"]["message"]
    assert mark_record.MarkRecord(slim).taken_ids() == frozenset()


def test_the_engine_refuses_a_job_proof_naming_no_job_or_no_playlist():
    for empty in (marks.JobSettled("", "pl-a"), marks.JobSettled("job-1", "")):
        with pytest.raises(CratekitError) as unnamed:
            marks.apply_deferred(
                (), local_output=empty, recheck=lambda _: True, apply=lambda _: None
            )
        assert unnamed.value.cause.reason == "sync-marks-blocked"
    applied = marks.apply_deferred(
        (marks.PendingMark("pl-a", "rename"),),
        local_output=marks.JobSettled("job-1", "pl-a"),
        recheck=lambda _: True,
        apply=lambda _: None,
    )
    assert applied == ("pl-a",)
