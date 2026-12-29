"""U1241: `scripts/sitting_playlists.py` lists every playlist made since a time, and who made it.

The landing here is the verb's own, over a disposable library and a fake account,
so what a record names and when its run was going are the product's. Every name is
made up.
"""

from __future__ import annotations

import importlib.util
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from cratekit.core import rb_writer, session
from cratekit.core.cause import refuse
from cratekit.label import catalogue
from cratekit.label.catalogue import AccountPlaylist
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import ledger
from tests import outbound_fakes
from tests.label_fakes import catalogue_factory
from tests.test_hand_jobs_named_u1205 import WARM_ID, _land
from tests.test_hand_jobs_named_u1205 import taken as taken  # noqa: PLC0414
from tests.test_inbox_split import WARMUP, _landed, _playlist_id
from tests.test_intake_land_account_playlists_native import (
    pinned_day as pinned_day,  # noqa: PLC0414
)
from tests.test_intake_land_native import _execute, _query
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "sitting_playlists.py"
SINCE = datetime(2026, 5, 4, 9, 0, tzinfo=timezone.utc)
AFTER, BEFORE = SINCE + timedelta(hours=1), SINCE - timedelta(hours=1)
#: rekordbox's kinds, as ``Attribute`` records them.
PLAYLIST, FOLDER, SMART = 0, 1, 4


@pytest.fixture
def script():
    spec = importlib.util.spec_from_file_location("sitting_playlists_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _node(cfg, node_id, name, *, made=AFTER, parent="root", kind=PLAYLIST, removed=0) -> str:
    """One playlist row as rekordbox writes it, its time as text at UTC."""
    stamp = made and f"{made.astimezone(timezone.utc):%Y-%m-%d %H:%M:%S}.000 +00:00"
    _execute(
        cfg,
        "INSERT INTO djmdPlaylist (ID, Seq, Name, Attribute, ParentID, rb_local_deleted, "
        "created_at, updated_at) VALUES (?, 1, ?, ?, ?, ?, ?, ?)",
        node_id, name, kind, parent, removed, stamp, stamp,
    )
    return node_id


def _record(cfg, workflow, detail, *, began=AFTER, ended=AFTER, session_id="run-1"):
    session.write_record(
        session.SessionRecord(
            session_id=session_id, workflow=workflow, detail=detail,
            state=session.SessionState.CLOSED,
            started=(began - timedelta(minutes=1)).isoformat(),
            ended=(ended + timedelta(minutes=1)).isoformat(),
        ),
        cfg,
    )


def _asked(script, capsys, *argv, code=0) -> dict:
    assert script.main(["--since", SINCE.isoformat(), "--json", *argv]) == code
    return json.loads(capsys.readouterr().out)


def _by_id(found: dict) -> dict:
    return {row["id"]: row for row in found["playlists"]}


@pytest.fixture
def account(monkeypatch):
    """A fake account: its listing, and the root folders its playlists sit in."""
    from tests.label_fakes import FakeCatalogue

    listed, remote = FakeCatalogue(), outbound_fakes.FakeAccount()
    monkeypatch.setattr(catalogue, "resolve", catalogue_factory(listed))
    monkeypatch.setattr(account_module, "resolve", outbound_fakes.account_factory(remote))

    def add(playlist_id, name, *, made=AFTER, tracks=3, folder=""):
        listed.account.append(AccountPlaylist(
            playlist_id, name, tracks, created=made.isoformat() if made else None))
        remote.playlists[playlist_id], remote.titles[playlist_id] = [], name
        if folder:
            remote.folder_names[folder] = f"Folder {folder}"
            remote.placed[playlist_id] = folder

    add.listed, add.remote = listed, remote
    return add


# ── who made it ──────────────────────────────────────────────────────────────


def test_a_playlist_made_by_hand_is_listed_before_the_ones_a_landing_made(
        taken, script, capsys):
    """The landing's own record, driven through the verb, and a hand made one after it."""
    cfg, root_id, ids, _fake = taken
    start = datetime.now(timezone.utc) - timedelta(seconds=1)
    _landed(_land(ids))
    warm = _playlist_id(cfg, root_id, WARMUP)
    _node(cfg, "77001", "Hand Made", made=datetime.now(timezone.utc) + timedelta(seconds=5))
    assert script.main(["--since", start.isoformat(), "--json"]) == 0
    found = json.loads(capsys.readouterr().out)
    made = [bool(row["made_by"]) for row in found["playlists"]]
    assert made == sorted(made) and len(set(made)) == 2
    rows = _by_id(found)
    assert rows["77001"]["made_by"] == rows["77001"]["named_by"] == []
    landing = max((r for r in session.records(cfg) if r.workflow == "intake"),
                  key=lambda one: one.started)
    assert rows[warm]["made_by"] == [f"intake {landing.session_id}"]
    assert rows[warm]["folder"].endswith("INBOX") and rows[warm]["tracks"] == 5
    said = script.text(found)
    assert said.index("Hand Made") < said.index("A recorded run made these:") < said.index(WARMUP)
    # ANALYZE, which a landing makes and its record does not name: the run is shown, not claimed.
    (analyze,) = [row for row in found["playlists"] if row["name"] == "Analyze"]
    assert analyze["made_by"] == [] and analyze["going"]


def test_a_record_that_began_later_names_it_and_did_not_make_it(machine, script, capsys):
    """A removal from a hand made playlist names it, and must not bury it."""
    _node(machine, "77001", "Hand Made")
    _record(machine, "sync-removed", {"undo": [{"playlist": "77001"}]},
            began=AFTER + timedelta(hours=1), ended=AFTER + timedelta(hours=1))
    row = _by_id(_asked(script, capsys))["77001"]
    assert (row["made_by"], row["named_by"], row["going"]) == ([], ["sync-removed run-1"], [])


def test_a_run_going_that_names_no_playlist_is_shown_and_is_not_a_maker(machine, script, capsys):
    _node(machine, "77001", "Paired")
    # A TRACK'S IDENTIFIER of the same digits is not the playlist's.
    _record(machine, "playlist-pair", {"rows": [{"content_id": "77001"}]})
    found = _asked(script, capsys)
    row = _by_id(found)["77001"]
    assert (row["made_by"], row["named_by"]) == ([], [])
    assert row["going"] == ["playlist-pair run-1"]
    assert "names no such playlist: playlist-pair run-1" in script.text(found)


def test_a_run_that_ended_before_is_not_said_to_be_going(machine, script, capsys):
    _node(machine, "77001", "Hand Made")
    _record(machine, "playlist-pair", {}, began=BEFORE, ended=BEFORE)
    row = _by_id(_asked(script, capsys))["77001"]
    assert row["made_by"] == row["named_by"] == row["going"] == []


def test_an_unreadable_record_is_said_and_every_no_record_is_qualified(machine, script, capsys):
    _node(machine, "77001", "Hand Made")
    log = session.log_dir(machine)
    log.mkdir(parents=True, exist_ok=True)
    (log / "torn.json").write_text("{")
    found = _asked(script, capsys, code=1)
    assert _by_id(found)["77001"]["made_by"] == []
    (unread,) = found["unread"]
    assert "1 entry this build cannot read: torn.json" in unread
    assert str(machine.library.root) not in json.dumps(found)
    said = script.text(found)
    assert "no record among those read" in said and "NOT READ" in said


# ── which are listed ─────────────────────────────────────────────────────────


def test_only_a_live_playlist_made_since_is_listed_with_its_folder_and_live_tracks(
        machine, script, capsys):
    _node(machine, "77010", "Sets", kind=FOLDER)
    _node(machine, "77011", "2026", kind=FOLDER, parent="77010", made=BEFORE)
    _node(machine, "77001", "At The Time", made=SINCE, parent="77011")
    _node(machine, "77002", "Older", made=BEFORE)
    _node(machine, "77003", "Removed", removed=1)
    _node(machine, "77004", "Rules", kind=SMART)
    _node(machine, "77005", "No Time", made=None)
    _node(machine, "77012", "Gone Folder", kind=FOLDER, removed=1)
    _node(machine, "77006", "Orphan", parent="77012")
    ((content,),) = _query(machine, "SELECT ID FROM djmdContent LIMIT 1")
    for key, gone in (("m1", 0), ("m2", 1)):
        _execute(machine, "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, "
                 "rb_local_deleted) VALUES (?, '77001', ?, 1, ?)", key, content, gone)
    found = _asked(script, capsys)
    rows = {k: v for k, v in _by_id(found).items() if k.startswith("7700")}
    assert sorted(rows) == ["77001", "77004", "77005", "77006"]
    assert (rows["77001"]["folder"], rows["77001"]["tracks"]) == ("Sets / 2026", 1)
    assert rows["77004"]["smart"] and rows["77004"]["tracks"] is None
    assert rows["77005"]["made"] is None and found["playlists"][-1]["made"] is None
    assert rows["77006"]["folder"] == "(a folder rekordbox removed)"
    assert "These record no time they were made" in script.text(found)
    assert found["account_asked"] is False and "the account not asked" in script.text(found)


def test_a_time_with_no_offset_is_this_machines_and_one_not_come_is_refused(script, capsys):
    assert script.moment("2026-05-04T09:00") == datetime(2026, 5, 4, 9).astimezone()
    assert script.moment("2026-05-04T09:00Z") == SINCE
    for typed, said in (("9999-01-01", "has not come yet"), ("this morning", "is not a time")):
        assert script.main(["--since", typed]) == 2
        assert said in capsys.readouterr().err


# ── copies ───────────────────────────────────────────────────────────────────


def test_a_copy_an_earlier_listing_showed_elsewhere_is_beside_it(machine, script, capsys, tmp_path):
    """Moved to the Archive, removed since, and still here: each said as what it is."""
    _node(machine, "77010", "INBOX", kind=FOLDER, made=BEFORE)
    _node(machine, "77011", "Archive", kind=FOLDER, parent="77010", made=BEFORE)
    _node(machine, "77001", "Warm Test", parent="77010")
    _node(machine, "77002", "Warm Test", parent="77010")
    _node(machine, "77003", "Other", parent="77010")
    first = tmp_path / "first.json"
    first.write_text(json.dumps(_asked(script, capsys)))
    _execute(machine, "UPDATE djmdPlaylist SET ParentID = '77011' WHERE ID = '77001'")
    _execute(machine, "DELETE FROM djmdPlaylist WHERE ID = '77002'")
    _node(machine, "77004", "warm test")
    found = _asked(script, capsys, "--earlier", str(first))
    rows = _by_id(found)
    assert {(c["id"], c["folder"], c["now"]) for c in rows["77001"]["copies"]} == {
        ("77001", "INBOX", "moved"), ("77002", "INBOX", "not listed"),
        ("77004", "the top level", "listed"),
    }
    assert rows["77003"]["copies"] == []
    said = script.text(found)
    assert "id 77002, not in this listing" in said and "the same playlist, moved since" in said


def test_a_file_that_is_no_listing_is_refused_and_never_read_as_empty(script, capsys, tmp_path):
    other = tmp_path / "other.json"
    other.write_text('{"playlists": []}')
    for path, said in ((other, "is not a listing"), (tmp_path / "gone.json", "could not be read")):
        assert script.main(["--since", SINCE.isoformat(), "--earlier", str(path)]) == 2
        assert said in capsys.readouterr().err
    assert script.main(["--show", str(other), "--account"]) == 2


# ── the account ──────────────────────────────────────────────────────────────


def test_the_account_is_read_only_when_asked(machine, account, script, capsys):
    account("acc-1", "Tidal Test")
    assert "acc-1" not in _by_id(_asked(script, capsys)) and account.listed.account_listings == 0
    assert "acc-1" in _by_id(_asked(script, capsys, "--account"))


def test_an_account_playlist_carries_its_folder_and_only_the_ledger_says_cratekit_made_it(
        machine, account, script, capsys, monkeypatch):
    account("acc-1", "Tidal Test", folder="f1")
    account("acc-2", "Mirrored", tracks=None)
    account("acc-3", "Older", made=BEFORE)
    account("acc-4", "No Time", made=None)
    monkeypatch.setattr(
        ledger, "product_made_among", lambda _cfg, asked: frozenset(asked) & {"acc-2"})
    rows = _by_id(_asked(script, capsys, "--account"))
    assert {"acc-1", "acc-2", "acc-4"} == {one for one in rows if one.startswith("acc")}
    assert (rows["acc-1"]["folder"], rows["acc-1"]["tracks"]) == ("Folder f1", 3)
    assert rows["acc-1"]["made_by"] == []
    assert rows["acc-2"]["folder"] == script.NO_FOLDER and rows["acc-2"]["tracks"] is None
    assert rows["acc-2"]["made_by"] == ["Cratekit, by its own account ledger"]


def test_a_landing_that_took_an_account_playlist_is_not_its_maker_and_ties_the_copy(
        taken, account, script, capsys):
    """The case of 2026-12-29: a test made on the account, with its INBOX copy dated by the landing."""
    cfg, root_id, ids, _fake = taken
    made = datetime.now(timezone.utc) - timedelta(hours=2)
    account(WARM_ID, "Sunset Warmup", made=made)
    _landed(_land(ids))
    warm = _playlist_id(cfg, root_id, WARMUP)
    assert script.main(["--since", made.isoformat(), "--account", "--json"]) == 0
    rows = _by_id(json.loads(capsys.readouterr().out))
    assert rows[WARM_ID]["made_by"] == [] and rows[WARM_ID]["named_by"] == rows[warm]["made_by"]
    assert WARMUP != "Sunset Warmup"
    # Its INBOX copy by the landing's record, and the permanent one by its name.
    (permanent,) = [one for one, row in rows.items()
                    if row["name"] == "Sunset Warmup" and row["where"] == script.REKORDBOX]
    assert {c["id"] for c in rows[WARM_ID]["copies"]} == {warm, permanent}
    assert {c["id"] for c in rows[warm]["copies"]} == {WARM_ID, permanent}
    # WITH THE ACCOUNT NOT READ the two landed copies are still beside each other.
    assert script.main(["--since", made.isoformat(), "--json"]) == 0
    rows = _by_id(json.loads(capsys.readouterr().out))
    assert [c["id"] for c in rows[warm]["copies"]] == [permanent]


@pytest.mark.parametrize("part", ["listing", "folders"])
def test_an_account_not_reached_is_said_and_rekordbox_is_still_listed(
        machine, account, script, capsys, monkeypatch, part):
    _node(machine, "77001", "Hand Made")
    account("acc-1", "Tidal Test")

    def gone(_cfg):
        raise refuse("unavailable-transient", "no answer at /made/up/path", origin=("test",))

    monkeypatch.setattr(catalogue if part == "listing" else account_module, "resolve", gone)
    found = _asked(script, capsys, "--account", code=1)
    rows = _by_id(found)
    assert "77001" in rows and ("acc-1" in rows) is (part == "folders")
    if part == "folders":
        assert rows["acc-1"]["folder"] == script.FOLDER_UNREAD
    (unread,) = found["unread"]
    assert unread.startswith("the account's") and "(unavailable-transient)" in unread
    assert "/made/up" not in unread


def test_a_ledger_not_read_is_said_and_the_account_is_still_listed(
        machine, account, script, capsys, monkeypatch):
    account("acc-1", "Tidal Test")

    def torn(_cfg, _asked):
        raise refuse("unavailable-transient", "made up", origin=("test",))

    monkeypatch.setattr(ledger, "product_made_among", torn)
    found = _asked(script, capsys, "--account", code=1)
    assert "acc-1" in _by_id(found) and found["unread"][0].startswith("the ledger of what")


@pytest.fixture
def pacific():
    """This process west of UTC, where the clocks go back at 09:00 UTC on 2026-11-01."""
    with pytest.MonkeyPatch.context() as own:
        own.setenv("TZ", "America/Los_Angeles")
        time.tzset()
        yield
    time.tzset()


def test_the_hour_the_clocks_repeat_leaves_no_playlist_out(machine, script, capsys, pacific):
    _node(machine, "77001", "Second Half Past One", made=datetime(2026, 11, 1, 9, 30, tzinfo=timezone.utc))
    assert script.main(["--since", "2026-11-01T09:15Z", "--json"]) == 0
    assert "77001" in _by_id(json.loads(capsys.readouterr().out))


def test_rekordbox_not_read_is_said_and_never_an_empty_list(
        machine, account, script, capsys, monkeypatch):
    account("acc-1", "Tidal Test")
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    found = _asked(script, capsys, "--account", code=1)
    assert [row["id"] for row in found["playlists"]] == ["acc-1"]
    assert found["unread"][0].startswith("rekordbox's playlists (")


# ── what it prints and what it leaves alone ──────────────────────────────────


def test_the_record_form_carries_no_name_and_a_kept_listing_prints_the_same(
        machine, script, capsys, tmp_path):
    _node(machine, "77010", "Secret Folder", kind=FOLDER, made=BEFORE)
    _node(machine, "77001", "Secret Name", parent="77010")
    _node(machine, "77002", "Secret Name")
    database = Path(machine.library.db_path)
    before = database.read_bytes()
    found = _asked(script, capsys)
    assert database.read_bytes() == before
    kept = tmp_path / "kept.json"
    kept.write_text(json.dumps(found))
    assert script.main(["--show", str(kept)]) == 0
    assert capsys.readouterr().out.strip() == script.text(found)
    assert script.main(["--show", str(kept), "--record"]) == 0
    said = capsys.readouterr().out
    assert "Secret" not in said and "id 77001" in said and "id 77002" in said
