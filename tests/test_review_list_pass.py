"""U1141: ``review list`` says when, by which verb and in which pass each question was raised.

A session answering the questions its own sync pass raised lists them with
``--pass`` rather than opening every item in the queue. The pass is recorded
once, when the item is first raised, so a question every pass leaves open
stays the pass's that asked it first; an item no pass raised is left out of
``--pass`` and kept by ``--since``; a pass nobody ran lists nothing.
"""

from __future__ import annotations

import io
import json
import os
import time

import pytest

from cratekit import cli
from cratekit.acquire import match, match_cli
from cratekit.core import config, jobs, review
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import cli as intake_cli
from cratekit.intake import missing_cli

PASS = "2026-12-01T090000Z-ab12_synced"
LATER = "2026-12-08T090000Z-cd34_synced"


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    root = tmp_path / "library"
    (root / "Music").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    built = config.from_dict(
        {
            "schema_version": config.CURRENT_SCHEMA_VERSION,
            "library": {
                "root": str(root), "volume_id": "F1E2-D3C4",
                "db_path": str(root / "db" / "master.db"),
            },
            "paths": {"download_staging": str(tmp_path / "staging")}, "profile": {"name": "full"},
        }
    )
    config.save(built)
    config.reset_cache()
    return built


@pytest.fixture
def store(cfg):
    with review.open_store(cfg) as opened:
        yield opened


def _offer(store, key: str, *, handler_key: str = "intake.playlist", raised_in=None):
    return review.offer(
        store, queue=review.Queue.VERSION_MATCH, kind="version-difference",
        identity={"source": "list-1", "row": key}, payload={"wanted": f"track {key}"},
        options=(review.Option(option_id="opt-a", summary="the same recording"),),
        handler_key=handler_key, raised_in=raised_in,
    )


def _created(store, item_id: str, when: str) -> None:
    store.conn.execute("UPDATE review_items SET created = ? WHERE item_id = ?", (when, item_id))
    store.conn.commit()


def _drive(*argv: str) -> tuple[int, dict]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", "review", "list", *argv], stdout=out, stderr=err)
    return code, json.loads(out.getvalue())


def _ids(*argv: str) -> list[str]:
    code, envelope = _drive(*argv)
    assert code == int(ExitCode.OK), envelope
    return [row["id"] for row in envelope["data"]["items"]]


def _refused(*argv: str) -> dict:
    code, envelope = _drive(*argv)
    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == "review-selection-invalid"
    return envelope


# The listing's new fields


def test_each_listed_item_says_when_it_was_raised_by_which_verb_and_in_which_pass(store):
    ours = _offer(store, "a", raised_in=PASS)
    older = _offer(store, "b", handler_key="intake.missing")
    code, envelope = _drive("--queue", "version-match")
    assert code == int(ExitCode.OK)
    rows = {row["id"]: row for row in envelope["data"]["items"]}
    assert rows[ours.item_id]["created"] == ours.created
    assert rows[ours.item_id]["handler"] == "intake.playlist"
    assert rows[ours.item_id]["pass"] == PASS
    assert rows[older.item_id]["handler"] == "intake.missing"
    assert rows[older.item_id]["pass"] is None


# --pass


def test_pass_lists_only_the_items_that_pass_raised(store):
    ours = [_offer(store, key, raised_in=PASS).item_id for key in ("a", "b")]
    _offer(store, "c", raised_in=LATER)
    _offer(store, "d", handler_key="intake.missing")
    assert _ids("--queue", "version-match", "--pass", PASS) == ours


def test_an_item_no_pass_raised_is_left_out_of_pass(store):
    _offer(store, "a", handler_key="intake.missing")
    code, envelope = _drive("--pass", PASS)
    assert code == int(ExitCode.OK)
    assert envelope["outcome"] == "no_op"
    assert envelope["data"]["items"] == []


def test_a_pass_nobody_ran_lists_nothing_never_everything(store):
    _offer(store, "a", raised_in=PASS)
    _offer(store, "b")
    assert _ids("--pass", "2026-01-01T000000Z-none_synced") == []
    assert _ids("--pass", "") == []


def test_a_later_pass_asking_an_older_question_again_does_not_claim_it(store):
    first = _offer(store, "a", raised_in=PASS)
    again = _offer(store, "a", raised_in=LATER)
    assert again.item_id == first.item_id
    assert review.passes_of(store, [first.item_id]) == {first.item_id: PASS}
    assert _ids("--pass", LATER) == []


def test_an_item_offered_with_no_pass_is_not_claimed_by_a_pass_offering_it_later(store):
    first = _offer(store, "a")
    _offer(store, "a", raised_in=PASS)
    assert review.passes_of(store, [first.item_id]) == {}


def test_pass_pages_on_the_filtered_items_not_the_whole_queue(store):
    ours = []
    for n in range(5):
        _offer(store, f"x{n}")
        ours.append(_offer(store, f"p{n}", raised_in=PASS).item_id)
    first = review.list_items(store, raised_in=PASS, limit=3)
    second = review.list_items(store, raised_in=PASS, limit=3, after=first.next_cursor)
    assert [one.item_id for one in (*first.items, *second.items)] == ours
    assert second.next_cursor is None


def test_an_item_deleted_and_raised_again_outside_a_pass_does_not_keep_the_old_pass(store):
    first = _offer(store, "a", raised_in=PASS)
    store.conn.execute("DELETE FROM review_items WHERE item_id = ?", (first.item_id,))
    store.conn.commit()
    again = _offer(store, "a")
    assert again.item_id == first.item_id
    assert review.passes_of(store, [again.item_id]) == {}
    assert _ids("--pass", PASS) == []


def test_resolve_and_clear_report_the_pass_rather_than_null(store):
    held = _offer(store, "a", raised_in=PASS)
    out = io.StringIO()
    code = cli.run(["--output", "json", "review", "resolve", held.item_id, "--verdict",
                    "accepted", "--option", "opt-a", "--actor", "session"],
                   stdout=out, stderr=io.StringIO())
    assert code == int(ExitCode.OK)
    assert [row["pass"] for row in json.loads(out.getvalue())["data"]["items"]] == [PASS]
    out = io.StringIO()
    code = cli.run(["--output", "json", "review", "clear", held.item_id],
                   stdout=out, stderr=io.StringIO())
    assert code == int(ExitCode.OK)
    assert [row["pass"] for row in json.loads(out.getvalue())["data"]["items"]] == [PASS]


# --since


def test_since_with_no_offset_is_utc_whatever_the_machines_zone(store):
    held = _offer(store, "a")
    _created(store, held.item_id, "2026-12-16T12:00:00+00:00")
    # The zone is set and put back here, around the clock's own reset, rather
    # than through a fixture that would leave the process clock in this zone.
    before = os.environ.get("TZ")
    os.environ["TZ"] = "America/New_York"
    time.tzset()
    try:
        assert review.since_instant("2026-12-16T11:00:00") == "2026-12-16T11:00:00+00:00"
        assert _ids("--since", "2026-12-16T12:30:00") == []
    finally:
        if before is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = before
        time.tzset()


def test_since_keeps_an_item_with_no_pass_and_drops_what_was_raised_before(store):
    old = _offer(store, "a", handler_key="intake.missing")
    new = _offer(store, "b", handler_key="intake.missing")
    ours = _offer(store, "c", raised_in=PASS)
    _created(store, old.item_id, "2026-09-24T10:00:00.250000+00:00")
    _created(store, new.item_id, "2026-12-16T10:00:00+00:00")
    _created(store, ours.item_id, "2026-12-17T10:00:00.5+00:00")
    assert _ids("--since", "2026-12-16") == [new.item_id, ours.item_id]
    assert _ids("--since", "2026-12-16T10:00:00+00:00") == [new.item_id, ours.item_id]
    assert _ids("--since", "2026-12-16T10:00:01Z") == [ours.item_id]
    assert _ids("--since", "2026-12-17T11:00:00+01:00") == [ours.item_id]
    assert _ids("--since", "2026-12-16", "--pass", PASS) == [ours.item_id]


def test_since_counts_a_stored_whole_second_as_at_the_instant_not_before_it(store):
    held = _offer(store, "a")
    _created(store, held.item_id, "2026-12-16T10:00:00+00:00")
    assert _ids("--since", "2026-12-16T10:00:00.000000+00:00") == [held.item_id]


def test_since_reads_a_created_in_another_offset_as_the_instant_it_names(store):
    # An import keeps an exported item's created as the document wrote it.
    held = _offer(store, "a")
    _created(store, held.item_id, "2026-12-16T09:00:00-05:00")
    assert _ids("--since", "2026-12-16T12:00:00Z") == [held.item_id]
    assert _ids("--since", "2026-12-16T14:00:01Z") == []


def test_since_that_is_no_time_is_refused_rather_than_read_as_nothing(store):
    _offer(store, "a")
    envelope = _refused("--since", "last tuesday")
    assert envelope["cause"]["detail"]["since"] == "last tuesday"


def test_group_by_with_pass_or_since_is_refused_rather_than_counting_the_whole_queue(store):
    _offer(store, "a", raised_in=PASS)
    _refused("--queue", "label-release", "--group-by", "label", "--pass", PASS)
    _refused("--queue", "label-release", "--group-by", "label", "--since", "2026-12-01")


def test_the_listing_reads_and_never_writes(cfg, store):
    _offer(store, "a", raised_in=PASS)
    before = store.conn.execute("SELECT * FROM review_items").fetchall()
    raised = store.conn.execute("SELECT * FROM review_raised").fetchall()
    _ids("--pass", PASS)
    _ids("--since", "2026-01-01")
    assert [tuple(r) for r in store.conn.execute("SELECT * FROM review_items")] == [
        tuple(r) for r in before
    ]
    assert [tuple(r) for r in store.conn.execute("SELECT * FROM review_raised")] == [
        tuple(r) for r in raised
    ]


def test_an_existing_queue_opens_without_a_schema_bump(cfg, store):
    assert review.SCHEMA_VERSION == store.conn.execute(
        "SELECT version FROM review_schema"
    ).fetchone()["version"]


# What the intake verbs stamp


def _job(**payload) -> jobs.Job:
    return jobs.Job(
        "j", "intake.playlist", payload, "", "", "lib", jobs.JobState.SUCCEEDED,
        created="", updated="")


def test_a_job_queued_by_a_sync_pass_names_the_pass_its_listing_prints():
    run_id = "2026-12-01T09:00:00Z-ab12"
    assert intake_cli.pass_of(_job(run_id=run_id)) == missing_cli.synced_name(run_id)
    assert intake_cli.pass_of(_job(run_id=run_id)) == "2026-12-01T090000Z-ab12_synced"


@pytest.mark.parametrize("payload", [{}, {"run_id": ""}, {"run_id": "  "}, {"run_id": None}])
def test_a_job_no_pass_queued_names_no_pass(payload):
    assert intake_cli.pass_of(_job(**payload)) is None


def _asked(store, music, *, raised_in):
    (music / "Aurora Bloom - Sun Path (Someone Remix).flac").write_bytes(b"")
    wanted = match.Wanted(artist="Aurora Bloom", title="Sun Path", version="", key=None,
                          origin=match.TEXT)
    index = match.index_library(music)
    found = match.resolve_all([wanted], index, suppresses=lambda *_: False,
                              suppression_id=lambda kind, identity: f"{kind}{identity}")
    return match_cli.adjudicate(
        store, found, handler_key="intake.playlist", suppresses=lambda *_: False,
        suppression_id=lambda kind, identity: f"{kind}{identity}", raised_in=raised_in,
    ).matches[0]


def test_a_question_the_worker_raises_in_a_pass_carries_that_pass(cfg, store):
    music = cfg.library.root / cfg.library.music_dir
    asked = _asked(store, music, raised_in=PASS)
    assert asked.state is match.MatchState.NEEDS_REVIEW
    assert review.passes_of(store, [asked.item_id]) == {asked.item_id: PASS}
    assert _ids("--pass", PASS) == [asked.item_id]


def test_a_question_raised_outside_a_pass_carries_none(cfg, store):
    music = cfg.library.root / cfg.library.music_dir
    asked = _asked(store, music, raised_in=None)
    assert asked.state is match.MatchState.NEEDS_REVIEW
    assert review.passes_of(store, [asked.item_id]) == {}


def test_the_worker_hands_its_jobs_pass_to_the_question(cfg, monkeypatch):
    seen = {}

    def recorded(items, result, **kwargs):
        seen.update(kwargs)
        return result

    monkeypatch.setattr(match_cli, "adjudicate", recorded)
    monkeypatch.setattr(match_cli, "touches_the_queue", lambda found: True)
    intake_cli.reset_cache()
    wanted = match.Wanted(artist="Aurora Bloom", title="Sun Path", version="", key=None,
                          origin=match.TEXT)
    intake_cli.resolve_track(wanted, _job(run_id="2026-12-01T09:00:00Z-ab12"), cfg)
    assert seen["raised_in"] == "2026-12-01T090000Z-ab12_synced"
    intake_cli.reset_cache()
