"""U1090. A track a pair's own job queued joins the pair once a landing brings it in.

Whatever route landed it: a landing run with ``--manifest`` and no ``--pass``
names no INBOX playlist for the account, and the job's reports, written before
the download, still say missing. The landing's record of the rows it made
names the row, and the row's file carries the ISRC.
"""

from __future__ import annotations

import dataclasses
import json
import types
from datetime import datetime, timezone

import pytest

from cratekit.cli import output, sync_land
from cratekit.core import jobs, session
from cratekit.intake import ingest, native
from cratekit.sync import pair_cli, pair_read
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import (
    ACCOUNT,
    LACKING,
    NAME,
    VERB,
    _acquired,
    _awaiting,
    _codes,
    _lacking,
    _landed_for,
    _pair,
    _sql,
    _untagged_row,
    exited,
    sync,
)
from tests.test_sync_pair import db as db  # noqa: PLC0414
from tests.test_sync_pair import world as world  # noqa: PLC0414

CODE = LACKING["t40"]
#: A moment before any job of a test was queued.
LONG_AGO = "2020-01-01T00:00:00+00:00"


def _queued(world):
    """A pair whose first sync queued t40, which the library lacks, for intake."""
    w = world(account=("1",), rekordbox=("1",))
    _lacking(w)
    first = exited(sync(w.args()))
    assert _acquired(first) == ["t40"]
    return w


def _landed(cfg, content_ids, *, session_id="s-manifest", started=None):
    """Record a native landing that made the rows named and no INBOX playlist, as ``--manifest`` does."""
    detail = {
        native.LANDED_ROWS_KEY: {
            "database_identity": "db",
            "sequence": 1,
            "playlists": [],
            "rows": [{"content_id": one, "columns": {"ID": one}} for one in content_ids],
        }
    }
    session.write_record(
        session.SessionRecord(
            session_id=session_id,
            workflow=ingest.INTAKE_WORKFLOW,
            started=started or output.timestamp(),
            state=session.SessionState.CLOSED,
            detail=detail,
        ),
        cfg,
    )


def _brought_in(cfg, tmp_path, content_id="8"):
    """Row ``content_id`` now holds t40's track, its ISRC in its file alone."""
    _untagged_row(cfg, content_id, tmp_path, file_isrc=CODE)


def test_a_track_landed_by_manifest_with_no_pass_joins_the_pair(world, cfg, tmp_path):
    w = _queued(world)
    _brought_in(cfg, tmp_path)
    _landed(cfg, ("8",))
    envelope = exited(sync([*VERB, ACCOUNT]))
    assert w.held() == ["1", "8"]
    assert envelope["data"]["totals"]["queued_jobs"] == []
    assert _awaiting(envelope) == []
    assert _pair(cfg).links.get("t40") == "8"


def test_a_track_landed_by_a_pass_still_joins(world, cfg, tmp_path):
    w = _queued(world)
    _brought_in(cfg, tmp_path)
    _landed_for(w, cfg, ACCOUNT, ("8",), session_id="s-pass", name=NAME)
    envelope = exited(sync([*VERB, ACCOUNT]))
    assert w.held() == ["1", "8"]
    assert envelope["data"]["totals"]["queued_jobs"] == []


def test_two_landed_rows_carrying_the_code_stay_ambiguous(world, cfg, tmp_path):
    w = _queued(world)
    _brought_in(cfg, tmp_path, "8")
    _brought_in(cfg, tmp_path, "9")
    _landed(cfg, ("8", "9"))
    envelope = exited(sync([*VERB, ACCOUNT]))
    assert w.held() == ["1"]
    assert pair_cli.AMBIGUOUS in _codes(envelope)
    assert envelope["data"]["totals"]["queued_jobs"] == []


def test_two_rows_carrying_the_code_in_their_column_stay_ambiguous_beside_a_landed_one(
    world, cfg, tmp_path
):
    """The step answers only what the earlier steps left lacking, never an ambiguous track."""
    w = _queued(world)
    for content_id in ("6", "7"):
        _sql(cfg.library.db_path, "UPDATE djmdContent SET ISRC = ? WHERE ID = ?", CODE, content_id)
    _brought_in(cfg, tmp_path)
    _landed(cfg, ("8",))
    envelope = exited(sync([*VERB, ACCOUNT]))
    assert w.held() == ["1"]
    assert pair_cli.AMBIGUOUS in _codes(envelope)


def test_a_track_never_landed_stays_awaiting_and_is_not_queued_again(world, cfg, tmp_path):
    w = _queued(world)
    # A landing since holds another row, none carrying t40's code.
    _landed(cfg, ("7",))
    envelope = exited(sync([*VERB, ACCOUNT]))
    assert w.held() == ["1"]
    assert envelope["data"]["totals"]["queued_jobs"] == []
    assert [track for _pair_id, track, _why in _awaiting(envelope)] == ["t40"]


@pytest.mark.parametrize("how", ["unknown-state", "torn"])
def test_an_unreadable_landing_record_still_holds_the_track(world, cfg, tmp_path, how):
    w = _queued(world)
    _brought_in(cfg, tmp_path)
    _landed(cfg, ("8",))
    path = session.log_path("s-manifest", cfg)
    whole = path.read_bytes()
    if how == "torn":
        path.write_bytes(whole[: len(whole) // 2])
    else:
        data = json.loads(whole)
        data[session.STATE_KEY] = "landed-by-a-later-build"
        path.write_text(json.dumps(data))
    envelope = exited(sync([*VERB, ACCOUNT]))
    assert w.held() == ["1"]
    assert envelope["data"]["totals"]["queued_jobs"] == []
    assert envelope["data"]["totals"]["acquire"] == 0
    assert [track for _pair_id, track, _why in _awaiting(envelope)] == ["t40"]


def test_a_row_landed_before_the_job_was_queued_is_not_read(world, cfg, tmp_path):
    w = _queued(world)
    _brought_in(cfg, tmp_path)
    _landed(cfg, ("8",), started=LONG_AGO)
    envelope = exited(sync([*VERB, ACCOUNT]))
    assert w.held() == ["1"]
    assert [track for _pair_id, track, _why in _awaiting(envelope)] == ["t40"]


def test_a_landed_row_removed_since_is_not_added(world, cfg, tmp_path):
    w = _queued(world)
    _brought_in(cfg, tmp_path)
    _landed(cfg, ("8",))
    _sql(cfg.library.db_path, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = ?", "8")
    envelope = exited(sync([*VERB, ACCOUNT]))
    assert w.held() == ["1"]
    assert [track for _pair_id, track, _why in _awaiting(envelope)] == ["t40"]


def test_a_landing_that_did_not_stand_names_no_row(world, cfg, tmp_path):
    w = _queued(world)
    _brought_in(cfg, tmp_path)
    _landed(cfg, ("8",))
    path = session.log_path("s-manifest", cfg)
    data = json.loads(path.read_text())
    data[session.STATE_KEY] = str(session.SessionState.ABANDONED)
    path.write_text(json.dumps(data))
    exited(sync([*VERB, ACCOUNT]))
    assert w.held() == ["1"]


def test_each_landed_row_is_read_once_per_plan(cfg, monkeypatch):
    """Two asks of the same landings read the database and each file once."""
    asked: list[tuple[str, ...]] = []
    files: list[str] = []

    def live(_db, ids):
        asked.append(tuple(sorted(ids)))
        return {
            "8": types.SimpleNamespace(isrc="", path="eight.flac"),
            "9": types.SimpleNamespace(isrc="USAAA2600009", path="nine.flac"),
        }

    def identity(_cfg, recorded):
        files.append(recorded)
        return (CODE, "") if recorded == "eight.flac" else ("", "")

    monkeypatch.setattr(pair_read.playlist_pair, "content", live)
    monkeypatch.setattr(pair_read, "file_identity", identity)
    since = datetime(2026, 12, 1, tzinfo=timezone.utc)
    later = datetime(2026, 12, 2, tzinfo=timezone.utc)
    reader = types.SimpleNamespace(
        landed_made=((later, "8"), (later, "9"), (later, "6"), (None, "8")),
        landed_row_codes={},
        db=None,
        cfg=cfg,
    )
    first = pair_read._Reader.landed_since(reader, since)
    second = pair_read._Reader.landed_since(reader, since)
    assert first == second == {CODE: ("8",), "USAAA2600009": ("9",)}
    assert asked == [("6", "8", "9")]
    assert files == ["eight.flac"]


def test_a_row_landed_before_since_is_left_out_and_an_unread_start_kept():
    reader = types.SimpleNamespace(
        landed_made=(
            (datetime(2026, 11, 30, tzinfo=timezone.utc), "7"),
            (None, "8"),
            (datetime(2026, 12, 1, tzinfo=timezone.utc), "9"),
        ),
        landed_row_codes={"7": "C7", "8": "C8", "9": "C9"},
        db=None,
        cfg=None,
    )
    since = datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert pair_read._Reader.landed_since(reader, since) == {"C8": ("8",), "C9": ("9",)}
    assert set(pair_read._Reader.landed_since(reader, None)) == {"C7", "C8", "C9"}


def test_landed_rows_reads_only_standing_intake_records():
    def record(workflow, state, landed):
        return types.SimpleNamespace(
            workflow=workflow, state=state, started=LONG_AGO, detail={native.LANDED_ROWS_KEY: landed}
        )

    def one(content_id):
        return {"rows": [{"content_id": content_id}]}

    intake = ingest.INTAKE_WORKFLOW
    records = (
        record(intake, session.SessionState.CLOSED, {"rows": [{"content_id": "8"}, {"content_id": ""}, "torn", {}]}),
        record(intake, session.SessionState.COMMITTED_UNVERIFIED, one("9")),
        record(intake, session.SessionState.AWAITING_IMPORT, one("10")),
        record(intake, session.SessionState.ABANDONED, one("5")),
        record(intake, session.SessionState.OPEN, one("3")),
        record("other", session.SessionState.CLOSED, one("4")),
        record(intake, session.SessionState.CLOSED, ["not", "a", "mapping"]),
    )
    found = pair_read.landed_rows(records)
    assert [content_id for _began, content_id in found] == ["8", "9", "10"]
    assert found[0][0] == datetime(2020, 1, 1, tzinfo=timezone.utc)


def test_a_naive_moment_reads_as_utc_and_nonsense_as_none():
    assert pair_read.moment("2026-12-03T00:00:00") == datetime(2026, 12, 3, tzinfo=timezone.utc)
    assert pair_read.moment("2026-12-03T01:00:00+01:00") == datetime(2026, 12, 3, tzinfo=timezone.utc)
    assert pair_read.moment("") is None
    assert pair_read.moment(None) is None


def test_queued_at_is_the_earliest_job_holding_the_track():
    def job(created, tracks):
        return types.SimpleNamespace(
            created=created, payload={"tracks": {one: {} for one in tracks}}
        )

    reader = types.SimpleNamespace(
        pair_jobs=(
            job("2026-12-02T00:00:00+00:00", ("a", "b")),
            job("2026-12-01T00:00:00+00:00", ("a",)),
            job("not a moment", ("b",)),
            job("2026-12-03T00:00:00", ("c",)),
        )
    )
    held = pair_read._Reader.queued_at.func(reader)
    assert held["a"] == datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert held["b"] is None
    assert held["c"] == datetime(2026, 12, 3, tzinfo=timezone.utc)


def test_the_left_open_line_for_a_pair_job_says_any_landing_route_will_do():
    job = jobs.Job(
        job_id="job-pair",
        handler_key="intake.playlist",
        payload={"source_id": "playlist-pair", "source": ACCOUNT},
        config_fingerprint="",
        config_toml="",
        library_id="vol",
        state=jobs.JobState.QUEUED,
        created=LONG_AGO,
        updated=LONG_AGO,
    )
    hold = types.SimpleNamespace(job=job, same_tracks=(), tracks=2, age=lambda: "1 day old")
    said = sync_land._way_on(hold)
    assert "queued by crate sync pair" in said
    assert "with any crate landing and leave the job open" in said
    assert "queued by hand" not in said
    by_hand = types.SimpleNamespace(
        job=dataclasses.replace(job, payload={"source": ACCOUNT}),
        same_tracks=(),
        tracks=2,
        age=lambda: "1 day old",
    )
    assert "queued by hand" in sync_land._way_on(by_hand)

