"""U1219: the twin of a playlist whose name starts with a mapped word lives in the folder it names.

``outbound.twin_name_homes`` maps ``guest`` to rekordbox's top folder ``GUEST``,
so ``guest_12`` has its twin directly in there, whichever account folder lists
it. The setting empty is U1133's and U1204's own suites. Nothing here is real (D1).
"""

from __future__ import annotations

from dataclasses import replace
from types import MappingProxyType

import pytest

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import account as account_module
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_cli, pair_model, twins, twins_cli
from tests._sync_builders import exited, failed, pair_decide
from tests.cli_drive import drive
from tests.test_sync_twins import VERB, World, _codes, backfill, remote, sync_pair
from tests.test_sync_twins import _less_work as _less_work  # noqa: PLC0414
from tests.test_sync_twins import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_sync_twins import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_sync_twins import cfg as cfg  # noqa: PLC0414
from tests.test_sync_twins import db as db  # noqa: PLC0414
from tests.test_sync_twins import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_sync_twins import library as library  # noqa: PLC0414
from tests.test_sync_twins import world as world  # noqa: PLC0414
from tests.test_twin_homes_mapped import (
    DRAFTS,
    F_DRAFTS,
    F_INBOX,
    HOMES,
    INBOX,
    MOVES,
    TOP,
    _applied,
    _said,
    _stale,
    _tree,
    _twin,
)
from tests.test_twin_homes_move import YEAR, _by_jobs, _owned_job, _parent
from tests.test_twin_homes_move import pinned_day as pinned_day  # noqa: PLC0414 - autouse

WORDS = {"guest": TOP}
LAST = twins.folder_name(2025)


def _set(cfg, monkeypatch, words=WORDS, homes=None, **library):
    """The configuration with both twins' settings, as every verb loads it."""
    moved = replace(cfg, outbound=replace(
        cfg.outbound, twin_name_homes=MappingProxyType(dict(words)),
        twin_homes=MappingProxyType(dict(homes or {}))))
    if library:
        moved = replace(moved, library=replace(moved.library, **library))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: moved)
    return moved


@pytest.fixture
def worded(world, cfg, monkeypatch):
    """The word mapped, and no account folder."""
    return _set(cfg, monkeypatch)


@pytest.fixture
def both(world, cfg, monkeypatch):
    """The word mapped beside the two account folders of U1204, which the account holds."""
    world.account.folder_names.update({F_INBOX: INBOX, F_DRAFTS: DRAFTS})
    return _set(cfg, monkeypatch, homes=HOMES)


# The match


@pytest.mark.parametrize(
    ("name", "word"),
    [
        ("Guest_10_27_26", "guest"), ("guest tasha blank", "guest"), ("guest_12/7/26", "guest"),
        ("GUEST", "guest"), ("guest9", "guest"), ("DOWNLOADED Guest_10", "guest"),
        ("Guesthouse nights", ""), ("Guest\u00e9 nights", ""), ("my guest", ""), ("", ""),
        ("gues", ""),
    ],
)
def test_a_name_starts_with_the_word_when_no_letter_follows_it(name, word):
    assert twins.word_of(WORDS, name) == word


def test_of_two_words_that_start_a_name_the_longer_wins_whatever_their_order():
    for words in ({"guest": "A", "Guest Mix": "B"}, {"Guest Mix": "B", "guest": "A"}):
        assert twins.word_of(words, "guest mix 9") == "Guest Mix"
        assert twins.word_of(words, "guest_9") == "guest"
    # AN ACCENT WRITTEN AS ITS OWN MARK is the letter it makes.
    assert twins.word_of({"caf\u00e9": "C"}, "Cafe\u0301 1") == "caf\u00e9"


# The moves


def test_twins_move_from_two_years_into_the_folder_made_once_keeping_everything(world, worded):
    last = world.make(LAST, folder=True)
    made = {
        "acc-1": _twin(world, worded, "acc-1", "Guest_10_27_26", ["3", "1", "2"], "fold-2026",
                       parent=world.make(YEAR, folder=True)),
        "acc-2": _twin(world, worded, "acc-2", "guest warm up", ["2"], "", parent=last),
        "acc-3": _twin(world, worded, "acc-3", "Guesthouse nights", ["1"], "", parent=last),
    }
    held = {key: world.held(row) for key, row in made.items()}
    asked = exited(drive(MOVES), ExitCode.DECISION_REQUIRED)
    shown = asked["cause"]["detail"]["shown"]
    assert shown["folders to make"] == TOP
    assert shown["moves"] == (
        f"{YEAR} / Guest_10_27_26 to GUEST / Guest_10_27_26; {LAST} / guest warm up to GUEST / guest warm up")
    assert shown["plan writes"] == {"adds": 1, "changes": 2}
    done = _applied(MOVES)
    assert done["data"]["totals"]["moved"] == 2 and done["data"]["totals"]["folders_made"] == 1
    assert _tree(world, _tree(world)[TOP]) == {
        "Guest_10_27_26": made["acc-1"], "guest warm up": made["acc-2"]}
    assert _parent(world, made["acc-3"]) == last, "a name the word does not start was moved"
    assert {key: world.held(row) for key, row in made.items()} == held
    after = pairs.PairStore(worded).all()
    assert {key: one.rekordbox_id for key, one in after.items()} == made
    assert all(one.twin for one in after.values())
    for verb in (MOVES, VERB):
        assert _codes(exited(drive(verb))) == {twins_cli.NOTHING}


def test_the_accounts_name_now_decides_and_not_the_one_the_twin_was_made_with(world, worded):
    away = _twin(world, worded, "acc-1", "guest_1", ["1"], "")
    here = _twin(world, worded, "acc-2", "Mix 2", ["2"], "")
    for one in world.catalogue.account:
        one_name = {"acc-1": "Solo 1", "acc-2": "guest_2"}[one.playlist_id]
        world.catalogue.account[world.catalogue.account.index(one)] = replace(one, name=one_name)
    _applied(MOVES)
    assert _parent(world, away) == world.folder()[0]
    assert _tree(world, _tree(world)[TOP]) == {"Mix 2": here}, "the twin was renamed or not moved"


def test_the_word_wins_over_the_account_folders_own_name(world, worded):
    toolbox = world.make("TOOLBOX", folder=True)
    world.account.folder_names["f-tool"] = "TOOLBOX"
    twin = _twin(world, worded, "acc-1", "guest_1", ["1"], "f-tool")
    plain = _twin(world, worded, "acc-2", "Mix 2", ["1"], "f-tool")
    _applied(MOVES)
    assert _parent(world, twin) == _tree(world)[TOP] and _parent(world, plain) == toolbox


def test_a_mapped_folder_wins_and_one_top_folder_is_made_for_both(world, both):
    inner = _twin(world, both, "acc-1", "guest_1", ["3", "1"], F_INBOX)
    direct = _twin(world, both, "acc-2", "guest_2", ["2"], "")
    done = _applied(MOVES)
    assert done["data"]["totals"]["folders_made"] == 2
    inside = _tree(world, _tree(world)[TOP])
    assert set(inside) == {INBOX, "guest_2"} and inside["guest_2"] == direct
    assert _tree(world, inside[INBOX]) == {"guest_1": inner}
    assert _codes(exited(drive(MOVES))) == {twins_cli.NOTHING}


def test_a_twin_in_the_top_folder_moves_on_when_its_playlist_goes_into_a_mapped_one(world, both):
    top = world.make(TOP, folder=True)
    twin = _twin(world, both, "acc-1", "guest_1", ["3", "1"], "", parent=top)
    # RENAMED ON THE ACCOUNT SINCE, it is still the twin the word put there.
    old = _twin(world, both, "acc-2", "guest_2", ["2"], F_DRAFTS, parent=top)
    world.catalogue.account[-1] = replace(world.catalogue.account[-1], name="Solo 2")
    world.account.placed["acc-1"] = F_INBOX
    done = _applied(MOVES)
    assert "GUEST / guest_1 to GUEST / Guest Inbox / guest_1" in _said(done, twins_cli.MOVED)
    inside = _tree(world, top)
    assert set(inside) == {INBOX, DRAFTS}
    assert _parent(world, twin) == inside[INBOX] and world.held(twin) == ["3", "1"]
    assert _parent(world, old) == inside[DRAFTS]
    # AND NOT BACK when it leaves the mapped folder, as U1204 has it.
    world.account.placed["acc-1"] = "fold-2026"
    assert _codes(exited(drive(MOVES))) == {twins_cli.NOTHING}
    assert _parent(world, twin) == inside[INBOX]


def test_a_twin_a_person_moved_to_any_other_folder_stays_and_nothing_is_said(world, both):
    top = world.make(TOP, folder=True)
    keep = world.make("GIG READY", folder=True)
    seats = {
        "acc-1": (world.make("Elsewhere", folder=True), "guest_1", ""),
        "acc-2": (world.make("Deeper", parent=top, folder=True), "guest_2", F_INBOX),
        "acc-3": (keep, "guest_3", ""),
        # NO WORD PUT THIS ONE IN THE TOP FOLDER, so a person did.
        "acc-4": (top, "Mix 4", F_INBOX),
        "acc-5": (world.make("Other", folder=True), "guest_5", F_INBOX),
    }
    made = {key: _twin(world, both, key, name, ["1"], folder, parent=seat)
            for key, (seat, name, folder) in seats.items()}
    assert _codes(exited(drive(MOVES))) == {twins_cli.NOTHING}
    assert {key: _parent(world, row) for key, row in made.items()} == {
        key: seat for key, (seat, _name, _folder) in seats.items()}


def test_a_twin_in_a_removed_folder_of_the_name_stays(world, both):
    top = world.make(TOP, folder=True)
    twin = _twin(world, both, "acc-1", "guest_1", ["1"], F_INBOX, parent=top)
    world.write("UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", top)
    assert _codes(exited(drive(MOVES))) == {twins_cli.NOTHING}
    assert _parent(world, twin) == top


def test_a_match_no_pair_holds_is_left_and_listed_with_why(world, worded):
    year = world.make(LAST, folder=True)
    loose = world.make("guest loose", parent=year)
    world.rekordbox_add(loose, "1", "2")
    world.make("Mix loose", parent=year)
    by_hand = world.make("guest by hand", parent=year)
    pairs.PairStore(worded).mark("acc-h", by_hand, name="guest by hand")
    envelope = exited(drive(MOVES))
    assert _codes(envelope) == {twins_cli.NOTHING, twins_cli.UNMOVED}
    said = _said(envelope, twins_cli.UNMOVED)
    assert said.startswith("2 twin(s) stay in their year folder")
    assert f"{LAST} / guest loose: no pair holds it" in said
    assert f"{LAST} / guest by hand: its pair was made by hand" in said and "Mix loose" not in said
    (item,) = [one for one in envelope["data"]["items"] if one["id"] == loose]
    assert (item["action"], item["id"], item["to"], item["tracks"]) == (twins.LEFT, loose, TOP, 2)
    assert _parent(world, loose) == year and _parent(world, by_hand) == year


def test_a_playlist_two_folders_list_is_undecided_only_when_one_of_them_is_mapped(world, both):
    world.account.folder_names["f-tool"] = "TOOLBOX"
    world.make("TOOLBOX", folder=True)
    twin = _twin(world, both, "acc-1", "guest_1", ["1"], F_INBOX)
    free = _twin(world, both, "acc-2", "guest_2", ["1"], "f-tool")
    real = world.account.folder_playlists

    def twice(folder_id: str) -> dict[str, str]:
        extra = {"f-tool": {"acc-1": "guest_1"}, "f-shop": {"acc-2": "guest_2"}}
        return {**real(folder_id), **extra.get(folder_id, {})}

    world.account.folder_names["f-shop"] = "WORKSHOP"
    world.make("WORKSHOP", folder=True)
    world.account.folder_playlists = twice
    done = _applied(MOVES)
    assert "the account lists it in 2 folders" in _said(done, twins_cli.UNMOVED)
    assert _parent(world, twin) == world.folder()[0]
    assert _parent(world, free) == _tree(world)[TOP]


def test_a_twin_in_one_of_two_top_folders_of_the_name_stays_and_says_so(world, both):
    first = world.make(TOP, folder=True)
    # KNOWN BY ITS ACCOUNT NAME ALONE, since the twin keeps the name it was made with.
    twin = _twin(world, both, "acc-1", "Mix 1", ["1"], F_INBOX, parent=first)
    world.catalogue.account[-1] = replace(world.catalogue.account[-1], name="guest_1")
    world.make(TOP, folder=True)
    # ONE A PERSON MOVED ELSEWHERE is in neither, and goes unsaid.
    _twin(world, both, "acc-2", "guest_2", ["1"], F_INBOX, parent=world.make("Elsewhere", folder=True))
    said = _said(exited(drive(MOVES)), twins_cli.UNMOVED)
    assert said.startswith("1 twin(s) stay where they are") and "holds 2 nodes" in said
    assert _parent(world, twin) == first


# The twins made


def test_a_new_twin_is_made_in_the_folder_and_no_year_folder_for_it(world, worded):
    world.playlist("acc-new", "DOWNLOADED guest_9", ["t3", "t1"])
    world.playlist("acc-mix", "DOWNLOADED Mix 9", ["t2"])
    done = exited(backfill())
    assert done["data"]["totals"]["made"] == 2 and done["data"]["totals"]["folders_made"] == 2
    held = pairs.PairStore(worded).all()
    twin = held["acc-new"].rekordbox_id
    assert _tree(world, _tree(world)[TOP]) == {"guest_9": twin} and world.held(twin) == ["3", "1"]
    assert held["acc-new"].twin and _parent(world, held["acc-mix"].rekordbox_id) == world.folder()[0]
    assert _codes(exited(drive(VERB))) == {twins_cli.NOTHING}


def test_a_new_twin_of_a_mapped_folder_is_made_in_its_mapped_home(world, both):
    world.playlist("acc-new", "DOWNLOADED guest_9", ["t3"])
    real = world.account.folder_playlists
    # IN ITS YEAR FOLDER, where the backfill finds it, and in the mapped one.
    world.account.folder_playlists = lambda folder: {
        **real(folder), **({"acc-new": "guest_9"} if folder == F_INBOX else {})}
    exited(backfill())
    assert set(_tree(world, _tree(world)[TOP])) == {INBOX}


def test_a_twin_made_and_a_twin_moved_in_one_write_never_take_one_name(world, worded):
    moving = _twin(world, worded, "acc-1", "guest_9", ["1"], "")
    world.playlist("acc-new", "DOWNLOADED guest_9", ["t3"])
    done = exited(backfill())
    assert done["data"]["totals"]["made"] == 1 and "moved" not in done["data"]["totals"]
    assert "already holds a playlist named 'guest_9'" in _said(done, twins_cli.UNMOVED)
    assert _parent(world, moving) == world.folder()[0]
    assert _tree(world, _tree(world)[TOP]) == {"guest_9": pairs.PairStore(worded).get("acc-new").rekordbox_id}


def test_a_twin_a_job_names_is_made_in_the_folder(world, cfg, monkeypatch):
    moved = _set(cfg, monkeypatch, {"owned": TOP})
    top = world.make(TOP, folder=True)
    job = _owned_job(world, moved, monkeypatch, "acc-own", "")
    done = exited(_by_jobs(job.job_id))
    assert done["data"]["totals"]["made"] == 1 and done["data"]["totals"]["folders_made"] == 0
    assert _tree(world, top) == {"Owned acc-own": pairs.PairStore(moved).get("acc-own").rekordbox_id}
    assert world.folder() == []


@pytest.mark.parametrize("where", [YEAR, LAST, TOP])
def test_a_playlist_of_the_name_no_pair_holds_is_never_made_a_second_time(world, worded, where):
    """It may be the twin an interrupted run made, wherever the word or the year put it."""
    world.make("guest_9", parent=world.make(where, folder=True))
    world.playlist("acc-new", "DOWNLOADED guest_9", ["t3"])
    envelope = exited(drive(VERB))
    assert f"'{where}' already holds a playlist named 'guest_9' that no pair holds" in _said(
        envelope, twins_cli.LEFT)
    assert world.sql("SELECT COUNT(*) FROM djmdPlaylist WHERE Name = 'guest_9'") == [(1,)]
    assert "acc-new" not in pairs.PairStore(worded).all()


def test_one_no_pair_holds_is_not_doubled_in_a_mapped_folder_that_wins_over_the_word(world, both):
    world.make("guest_9", parent=world.make(LAST, folder=True))
    world.playlist("acc-new", "DOWNLOADED guest_9", ["t3"])
    real = world.account.folder_playlists
    world.account.folder_playlists = lambda folder: {
        **real(folder), **({"acc-new": "guest_9"} if folder == F_INBOX else {})}
    assert "that no pair holds, which may be its twin" in _said(exited(drive(VERB)), twins_cli.LEFT)


def test_only_a_live_playlist_directly_in_such_a_folder_leaves_a_matching_twin(world, worded):
    """Not a removed one, a folder of the name, or one in a folder named so further down."""
    year = world.make(LAST, folder=True)
    gone = world.make("guest_1", parent=year)
    world.write("UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", gone)
    world.make("guest_2", parent=year, folder=True)
    world.make("guest_3", parent=world.make(TOP, parent=world.make("Deeper", folder=True), folder=True))
    # NOR ONE NO WORD MATCHES, which is made as with no word mapped.
    world.make("Mix 4", parent=year)
    for number, name in enumerate(("guest_1", "guest_2", "guest_3", "Mix 4")):
        world.playlist(f"acc-{number}", f"DOWNLOADED {name}", ["t3"])
    done = exited(backfill())
    assert done["data"]["totals"]["made"] == 4
    assert set(_tree(world, _tree(world)[TOP])) == {"guest_1", "guest_2", "guest_3"}


def test_a_twin_unpaired_and_its_playlist_made_again_is_not_doubled_by_a_job(
    world, cfg, monkeypatch
):
    moved = _set(cfg, monkeypatch, {"owned": TOP})
    world.make("Owned acc-own", parent=world.make(YEAR, folder=True))
    job = _owned_job(world, moved, monkeypatch, "acc-own", "")
    envelope = exited(drive([*VERB, "--job", job.job_id]))
    assert "that no pair holds, which may be its twin" in _said(envelope, twins_cli.LEFT)
    assert TOP not in _tree(world)


def test_a_name_another_pair_holds_in_the_year_folder_takes_nothing_from_the_home(world, worded):
    _twin(world, worded, "acc-old", "Solo", ["1"], "")
    world.write("UPDATE djmdPlaylist SET Name = 'guest_9' WHERE Name = 'Solo'")
    world.playlist("acc-new", "DOWNLOADED guest_9", ["t3"])
    exited(backfill())
    assert set(_tree(world, _tree(world)[TOP])) == {"guest_9"}


def test_a_plain_playlist_beside_a_matching_one_is_placed_as_with_no_word_mapped(world, worded):
    toolbox = world.make("TOOLBOX", folder=True)
    world.account.folder_names["f-tool"] = "TOOLBOX"
    world.playlist("acc-mix", "DOWNLOADED Mix 9", ["t2"])
    real = world.account.folder_playlists
    world.account.folder_playlists = lambda folder: {
        **real(folder), **({"acc-mix": "Mix 9"} if folder == "f-tool" else {})}
    exited(backfill())
    assert _parent(world, pairs.PairStore(worded).get("acc-mix").rekordbox_id) == world.folder()[0]
    assert _tree(world, toolbox) == {}


# Each refusal, the twin left where it is and the reason said


def _left(w: World, cfg, name: str = "guest_1") -> str:
    twin = _twin(w, cfg, "acc-1", name, ["1"], "")
    envelope = exited(drive(MOVES))
    assert _codes(envelope) == {twins_cli.NOTHING, twins_cli.UNMOVED}
    assert _parent(w, twin) == w.folder()[0]
    return _said(envelope, twins_cli.UNMOVED)


@pytest.mark.parametrize(
    ("top", "why"),
    [
        ("INBOX", "one of Cratekit's trees"),
        (LAST, "a twins' folder"),
        ("DEADCA7", "another app's folder"),
        ("GIG READY", "a keep folder"),
        ("GIG READY\u200b", "one invisible mark from 'GIG READY'"),
        ("\u200b", "outbound.twin_name_homes names 'guest' under"),
    ],
)
@pytest.mark.parametrize("held", [True, False])
def test_a_top_that_is_never_a_home_is_refused_held_or_not_yet_made(
    world, cfg, monkeypatch, top, why, held
):
    moved = _set(cfg, monkeypatch, {"guest": top}, keep_folders=("GIG READY",))
    if held:
        world.make(top, folder=True)
    before = set(_tree(world))
    assert why in _left(world, moved)
    assert set(_tree(world)) - before == {YEAR}, "a folder was made for a refused home"


def test_two_top_folders_of_the_name_refuse_the_home_and_name_both_rows(world, worded):
    rows = [world.make(TOP, folder=True), world.make(TOP, folder=True)]
    said = _left(world, worded)
    assert "rekordbox's root holds 2 nodes" in said and all(f"row {one}" in said for one in rows)


def test_a_root_playlist_of_the_name_is_no_folder(world, worded):
    world.make(TOP)
    assert "'GUEST' at the root is a playlist, not a folder" in _left(world, worded)


def test_a_home_already_holding_the_name_leaves_the_twin_and_says_which(world, worded):
    world.make("guest_1", parent=world.make(TOP, folder=True))
    assert "'GUEST' already holds a playlist named 'guest_1'" in _left(world, worded)


def test_a_twin_named_as_a_mapped_folder_is_refused_before_that_folder_is_made(world, both):
    """Made there, it would leave the mapped home a name two nodes answer to."""
    said = _left(world, both, "Guest Inbox")
    assert "'Guest Inbox' is the name of the folder outbound.twin_homes keeps in 'GUEST'" in said
    assert TOP not in _tree(world)


def test_a_folder_the_registry_records_or_that_holds_the_favourites_is_refused(world):
    top = world.make(TOP, folder=True)
    word = twins.Worded("guest", TOP)

    def home(shut: twins.Shut):
        with world.opened() as handle:
            return twins.home_of(handle, "", shut=shut, year=2026, worded=word)

    assert home(twins.Shut(favorites="All Favorites"))[0].folder_id == top
    folder, why = home(twins.Shut(roots=frozenset({top})))
    assert folder is None and "one of Cratekit's trees" in why
    world.make("All Favorites", parent=top)
    folder, why = home(twins.Shut(favorites="All Favorites"))
    assert folder is None and "holds the favourites" in why


def test_a_refused_home_makes_the_new_twin_in_its_year_folder_and_says_why(
    world, cfg, monkeypatch
):
    _set(cfg, monkeypatch, {"guest": "GIG READY"}, keep_folders=("GIG READY",))
    world.playlist("acc-new", "DOWNLOADED guest_9", ["t3"])
    shown = exited(drive(VERB), ExitCode.DECISION_REQUIRED)["cause"]["detail"]["shown"]
    assert f"{YEAR} / guest_9: 1 track(s) (rekordbox's 'GIG READY' is a keep folder" in shown["twins"]


@pytest.mark.parametrize("seam", ["folders", "names"])
def test_an_account_that_cannot_be_read_moves_nothing(world, worded, monkeypatch, seam):
    from cratekit.core.cause import refuse
    from cratekit.label import catalogue

    twin = _twin(world, worded, "acc-1", "guest_1", ["1"], "")

    def unread(_cfg):
        raise refuse("auth-failed", "no stored session", origin=("test",))

    monkeypatch.setattr(account_module if seam == "folders" else catalogue, "resolve", unread)
    assert failed(drive(MOVES))["cause"]["reason"] == "auth-failed"
    assert _parent(world, twin) == world.folder()[0] and TOP not in _tree(world)


def test_a_folder_made_or_doubled_or_a_name_taken_after_the_plan_is_stale(world, worded):
    _twin(world, worded, "acc-1", "guest_1", ["1"], "")
    plan = twins_cli.planned(worded)
    top = world.make(TOP, folder=True)
    _stale(world, plan)
    plan = twins_cli.planned(worded)
    second = world.make(TOP, folder=True)
    _stale(world, plan)
    world.write("UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", second)
    world.make("guest_1", parent=top)
    _stale(world, plan)


def test_a_twin_taken_out_of_the_top_folder_after_the_plan_is_stale(world, both):
    top = world.make(TOP, folder=True)
    twin = _twin(world, both, "acc-1", "guest_1", ["1"], F_INBOX, parent=top)
    plan = twins_cli.planned(both)
    assert [one.playlist_id for one in plan.moved] == [twin]
    world.write("UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?",
                world.make("Elsewhere", folder=True), twin)
    _stale(world, plan)


# sync pair


def test_after_the_move_a_sync_carries_both_sides_and_makes_nothing_on_the_account(world, worded):
    twin = _twin(world, worded, "acc-1", "guest_1", ["3", "1", "2"], "")
    exited(sync_pair())
    _applied(MOVES)
    world.account.playlists["acc-1"].append("t4")
    world.rekordbox_remove(twin, "1")
    folders, titles = dict(world.account.folder_names), dict(world.account.titles)
    exited(sync_pair())
    assert world.held(twin) == ["3", "2", "4"]
    assert world.account.playlists["acc-1"] == ["t3", "t2", "t4"]
    assert world.account.created == [] and world.account.folder_names == folders
    assert world.account.titles == titles, "a playlist was renamed on the account"
    assert sorted(pairs.PairStore(worded).all()) == ["acc-1"]


@pytest.mark.parametrize("homes", [{}, HOMES])
def test_an_unpaired_playlist_under_the_top_folder_is_listed_and_never_made(
    world, cfg, monkeypatch, homes
):
    _set(cfg, monkeypatch, homes=homes)
    world.rekordbox_add(world.make("By Hand", parent=world.make(TOP, folder=True)), "1")
    said = _said(exited(sync_pair()), pair_cli.NOT_DISCOVERED)
    # THE SETTING THAT KEEPS IT THERE is the one named, the older when both do.
    setting = "outbound.twin_homes" if homes else "outbound.twin_name_homes"
    assert f"under a folder {setting} keeps twins in" in said and "By Hand" in said
    assert world.account.created == [] and TOP not in world.account.folder_names.values()


def test_no_matching_account_playlist_is_made_as_a_pair_beside_its_twin(world, cfg, monkeypatch):
    for name in ("TOOLBOX", TOP):
        world.rekordbox_add(world.make("Old", parent=world.make(name, folder=True)), "1")
    exited(sync_pair())
    _set(cfg, monkeypatch)
    ids = {text: one for one, text in world.account.folders().items()}
    world.playlist("new-1", "guest_7", [remote("2")], folder=ids["TOOLBOX"])
    world.playlist("new-2", "GUESTS New", [remote("2")], folder=ids[TOP])
    said = _said(exited(sync_pair()), pair_cli.NOT_BROUGHT)
    assert "its name starts with 'guest', a word outbound.twin_name_homes maps" in said
    assert "'GUEST' is a folder outbound.twin_name_homes keeps twins in" in said
    for name in ("TOOLBOX", TOP):
        assert set(_tree(world, _tree(world)[name])) == {"Old"}


@pytest.mark.parametrize("way", ["discovered", "brought"])
def test_a_word_mapped_after_the_sync_was_approved_refuses_it_as_stale(world, cfg, monkeypatch, way):
    """The write reads both ways again by the setting as it is now."""
    world.rekordbox_add(world.make("Old", parent=world.make("TOOLBOX", folder=True)), "1")
    exited(sync_pair())
    if way == "discovered":
        world.rekordbox_add(world.make("By Hand", parent=world.make(TOP, folder=True)), "2")
    else:
        folder = next(one for one, text in world.account.folders().items() if text == "TOOLBOX")
        world.playlist("new-1", "guest_7", [remote("2")], folder=folder)
    asked = exited(drive(["sync", "pair"]), ExitCode.DECISION_REQUIRED)
    while True:
        gate = asked["cause"]["detail"]["gate"]
        exited(pair_decide([asked["run_id"], gate, "apply", "--actor", "a-person"]))
        if gate == pair_model.ACCOUNT_GATE:  # the last before the write
            break
        asked = exited(drive(["--run", asked["run_id"], "sync", "pair"]), ExitCode.DECISION_REQUIRED)
    _set(cfg, monkeypatch)
    before = dict(world.account.titles)
    assert failed(drive(["--run", asked["run_id"], "sync", "pair"]))["cause"]["reason"] == "decision-stale"
    assert world.account.titles == before and "guest_7" not in _tree(world, _tree(world)["TOOLBOX"])


# The setting


def test_a_folder_no_word_maps_digests_as_it_did():
    plain = twins.Folder(year="2026", name=TOP, folder_id="7")
    assert "word" not in plain.identity()
    assert replace(plain, word="guest").identity() == {**plain.identity(), "word": "guest"}


def test_with_the_setting_empty_the_accounts_names_are_never_listed(world, cfg, monkeypatch):
    from cratekit.label import catalogue

    twin = _twin(world, cfg, "acc-1", "guest_1", ["1"], "")

    def listed(_cfg):
        raise AssertionError("the account's playlists were listed")

    monkeypatch.setattr(catalogue, "resolve", listed)
    assert _codes(exited(drive(MOVES))) == {twins_cli.NOTHING}
    assert _parent(world, twin) == world.folder()[0]


def test_the_setting_is_a_table_of_words_and_says_why_when_it_is_not(library):
    from tests.test_rebuild import valid_data

    empty = config.from_dict(valid_data(library))
    assert dict(empty.outbound.twin_name_homes) == {}
    assert "twin_name_homes" not in empty.to_toml_dict().get("outbound", {}), "the fingerprint moved"
    read = config.from_dict(
        valid_data(library, outbound={"twin_name_homes": {" guest ": "GUEST "}}))
    assert dict(read.outbound.twin_name_homes) == WORDS
    assert read.to_toml_dict()["outbound"]["twin_name_homes"] == WORDS
    for value, why in (
        ("GUEST", "must be a table"), (["guest"], "must be a table"),
        ({"guest": " "}, "must be a table"), ({"  ": TOP}, "must be a table"),
        ({"guest": 3}, "must be a table"), ({"guest": TOP, "Guest": "OTHER"}, "more than once"),
        ({"guest": TOP, "guest ": TOP}, "more than once"),
    ):
        problems = config.validate(valid_data(library, outbound={"twin_name_homes": value}))
        assert [
            one for one in problems if config.TWIN_NAME_HOMES_KEY in one and why in one
        ], (value, problems)

