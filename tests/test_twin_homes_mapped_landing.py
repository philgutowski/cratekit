"""U1204 at the landing: a new playlist's twin is written straight into its mapped home.

The two folders are made in the landing's own commit, once. Nothing here is real (D1).
"""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import land_cli, land_native
from cratekit.modules.outbound import pairs
from tests.cli_drive import drive
from tests.test_intake_land_account_playlists_native import _land, _stage, swept
from tests.test_intake_land_account_playlists_native import pinned_day as pinned_day
from tests.test_intake_land_native import _answered, _query
from tests.test_intake_land_native import _platform_seams as _platform_seams
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged
from tests.test_intake_land_native import library as library
from tests.test_intake_land_native import machine as machine
from tests.test_intake_land_native import native_library as native_library
from tests.test_intake_land_native import silence as silence
from tests.test_intake_land_twins import FOLDER, _codes, _make, _twins
from tests.test_twin_homes_landing import DEEP, PEAK, _account, _held, _land_two, _shown

HOMES = {"Guest Inbox": "GUEST", "Guest Drafts": "GUEST"}


def _mapped(cfg, monkeypatch, *, drafts: bool = True):
    """The setting, and the account holding ``Guest Inbox`` and, unless off, ``Guest Drafts``."""
    moved = replace(cfg, outbound=replace(cfg.outbound, twin_homes=MappingProxyType(HOMES)))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: moved)
    fake = _account(monkeypatch)
    fake.folder_names["f-in"] = "Guest Inbox"
    if drafts:
        fake.folder_names["f-draft"] = "Guest Drafts"
    return fake


def _folders(cfg, name: str) -> list[tuple[str, str]]:
    return [
        (str(row), str(parent)) for row, parent in _query(
            cfg, "SELECT ID, ParentID FROM djmdPlaylist WHERE Name = ? AND Attribute = 1 AND "
            "rb_local_deleted = 0", name)
    ]


def test_a_landing_makes_the_mapped_homes_once_and_writes_each_twin_there(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    _mapped(cfg, monkeypatch).placed.update({PEAK: "f-in", DEEP: "f-draft"})
    acted, refused = _land_two(cfg, silence)
    ((top, above),) = _folders(cfg, "GUEST")
    assert above == "root"
    ((inbox, inbox_above),) = _folders(cfg, "Guest Inbox")
    ((drafts, drafts_above),) = _folders(cfg, "Guest Drafts")
    assert inbox_above == top and drafts_above == top
    assert _held(cfg, inbox) == {"Warm Up Grooves": ["One", "Two"]}
    assert _held(cfg, drafts) == {"Deep Cuts": ["Three"]}
    assert _folders(cfg, FOLDER) == [], "a year folder was made for twins that have a home"
    said = _shown(refused)
    assert said == "GUEST / Guest Inbox / Warm Up Grooves; GUEST / Guest Drafts / Deep Cuts"
    assert land_native.twin_planned(said, "Warm Up Grooves", HOMES)
    assert not land_native.twin_planned(said, "Grooves", HOMES)
    made = {item["account_id"]: item for item in acted["data"]["items"]
            if item["action"] == land_cli.TWIN}
    assert made[PEAK]["playlist"] == "GUEST / Guest Inbox / Warm Up Grooves"
    held = pairs.PairStore(cfg).get(PEAK)
    assert held is not None and held.twin and held.rekordbox_id == made[PEAK]["id"]


def test_two_top_folders_land_the_twin_in_the_year_folder_and_name_both(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    rows = [_make(cfg, "GUEST", folder=True), _make(cfg, "GUEST", folder=True)]
    _mapped(cfg, monkeypatch).placed.update({PEAK: "f-in", DEEP: "f-year"})
    _acted, refused = _land_two(cfg, silence)
    assert _twins(cfg) == {"Warm Up Grooves": ["One", "Two"], "Deep Cuts": ["Three"]}
    assert all(f"row {one}" in _shown(refused) for one in rows)
    assert [_held(cfg, one) for one in rows] == [{}, {}]


def test_a_mapped_folder_not_on_the_account_is_named_after_the_landing(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    _mapped(cfg, monkeypatch, drafts=False).placed.update({PEAK: "f-in", DEEP: "f-year"})
    acted, _refused = _land_two(cfg, silence)
    said = next(one["message"] for one in acted["warnings"]
                if one["code"] == land_native.TWINS_FOLDER_ABSENT)
    assert "'Guest Drafts'" in said and "'Guest Inbox'" not in said
    assert _twins(cfg) == {"Deep Cuts": ["Three"]}


def test_a_top_folder_made_after_the_gate_refuses_and_writes_nothing(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    _mapped(cfg, monkeypatch).placed[PEAK] = "f-in"
    swept(cfg, {PEAK: ("Warm Up Grooves", ("One",))})
    staged = _stage(cfg, silence, "One")
    run_id = _answered(_land())[1]
    top = _make(cfg, "GUEST", folder=True)
    code, acted = drive(["--run", run_id, *_land()])
    assert code != int(ExitCode.OK), acted
    assert acted["cause"]["reason"] == "decision-stale", acted["cause"]
    assert staged.exists() and _held(cfg, top) == {} and pairs.PairStore(cfg).all() == {}


def test_an_account_it_cannot_read_lands_in_the_year_folder_and_makes_no_home(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    moved = replace(cfg, outbound=replace(cfg.outbound, twin_homes=MappingProxyType(HOMES)))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: moved)
    acted, _refused = _land_two(cfg, silence)
    assert _twins(cfg) == {"Warm Up Grooves": ["One", "Two"], "Deep Cuts": ["Three"]}
    assert land_cli.TWINS_HOMES_UNREAD in _codes(acted) and _folders(cfg, "GUEST") == []
