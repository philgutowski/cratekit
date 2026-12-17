"""U1133 at the landing: a twin lands in the rekordbox folder its account folder names.

The account is a fake whose folders the landing reads once; with none
stored, the account cannot be read and every twin lands in its year folder
as before. Nothing here is real (D1).
"""

from __future__ import annotations

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import land_cli
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import pairs
from tests import outbound_fakes
from tests.cli_drive import drive
from tests.test_intake_land_account_playlists_native import _land, _stage, swept
from tests.test_intake_land_account_playlists_native import pinned_day as pinned_day
from tests.test_intake_land_native import _answered, _lands, _members, _query
from tests.test_intake_land_native import _platform_seams as _platform_seams
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged
from tests.test_intake_land_native import library as library
from tests.test_intake_land_native import machine as machine
from tests.test_intake_land_native import native_library as native_library
from tests.test_intake_land_native import silence as silence
from tests.test_intake_land_twins import FOLDER, _codes, _make, _twins

PEAK, DEEP = "pl-peak", "pl-deep"


def _account(monkeypatch, **placed: str) -> outbound_fakes.FakeAccount:
    """The account: ``TOOLBOX`` and ``2026`` root folders, each playlist in the one named."""
    fake = outbound_fakes.FakeAccount({})
    fake.folder_names.update({"f-tool": "TOOLBOX", "f-year": "2026", "f-tree": "INBOX"})
    by_title = {title: key for key, title in fake.folder_names.items()}
    fake.placed.update({playlist: by_title[title] for playlist, title in placed.items()})
    monkeypatch.setattr(account_module, "resolve", outbound_fakes.account_factory(fake))
    return fake


def _held(cfg: config.Config, folder_id: str) -> dict[str, list[str]]:
    """Every live playlist directly in one folder and the titles it holds."""
    rows = _query(cfg, "SELECT ID, Name FROM djmdPlaylist WHERE ParentID = ? AND "
                  "rb_local_deleted = 0 ORDER BY Seq", folder_id)
    titles = {str(one): str(title) for one, title in _query(cfg, "SELECT ID, Title FROM djmdContent")}
    return {str(name): [titles[m] for m in _members(cfg, str(playlist_id))]
            for playlist_id, name in rows}


def _land_two(cfg, silence) -> tuple[dict, dict]:
    swept(cfg, {PEAK: ("Peak Energy House", ("One", "Two")), DEEP: ("Deep Cuts", ("Three",))})
    for title in ("One", "Two", "Three"):
        _stage(cfg, silence, title)
    return _lands(verb=_land())


def _shown(refused: dict) -> str:
    return refused["cause"]["detail"]["shown"]["custom playlist twins"]


def test_a_twin_of_a_playlist_in_toolbox_lands_in_rekordbox_s_toolbox(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    toolbox = _make(cfg, "TOOLBOX", folder=True)
    _make(cfg, "Kept By Hand", parent=toolbox)
    _account(monkeypatch, **{PEAK: "TOOLBOX", DEEP: "2026"})
    acted, refused = _land_two(cfg, silence)
    assert _held(cfg, toolbox) == {"Kept By Hand": [], "Peak Energy House": ["One", "Two"]}
    assert _twins(cfg) == {"Deep Cuts": ["Three"]}
    assert _shown(refused) == f"TOOLBOX / Peak Energy House; {FOLDER} / Deep Cuts"
    made = {item["account_id"]: item for item in acted["data"]["items"]
            if item["action"] == land_cli.TWIN}
    assert made[PEAK]["playlist"] == "TOOLBOX / Peak Energy House"
    held = pairs.PairStore(cfg).get(PEAK)
    assert held is not None and held.twin and held.rekordbox_id == made[PEAK]["id"]
    assert land_cli.TWINS_HOMES_UNREAD not in _codes(acted)


def test_with_no_rekordbox_folder_of_its_name_the_twin_lands_in_the_year_folder(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    _make(cfg, "Toolbox", folder=True)  # case counts, as for the keep folders
    _account(monkeypatch, **{PEAK: "TOOLBOX", DEEP: "2026"})
    _acted, refused = _land_two(cfg, silence)
    assert _twins(cfg) == {"Peak Energy House": ["One", "Two"], "Deep Cuts": ["Three"]}
    assert _shown(refused) == f"{FOLDER} / Peak Energy House; {FOLDER} / Deep Cuts"


def test_an_account_folder_named_as_a_cratekit_tree_lands_in_the_year_folder_and_says_why(
        native_library, silence, monkeypatch):
    cfg, root_id = native_library
    ((inbox,),) = _query(cfg, "SELECT Name FROM djmdPlaylist WHERE ID = ?", root_id)
    assert inbox == "INBOX", "the fixture's intake root is named otherwise"
    _account(monkeypatch, **{PEAK: "INBOX", DEEP: "2026"})
    _acted, refused = _land_two(cfg, silence)
    assert _twins(cfg) == {"Peak Energy House": ["One", "Two"], "Deep Cuts": ["Three"]}
    said = _shown(refused)
    assert said.startswith(f"{FOLDER} / Peak Energy House (rekordbox's 'INBOX' is one of Cratekit")
    assert "Peak Energy House" not in _held(cfg, root_id)


def test_two_rekordbox_toolbox_folders_land_it_in_the_year_folder_and_name_both(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    first = _make(cfg, "TOOLBOX", folder=True)
    second = _make(cfg, "TOOLBOX", folder=True)
    _account(monkeypatch, **{PEAK: "TOOLBOX", DEEP: "2026"})
    _acted, refused = _land_two(cfg, silence)
    assert _twins(cfg) == {"Peak Energy House": ["One", "Two"], "Deep Cuts": ["Three"]}
    said = _shown(refused)
    assert f"row {first}" in said and f"row {second}" in said
    assert _held(cfg, first) == {} and _held(cfg, second) == {}


def test_an_account_it_cannot_read_lands_every_twin_in_the_year_folder_and_says_so(
        native_library, silence):
    cfg, _root_id = native_library
    toolbox = _make(cfg, "TOOLBOX", folder=True)
    acted, refused = _land_two(cfg, silence)
    assert _twins(cfg) == {"Peak Energy House": ["One", "Two"], "Deep Cuts": ["Three"]}
    assert _held(cfg, toolbox) == {}
    assert land_cli.TWINS_HOMES_UNREAD in _codes(acted)
    assert _shown(refused) == f"{FOLDER} / Peak Energy House; {FOLDER} / Deep Cuts"


def test_a_second_toolbox_made_after_the_gate_refuses_and_writes_nothing(
        native_library, silence, monkeypatch):
    cfg, root_id = native_library
    toolbox = _make(cfg, "TOOLBOX", folder=True)
    _account(monkeypatch, **{PEAK: "TOOLBOX"})
    swept(cfg, {PEAK: ("Peak Energy House", ("One",))})
    staged = _stage(cfg, silence, "One")
    run_id = _answered(_land())[1]
    _make(cfg, "TOOLBOX", folder=True)
    code, acted = drive(["--run", run_id, *_land()])
    assert code != int(ExitCode.OK), acted
    assert acted["cause"]["reason"] == "decision-stale", acted["cause"]
    assert staged.exists(), "the file moved under a plan that was stale"
    assert _held(cfg, toolbox) == {}
    assert pairs.PairStore(cfg).all() == {}


def test_a_home_already_holding_the_twins_name_lands_it_in_the_year_folder_and_says_why(
        native_library, silence, monkeypatch):
    cfg, _root_id = native_library
    toolbox = _make(cfg, "TOOLBOX", folder=True)
    _make(cfg, "Peak Energy House", parent=toolbox)
    _account(monkeypatch, **{PEAK: "TOOLBOX", DEEP: "2026"})
    _acted, refused = _land_two(cfg, silence)
    assert _twins(cfg) == {"Peak Energy House": ["One", "Two"], "Deep Cuts": ["Three"]}
    assert _held(cfg, toolbox) == {"Peak Energy House": []}
    assert _shown(refused) == (
        f"{FOLDER} / Peak Energy House ('TOOLBOX' already holds a playlist named "
        f"'Peak Energy House'); {FOLDER} / Deep Cuts"
    )
    assert pairs.PairStore(cfg).get(PEAK) is not None
