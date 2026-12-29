"""U1219 at the landing: a new playlist's twin is written straight into the folder its name gives.

The folder is made in the landing's own commit when absent, and the account's
name now is what is read. Nothing here is real (D1).
"""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType

import pytest

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import land_cli, land_native
from cratekit.label import catalogue
from cratekit.label.catalogue import AccountPlaylist
from cratekit.modules.outbound import pairs
from tests.cli_drive import drive
from tests.label_fakes import FakeCatalogue, catalogue_factory
from tests.test_intake_land_account_playlists_native import _land, _stage, swept
from tests.test_intake_land_account_playlists_native import pinned_day as pinned_day
from tests.test_intake_land_native import _answered, _lands
from tests.test_intake_land_native import _platform_seams as _platform_seams
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged
from tests.test_intake_land_native import library as library
from tests.test_intake_land_native import machine as machine
from tests.test_intake_land_native import native_library as native_library
from tests.test_intake_land_native import silence as silence
from tests.test_intake_land_twins import FOLDER, _codes, _make, _twins
from tests.test_twin_homes_landing import DEEP, PEAK, _account, _held, _shown
from tests.test_twin_homes_mapped_landing import HOMES, _folders

NAMES = {PEAK: "guest_12/7/26", DEEP: "Deep Cuts"}


def _worded(cfg, monkeypatch, homes=None, names=NAMES):
    """The word mapped, and the account listing each playlist by its name now."""
    moved = replace(cfg, outbound=replace(
        cfg.outbound, twin_name_homes=MappingProxyType({"guest": "GUEST"}),
        twin_homes=MappingProxyType(dict(homes or {}))))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: moved)
    listed = [AccountPlaylist(playlist_id=key, name=name) for key, name in names.items()]
    monkeypatch.setattr(
        catalogue, "resolve", catalogue_factory(FakeCatalogue(playlists={}, account=listed)))
    fake = _account(monkeypatch)
    fake.folder_names["f-in"] = "Guest Inbox"
    return fake


def _land_both(cfg, silence, name: str = NAMES[PEAK]) -> tuple[dict, dict]:
    swept(cfg, {PEAK: (name, ("One", "Two")), DEEP: ("Deep Cuts", ("Three",))})
    for title in ("One", "Two", "Three"):
        _stage(cfg, silence, title)
    return _lands(verb=_land())


@pytest.mark.parametrize("there", [True, False])
def test_a_matching_playlist_lands_its_twin_in_the_folder_found_or_made(
        native_library, silence, monkeypatch, there):
    cfg, _root_id = native_library
    row = _make(cfg, "GUEST", folder=True) if there else ""
    _worded(cfg, monkeypatch)
    acted, refused = _land_both(cfg, silence)
    ((top, above),) = _folders(cfg, "GUEST")
    assert above == "root" and (not there or top == row)
    assert _held(cfg, top) == {"guest_12/7/26": ["One", "Two"]}
    assert _twins(cfg) == {"Deep Cuts": ["Three"]}
    said = _shown(refused)
    assert said == f"GUEST / guest_12/7/26; {FOLDER} / Deep Cuts"
    assert land_native.twin_planned(said, "guest_12/7/26", {})
    made = {item["account_id"]: item for item in acted["data"]["items"]
            if item["action"] == land_cli.TWIN}
    assert made[PEAK]["playlist"] == "GUEST / guest_12/7/26"
    held = pairs.PairStore(cfg).get(PEAK)
    assert held is not None and held.twin and held.rekordbox_id == made[PEAK]["id"]


def test_the_mapped_folder_wins_at_the_landing_and_one_top_folder_is_made(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    _worded(cfg, monkeypatch, homes=HOMES, names={**NAMES, DEEP: "guest deep"}).placed[PEAK] = "f-in"
    _acted, _refused = _land_both(cfg, silence)
    ((top, _above),) = _folders(cfg, "GUEST")
    ((inbox, inside),) = _folders(cfg, "Guest Inbox")
    assert inside == top and _held(cfg, inbox) == {"guest_12/7/26": ["One", "Two"]}
    assert _held(cfg, top) == {"Guest Inbox": [], "Deep Cuts": ["Three"]}
    assert _folders(cfg, FOLDER) == []


def test_the_name_the_account_lists_now_decides_and_not_the_jobs(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    _worded(cfg, monkeypatch, names={**NAMES, PEAK: "Solo now"})
    _land_both(cfg, silence)
    assert _twins(cfg) == {"guest_12/7/26": ["One", "Two"], "Deep Cuts": ["Three"]}
    assert _folders(cfg, "GUEST") == []


def test_a_listing_it_cannot_read_lands_in_the_year_folder_and_says_so(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    _worded(cfg, monkeypatch)

    class Broken(FakeCatalogue):
        def account_playlists(self):
            raise OSError("the provider went away")

    monkeypatch.setattr(
        catalogue, "resolve", catalogue_factory(Broken(playlists={}, account=[])))
    acted, _refused = _land_both(cfg, silence)
    assert _twins(cfg) == {"guest_12/7/26": ["One", "Two"], "Deep Cuts": ["Three"]}
    assert land_cli.TWINS_HOMES_UNREAD in _codes(acted) and _folders(cfg, "GUEST") == []


def test_a_top_folder_made_after_the_gate_refuses_and_writes_nothing(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    _worded(cfg, monkeypatch)
    swept(cfg, {PEAK: (NAMES[PEAK], ("One",))})
    staged = _stage(cfg, silence, "One")
    run_id = _answered(_land())[1]
    top = _make(cfg, "GUEST", folder=True)
    code, acted = drive(["--run", run_id, *_land()])
    assert code != int(ExitCode.OK) and acted["cause"]["reason"] == "decision-stale", acted
    assert staged.exists() and _held(cfg, top) == {} and pairs.PairStore(cfg).all() == {}


def test_a_playlist_of_the_name_no_pair_holds_is_never_landed_a_second_time(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    _make(cfg, "guest_12/7/26", parent=_make(cfg, FOLDER, folder=True))
    _worded(cfg, monkeypatch)
    acted, refused = _land_both(cfg, silence)
    assert f"'{FOLDER}' already holds a playlist named 'guest_12/7/26' that no pair holds" in _shown(refused)
    assert land_cli.TWINS_LEFT in _codes(acted) and _folders(cfg, "GUEST") == []
    assert _twins(cfg) == {"guest_12/7/26": [], "Deep Cuts": ["Three"]}
