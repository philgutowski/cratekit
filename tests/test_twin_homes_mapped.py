"""U1204: a twin lives in the folder its account folder is mapped to, ``GUEST / Guest Inbox``.

``outbound.twin_homes`` names two account folders and the rekordbox top folder
their twins sit under, neither made in rekordbox yet. ``crate sync twins``
makes them once and moves the twins in, a twin follows its account playlist
from one to the other, and a twin a person put elsewhere stays. The setting
empty is U1133's own suites. Nothing here is real (D1).
"""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType

import pytest

from cratekit.core import config
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_cli, twins, twins_cli
from tests import outbound_fakes
from tests._sync_builders import exited, failed, pair_decide
from tests.cli_drive import drive
from tests.test_sync_twins import (
    VERB,
    World,
    _codes,
    _tables,
    remote,
    sync_pair,
)
from tests.test_sync_twins import _less_work as _less_work  # noqa: PLC0414
from tests.test_sync_twins import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_sync_twins import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_sync_twins import cfg as cfg  # noqa: PLC0414
from tests.test_sync_twins import db as db  # noqa: PLC0414
from tests.test_sync_twins import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_sync_twins import library as library  # noqa: PLC0414
from tests.test_sync_twins import world as world  # noqa: PLC0414
from tests.test_twin_homes_move import YEAR, _by_jobs, _owned_job, _parent
from tests.test_twin_homes_move import pinned_day as pinned_day  # noqa: PLC0414 - autouse

INBOX, DRAFTS, TOP = "Guest Inbox", "Guest Drafts", "GUEST"
HOMES = {INBOX: TOP, DRAFTS: TOP}
F_INBOX, F_DRAFTS = "fold-inbox", "fold-drafts"
MOVES = [*VERB, "--moves"]


def _set(cfg, monkeypatch, homes: dict[str, str]):
    """The configuration with ``outbound.twin_homes`` set, as every verb loads it."""
    moved = replace(cfg, outbound=replace(cfg.outbound, twin_homes=MappingProxyType(homes)))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: moved)
    return moved


@pytest.fixture
def mapped(world, cfg, monkeypatch):
    """The account holding both mapped folders, the setting naming them."""
    world.account.folder_names.update({F_INBOX: INBOX, F_DRAFTS: DRAFTS})
    return _set(cfg, monkeypatch, HOMES)


def _twin(w: World, cfg, key: str, name: str, rows: list[str], folder: str, *, parent: str = "") -> str:
    """A landed twin, paired, in ``parent`` or the year folder, its account playlist in ``folder``."""
    year = parent or next(iter(w.folder()), "") or w.make(YEAR, folder=True)
    made = w.make(name, parent=year)
    w.rekordbox_add(made, *rows)
    pairs.PairStore(cfg).mark(key, made, name=name, twin=True, on_hold={})
    w.playlist(key, name, [remote(one) for one in rows], folder=folder)
    return made


def _decide(asked: dict, verb: list[str]):
    """The gate answered as the session, then the verb run again under its run."""
    exited(pair_decide([asked["run_id"], twins_cli.APPROVE_GATE, "approve", "--actor", "session"]))
    return drive(["--run", asked["run_id"], *verb])


def _tree(w: World, parent: str = "root") -> dict[str, str]:
    """The live nodes directly in ``parent``, name to row; a name held twice fails."""
    found = w.sql(
        "SELECT Name, ID FROM djmdPlaylist WHERE ParentID = ? AND COALESCE(rb_local_deleted, 0) = 0",
        parent,
    )
    assert len({name for name, _row in found}) == len(found), found
    return {str(name): str(row) for name, row in found}


def _applied(verb: list[str] = VERB) -> dict:
    """The plan refused unrehearsed, rehearsed on a copy, then approved and applied."""
    asked = exited(drive(verb), ExitCode.DECISION_REQUIRED)
    assert failed(_decide(asked, verb))["cause"]["reason"] == "rehearsal-required"
    exited(drive([*verb, "--rehearse"]))
    asked = exited(drive(verb), ExitCode.DECISION_REQUIRED)
    assert asked["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"
    return exited(_decide(asked, verb))


def _said(envelope: dict, code: str) -> str:
    return next(one["message"] for one in envelope["warnings"] if one["code"] == code)


# The brief's scenarios


def test_six_landed_twins_move_into_two_folders_made_under_one_top_folder(world, mapped):
    made = {
        f"acc-{n}": _twin(world, mapped, f"acc-{n}", f"Mix {n}", rows, folder)
        for n, rows, folder in (
            (1, ["3", "1", "2"], F_INBOX), (2, ["2"], F_DRAFTS), (3, ["5", "4"], F_DRAFTS),
            (4, ["1"], F_DRAFTS), (5, ["6", "1"], F_DRAFTS), (6, ["7"], F_DRAFTS),
        )
    }
    held = {key: world.held(row) for key, row in made.items()}
    ids = {key: one.rekordbox_id for key, one in pairs.PairStore(mapped).all().items()}
    (year,) = world.folder()
    asked = exited(drive(MOVES), ExitCode.DECISION_REQUIRED)
    shown = asked["cause"]["detail"]["shown"]
    assert shown["folders to make"] == "GUEST; GUEST / Guest Inbox; GUEST / Guest Drafts"
    assert shown["moves"].startswith(f"{YEAR} / Mix 1 to GUEST / Guest Inbox / Mix 1; ")
    # THREE FOLDERS MADE AND SIX TWINS MOVED.
    assert shown["plan writes"] == {"adds": 3, "changes": 6}
    assert failed(_decide(asked, MOVES))["cause"]["reason"] == "rehearsal-required"
    assert set(_tree(world, year).values()) == set(made.values()), "an unrehearsed move applied"
    rehearsed = exited(drive([*MOVES, "--rehearse"]))
    assert rehearsed["data"]["totals"]["rehearsal"]["moved"] == 6
    assert "crate sync twins --moves to make them" in _said(rehearsed, twins_cli.REHEARSED)
    assert TOP not in _tree(world), "the rehearsal made a folder in the library"

    done = exited(_decide(exited(drive(MOVES), ExitCode.DECISION_REQUIRED), MOVES))
    assert done["data"]["totals"]["folders_made"] == 3 and done["data"]["totals"]["moved"] == 6
    inside = _tree(world, _tree(world)[TOP])
    assert sorted(inside) == [DRAFTS, INBOX]
    assert _tree(world, inside[INBOX]) == {"Mix 1": made["acc-1"]}
    assert _tree(world, inside[DRAFTS]) == {f"Mix {n}": made[f"acc-{n}"] for n in range(2, 7)}
    assert {key: world.held(row) for key, row in made.items()} == held
    after = pairs.PairStore(mapped).all()
    assert {key: one.rekordbox_id for key, one in after.items()} == ids
    assert all(one.twin for one in after.values())
    # A SECOND RUN PLANS NOTHING, by either command.
    for verb in (MOVES, VERB):
        assert _codes(exited(drive(verb))) == {twins_cli.NOTHING}


def test_two_twins_a_job_names_are_made_in_folders_made_once_in_one_commit(
    world, mapped, monkeypatch
):
    jobs = [
        _owned_job(world, mapped, monkeypatch, key, folder)
        for key, folder in (("acc-a", F_INBOX), ("acc-b", F_DRAFTS), ("acc-c", F_INBOX))
    ]
    done = exited(_by_jobs(*(job.job_id for job in jobs)))
    assert done["data"]["totals"]["made"] == 3 and done["data"]["totals"]["folders_made"] == 3
    inside = _tree(world, _tree(world)[TOP])
    held = {key: one.rekordbox_id for key, one in pairs.PairStore(mapped).all().items()}
    assert _tree(world, inside[INBOX]) == {
        "Owned acc-a": held["acc-a"], "Owned acc-c": held["acc-c"]}
    assert _tree(world, inside[DRAFTS]) == {"Owned acc-b": held["acc-b"]}
    assert world.folder() == [], "a year folder was made for twins that have a home"


def test_a_twin_follows_its_account_playlist_between_two_mapped_folders(world, mapped):
    top = world.make(TOP, folder=True)
    inbox = world.make(INBOX, parent=top, folder=True)
    twin = _twin(world, mapped, "acc-1", "Mix 1", ["3", "1", "2"], F_INBOX, parent=inbox)
    assert twins_cli.NOTHING in _codes(exited(drive(MOVES)))
    world.account.placed["acc-1"] = F_DRAFTS
    done = _applied(MOVES)
    assert "GUEST / Guest Inbox / Mix 1 to GUEST / Guest Drafts / Mix 1" in _said(
        done, twins_cli.MOVED)
    drafts = _tree(world, top)[DRAFTS]
    assert _parent(world, twin) == drafts and world.held(twin) == ["3", "1", "2"]
    assert pairs.PairStore(mapped).get("acc-1").rekordbox_id == twin
    assert _tree(world, inbox) == {}


def test_a_twin_moved_by_hand_to_any_other_folder_is_left_and_nothing_is_said(world, mapped):
    top = world.make(TOP, folder=True)
    deeper = world.make("Deeper", parent=world.make(INBOX, parent=top, folder=True), folder=True)
    elsewhere = world.make("Elsewhere", folder=True)
    seats = {
        "acc-1": elsewhere, "acc-2": top, "acc-3": deeper,
        # A FOLDER OF THE NAME UNDER ANOTHER TOP is not the mapped one.
        "acc-4": world.make(INBOX, parent=elsewhere, folder=True),
    }
    made = {key: _twin(world, mapped, key, f"Mix {key}", ["1"], F_DRAFTS, parent=seat)
            for key, seat in seats.items()}
    envelope = exited(drive(MOVES))
    assert _codes(envelope) == {twins_cli.NOTHING}
    assert {key: _parent(world, row) for key, row in made.items()} == seats


def test_two_top_folders_of_the_name_say_nothing_of_a_twin_under_another_top(world, mapped):
    world.make(TOP, folder=True)
    world.make(TOP, folder=True)
    seat = world.make(INBOX, parent=world.make("Elsewhere", folder=True), folder=True)
    twin = _twin(world, mapped, "acc-1", "Mix 1", ["1"], F_DRAFTS, parent=seat)
    assert _codes(exited(drive(MOVES))) == {twins_cli.NOTHING}
    assert _parent(world, twin) == seat


def test_a_mapped_twin_whose_playlist_goes_to_a_folder_no_setting_maps_stays(world, mapped):
    top = world.make(TOP, folder=True)
    inbox = world.make(INBOX, parent=top, folder=True)
    twin = _twin(world, mapped, "acc-1", "Mix 1", ["1"], F_INBOX, parent=inbox)
    # NOT EVEN ONE REKORDBOX'S ROOT NAMES, which homes a twin in its year folder.
    world.make("TOOLBOX", folder=True)
    world.account.folder_names["f-tool"] = "TOOLBOX"
    world.account.placed["acc-1"] = "f-tool"
    assert _codes(exited(drive(MOVES))) == {twins_cli.NOTHING}
    assert _parent(world, twin) == inbox


def test_after_the_move_a_sync_carries_both_sides_and_makes_nothing_on_the_account(world, mapped):
    twin = _twin(world, mapped, "acc-1", "Mix 1", ["3", "1", "2"], F_INBOX)
    exited(sync_pair())
    _applied(MOVES)
    world.account.playlists["acc-1"].append("t4")
    world.rekordbox_remove(twin, "1")
    folders = dict(world.account.folder_names)
    exited(sync_pair())
    assert world.held(twin) == ["3", "2", "4"]
    assert world.account.playlists["acc-1"] == ["t3", "t2", "t4"]
    assert world.account.created == [] and world.account.folder_names == folders
    assert sorted(pairs.PairStore(mapped).all()) == ["acc-1"]


def test_an_unpaired_playlist_under_the_mapped_top_is_listed_and_never_made(world, mapped):
    top = world.make(TOP, folder=True)
    world.rekordbox_add(world.make("By Hand", parent=top), "1")
    world.rekordbox_add(world.make("Beside", parent=world.make(INBOX, parent=top, folder=True)), "2")
    envelope = exited(sync_pair())
    said = _said(envelope, pair_cli.NOT_DISCOVERED)
    assert "outbound.twin_homes" in said and "By Hand" in said and "Beside" in said
    assert world.account.created == [] and TOP not in world.account.folder_names.values()


def test_no_account_playlist_is_made_as_a_pair_under_the_top_or_beside_the_mapped_home(
    world, mapped, monkeypatch
):
    """The other way: an account root folder of the mapped folder's or the top's name."""
    _set(mapped, monkeypatch, {})
    for name in (INBOX, TOP):
        world.rekordbox_add(world.make("Old", parent=world.make(name, folder=True)), "1")
    exited(sync_pair())
    _set(mapped, monkeypatch, HOMES)
    for name in (INBOX, TOP):
        folder = next(one for one, text in world.account.folders().items() if text == name)
        world.playlist(f"new-{folder}", f"{name} New", [remote("2")], folder=folder)
    said = _said(exited(sync_pair()), pair_cli.NOT_BROUGHT)
    assert "comes to rekordbox as a twin" in said
    assert "'GUEST' is a folder outbound.twin_homes keeps twins in" in said
    for name in (INBOX, TOP):
        assert set(_tree(world, _tree(world)[name])) == {"Old"}


def test_the_mapping_wins_over_a_root_folder_of_the_account_folders_own_name(world, mapped):
    plain = world.make(INBOX, folder=True)
    twin = _twin(world, mapped, "acc-1", "Mix 1", ["1"], F_INBOX)
    _applied(MOVES)
    assert _tree(world, plain) == {}
    assert _parent(world, twin) == _tree(world, _tree(world)[TOP])[INBOX]


def test_an_unmapped_folder_keeps_the_same_name_rule_beside_the_mapping(world, mapped):
    toolbox = world.make("TOOLBOX", folder=True)
    world.account.folder_names["f-tool"] = "TOOLBOX"
    twin = _twin(world, mapped, "acc-1", "Mix 1", ["1"], "f-tool")
    _applied(MOVES)
    assert _parent(world, twin) == toolbox and TOP not in _tree(world)


def test_moves_makes_no_twin_and_takes_no_job(world, mapped):
    world.playlist("acc-new", "DOWNLOADED New One", ["t1"])
    envelope = exited(drive(MOVES))
    assert "no twin is to move to its home" in _said(envelope, twins_cli.NOTHING)
    assert envelope["data"]["totals"]["twins"] == 0
    assert drive([*MOVES, "--job", "any"])[0] == int(ExitCode.USAGE)


# Each refusal, the twin left in its year folder and the reason said


def _left(w: World, cfg, *, folder: str = F_INBOX) -> str:
    """A twin in its year folder that cannot move, and why the screen says so."""
    twin = _twin(w, cfg, "acc-1", "Mix 1", ["1"], folder)
    envelope = exited(drive(MOVES))
    assert _codes(envelope) == {twins_cli.NOTHING, twins_cli.UNMOVED}
    assert _parent(w, twin) == w.folder()[0]
    return _said(envelope, twins_cli.UNMOVED)


def test_two_top_folders_of_the_name_refuse_the_home_and_name_both_rows(world, mapped):
    rows = [world.make(TOP, folder=True), world.make(TOP, folder=True)]
    said = _left(world, mapped)
    assert "rekordbox's root holds 2 nodes" in said and all(f"row {one}" in said for one in rows)


def test_two_inner_folders_of_the_name_refuse_the_home_and_name_both_rows(world, mapped):
    top = world.make(TOP, folder=True)
    rows = [world.make(INBOX, parent=top, folder=True), world.make(INBOX, parent=top, folder=True)]
    said = _left(world, mapped)
    assert "rekordbox's 'GUEST' holds 2 nodes" in said and all(f"row {one}" in said for one in rows)


def test_a_home_already_holding_the_name_leaves_the_twin_and_says_which(world, mapped):
    inner = world.make(INBOX, parent=world.make(TOP, folder=True), folder=True)
    world.make("Mix 1", parent=inner)
    assert "'GUEST / Guest Inbox' already holds a playlist named 'Mix 1'" in _left(world, mapped)


def test_a_playlist_of_either_name_is_no_folder(world, mapped):
    world.make(INBOX, parent=world.make(TOP, folder=True))
    assert "'Guest Inbox' in 'GUEST' is a playlist, not a folder" in _left(world, mapped)


@pytest.mark.parametrize(
    ("top", "why"),
    [
        ("INBOX", "one of Cratekit's trees"),
        ("Custom Playlists 2025", "a twins' folder"),
        ("DEADCA7", "another app's folder"),
        ("GIG READY", "a keep folder"),
    ],
)
@pytest.mark.parametrize("held", [True, False])
def test_a_top_that_is_never_a_home_is_refused_held_or_not_yet_made(
    world, cfg, monkeypatch, top, why, held
):
    world.account.folder_names[F_INBOX] = INBOX
    moved = _set(cfg, monkeypatch, {INBOX: top})
    moved = replace(moved, library=replace(moved.library, keep_folders=("GIG READY",)))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: moved)
    if held:
        world.make(top, folder=True)
    before = _tree(world)
    assert why in _left(world, moved)
    assert set(_tree(world)) - set(before) == {YEAR}, "a folder was made for a refused home"


def test_a_top_the_registry_records_or_that_holds_the_favourites_is_refused(world):
    top = world.make(TOP, folder=True)
    inner = world.make(INBOX, parent=top, folder=True)

    def home(shut: twins.Shut):
        with world.opened() as handle:
            return twins.home_of(handle, INBOX, shut=shut, year=2026, mapped=(INBOX, TOP))

    assert home(twins.Shut())[0].folder_id == inner
    for one in (top, inner):
        folder, why = home(twins.Shut(roots=frozenset({one})))
        assert folder is None and "one of Cratekit's trees" in why
    world.make("All Favorites", parent=top)
    folder, why = home(twins.Shut(favorites="All Favorites"))
    assert folder is None and "holds the favourites" in why
    world.write("UPDATE djmdPlaylist SET ParentID = ? WHERE Name = 'All Favorites'", inner)
    folder, why = home(twins.Shut(favorites="All Favorites"))
    assert folder is None and "'GUEST / Guest Inbox' holds the favourites" in why


def test_a_name_an_invisible_mark_hides_in_is_never_made(world):
    def why(name: str, top: str) -> str:
        with world.opened() as handle:
            folder, said = twins.home_of(
                handle, INBOX, year=2026, mapped=(name, top),
                shut=twins.Shut(keep=("WIP",), names=frozenset({"INBOX"})))
        assert folder is None
        return said

    assert "one invisible mark from 'WIP'" in why(INBOX, "WIP\u200b")
    assert "one invisible mark from 'INBOX'" in why(INBOX, "IN\u200bBOX")
    assert "a name nothing shows" in why(INBOX, "\u200b")
    assert "a name nothing shows" in why("\u200b", TOP)


def test_a_mapped_folder_the_account_does_not_hold_is_named_and_its_twins_stay(world, mapped):
    twin = _twin(world, mapped, "acc-1", "Mix 1", ["1"], F_INBOX)
    world.account.folder_names[F_INBOX] = "Guest Inbox renamed"
    envelope = exited(drive(MOVES))
    assert _codes(envelope) == {twins_cli.NOTHING, twins_cli.ABSENT}
    said = _said(envelope, twins_cli.ABSENT)
    assert "'Guest Inbox'" in said and "'Guest Drafts'" not in said
    assert _parent(world, twin) == world.folder()[0]


def test_a_missing_mapped_folder_is_named_on_the_gate_of_the_other_ones_move(world, mapped):
    _twin(world, mapped, "acc-1", "Mix 1", ["1"], F_DRAFTS)
    del world.account.folder_names[F_INBOX]
    shown = exited(drive(MOVES), ExitCode.DECISION_REQUIRED)["cause"]["detail"]["shown"]
    assert "'Guest Inbox'" in shown["not on the account"]


def test_a_missing_mapped_folder_is_named_on_the_gate_of_a_jobs_twin(world, mapped, monkeypatch):
    del world.account.folder_names[F_DRAFTS]
    job = _owned_job(world, mapped, monkeypatch, "acc-own", F_INBOX)
    asked = exited(drive([*VERB, "--job", job.job_id]), ExitCode.DECISION_REQUIRED)
    assert "'Guest Drafts'" in asked["cause"]["detail"]["shown"]["not on the account"]


def test_an_account_that_cannot_be_read_moves_nothing(world, mapped, monkeypatch):
    twin = _twin(world, mapped, "acc-1", "Mix 1", ["1"], F_INBOX)
    from cratekit.core.cause import refuse

    def unread(_cfg):
        raise refuse("auth-failed", "no stored session", origin=("test",))

    monkeypatch.setattr(account_module, "resolve", unread)
    assert failed(drive(MOVES))["cause"]["reason"] == "auth-failed"
    assert _parent(world, twin) == world.folder()[0] and TOP not in _tree(world)


def test_a_twin_in_one_of_two_mapped_homes_of_one_name_stays_and_says_so(world, mapped):
    top = world.make(TOP, folder=True)
    first = world.make(INBOX, parent=top, folder=True)
    world.make(INBOX, parent=top, folder=True)
    twin = _twin(world, mapped, "acc-1", "Mix 1", ["1"], F_DRAFTS, parent=first)
    envelope = exited(drive(MOVES))
    said = _said(envelope, twins_cli.UNMOVED)
    assert said.startswith("1 twin(s) stay where they are") and "holds 2 nodes" in said
    assert _parent(world, twin) == first


# A write whose plan moved since is stale, and nothing is made


def _stale(w: World, plan) -> None:
    before = w.sql("SELECT ID, ParentID, Name FROM djmdPlaylist ORDER BY ID")
    with pytest.raises(CratekitError) as refused:
        twins_cli.written(w.cfg, plan)
    assert refused.value.cause.reason == "decision-stale"
    assert w.sql("SELECT ID, ParentID, Name FROM djmdPlaylist ORDER BY ID") == before


def test_a_top_or_inner_folder_made_after_the_plan_refuses_as_stale(world, mapped):
    _twin(world, mapped, "acc-1", "Mix 1", ["1"], F_INBOX)
    plan = twins_cli.planned(mapped)
    top = world.make(TOP, folder=True)
    _stale(world, plan)
    plan = twins_cli.planned(mapped)
    world.make(INBOX, parent=top, folder=True)
    _stale(world, plan)


def test_a_mapped_twin_moved_or_changed_after_the_plan_refuses_as_stale(world, mapped):
    top = world.make(TOP, folder=True)
    inbox = world.make(INBOX, parent=top, folder=True)
    twin = _twin(world, mapped, "acc-1", "Mix 1", ["1"], F_DRAFTS, parent=inbox)
    plan = twins_cli.planned(mapped)
    world.write("UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", top, twin)
    _stale(world, plan)
    world.write("UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", inbox, twin)
    # THE WHOLE FOLDER MOVED under another top is another place too.
    elsewhere = world.make("Elsewhere", folder=True)
    world.write("UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", elsewhere, inbox)
    _stale(world, plan)
    world.write("UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", top, inbox)
    world.rekordbox_add(twin, "4")
    _stale(world, plan)


def test_a_moved_or_made_twin_that_reads_back_outside_the_folder_made_is_refused(world, mapped):
    _twin(world, mapped, "acc-1", "Mix 1", ["1"], F_INBOX)
    plan = twins_cli.planned(mapped)
    done = twins_cli.written(mapped, plan)
    twins.assert_read_back(plan, done)
    (moved,) = done.moved
    for wrong in (
        replace(done, moved=(replace(moved, parent_id=_tree(world)[TOP]),)),
        replace(done, folder_rows={}),
    ):
        with pytest.raises(CratekitError) as refused:
            twins.assert_read_back(plan, wrong)
        assert refused.value.cause.reason == "session-committed-unverified"


# The account read, the digest and the SQL confinement


def test_the_account_read_lists_a_mapped_folder_rekordbox_does_not_name_and_says_which_is_absent():
    account = outbound_fakes.FakeAccount({})
    account.folder_names.update({"f-in": " Guest Inbox ", "f-year": "2026", "f-else": "Elsewhere"})
    account.placed.update({"p-a": "f-in", "p-b": "f-year", "p-c": "f-else"})
    found = twins.places(account, set(), ["p-a", "p-b", "p-c"], HOMES)
    assert dict(found.by_account) == {"p-a": " Guest Inbox "}
    assert found.absent == (DRAFTS,)
    assert found.entry(" Guest Inbox ") == (INBOX, TOP) and found.entry("guest inbox") is None
    # WITH NO TWIN TO PLACE the folders are still checked, and no playlist is listed.
    account.folder_playlists = None  # type: ignore[assignment]
    assert twins.places(account, set(), [], HOMES).absent == (DRAFTS,)


def test_a_folder_no_setting_maps_digests_as_it_did():
    assert twins.Folder(year="2026", name="TOOLBOX", folder_id="7", account_folder="TOOLBOX").identity() == {
        "year": "2026", "name": "TOOLBOX", "folder_id": "7", "why": "", "account_folder": "TOOLBOX"}
    assert twins.Folder(year="2026", name=YEAR).identity() == {
        "year": "2026", "name": YEAR, "folder_id": "", "why": ""}
    assert twins.Folder(year="2026", name=YEAR).key == f"new:{YEAR}"
    # TWO MAPPED HOMES A SLASH COULD CONFUSE are two folders.
    assert (twins.Folder(year="", name="C", top="A / B").key
            != twins.Folder(year="", name="B / C", top="A").key)


BEFORE = _tables(
    {
        "20": ("20", YEAR, "root", 1, 1, 0),
        "21": ("21", "Mix 1", "20", 0, 1, 0),
        "40": ("40", "Mine", "root", 1, 2, 0),
        "41": ("41", "Kept By Hand", "40", 0, 1, 0),
    },
    {"m1": ("m1", "21", "1", 0)},
)
FOLDERS = {"50": TOP, "51": INBOX}


def _violations(folders=FOLDERS, inside=None, **rows) -> list[str]:
    playlists = {
        **BEFORE.playlists, "50": ("50", TOP, "root", 1, 3, 0), "51": ("51", INBOX, "50", 1, 1, 0),
        "21": ("21", "Mix 1", "51", 0, 1, 0), **rows,
    }
    return twins.addition_violations(
        BEFORE, _tables(playlists, dict(BEFORE.memberships)), folders=folders, playlists={},
        moved={"21": "51"}, inside={"51": "50"} if inside is None else inside,
    )


def test_the_confinement_admits_the_two_folder_rows_and_the_move():
    assert _violations() == []


@pytest.mark.parametrize(
    "rows",
    [
        {"51": ("51", INBOX, "root", 1, 4, 0)},
        {"51": ("51", INBOX, "40", 1, 1, 0)},
        {"51": ("51", "Other", "50", 1, 1, 0)},
        {"51": ("51", INBOX, "50", 0, 1, 0)},
        {"51": ("51", INBOX, "50", 1, 1, 1)},
        {"50": ("50", TOP, "40", 1, 3, 0)},
        {"52": ("52", "Unplanned", "50", 1, 2, 0)},
        {"41": ("41", "Kept By Hand", "40", 0, 2, 0)},
    ],
)
def test_the_confinement_refuses_any_other_row_beside_them(rows):
    assert _violations(**rows)


def test_an_inner_folder_no_plan_places_is_no_top_level_folder():
    assert _violations(inside={})


def test_a_folder_made_in_a_top_that_was_there_admits_no_change_at_the_root():
    before = _tables({**BEFORE.playlists, "50": ("50", TOP, "root", 1, 3, 0)}, dict(BEFORE.memberships))

    def said(**rows):
        after = _tables(
            {**before.playlists, "51": ("51", INBOX, "50", 1, 1, 0),
             "21": ("21", "Mix 1", "51", 0, 1, 0), **rows}, dict(BEFORE.memberships))
        return twins.addition_violations(
            before, after, folders={"51": INBOX}, playlists={}, moved={"21": "51"},
            inside={"51": "50"})

    assert said() == []
    assert said(**{"40": ("40", "Mine", "root", 1, 9, 0)})


# The setting


def test_the_setting_is_a_table_of_names_and_says_why_when_it_is_not(library):
    from tests.test_rebuild import valid_data

    empty = config.from_dict(valid_data(library))
    assert dict(empty.outbound.twin_homes) == {}
    assert "twin_homes" not in empty.to_toml_dict().get("outbound", {}), "the fingerprint moved"
    read = config.from_dict(valid_data(library, outbound={"twin_homes": {" Guest Inbox ": "GUEST "}}))
    assert dict(read.outbound.twin_homes) == {INBOX: TOP}
    assert read.to_toml_dict()["outbound"]["twin_homes"] == {INBOX: TOP}
    for value, why in (
        ("GUEST", "must be a table"), ([INBOX], "must be a table"),
        ({INBOX: ""}, "must be a table"), ({"  ": TOP}, "must be a table"),
        ({INBOX: 3}, "must be a table"),
        ({INBOX: TOP, f"{INBOX} ": "OTHER"}, "more than once"), ({"2026": TOP}, "a year folder"),
    ):
        problems = config.validate(valid_data(library, outbound={"twin_homes": value}))
        assert [one for one in problems if config.TWIN_HOMES_KEY in one and why in one], (value, problems)
