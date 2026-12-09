"""A sync finishes on its own (U1088): a playlist whose leftover tracks were
refused for good or wait on a question is marked, and the leftovers log names them.

The pass, its jobs, reports and review questions are the product's own, as
``tests/test_sync_mark.py`` builds them; the download job's item rows are
settled by hand, each the way the download settles it.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from cratekit.acquire import cli as acquire_cli
from cratekit.cli import jobs as cli_jobs
from cratekit.core import config, jobs, review
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import beside, missing_cli
from cratekit.sync import leftovers, leftovers_cli, mark_cli
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_sync_all import _playlist, _playlist_jobs, _tracks, bind_playlists
from tests.test_sync_mark import (
    _answered,
    _bare,
    _by_id,
    _decided,
    _land,
    _mark,
    _shown,
    _swept_pass,
    _took,
    fresh_cache,  # noqa: F401 - the autouse fixture, so this module resets the cache too
)
from tests.test_sync_mark import slim as slim  # noqa: PLC0414 - the fixture, re-exported
from tests.test_sync_unmark import _answered as _unmarked

# How the download settles an item, by the cause it records.
LOSSY = ("lossy-refused", "the only stream on offer is lossy and the policy is lossless")
GONE = ("unavailable-permanent", "the provider answered not found for this track")
WAIT = ("unavailable-transient", "the provider was rate limited; try again later")
SIGNIN = ("auth-failed", "the provider answered 401, so the sign in needs renewing")
BROKEN = ("adapter-broken", "the download tool crashed on this track")


def _cause(reason: str, message: str):
    retryable = reason in ("unavailable-transient", "auth-failed")
    return refuse(reason, message, retryable=retryable, origin=("test",)).cause


def _downloaded(cfg: config.Config, name: str, **settled: tuple[str, str] | None) -> jobs.Job:
    """The pass's own download job over its list, each item settled: a refusal
    declined (permanent) or failed (one that may pass later), ``None`` done."""
    listed = Path(cfg.paths.download_staging) / missing_cli.LISTS_DIR / f"{name}.list.json"
    with jobs.open_store() as store:
        job = jobs.enqueue(
            store,
            handler_key=beside.DOWNLOAD_KEY,
            payload={acquire_cli.LIST: str(listed)},
            cfg=cfg,
            item_ids=tuple(settled),
        )
        for item_id, how in settled.items():
            if how is None:
                jobs.complete_item(store, job.job_id, item_id)
                continue
            cause = _cause(*how)
            if acquire_cli.refused_for_good(cause):
                jobs.decline_item(store, job.job_id, item_id, cause)
            else:
                jobs.fail_item(store, job.job_id, item_id, cause)
    assert beside.pass_of(job) == name
    return job


def _one(monkeypatch, *ids: str) -> str:
    """One playlist ``pl-a`` holding ``ids``, swept and listed, the account bound: the pass."""
    _fake, name = _swept_pass(monkeypatch, (_playlist("pl-a", "Warmup"), _tracks(*ids)))
    _bare(monkeypatch)
    return name


def _log(cfg: config.Config) -> dict[tuple[str, str], leftovers.Leftover]:
    return leftovers.LeftoversLog(cfg).read()


def _listed() -> dict:
    return exited(drive(["sync", "leftovers"]))


# 1. A refusal for good settles; one that may pass later holds


def test_a_track_refused_lossy_only_is_settled_marked_and_logged(slim, monkeypatch):
    name = _one(monkeypatch, "101", "102")
    _downloaded(slim, name, **{"101": None, "102": LOSSY})
    xml = _land(slim, name, "101")
    assert _shown(xml)[mark_cli.LEFT_SAID] == [
        "Warmup: Artist 102 - Title 102 (refused, lossy-refused)"
    ]
    done = exited(_answered(xml))
    item = _by_id(done)["pl-a"]
    assert item["action"] == "marked", item.get("why")
    assert (item["landed"], item[mark_cli.REFUSED], item[mark_cli.ASKED]) == (1, 1, 0)
    assert [row["id"] for row in item["leftovers"]] == ["102"]
    (entry,) = _log(slim).values()
    assert (entry.playlist_id, entry.playlist, entry.track_id) == ("pl-a", "Warmup", "102")
    assert (entry.kind, entry.reason, entry.pass_name) == ("refused", "lossy-refused", name)
    assert entry.why and entry.item_id == ""
    assert (entry.artist, entry.title) == ("Artist 102", "Title 102")


@pytest.mark.parametrize(("how", "settles"), [
    (GONE, True), (WAIT, False), (SIGNIN, False), (BROKEN, False),
], ids=["unavailable-permanent", "rate-limited", "401", "adapter-broken"])
def test_only_a_refusal_for_good_settles_its_track(slim, monkeypatch, how, settles):
    name = _one(monkeypatch, "101", "102")
    _downloaded(slim, name, **{"101": None, "102": how})
    done = exited(_answered(_land(slim, name, "101")))
    item = _by_id(done)["pl-a"]
    if settles:
        assert item["action"] == "marked" and item[mark_cli.REFUSED] == 1
        assert [one.reason for one in _log(slim).values()] == [how[0]]
    else:
        assert (item["action"], item["reason"]) == ("skip", mark_cli.ROWS_OUTSTANDING)
        assert [row["id"] for row in item["outstanding"]] == ["102"]
        assert _log(slim) == {}


def test_a_track_missing_with_no_refusal_and_no_question_still_holds(slim, monkeypatch):
    """An unexplained gap is never marked over, whatever another track's download said."""
    name = _one(monkeypatch, "101", "102", "103")
    _downloaded(slim, name, **{"101": None, "103": LOSSY})
    done = exited(_answered(_land(slim, name, "101")))
    item = _by_id(done)["pl-a"]
    assert (item["action"], item["reason"]) == ("skip", mark_cli.ROWS_OUTSTANDING)
    assert [row["id"] for row in item["outstanding"]] == ["102"]
    assert _log(slim) == {}, "a playlist left alone logs nothing"


def test_a_later_download_that_took_the_track_outranks_an_older_refusal(slim, monkeypatch):
    """The newest of the pass's downloads speaks for each track."""
    name = _one(monkeypatch, "101", "102")
    _downloaded(slim, name, **{"101": None, "102": LOSSY})
    _downloaded(slim, name, **{"102": WAIT})
    done = exited(_answered(_land(slim, name, "101")))
    assert _by_id(done)["pl-a"]["reason"] == mark_cli.ROWS_OUTSTANDING


def test_a_later_mark_drops_an_entry_whose_track_the_library_now_holds(slim, monkeypatch):
    """``102`` was refused and ``pl-a`` marked over it; it arrives since, and the
    next mark that takes a playlist finds it and lets the entry go."""
    _fake, name = _swept_pass(
        monkeypatch,
        (_playlist("pl-a", "Warmup"), _tracks("101", "102")),
        (_playlist("pl-b", "Peak"), _tracks("201")),
    )
    _bare(monkeypatch)
    _downloaded(slim, name, **{"101": None, "102": LOSSY})
    xml = _land(slim, name, "101")
    exited(_answered(xml))
    assert [key for key in _log(slim)] == [("pl-a", "102")]
    music = Path(slim.library.root) / slim.library.music_dir
    (music / "Artist 102 - Title 102.flac").write_bytes(b"")
    exited(_answered(_land(slim, name, "101", "201")))
    assert _log(slim) == {}


def test_a_download_failed_for_good_settles_as_a_decline_does(slim, monkeypatch):
    """A FAILED item whose cause no retry clears is refused for good too."""
    name = _one(monkeypatch, "101", "102")
    job = _downloaded(slim, name, **{"101": None, "102": None})
    with jobs.open_store() as store:
        jobs.fail_item(store, job.job_id, "102", _cause(*GONE))
        (item,) = [one for one in jobs.items(store, job.job_id) if one.item_id == "102"]
    assert item.state is jobs.ItemState.FAILED
    done = exited(_answered(_land(slim, name, "101")))
    assert _by_id(done)["pl-a"][mark_cli.REFUSED] == 1


def test_a_cancelled_download_s_refusal_settles_nothing(slim, monkeypatch):
    name = _one(monkeypatch, "101", "102")
    job = _downloaded(slim, name, **{"101": None, "102": LOSSY})
    with jobs.open_store() as store:
        jobs.cancel(store, job.job_id)
    done = exited(_answered(_land(slim, name, "101")))
    assert _by_id(done)["pl-a"]["reason"] == mark_cli.ROWS_OUTSTANDING


def test_an_answer_is_stale_once_what_is_settled_without_its_track_changes(slim, monkeypatch):
    """The leftovers are part of the question: another refusal is another plan."""
    name = _one(monkeypatch, "101", "102")
    _downloaded(slim, name, **{"101": None, "102": LOSSY})
    xml = _land(slim, name, "101")
    run_id = _decided(_mark(xml))
    _downloaded(slim, name, **{"102": GONE})
    failed(drive(["--run", run_id, "sync", "mark", "--xml", str(xml)]))
    assert _took(slim, _bare(monkeypatch)) == []


def test_another_library_s_download_settles_nothing_here(slim, monkeypatch):
    name = _one(monkeypatch, "101", "102")
    elsewhere = dataclasses.replace(
        slim, library=dataclasses.replace(slim.library, volume_id="another-volume")
    )
    _downloaded(slim, name, **{"101": None})
    _downloaded(elsewhere, name, **{"102": LOSSY})
    done = exited(_answered(_land(slim, name, "101")))
    assert _by_id(done)["pl-a"]["reason"] == mark_cli.ROWS_OUTSTANDING


def test_another_pass_s_refusal_settles_nothing_here(slim, monkeypatch):
    name = _one(monkeypatch, "101", "102")
    _downloaded(slim, "20261201T000000Z_synced", **{"102": LOSSY})
    done = exited(_answered(_land(slim, name, "101")))
    assert _by_id(done)["pl-a"]["reason"] == mark_cli.ROWS_OUTSTANDING


# 2. An open question settles as asked; an answer is read


def _asking(slim, monkeypatch) -> tuple[str, Path]:
    """``102`` held in another version, so the pass offered it for review: (pass, xml)."""
    music = Path(slim.library.root) / slim.library.music_dir
    (music / "Artist 102 - Title 102 (Someone Remix).flac").write_bytes(b"")
    name = _one(monkeypatch, "101", "102")
    return name, _land(slim, name, "101")


def _question() -> review.Item:
    """``102``'s question. ``101`` is asked about too, its title being close to the
    remix's, until it lands."""
    with review.open_store() as store:
        (item,) = [
            one
            for one in review.list_items(
                store, queue=str(review.Queue.VERSION_MATCH), include_resolved=True
            ).items
            if "102" in review.identity_of(store, one.item_id)["recording"]
        ]
    return item


def test_an_open_version_question_settles_as_asked_and_stays_open(slim, monkeypatch):
    name, xml = _asking(slim, monkeypatch)
    question = _question()
    done = exited(_answered(xml))
    item = _by_id(done)["pl-a"]
    assert item["action"] == "marked", item.get("why")
    assert (item["landed"], item[mark_cli.ASKED], item[mark_cli.REFUSED]) == (1, 1, 0)
    (entry,) = _log(slim).values()
    assert (entry.kind, entry.reason, entry.item_id) == ("asked", "version-differs", question.item_id)
    assert not _question().resolved, "the mark answered the question"


def test_a_question_answered_keep_counts_owned_and_leaves_the_log(slim, monkeypatch):
    name, xml = _asking(slim, monkeypatch)
    exited(_answered(xml))
    assert len(_log(slim)) == 1
    question = _question()
    exited(drive([
        "review", "resolve", question.item_id, "--verdict", "accepted",
        "--option", question.options[0].option_id, "--actor", "a-person",
    ]))
    listed = _listed()
    assert listed["data"]["summary"]["count"] == 0, "an answered keep is still listed"
    # The next mark that plans the pass writes the log without it.
    exited(_unmarked(name))
    done = exited(_answered(xml))
    item = _by_id(done)["pl-a"]
    assert (item["action"], item["owned"], item[mark_cli.ASKED]) == ("marked", 1, 0)
    assert _log(slim) == {}


def test_a_question_answered_for_the_other_version_holds_the_playlist(slim, monkeypatch):
    """The next pass's ``intake missing`` lists it for download, the existing review path."""
    _name, xml = _asking(slim, monkeypatch)
    question = _question()
    exited(drive([
        "review", "resolve", question.item_id, "--verdict", "rejected", "--actor", "a-person",
    ]))
    done = exited(_answered(xml))
    item = _by_id(done)["pl-a"]
    assert (item["action"], item["reason"]) == ("skip", mark_cli.ROWS_OUTSTANDING)
    assert _log(slim) == {}


def test_a_question_answered_for_the_other_version_after_the_mark_says_so(slim, monkeypatch):
    """The listing says the next pass downloads it rather than still calling it a
    question (round one's finding, R-2577)."""
    _name, xml = _asking(slim, monkeypatch)
    exited(_answered(xml))
    question = _question()
    exited(drive([
        "review", "resolve", question.item_id, "--verdict", "rejected", "--actor", "a-person",
    ]))
    summary = _listed()["data"]["summary"]
    assert summary["count"] == 1
    (row,) = summary["playlists"][0]["tracks"]
    assert row["why"].endswith(leftovers_cli.OTHER_SAID)


# 3. The log, its verb and its refusals


def test_an_unreadable_log_refuses_the_mark_and_takes_nothing(slim, monkeypatch):
    name = _one(monkeypatch, "101", "102")
    _downloaded(slim, name, **{"101": None, "102": LOSSY})
    xml = _land(slim, name, "101")
    path = leftovers.path_of(slim)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    refused = exited(_mark(xml), ExitCode.PRECONDITION)
    assert refused["cause"]["reason"] == leftovers.UNUSABLE
    assert _took(slim, _bare(monkeypatch)) == []
    assert path.read_text(encoding="utf-8") == "{not json", "the log was written over"


def test_sync_leftovers_on_an_empty_log_reports_none_and_exits_zero(slim):
    listed = _listed()
    assert listed["data"]["summary"]["count"] == 0
    assert listed["data"]["summary"]["playlists"] == []
    assert listed["data"]["summary"]["log"] == str(leftovers.path_of(slim))


def test_sync_leftovers_lists_the_log_by_playlist_with_counts(slim, monkeypatch):
    name = _one(monkeypatch, "101", "102", "103")
    _downloaded(slim, name, **{"101": None, "102": LOSSY, "103": GONE})
    exited(_answered(_land(slim, name, "101")))
    summary = _listed()["data"]["summary"]
    assert summary["count"] == 2
    (playlist,) = summary["playlists"]
    assert (playlist["id"], playlist["name"], playlist["count"]) == ("pl-a", "Warmup", 2)
    assert (playlist["refused"], playlist["asked"]) == (2, 0)
    assert sorted(row["reason"] for row in playlist["tracks"]) == [
        "lossy-refused", "unavailable-permanent",
    ]


def test_unmarking_a_playlist_drops_its_leftovers(slim, monkeypatch):
    name = _one(monkeypatch, "101", "102")
    _downloaded(slim, name, **{"101": None, "102": LOSSY})
    exited(_answered(_land(slim, name, "101")))
    assert len(_log(slim)) == 1
    exited(_unmarked(name))
    assert _log(slim) == {}


_ENTRY = {
    "pass_name": "p_synced", "playlist_id": "pl-a", "playlist": "Warmup", "track_id": "102",
    "artist": "A", "title": "T", "version": "", "kind": "refused", "reason": "lossy-refused",
    "why": "refused", "item_id": "", "at": "2026-12-09T00:00:00+00:00", "track": {},
}


@pytest.mark.parametrize(("document", "problem"), [
    ([], "not a log"),
    ({"version": 2, "tracks": []}, "version"),
    ({"version": 1, "library_id": "another", "tracks": []}, "written for library"),
    ({"version": 1, "tracks": [{"kind": "asked"}]}, "field that is not text"),
    ({"version": 1, "tracks": [{**_ENTRY, "track_id": ""}]}, "names no pass"),
    ({"version": 1, "tracks": [{**_ENTRY, "kind": "lost"}]}, "of kind"),
    ({"version": 1, "tracks": [{**_ENTRY, "kind": "asked"}]}, "names no review item"),
    ({"version": 1, "tracks": [{**_ENTRY, "track": "102"}]}, "carries no track"),
    ({"version": 1, "tracks": [_ENTRY, _ENTRY]}, "a second time"),
], ids=["not-a-mapping", "version", "library", "entry", "no-track-id", "kind", "asked-unaddressed",
        "track", "twice"])
def test_a_log_it_cannot_recognize_is_refused_by_what_is_wrong(slim, document, problem):
    path = leftovers.path_of(slim)
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(document, dict) and "library_id" not in document:
        document["library_id"] = slim.library.volume_id
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(Exception) as caught:
        leftovers.LeftoversLog(slim).read()
    assert caught.value.cause.reason == leftovers.UNUSABLE
    assert problem in caught.value.cause.message


# 4. A question answered for the other version after the mark is downloaded (R-2577)


def _rejected() -> review.Item:
    """``102``'s question answered for the other version, by a person."""
    question = _question()
    exited(drive([
        "review", "resolve", question.item_id, "--verdict", "rejected", "--actor", "a-person",
    ]))
    return question


def _next_pass(monkeypatch) -> tuple[str, str]:
    """A later ``sync all`` that sweeps ``pl-b`` Peak (``201``) beside the marked ``pl-a``,
    every job it queued finished: (run, pass)."""
    bind_playlists(
        monkeypatch,
        (_playlist("pl-a", "Warmup"), _tracks("101", "102")),
        (_playlist("pl-b", "Peak"), _tracks("201")),
    )
    run_id = exited(drive(["sync", "all"]))["run_id"]
    for job in _playlist_jobs():
        if job.state is not jobs.JobState.SUCCEEDED:
            exited(drive(cli_jobs.argv_for(job)))
    return run_id, missing_cli.synced_name(run_id)


def _run_listed(run_id: str) -> dict:
    """The pass's own ``intake missing --run``, as ``sync land`` drives it: its summary."""
    return exited(drive(["intake", "missing", "--run", run_id]))["data"]["summary"]


def _ids(summary: dict) -> list[str]:
    """The ids the pass's download list holds, none when it wrote no list."""
    if summary["list"] is None:
        return []
    return [one["id"] for one in json.loads(Path(summary["list"]).read_text())["tracks"]]


def test_a_question_answered_for_the_other_version_after_the_mark_is_downloaded_by_the_next_pass(
    slim, monkeypatch
):
    """The brief's scenario: marked over the open question, answered rejected, listed by
    the next pass with its own, landed, and the next mark drops the entry."""
    _name, xml = _asking(slim, monkeypatch)
    exited(_answered(xml))
    question = _rejected()
    run_id, name = _next_pass(monkeypatch)
    summary = _run_listed(run_id)
    # ``201`` is this pass's own question, its title close to the remix's.
    assert _ids(summary) == ["102"], "the track left behind is not in the pass's list"
    assert (summary["leftovers"], summary["leftovers_listed"]) == (1, 1)
    assert summary["offered"] == 1, "a track left behind counted as this pass's question"
    manifest = json.loads(Path(summary["manifest"]).read_text())
    said = manifest["rows"]["102"]
    assert (said["source"], said["source_ref"]) == ("playlist", "pl-a")
    assert _question().verdict is review.Verdict.REJECTED, "the listing re-asked the question"
    assert question.item_id == _question().item_id
    # The pass lands both; the next mark takes Peak and lets the entry go.
    exited(_answered(_land(slim, name, "201", "102")))
    assert _log(slim) == {}
    assert _listed()["data"]["summary"]["count"] == 0


@pytest.mark.parametrize("answer", ["accepted", None], ids=["answered-keep", "still-open"])
def test_a_question_answered_keep_or_still_open_is_never_listed_for_download(
    slim, monkeypatch, answer
):
    _name, xml = _asking(slim, monkeypatch)
    exited(_answered(xml))
    question = _question()
    if answer is not None:
        exited(drive([
            "review", "resolve", question.item_id, "--verdict", answer,
            "--option", question.options[0].option_id, "--actor", "a-person",
        ]))
    run_id, _pass = _next_pass(monkeypatch)
    summary = _run_listed(run_id)
    assert _ids(summary) == []
    assert (summary["leftovers"], summary["leftovers_listed"]) == (0, 0)
    assert len(_log(slim)) == 1, "the listing wrote the log"


def test_a_track_left_behind_the_library_holds_by_now_is_not_listed(slim, monkeypatch):
    """Asked of the library again, as the pass's own rows are, so nothing is downloaded twice."""
    _name, xml = _asking(slim, monkeypatch)
    exited(_answered(xml))
    _rejected()
    music = Path(slim.library.root) / slim.library.music_dir
    (music / "Artist 102 - Title 102.flac").write_bytes(b"")
    run_id, _pass = _next_pass(monkeypatch)
    summary = _run_listed(run_id)
    assert _ids(summary) == []
    assert (summary["leftovers"], summary["leftovers_listed"]) == (1, 0)
    detail = {row["key"]: row["detail"] for row in _envelope_checks(run_id)}
    assert "0 still missing" in detail["intake.missing.leftovers"]


def _envelope_checks(run_id: str) -> list[dict]:
    return exited(drive(["intake", "missing", "--run", run_id]))["data"]["checks"]


def test_a_track_two_marked_playlists_left_behind_is_listed_once_naming_both(slim, monkeypatch):
    music = Path(slim.library.root) / slim.library.music_dir
    (music / "Artist 102 - Title 102 (Someone Remix).flac").write_bytes(b"")
    _fake, name = _swept_pass(
        monkeypatch,
        (_playlist("pl-a", "Warmup"), _tracks("101", "102")),
        (_playlist("pl-c", "Closing"), _tracks("102", "301")),
    )
    _bare(monkeypatch)
    exited(_answered(_land(slim, name, "101", "301")))
    assert {key for key in _log(slim)} == {("pl-a", "102"), ("pl-c", "102")}
    _rejected()
    run_id, _pass = _next_pass(monkeypatch)
    summary = _run_listed(run_id)
    assert _ids(summary) == ["102"]
    assert (summary["leftovers"], summary["leftovers_listed"]) == (2, 2)
    manifest = json.loads(Path(summary["manifest"]).read_text())
    said = manifest["rows"]["102"]
    assert said["source_refs"] == ["pl-a", "pl-c"]


def test_an_unreadable_log_refuses_the_pass_listing_and_writes_nothing(slim, monkeypatch):
    _name, xml = _asking(slim, monkeypatch)
    exited(_answered(xml))
    _rejected()
    run_id, name = _next_pass(monkeypatch)
    path = leftovers.path_of(slim)
    path.write_text("{not json", encoding="utf-8")
    refused = exited(drive(["intake", "missing", "--run", run_id]), ExitCode.PRECONDITION)
    assert refused["cause"]["reason"] == "intake-list-unusable"
    assert "leftovers log" in refused["cause"]["message"]
    lists = Path(slim.paths.download_staging) / missing_cli.LISTS_DIR
    assert not (lists / f"{name}.list.json").exists()
