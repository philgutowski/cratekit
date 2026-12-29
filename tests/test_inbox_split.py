"""U1171: a batch landed from hand taken playlist jobs gets one INBOX playlist per account playlist.

Jobs queued by hand carry no run, so a landing of no pass made one batch
playlist. ``intake land --jobs`` claims the files as a pass's landing does, and
``inbox split BATCH --jobs`` gives a batch already landed the same playlists
and the same record, a hand made playlist of the planned name adopted. Every
job, batch and playlist name here is made up. D1 applies.
"""

from __future__ import annotations

import contextlib
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from cratekit.acquire import match
from cratekit.cli import jobs as cli_jobs
from cratekit.core import config, jobs, rb_writer, session, tree_registry
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import account_playlists, inbox_join, native, refill, rotate, split, split_cli
from cratekit.intake import cli as intake_cli
from tests.cli_drive import drive
from tests.test_inbox_refill import offline as offline  # noqa: PLC0414
from tests.test_inbox_rotate import DECLARED, OLD, _handle
from tests.test_inbox_rotate import _two_acts as _gated
from tests.test_intake_land_account_playlists_native import _owned, _stage
from tests.test_intake_land_account_playlists_native import (
    pinned_day as pinned_day,  # noqa: PLC0414
)
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _query
from tests.test_intake_land_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_land_native import _two_acts as _land_acts
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414

GATE = split_cli.APPROVE_GATE
#: Today, as a rotation run beside the split reads it: every playlist here was made just now.
DAY = date.today()
#: The landing of no pass on the pinned day, and its INBOX playlist (U1162).
BATCH = "2026-10-03 Downloads"
BATCH_PLAYLIST = "Downloads oct 26"
WARMUP = "Sunset Warmup oct 26"
CUTS = "Deep Cuts oct 26"


def _hand_jobs(cfg: config.Config, listed: dict[str, tuple[str, tuple[str, ...]]]) -> list[str]:
    """One playlist job per entry, ``id -> (account name, titles)``, queued by hand and run.

    No run and no source, as ``crate intake playlist`` queues one outside a pass.
    """
    def track(title: str) -> dict:
        return {"artist": "Probe", "title": title, "origin": match.TIDAL, "ref": f"tid-{title}"}

    with jobs.open_store() as store:
        queued = [
            intake_cli.queue_playlist(
                store, cfg, handler_key="intake.playlist", reference=playlist_id,
                tracks={f"tid-{title}": track(title) for title in titles}, name=name)
            for playlist_id, (name, titles) in listed.items()
        ]
    for job in queued:
        code, resumed = drive(cli_jobs.argv_for(job))
        assert code == int(ExitCode.OK), resumed
        assert resumed["data"]["state"] == str(jobs.JobState.SUCCEEDED), resumed
    return [job.job_id for job in queued]


def _two_playlists(cfg: config.Config, silence: Path) -> list[str]:
    """Three owned rows, two hand jobs, and their two new files staged."""
    _owned(cfg, silence, ("Held1", "Held2", "Held3"))
    ids = _hand_jobs(cfg, {
        "pl-warm": ("Sunset Warmup", ("Held1", "New1", "Held2", "New2", "Held3")),
        "pl-cuts": ("Deep Cuts", ("New1", "Held1")),
    })
    for title in ("New1", "New2"):
        _stage(cfg, silence, title)
    return ids


def _landed(verb: list[str]) -> dict:
    code, acted, _refused = _land_acts(verb)
    assert code == int(ExitCode.OK), acted
    return acted


def _split_verb(job_ids: list[str], batch: str = BATCH) -> list[str]:
    return ["inbox", "split", batch, "--jobs", *job_ids]


def _split(job_ids: list[str], batch: str = BATCH) -> tuple[dict, dict]:
    """The rehearsal, then R34's two acts, the second applying."""
    rehearsed, envelope = drive([*_split_verb(job_ids, batch), "--rehearse"])
    assert rehearsed == int(ExitCode.OK), envelope.get("cause")
    code, acted, refused = _gated(_split_verb(job_ids, batch), gate=GATE, answer="apply")
    assert code == int(ExitCode.OK), acted
    return acted, refused


def _entries(cfg: config.Config) -> list[dict]:
    """Every account playlist entry the intake records carry, oldest first."""
    found: list[dict] = []
    for record in sorted(session.records(cfg), key=lambda one: one.started):
        if record.workflow == native.WORKFLOW:
            found.extend(record.detail.get(native.INBOX_PLAYLISTS_KEY) or ())
    return found


def _shape(entries: list[dict]) -> list[dict]:
    """The entries less their playlist identifiers, which two libraries never share."""
    return [{key: value for key, value in one.items() if key != "id"} for one in entries]


def _live(cfg: config.Config, playlist_id: str) -> list[str]:
    sql = (
        "SELECT c.Title FROM djmdSongPlaylist s JOIN djmdContent c ON c.ID = s.ContentID "
        "WHERE s.PlaylistID = ? AND s.rb_local_deleted = 0 ORDER BY s.TrackNo"
    )
    return [str(row[0]).rsplit(" - ", 1)[-1] for row in _query(cfg, sql, playlist_id)]


def _inbox(cfg: config.Config, root_id: str) -> dict[str, list[str]]:
    """Every live playlist directly under the intake root and its live titles, but Analyze."""
    sql = (
        "SELECT ID, Name FROM djmdPlaylist WHERE ParentID = ? AND rb_local_deleted = 0 "
        "AND Name != ? ORDER BY Seq"
    )
    return {str(name): _live(cfg, str(one)) for one, name in _query(cfg, sql, root_id, native.ANALYZE)}


def _order(cfg: config.Config, root_id: str) -> list[tuple[str, int]]:
    """Every live child of INBOX by its place, Analyze and the folders among them."""
    sql = "SELECT ID, Seq FROM djmdPlaylist WHERE ParentID = ? AND rb_local_deleted = 0 ORDER BY Seq, ID"
    return [(str(one), int(seq)) for one, seq in _query(cfg, sql, root_id)]


def _playlist_id(cfg: config.Config, root_id: str, name: str) -> str:
    sql = "SELECT ID FROM djmdPlaylist WHERE Name = ? AND ParentID = ? AND rb_local_deleted = 0"
    ((playlist_id,),) = _query(cfg, sql, name, root_id)
    return str(playlist_id)


def _outside_inbox(cfg: config.Config, root_id: str) -> tuple:
    """Every content row, and every playlist and membership not under INBOX, as SQL reads them."""
    under = {root_id}
    rows = _query(cfg, "SELECT ID, ParentID FROM djmdPlaylist")
    grew = True
    while grew:
        grew = False
        for playlist_id, parent in rows:
            if str(parent) in under and str(playlist_id) not in under:
                under.add(str(playlist_id))
                grew = True
    outside = sorted(str(one) for one, _parent in rows if str(one) not in under)
    marks = ",".join("?" * len(outside)) or "''"
    return (
        _query(cfg, "SELECT * FROM djmdContent ORDER BY ID"),
        _query(cfg, f"SELECT * FROM djmdPlaylist WHERE ID IN ({marks}) ORDER BY ID", *outside),
        _query(
            cfg, f"SELECT * FROM djmdSongPlaylist WHERE PlaylistID IN ({marks}) ORDER BY ID",
            *outside,
        ),
    )


def _sql(cfg: config.Config, statement: str, *params) -> None:
    with contextlib.closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
        conn.execute(statement, params)


def _refused(verb: list[str], reason: str) -> dict:
    code, refused = drive(verb)
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), refused
    assert refused["cause"]["reason"] == reason, refused
    return refused


# ── intake land --jobs ─────────────────────────────────────────────────────


def test_two_jobs_land_as_two_inbox_playlists_in_account_order_with_owned_rows(
        native_library, silence):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    acted = _landed(["intake", "land", "--jobs", *ids])
    inbox = _inbox(cfg, root_id)
    assert inbox[WARMUP] == ["Held1", "New1", "Held2", "New2", "Held3"]
    assert inbox[CUTS] == ["New1", "Held1"]
    # EVERY FILE CLAIMED, so no batch playlist is written, as a pass lands.
    assert BATCH_PLAYLIST not in inbox
    # RECORDED AS A PASS RECORDS THEM, the job beside the account, no pass.
    assert _shape(_entries(cfg)) == [
        {"name": WARMUP, "account": "pl-warm", "pass": "", "job": ids[0]},
        {"name": CUTS, "account": "pl-cuts", "pass": "", "job": ids[1]},
    ]
    assert not [w for w in acted["warnings"] if w["code"] == account_playlists.LEFT_OUT]


def test_jobs_typed_in_another_order_are_the_same_plan(native_library, silence):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    one, two = drive(["intake", "land", "--jobs", *ids]), drive(["intake", "land", "--jobs", *ids[::-1]])
    assert one[0] == two[0] == int(ExitCode.DECISION_REQUIRED), (one, two)
    assert one[1]["cause"]["detail"]["shown"]["digest"] == two[1]["cause"]["detail"]["shown"]["digest"]


def test_a_job_that_is_not_a_succeeded_playlist_job_here_refuses_by_name(native_library, silence):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    refused = _refused(["intake", "land", "--jobs", ids[0], "no-such-job-1"],
                       account_playlists.JOBS_UNUSABLE)
    assert "'no-such-job-1'" in refused["cause"]["message"]
    # A hearts job is the account's hearts, never one of its playlists.
    with jobs.open_store() as store:
        hearts = intake_cli.queue_playlist(
            store, cfg, handler_key="intake.playlist", reference="favorites",
            tracks={}, source_id=intake_cli.FAVORITES_SOURCE_ID, name="Hearts")
        queued = intake_cli.queue_playlist(
            store, cfg, handler_key="intake.playlist", reference="pl-later",
            tracks={"tid-x": {"artist": "Probe", "title": "Later", "origin": match.TIDAL,
                              "ref": "tid-x"}}, name="Later")
    refused = _refused(["intake", "land", "--jobs", hearts.job_id], account_playlists.JOBS_UNUSABLE)
    assert hearts.job_id in refused["cause"]["message"]
    refused = _refused(["intake", "land", "--jobs", queued.job_id], account_playlists.JOBS_UNUSABLE)
    assert "not succeeded" in refused["cause"]["message"]
    # Nothing moved: the staged files are still there and INBOX holds no playlist.
    assert sorted(path.name for path in Path(cfg.paths.download_staging).iterdir()) == [
        "New1.flac", "New2.flac",
    ]
    assert _inbox(cfg, root_id).keys() <= {"older batch"}


@pytest.mark.parametrize("flag", [["--pass", "2026-10-03T101500Z-cd34_synced"], ["--set", "set-9"]])
def test_jobs_beside_a_pass_or_a_set_refuse(native_library, silence, flag):
    cfg, _root_id = native_library
    ids = _two_playlists(cfg, silence)
    refused = _refused(["intake", "land", "--jobs", *ids, *flag], "intake-list-unusable")
    assert flag[0] in refused["cause"]["message"]


def test_a_landing_refuses_a_planned_name_a_hand_made_playlist_holds(native_library, silence):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    with _handle(cfg) as handle:
        made = handle.create_playlist(WARMUP, parent=handle.get_playlist(ID=root_id))
        handle.session.commit()
        made_id = str(made.ID)
    before = _outside_inbox(cfg, root_id)
    refused = _refused(["intake", "land", "--jobs", *ids], split.NAME_HELD)
    assert made_id in refused["cause"]["message"]
    assert "inbox split" in " ".join(refused["cause"]["remediation"]["steps"])
    # NEVER DOUBLED: no ``Sunset Warmup oct 26 2``, and nothing written.
    assert sorted(_inbox(cfg, root_id)) == sorted({"older batch", WARMUP})
    assert _outside_inbox(cfg, root_id) == before


# ── inbox split ────────────────────────────────────────────────────────────


def test_a_split_of_a_batch_landed_by_hand_is_the_landing_it_would_have_been(
        native_library, silence, offline):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    # LANDED WITH NO PASS, one batch playlist and nothing else, as today.
    _landed(["intake", "land"])
    assert _inbox(cfg, root_id)[BATCH_PLAYLIST] == ["New1", "New2"]
    batch_id = _playlist_id(cfg, root_id, BATCH_PLAYLIST)
    before = _outside_inbox(cfg, root_id)
    acted, refused = _split(ids)
    inbox = _inbox(cfg, root_id)
    assert inbox[WARMUP] == ["Held1", "New1", "Held2", "New2", "Held3"]
    assert inbox[CUTS] == ["New1", "Held1"]
    # THE BATCH HELD NOTHING AFTER, so it went: its playlist node and memberships, no track.
    assert BATCH_PLAYLIST not in inbox
    ((removed,),) = _query(cfg, "SELECT rb_local_deleted FROM djmdPlaylist WHERE ID = ?", batch_id)
    assert int(removed) == 1
    assert _outside_inbox(cfg, root_id) == before
    assert acted["data"]["totals"]["batch_removed"] is True
    # THE SAME RECORD ENTRIES A LANDING OF THE JOBS WRITES.
    split_entries = [one for one in _entries(cfg) if one.get("job")]
    assert _shape(split_entries) == [
        {"name": WARMUP, "account": "pl-warm", "pass": "", "job": ids[0]},
        {"name": CUTS, "account": "pl-cuts", "pass": "", "job": ids[1]},
    ]
    assert refused["cause"]["detail"]["shown"]["batch"].startswith(BATCH_PLAYLIST)
    # A SECOND RUN finds no batch to split and refuses by name, writing nothing.
    _refused(_split_verb(ids), split.BATCH_UNFOUND)


@pytest.mark.parametrize("stray", [False, True])
def test_a_split_leaves_inbox_in_order_and_its_plan_names_each_row_that_moves(
        native_library, silence, offline, stray):
    """U1248: its playlists on top, a batch that stays under them, Archive and Analyze last."""
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    if stray:
        _stage(cfg, silence, "Stray")
    _landed(["intake", "land"])
    with _handle(cfg) as handle:
        archive = handle.create_playlist_folder(OLD, parent=handle.get_playlist(ID=root_id))
        handle.session.commit()
        archive_id = str(archive.ID)
    batch_id = _playlist_id(cfg, root_id, BATCH_PLAYLIST)
    analyze_id = _playlist_id(cfg, root_id, native.ANALYZE)
    held = _live(cfg, analyze_id)
    # The batch, the owned rows' own batch, Analyze, then the Archive made since.
    now = [one for one, _seq in _order(cfg, root_id)]
    owned_id = now[1]
    assert now == [batch_id, owned_id, analyze_id, archive_id]
    _code, rehearsed = drive([*_split_verb(ids), "--rehearse"])
    _acted, refused = _split(ids)
    shown = refused["cause"]["detail"]["shown"]
    # With the batch gone the two made leave Archive at its place; with it kept, none stays.
    kept = [batch_id] if stray else []
    moved = [*kept, owned_id, *([archive_id] if stray else []), analyze_id]
    assert shown["order"].startswith(f"{len(moved)} playlist(s) already in INBOX move, so it reads ")
    assert shown["order"].endswith(f"newest first, then {OLD}, then {native.ANALYZE} last")
    changed = rehearsed["data"]["totals"]["rehearsal"]["changed"]
    assert [one for one in changed if one.startswith("the playlist ")] == [
        f"the playlist {one} already in INBOX at place {now.index(one) + 1} moves, "
        f"as INBOX is put newest first"
        for one in now
        if one in moved
    ]
    cuts, warm = _playlist_id(cfg, root_id, CUTS), _playlist_id(cfg, root_id, WARMUP)
    wanted = [cuts, warm, *kept, owned_id, archive_id, analyze_id]
    assert _order(cfg, root_id) == [(one, place) for place, one in enumerate(wanted, start=1)]
    assert _live(cfg, analyze_id) == held and {"New1", "New2"} <= set(held)
    # THE ROTATION READS THE SAME ORDER, so it has nothing to write.
    with _handle(cfg) as handle:
        plan = rotate.plan_rotation(
            cfg, handle, declared=DECLARED, registry=tree_registry.read(cfg), today=DAY
        )
    assert not plan.repositioned


def test_a_split_names_every_move_it_makes_beside_an_adopted_a_joined_and_a_held_child(
        native_library, silence, offline, monkeypatch):
    """The plan's moves against SQL, and the rotation after it, which reads U1217's joined day too."""
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    made = {}
    with _handle(cfg) as handle:
        root = handle.get_playlist(ID=root_id)
        for name, age in (("Older", 25), (WARMUP, 10), ("Lisa picks", 9), ("Newer", 20)):
            make = handle.create_playlist_folder if name == "Lisa picks" else handle.create_playlist
            row = make(name, parent=root)
            row.created_at = datetime.now() - timedelta(days=age)
            handle.session.commit()
            made[name] = str(row.ID)
    joined = {made["Older"]: datetime.now() - timedelta(days=3)}
    monkeypatch.setattr(inbox_join, "raised", lambda _records: dict(joined))
    before = dict(_order(cfg, root_id))
    _code, rehearsed = drive([*_split_verb(ids), "--rehearse"])
    _split(ids)
    after = _order(cfg, root_id)
    held = [one for one, _seq in after]
    # Older reads by its later landing, above the adopted one and Newer; the folder keeps its slot.
    assert [one for one in held if one in (made["Older"], made[WARMUP], made["Newer"])] == [
        made["Older"], made[WARMUP], made["Newer"]
    ]
    assert held[-1] == _playlist_id(cfg, root_id, native.ANALYZE)
    moved = {one: before[one] for one, seq in after if one in before and before[one] != seq}
    changed = rehearsed["data"]["totals"]["rehearsal"]["changed"]
    assert [one for one in changed if one.startswith("the playlist ")] == [
        f"the playlist {one} already in INBOX at place {seq} moves, as INBOX is put newest first"
        for one, seq in sorted(moved.items(), key=lambda pair: pair[1])
    ]
    with _handle(cfg) as handle:
        plan = rotate.plan_rotation(
            cfg, handle, declared=DECLARED, registry=tree_registry.read(cfg), today=DAY
        )
    assert not plan.repositioned


def test_a_split_that_writes_nothing_says_nothing_of_inboxs_order(native_library, silence, offline):
    """No job holds a row of the batch, so INBOX stays as it reads, Analyze where it is."""
    cfg, root_id = native_library
    ids = _hand_jobs(cfg, {"pl-none": ("Nothing Here", ("Ghost",))})
    _stage(cfg, silence, "New1")
    _landed(["intake", "land"])
    with _handle(cfg) as handle:
        rows = [handle.get_playlist(ID=one) for one, _seq in reversed(_order(cfg, root_id))]
        rb_writer.reorder_children(handle, handle.get_playlist(ID=root_id), rows)
        handle.session.commit()
    code, refused = drive(_split_verb(ids))
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    shown = refused["cause"]["detail"]["shown"]
    assert shown["playlists"] == [] and "order" not in shown


def test_an_approval_of_a_split_never_covers_another_order_of_inbox(native_library, silence, offline):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    drive([*_split_verb(ids), "--rehearse"])
    code, refused = drive(_split_verb(ids))
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    run_id = refused["run_id"]
    decided, _ = drive(["run", "decide", run_id, GATE, "apply", "--actor", "a-person"])
    assert decided == int(ExitCode.OK)
    # INBOX put in another order since the plan read it.
    with _handle(cfg) as handle:
        rows = [handle.get_playlist(ID=one) for one, _seq in reversed(_order(cfg, root_id))]
        rb_writer.reorder_children(handle, handle.get_playlist(ID=root_id), rows)
        handle.session.commit()
    before = _order(cfg, root_id)
    code, acted = drive(["--run", run_id, *_split_verb(ids)])
    assert code != int(ExitCode.OK), acted
    assert _order(cfg, root_id) == before


def test_a_row_no_job_holds_stays_in_the_batch_and_is_named(native_library, silence, offline):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _stage(cfg, silence, "Stray")
    _landed(["intake", "land"])
    acted, _refused = _split(ids)
    inbox = _inbox(cfg, root_id)
    assert inbox[BATCH_PLAYLIST] == ["Stray"], (inbox, acted["data"], acted["warnings"])
    assert inbox[WARMUP][1] == "New1"
    (stays,) = [w for w in acted["warnings"] if w["code"] == split_cli.STAYS]
    assert "Stray" in stays["message"]


def test_a_hand_made_playlist_of_the_name_is_adopted_and_put_in_order_never_doubled(
        native_library, silence, offline):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    # Made by hand that night: two of its tracks, out of the account's order.
    with _handle(cfg) as handle:
        made = handle.create_playlist(WARMUP, parent=handle.get_playlist(ID=root_id))
        handle.session.commit()
        made_id = str(made.ID)
    held = dict((str(title).rsplit(" - ", 1)[-1], str(cid)) for cid, title in _query(
        cfg, "SELECT ID, Title FROM djmdContent WHERE rb_local_deleted = 0"))
    with _handle(cfg) as handle:
        playlist = handle.get_playlist(ID=made_id)
        for title in ("New2", "Held1"):
            handle.add_to_playlist(playlist, held[title])
        handle.session.commit()
    acted, refused = _split(ids)
    inbox = _inbox(cfg, root_id)
    assert inbox[WARMUP] == ["Held1", "New1", "Held2", "New2", "Held3"]
    assert _playlist_id(cfg, root_id, WARMUP) == made_id
    assert not [name for name in inbox if name.startswith(f"{WARMUP} ")]
    (warm,) = [one for one in acted["data"]["items"]
               if one["action"] == "playlist" and one["playlist"] == WARMUP]
    assert warm["how"] == split.ADOPTED and warm["playlist_id"] == made_id
    # The adopted playlist is recorded as the job's, so a refill finds it by record.
    (entry,) = [one for one in _entries(cfg) if one.get("name") == WARMUP]
    assert entry["id"] == made_id and entry["job"] == ids[0]


def test_two_hand_made_namesakes_refuse_by_name(native_library, silence):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    with _handle(cfg) as handle:
        for _ in range(2):
            handle.create_playlist(CUTS, parent=handle.get_playlist(ID=root_id))
        handle.session.commit()
    refused = _refused(_split_verb(ids), split.NAME_HELD)
    assert split.TWO_HELD in refused["cause"]["message"]


def test_the_apply_needs_an_equal_rehearsal_and_a_stale_plan_refuses(
        native_library, silence, offline):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    before = _inbox(cfg, root_id)
    code, acted, _refused = _gated(_split_verb(ids), gate=GATE, answer="apply")
    assert code != int(ExitCode.OK), acted
    assert acted["cause"]["reason"] == "rehearsal-required", acted
    assert _inbox(cfg, root_id) == before
    # A stale plan: the batch gains a row between the approval and the write.
    drive([*_split_verb(ids), "--rehearse"])
    code, refused = drive(_split_verb(ids))
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    run_id = refused["run_id"]
    decided, _ = drive(["run", "decide", run_id, GATE, "apply", "--actor", "a-person"])
    assert decided == int(ExitCode.OK)
    batch_id = _playlist_id(cfg, root_id, BATCH_PLAYLIST)
    ((other,),) = _query(cfg, "SELECT ID FROM djmdContent WHERE Title LIKE '%Held3'")
    with _handle(cfg) as handle:
        handle.add_to_playlist(handle.get_playlist(ID=batch_id), str(other))
        handle.session.commit()
    code, stale = drive(["--run", run_id, *_split_verb(ids)])
    assert code != int(ExitCode.OK), stale
    assert stale["cause"]["reason"] in {"decision-stale", "rehearsal-required"}, stale
    assert WARMUP not in _inbox(cfg, root_id)


def test_the_write_plans_again_and_refuses_a_batch_that_moved(native_library, silence):
    """The apply's own check on the write handle, beneath the gate's (no gate here)."""
    from cratekit.core import active_taxonomy

    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    declared = active_taxonomy.load(cfg)
    read = split.read_jobs(cfg, ids)
    plan = split_cli.planned(cfg, declared, BATCH, read)
    assert plan.writes and plan.empties
    batch_id = _playlist_id(cfg, root_id, BATCH_PLAYLIST)
    ((other,),) = _query(cfg, "SELECT ID FROM djmdContent WHERE Title LIKE '%Held3'")
    with _handle(cfg) as handle:
        handle.add_to_playlist(handle.get_playlist(ID=batch_id), str(other))
        handle.session.commit()
    before = _inbox(cfg, root_id)
    with pytest.raises(Exception) as caught:
        split_cli.written(cfg, declared, plan, read)
    assert getattr(caught.value, "cause").reason == "decision-stale"
    assert _inbox(cfg, root_id) == before


def test_a_batch_nobody_landed_refuses_by_name_and_writes_nothing(native_library, silence):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    before = (_inbox(cfg, root_id), _outside_inbox(cfg, root_id))
    refused = _refused(_split_verb(ids, "2026-10-03 Nobody"), split.BATCH_UNFOUND)
    assert "'2026-10-03 Nobody'" in refused["cause"]["message"]
    assert (_inbox(cfg, root_id), _outside_inbox(cfg, root_id)) == before


def test_with_no_acknowledgment_the_verb_refuses_before_the_gate(machine):
    code, refused = drive(_split_verb(["no-such-job-2"]))
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), refused
    assert refused["cause"]["reason"] == "backup-acknowledgment-missing", refused


# ── read as a pass batch ───────────────────────────────────────────────────


def test_refill_and_rotate_read_the_split_playlists_as_pass_batches(
        native_library, silence, offline):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    _split(ids)
    warm_id = _playlist_id(cfg, root_id, WARMUP)
    # THE ROTATION ages each split playlist by its record, as a pass's.
    landed = rotate.landings(cfg)
    assert warm_id in landed.by_id and _playlist_id(cfg, root_id, CUTS) in landed.by_id
    # THE REFILL: the playlist emptied, then refilled by its jobs.
    _sql(cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ?", warm_id)
    # Its removed rows are renumbered by the commit, a change, so rehearsed first (U1180),
    # the jobs named in the command the note gives.
    code, rehearsed = drive(["inbox", "refill", "--jobs", *ids, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    named = " ".join(["crate", "inbox", "refill", "--jobs", *ids])
    assert f"so run {named} to apply it" in rehearsed["warnings"][-1]["message"]
    code, acted, _refused = _gated(
        ["inbox", "refill", "--jobs", *ids], gate="inbox.refill.approve", answer="apply")
    assert code == int(ExitCode.OK), acted
    assert _live(cfg, warm_id) == ["Held1", "New1", "Held2", "New2", "Held3"]
    (record,) = [r for r in session.records(cfg) if r.workflow == refill.WORKFLOW]
    assert record.detail[refill.RECORD_KEY]["jobs"] == ids
    # A REFILL BY A PASS never takes a job's entry for its own.
    entries = refill.recorded_entries(session.records(cfg))
    assert not refill.recorded_ids(entries, pass_name="", account="pl-warm", name=WARMUP)


def test_a_rerun_of_the_jobs_mirrors_nothing_twice(native_library, silence):
    cfg, _root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land", "--jobs", *ids])
    assert account_playlists.mirrored_jobs(cfg, ids) == {"pl-warm", "pl-cuts"}
    assert account_playlists.mirrored_jobs(cfg, ids[:1]) == {"pl-warm"}


@pytest.mark.parametrize("given", [(), ("",)])
def test_no_job_named_is_refused(native_library, given):
    cfg, _root_id = native_library
    with pytest.raises(Exception) as caught:
        account_playlists.named_jobs(cfg, given)
    assert getattr(caught.value, "cause").reason == account_playlists.JOBS_UNUSABLE


# ── round one of the review: what is a batch, and its month ───────────────


@pytest.mark.parametrize("given", [native.ANALYZE, WARMUP])
def test_only_a_batch_a_landing_made_is_split_never_analyze_or_a_hand_made_playlist(
        native_library, silence, given):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    with _handle(cfg) as handle:
        root = handle.get_playlist(ID=root_id)
        if not list(handle.get_playlist(Name=native.ANALYZE)):
            handle.create_playlist(native.ANALYZE, parent=root)
        handle.create_playlist(WARMUP, parent=root)
        handle.session.commit()
    before = (_inbox(cfg, root_id), _outside_inbox(cfg, root_id))
    refused = _refused(_split_verb(ids, given), split.BATCH_UNFOUND)
    assert repr(given) in refused["cause"]["message"]
    assert (_inbox(cfg, root_id), _outside_inbox(cfg, root_id)) == before


def test_a_batch_named_by_its_playlist_is_named_for_the_month_it_landed(
        native_library, silence, offline, monkeypatch):
    from datetime import date

    from cratekit.intake import batch_name

    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    # SPLIT IN A LATER MONTH, by the INBOX playlist's own name.
    later = date(2026, 11, 20)
    monkeypatch.setattr(batch_name, "calendar_today", lambda: later)
    # The suite's pinned day, put back to the module's rule: a held day, else the calendar.
    monkeypatch.setattr(batch_name, "today", lambda: (
        held.day if (held := batch_name._NAMED_ON.get()) is not None else later))
    _split(ids, BATCH_PLAYLIST)
    inbox = _inbox(cfg, root_id)
    assert inbox[WARMUP] == ["Held1", "New1", "Held2", "New2", "Held3"]
    assert CUTS in inbox and not [name for name in inbox if "nov 26" in name]


def test_an_archive_namesake_does_not_defeat_adoption(native_library, silence, offline):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    with _handle(cfg) as handle:
        root = handle.get_playlist(ID=root_id)
        folder = handle.create_playlist_folder("Archive", parent=root)
        handle.create_playlist(WARMUP, parent=folder)
        made = handle.create_playlist(WARMUP, parent=root)
        handle.session.commit()
        made_id = str(made.ID)
    _split(ids)
    inbox = _inbox(cfg, root_id)
    assert _playlist_id(cfg, root_id, WARMUP) == made_id
    assert inbox[WARMUP] == ["Held1", "New1", "Held2", "New2", "Held3"]
    assert not [name for name in inbox if name.startswith(f"{WARMUP} ")]


def test_two_unrecorded_batches_of_one_date_first_name_refuse(native_library, silence):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    with _handle(cfg) as handle:
        for _ in range(2):
            handle.create_playlist("2026-09-01 Older", parent=handle.get_playlist(ID=root_id))
        handle.session.commit()
    refused = _refused(_split_verb(ids, "2026-09-01 Older"), split.BATCH_UNFOUND)
    assert "2 live playlists" in refused["cause"]["message"]


def test_a_job_a_pass_queued_is_refused_and_named_to_its_pass(native_library, silence):
    cfg, _root_id = native_library
    _owned(cfg, silence, ("Held1",))
    with jobs.open_store() as store:
        queued = intake_cli.queue_playlist(
            store, cfg, handler_key="intake.playlist", reference="pl-pass",
            tracks={}, run_id="2026-10-03T10:15:00Z-ab12", name="Pass Mix")
    refused = _refused(["intake", "land", "--jobs", queued.job_id], account_playlists.JOBS_UNUSABLE)
    assert "--pass" in refused["cause"]["message"]


def test_a_job_of_another_library_or_with_no_name_is_refused(native_library, silence):
    from dataclasses import replace

    cfg, _root_id = native_library
    ids = _two_playlists(cfg, silence)
    elsewhere = replace(cfg, library=replace(cfg.library, volume_id="another-volume"))
    with pytest.raises(Exception) as caught:
        account_playlists.named_jobs(elsewhere, ids[:1])
    assert "another library" in getattr(caught.value, "cause").message
    unnamed = _hand_jobs(cfg, {"pl-anon": (None, ("Held1",))})
    with pytest.raises(Exception) as caught:
        account_playlists.named_jobs(cfg, unnamed)
    assert "no account playlist name" in getattr(caught.value, "cause").message


def test_an_unreadable_record_refuses_adoption(native_library, silence, monkeypatch):
    cfg, root_id = native_library
    _two_playlists(cfg, silence)
    with _handle(cfg) as handle:
        handle.create_playlist(WARMUP, parent=handle.get_playlist(ID=root_id))
        handle.session.commit()
    scan = session.scan_log
    monkeypatch.setattr(session, "scan_log", lambda cfg: (scan(cfg)[0], 1))
    with _handle(cfg) as handle, pytest.raises(Exception) as caught:
        split.hand_made(cfg, handle, root_id, [WARMUP])
    assert getattr(caught.value, "cause").reason == split.NAME_HELD
    assert split.UNREAD in getattr(caught.value, "cause").message


def test_a_read_back_that_is_not_the_plan_is_never_vouched_for():
    target = split.Target("Mix oct 26", "pl-x", "Mix", "job-x", ("1", "2"))
    plan = split.SplitPlan("2026-10-03 Downloads", "t", "r", "INBOX", "9", "Downloads oct 26",
                           ("1", "2"), ("job-x",), (target,))
    good = split.Split("s", (split.Written("Mix oct 26", "5", "pl-x", "job-x", "new", ("1", "2")),),
                       (), True)
    split.assert_read_back(plan, good)
    for bad in (
        split.Split("s", (split.Written("Mix oct 26", "5", "pl-x", "job-x", "new", ("2", "1")),),
                    (), True),
        split.Split("s", good.written, ("1",), False),
    ):
        with pytest.raises(Exception) as caught:
            split.assert_read_back(plan, bad)
        assert getattr(caught.value, "cause").reason == "session-committed-unverified"


# ── round two of the review: a date first name, a namesake, a record ──────


def _rewrite_landing(cfg: config.Config, mutate) -> None:
    """The plain landing's record of ``BATCH``, handed to ``mutate(path, data)``."""
    import json

    for path in sorted(Path(session.log_dir(cfg)).glob("*.json")):
        data = json.loads(path.read_text())
        filed = (data.get("detail") or {}).get(native.FILED_BATCH_KEY) or {}
        if data.get("workflow") == native.WORKFLOW and filed.get("batch") == BATCH:
            mutate(path, data)
            return
    raise AssertionError("no landing record of the batch")


def test_a_hand_made_date_first_playlist_is_a_batch_only_with_its_folder(
        native_library, silence, offline):
    from cratekit.intake import landing

    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    named = "2026-10-20 Gig Prep"
    batch_id = _playlist_id(cfg, root_id, BATCH_PLAYLIST)
    with _handle(cfg) as handle:
        made = handle.create_playlist(named, parent=handle.get_playlist(ID=root_id))
        for song in list(handle.get_playlist_songs(PlaylistID=batch_id)):
            handle.add_to_playlist(made, str(song.ContentID))
        handle.session.commit()
    before = (_inbox(cfg, root_id), _outside_inbox(cfg, root_id))
    _refused(_split_verb(ids, named), split.BATCH_UNFOUND)
    assert (_inbox(cfg, root_id), _outside_inbox(cfg, root_id)) == before
    # ITS FOLDER UNDER THE MUSIC FOLDER proves it a batch landed before U1162.
    landing.target_dir(cfg, named).mkdir(parents=True)
    code, rehearsed = drive([*_split_verb(ids, named), "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed


def test_a_set_playlist_is_never_a_batch_to_split(native_library, silence, offline):
    cfg, _root_id = native_library
    _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    (record,) = [r for r in session.records(cfg)
                 if (r.detail.get(native.BATCH_PLAYLIST_KEY) or {}).get("name") == BATCH_PLAYLIST]
    assert split._batch_landings([record])
    kept = {**record.detail[native.BATCH_PLAYLIST_KEY], native.INBOX_JOB_KEY: "set-job-1"}
    as_set = session.SessionRecord.from_json(
        {**record.to_json(), "detail": {**record.detail, native.BATCH_PLAYLIST_KEY: kept}})
    assert split._batch_landings([as_set]) == []
    assert str(kept["id"]) in split._claimed_playlists([as_set])


def test_an_unreadable_record_refuses_the_split(native_library, silence, offline):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land"])
    _rewrite_landing(cfg, lambda path, data: path.write_text("{not json"))
    before = _inbox(cfg, root_id)
    refused = _refused(_split_verb(ids), "internal-error")
    assert "no batch name can be called free" in refused["cause"]["message"]
    assert _inbox(cfg, root_id) == before


def test_a_hand_made_namesake_beside_a_recorded_one_is_numbered_past_never_adopted(
        native_library, silence, offline):
    cfg, root_id = native_library
    ids = _two_playlists(cfg, silence)
    _landed(["intake", "land", "--jobs", *ids])
    with _handle(cfg) as handle:
        handle.create_playlist(WARMUP, parent=handle.get_playlist(ID=root_id))
        handle.session.commit()
    again = _hand_jobs(cfg, {"pl-warm-b": ("Sunset Warmup", ("New3",))})
    _stage(cfg, silence, "New3")
    _landed(["intake", "land"])
    (second,) = [r.detail[native.FILED_BATCH_KEY]["batch"] for r in session.records(cfg)
                 if r.detail.get(native.BATCH_PLAYLIST_KEY) and r.detail.get(native.FILED_BATCH_KEY)
                 and r.detail[native.FILED_BATCH_KEY]["batch"].startswith(BATCH)]
    acted, _refused_first = _split(again, second)
    (made,) = [one for one in acted["data"]["items"] if one["action"] == "playlist"]
    assert made["playlist"] == f"{WARMUP} 2" and made["how"] == split.NEW
    assert _inbox(cfg, root_id)[f"{WARMUP} 2"] == ["New3"]


# ── the two zeros of the mutation table, each given its test ──────────────


def test_a_refill_by_job_takes_only_that_jobs_entry_of_the_account():
    entries = [
        refill.Recorded("s1", "", "pl-a", "Mix oct 26", "101", "job-one"),
        refill.Recorded("s2", "", "pl-a", "Mix oct 26 2", "102", "job-two"),
    ]
    assert refill.recorded_ids(entries, pass_name="", account="pl-a", name="Mix oct 26",
                               job="job-two") == ("102",)


def test_a_succeeded_hearts_job_is_refused_as_no_account_playlist(native_library, silence):
    cfg, _root_id = native_library
    with jobs.open_store() as store:
        hearts = intake_cli.queue_playlist(
            store, cfg, handler_key="intake.playlist", reference="favorites",
            tracks={"tid-h": {"artist": "Probe", "title": "Hearted", "origin": match.TIDAL,
                              "ref": "tid-h"}},
            source_id=intake_cli.FAVORITES_SOURCE_ID, name="Hearts")
    code, resumed = drive(cli_jobs.argv_for(hearts))
    assert resumed["data"]["state"] == str(jobs.JobState.SUCCEEDED), resumed
    refused = _refused(["intake", "land", "--jobs", hearts.job_id], account_playlists.JOBS_UNUSABLE)
    assert "not an account playlist's" in refused["cause"]["message"]
