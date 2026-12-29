"""U1246: ``crate organize --only mirror --folder NAME`` mirrors the folders it names and leaves the rest. D1."""

from __future__ import annotations

import json
import shlex
from dataclasses import replace

import pytest

from cratekit.cli import gates
from cratekit.cli.verbs import runs
from cratekit.core import config
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import ledger, mirror
from cratekit.modules.outbound import mirror_edits as edits
from cratekit.organize import account_mirror, mirror_frozen, mirror_scope, rekordbox
from cratekit.organize.steps import NOTHING, Area
from tests import test_organize, test_organize_mirror_edits_u204
from tests.cli_drive import drive
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_organize import (
    ACCOUNT_GATE,
    ASKED,
    OK,
    ONLY_MIRROR,
    STALE,
    _account_steps,
    _again,
    _answered,
    _areas,
    _decided,
    _made_after,
    _not_planned,
    _on_account,
    _refused,
)
from tests.test_organize import machine as machine  # noqa: PLC0414 - fixture
from tests.test_organize import seams as seams  # noqa: PLC0414 - fixture
from tests.test_organize_mirror import World, folder
from tests.test_organize_mirror import world as world  # noqa: PLC0414 - fixture
from tests.test_organize_mirror_edits import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_organize_mirror_edits_u204 import BATCH_A, BATCH_B
from tests.test_organize_mirror_edits_u204 import World as Library
from tests.test_organize_mirror_swaps import (
    HOLDING,
    MONTHLY,
    NEW,
    SOURCE,
    agreed,
    replaced,
    untouched,
)
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture
from tests.test_routing_workers import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_routing_workers import _release_process_locks as _release_process_locks
from tests.test_routing_workers import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_routing_workers import configured as configured  # noqa: PLC0414
from tests.test_routing_workers import library as library  # noqa: PLC0414

#: Two worlds named ``world`` in their own files.
crate = test_organize.world
library_world = test_organize_mirror_edits_u204.world

RUN = "2026-12-29T10:00:00Z-1246"
INBOX_A, INBOX_B = f"INBOX {BATCH_A}", f"INBOX {BATCH_B}"


def _run(*folders: str, run_id: str = RUN, decided: bool = False, record: bool = True) -> account_mirror.Run:
    return account_mirror.Run(run_id=run_id, record=record, decided=decided, folders=folders)


def _plan(world, *folders: str, **how) -> Area:
    area = Area(name="account")
    account_mirror.add_steps(world.cfg, area, lambda: world.account, _run(*folders, **how))
    return area


def _apply(area: Area) -> Area:
    for step in area.steps:
        if step.apply is not None:
            step.applied = step.apply()
    return area


def _listings(world, monkeypatch) -> list[str]:
    """Every account title whose playlist is listed from here on."""
    asked: list[str] = []
    real = world.account.playlist_listing

    def listing(playlist_id, **how):
        asked.append(world.account.titles[playlist_id])
        return real(playlist_id, **how)

    monkeypatch.setattr(world.account, "playlist_listing", listing, raising=False)
    return asked


def _steps(area: Area) -> dict:
    return {step.key: step for step in area.steps}


def _record(cfg) -> dict:
    path = config.state_path("outbound_writes", cfg)
    return json.loads(path.read_text(encoding="utf-8"))["mirrors"]


def _three(world: World) -> None:
    world.mirror(folder("Techno", Low=(1,)), folder("Soul", Low=(2,)), folder("House", Low=(3,)))


# What a named run covers


def test_one_folder_of_three_is_planned_and_written_and_the_rest_neither_asked_nor_recorded(world, monkeypatch):
    _three(world)
    _apply(_plan(world))
    world.mirror(folder("Techno", Low=(1, 4)), folder("Soul", Low=(5,)), folder("House", Low=()))
    kept, matched, asked = _record(world.cfg), len(world.account.matches), _listings(world, monkeypatch)
    area = _apply(_plan(world, "Techno"))
    assert [step.key for step in area.steps] == ["mirror:Techno"]
    assert set(asked) == {"Techno Low"}
    assert [one["identity"] for one in world.account.matches[matched:]] == ["c4"]
    assert world.held("Techno Low") == ["r1", "r4"]
    assert world.held("Soul Low") == ["r2"] and world.held("House Low") == ["r3"]
    now = _record(world.cfg)
    assert {name: now[name] for name in ("Soul", "House")} == {name: kept[name] for name in ("Soul", "House")}
    assert now["Techno"] != kept["Techno"]


def test_a_named_run_makes_no_folder_the_account_lacks_but_its_own(world):
    _three(world)
    _apply(_plan(world, "Techno", "Soul"))
    assert world.account.folders_created == ["Techno", "Soul"]
    assert set(_record(world.cfg)) == {"Techno", "Soul"}


def test_a_recorded_folder_the_library_lost_is_not_named_by_a_run_that_did_not_look(world):
    _three(world)
    _apply(_plan(world))
    world.mirror(folder("Techno", Low=(1,)))
    assert list(_steps(_plan(world, "Techno"))) == ["mirror:Techno"]
    assert list(_steps(_plan(world))) == ["mirror:Techno", "mirror:House", "mirror:Soul"]


def test_inbox_is_left_with_its_removals_waiting_and_the_next_full_run_makes_them(library_world, monkeypatch):
    world = library_world
    world.sql("UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ?", world.batch_b)
    world.into_old(world.batch_a)
    kept, asked = _record(world.cfg), _listings(world, monkeypatch)
    area = _apply(_plan(world, "Deep House"))
    assert list(_steps(area)) == ["mirror:Deep House"]
    assert not [title for title in asked if title.startswith("INBOX")]
    assert world.held(INBOX_B) == ["r2"] and world.held(INBOX_A) == ["r1"]
    assert _record(world.cfg)["INBOX"] == kept["INBOX"]
    full = _apply(_plan(world, run_id="full"))
    assert _steps(full)["mirror:INBOX"].counts["remove playlist"] == 1
    assert world.held(INBOX_B) == []


def test_a_name_that_is_not_mirrored_refuses_the_run_naming_those_that_are(world):
    _three(world)
    world.library = replace(world.library, favorites="the favourites sit at the root")
    with pytest.raises(CratekitError) as caught:
        _plan(world, "Techno", "Tecno")
    cause = caught.value.cause
    assert cause.reason == mirror_scope.UNKNOWN_REASON
    assert cause.detail == {"unknown": ["Tecno"], "mirrored": ["House", "Soul", "Techno"]}
    assert "'Tecno'" in cause.message and "'House', 'Soul', 'Techno'" in cause.message
    assert "the favourites sit at the root" in cause.message
    assert world.account.matches == [] and world.account.folders_created == []


def test_a_folder_the_library_cannot_decide_is_refused_by_name_and_only_where_named(world):
    cause = refuse("account-mirror-ambiguous", "two of them", origin=("test",)).cause
    world.mirror(folder("Techno", Low=(1,)), refused={"Soul": cause})
    assert list(_steps(_plan(world, "Techno"))) == ["mirror:Techno"]
    assert [step.cause for step in _plan(world, "Soul").steps] == [cause]


def test_a_name_is_compared_stripped_and_given_twice_is_once(world):
    world.mirror(folder("WIP ", Low=(1,)), folder("Soul", Low=(2,)))
    area = _plan(world, " WIP", "WIP")
    assert list(_steps(area)) == ["mirror:WIP "] and area.folders == ("WIP",)


def test_a_rename_in_a_folder_left_out_is_not_recorded_and_the_next_full_run_takes_it(world):
    def named(techno: str) -> None:
        world.mirror(
            replace(folder(techno, Low=(1,)), node_id="n1"), replace(folder("Soul", Low=(2,)), node_id="n2")
        )

    named("Techno")
    _apply(_plan(world))
    named("Tekno")
    _apply(_plan(world, "Soul"))
    assert set(_record(world.cfg)) == {"Techno", "Soul"}
    _apply(_plan(world, run_id="full"))
    assert set(_record(world.cfg)) == {"Tekno", "Soul"}


def test_a_new_folder_given_the_old_name_of_one_left_out_waits_for_that_rename(world):
    first, second = replace(folder("Techno", Low=(1,)), node_id="n1"), replace(folder("Techno", Low=(2,)), node_id="n2")
    world.mirror(first)
    _apply(_plan(world))
    world.mirror(replace(folder("Tekno", Low=(1,)), node_id="n1"), second)
    (step,) = _apply(_plan(world, "Techno")).steps
    assert step.cause.reason == "account-mirror-ambiguous"
    assert "takes it once that one is mirrored" in step.cause.message
    assert world.held("Techno Low") == ["r1"]


def test_a_track_refused_on_a_folder_left_out_is_not_asked_about_nor_its_refusal_dropped(world):
    world.account.unaddable.add("r1")
    world.mirror(folder("Techno", Low=(1,)), folder("Soul", Low=(1,)), folder("House", Low=(2,)))
    _apply(_plan(world))
    world.account.withdrawn.add("r1")
    world.account.catalog["c1"] = "r901"
    kept = _record(world.cfg)["Soul"]
    _apply(_plan(world, "Techno"))
    assert world.account.offers_asked == [] and _record(world.cfg)["Soul"] == kept
    _apply(_plan(world, run_id="full"))
    assert world.held("Techno Low") == world.held("Soul Low") == ["r901"]


def test_a_track_refused_on_the_named_folder_alone_is_asked_about_as_ever(world):
    world.account.unaddable.add("r1")
    _three(world)
    _apply(_plan(world))
    world.account.withdrawn.add("r1")
    world.account.catalog["c1"] = "r901"
    _apply(_plan(world, "Techno"))
    assert world.account.offers_asked[0] == "r1" and world.held("Techno Low") == ["r901"]


def test_what_is_asked_again_leaves_out_a_track_a_folder_left_out_refused_or_holds_a_row_of():
    def held(name: str, *refused: str) -> ledger.MirrorFolder:
        title = f"{name} Low"
        one = ledger.MirrorPlaylist(name=title, remote_id=name, agreed=None, refused=frozenset(refused))
        return ledger.MirrorFolder(name=name, playlists={title: one})

    # Soul was refused r3, whose row it no longer holds, and holds r2's.
    recorded = {"Techno": held("Techno", "r1", "r2", "r3"), "Soul": held("Soul", "r3")}
    whole = account_mirror.Library(folders=(folder("Techno", Low=(1, 2, 3)), folder("Soul", Low=(2,))))
    links = {"c1": ("r1", ""), "c2": ("r2", ""), "c3": ("r3", "")}
    assert mirror_scope.refused_before(recorded, whole, links) == {"r1", "r2", "r3"}
    assert mirror_scope.refused_before(recorded, mirror_scope.narrowed(whole, ["Techno"]), links) == {"r1"}


# A track that moved past a folder left out


def _moved(world: World) -> None:
    """Track 1 mirrored in Techno, then moved to Soul in rekordbox."""
    world.mirror(folder("Techno", Low=(1, 2)), folder("Soul", Low=(3,)))
    _apply(_plan(world))
    world.mirror(folder("Techno", Low=(2,)), folder("Soul", Low=(3, 1)))


def test_a_track_moved_to_a_folder_left_out_stays_where_it_is_and_is_said_by_name(world):
    _moved(world)
    area = _apply(_plan(world, "Techno"))
    step = _steps(area)["mirror:Techno"]
    assert step.state == NOTHING and area.deletes == []
    assert "Artist 1 - Title 1 stays on 'Techno Low' on the account, since it moved to 'Soul Low'" in step.detail
    assert world.held("Techno Low") == ["r1", "r2"] and world.held("Soul Low") == ["r3"]
    # The next full run moves it, and one after that has nothing to do.
    _apply(_plan(world, run_id="full"))
    assert world.held("Techno Low") == ["r2"] and world.held("Soul Low") == ["r3", "r1"]
    assert not _plan(world, run_id="after").writes


def test_a_track_moved_from_a_folder_left_out_is_added_and_the_playlist_still_listing_it_is_said(world):
    _moved(world)
    step = _steps(_apply(_plan(world, "Soul")))["mirror:Soul"]
    assert "Artist 1 - Title 1 is added to 'Soul Low' and is still on 'Techno Low' on the account" in step.detail
    assert world.held("Soul Low") == ["r3", "r1"] and world.held("Techno Low") == ["r1", "r2"]


def test_a_move_between_two_folders_named_is_made_whole_and_nothing_is_said_to_stay(world):
    _moved(world)
    area = _apply(_plan(world, "Techno", "Soul"))
    assert world.held("Techno Low") == ["r2"] and world.held("Soul Low") == ["r3", "r1"]
    assert not any("this run leaves out" in step.detail for step in area.steps)


def test_a_track_a_folder_left_out_already_lists_is_taken_off_the_named_one(world):
    world.mirror(folder("Techno", Low=(1, 2)), folder("Soul", Low=(1,)))
    _apply(_plan(world))
    world.mirror(folder("Techno", Low=(2,)), folder("Soul", Low=(1,)))
    _apply(_plan(world, "Techno"))
    assert world.held("Techno Low") == ["r2"]


def test_a_track_of_two_genres_that_changed_band_is_not_said_to_have_moved_to_the_one_left_out(world):
    world.mirror(folder("Techno", Low=(1, 2), High=(3,)), folder("Soul", Low=(4,)))
    _apply(_plan(world))
    world.mirror(folder("Techno", Low=(2,), High=(3, 1)), folder("Soul", Low=(4, 1)))
    area = _apply(_plan(world, "Techno"))
    assert world.held("Techno Low") == ["r2"] and world.held("Techno High") == ["r3", "r1"]
    assert "this run leaves out" not in area.steps[0].detail


def _refile(world, source: tuple[str, str], to: tuple[str, str] | None, at: str = "2026-11-05 10:00:00.000 +00:00") -> None:
    """Track 1 moved in rekordbox from one genre playlist, its batch and its months left; ``to`` none takes it out."""
    world.sql(
        "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE ContentID = '1' AND PlaylistID = ?",
        world.playlists[source],
    )
    if to is not None:
        world.sql(
            "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, rb_local_deleted, created_at, "
            "updated_at) VALUES ('refiled', ?, '1', 1, 0, ?, ?)", world.playlists[to], at, at,
        )


@pytest.mark.parametrize("named", [("Deep House",), ("Deep House", "INBOX")])
def test_a_moved_track_still_in_its_batch_stays_and_is_said(library_world, named):
    """The batch lists it too, which says nothing of the genre playlist it moved to."""
    world = library_world
    _refile(world, ("Deep House", "Low"), ("Tech House", "High"))
    step = _steps(_apply(_plan(world, *named)))["mirror:Deep House"]
    assert world.held("Deep House Low") == ["r1"] and "moved to 'Tech House High'" in step.detail
    _apply(_plan(world, run_id="full"))
    assert world.held("Deep House Low") == [] and world.held("Tech House High") == ["r1"]


def test_a_moved_track_of_two_genres_stays_and_is_said(world):
    world.mirror(folder("Techno", Low=(1, 2)), folder("Soul", Low=(1,)), folder("House", Low=(3,)))
    _apply(_plan(world))
    world.mirror(folder("Techno", Low=(2,)), folder("Soul", Low=(1,)), folder("House", Low=(3, 1)))
    (step,) = _apply(_plan(world, "Techno")).steps
    assert world.held("Techno Low") == ["r1", "r2"] and "moved to 'House Low'" in step.detail


def test_a_track_out_of_every_genre_stays_while_a_genre_folder_is_not_read(library_world):
    """A person may have put it on the one left out, where a full run would hold it."""
    world = library_world
    world.put_in("Tech House Med", "r1", at="2026-11-09T10:00:00+00:00")
    _refile(world, ("Deep House", "Low"), None)
    step = _steps(_apply(_plan(world, "Deep House")))["mirror:Deep House"]
    assert world.held("Deep House Low") == ["r1"] and "no genre folder this run covers holds it" in step.detail


@pytest.mark.parametrize("rule", [edits.FAVORITES, edits.WIP])
def test_a_track_put_in_favorites_or_wip_did_not_leave_its_genre_for_it(rule):
    genre, other = folder("Techno", Low=(2,)), replace(folder("Beside", Low=(1,)), edits=rule)
    whole = mirror_scope.narrowed(account_mirror.Library(folders=(genre, other)), ["Techno"])
    assert mirror_scope.scope(whole, {}, {"c1": "r1", "c2": "r2"}, {}).staying == {}


def test_an_inbox_playlist_whose_batch_left_is_kept_while_a_track_of_it_moved_to_a_folder_left_out(library_world):
    world = library_world
    # Track 1's batch is filed: gone from INBOX, and its track in a genre playlist not mirrored yet.
    world.into_old(world.batch_a)
    world.sql("UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ?", world.playlists[("Deep House", "Low")])
    world.playlist("", world.playlists[("Tech House", "High")], ["1"])
    path = config.state_path("outbound_writes", world.cfg)
    document = json.loads(path.read_text(encoding="utf-8"))
    document["mirrors"]["Deep House"]["playlists"]["Deep House Low"]["agreed"] = []
    path.write_text(json.dumps(document), encoding="utf-8")
    area = _apply(_plan(world, "INBOX"))
    step = _steps(area)["mirror:INBOX"]
    assert step.counts["remove playlist"] == 0 and area.deletes == []
    assert f"stays on {INBOX_A!r} on the account, since it moved to 'Tech House High'" in step.detail
    assert any("1 track(s) of it moved to a folder this run leaves out" in str(one.get("playlist")) for one in step.items)
    assert world.held(INBOX_A) == ["r1"]
    _apply(_plan(world, run_id="full"))
    assert INBOX_A not in world.account.titles.values() or world.remote(INBOX_A) not in world.account.playlists
    assert world.held("Tech House High") == ["r1"]


def test_a_track_that_stays_is_kept_beside_one_a_person_put_there():
    said = mirror_scope.Scope(staying={"Techno": {"r1": ("Soul Low",)}})
    found = mirror_scope.holds(said, folder("Techno", Low=(2,)), {"Techno Low": edits.Hold(keep=frozenset({"r9"}))}, {})
    assert found["Techno Low"].keep == {"r1", "r9"}


def test_a_batch_playlist_not_listed_whole_is_kept_by_its_snapshot():
    plan = mirror.FolderPlan(name="INBOX", folder_id="f1", folder_action=mirror.ADOPT, playlists=(), retire=(("Gone", "p1"),))
    entry = ledger.MirrorPlaylist(name="Gone", remote_id="p1", agreed=frozenset({"r1"}))
    recorded = ledger.MirrorFolder(name="INBOX", playlists={"Gone": entry})
    said = mirror_scope.Scope(staying={"INBOX": {"r1": ("Tech House High",)}})
    kept, (line,) = mirror_scope.planned(said, plan, recorded, {})
    assert kept.retire == () and "moved to 'Tech House High'" in line


# An edit made on the account, with a genre folder left out


def _identities(area: Area) -> dict:
    return {step.key: step.identity() for step in area.steps}


def test_an_edit_beside_a_track_that_stays_is_held_too_and_reads_the_same_after(library_world):
    """One playlist holds both: a track a person put on it, and one moved to the folder left out."""
    world = library_world
    _refile(world, ("Deep House", "Low"), ("Tech House", "High"))
    world.put_in("Deep House Low", "r2")
    _apply(_plan(world, "Deep House"))
    assert world.held("Deep House Low") == ["r1", "r2"] and agreed(world, "Deep House Low") == {"r1"}


def test_an_add_of_the_mirrors_own_never_confirmed_is_no_edit(library_world):
    """Read as an edit it would be held, and the snapshot never take it (R-2986)."""
    world = library_world
    ledger.record_mirror_unconfirmed(world.cfg, "Deep House", "Deep House High", ["r2"])
    world.put_in("Deep House High", "r2")
    shared = account_mirror.Shared(world.cfg, lambda: world.account, _run("Deep House"))
    assert shared.reading().decided.decisions == ()


def test_an_edit_across_two_genres_is_held_and_the_full_run_reads_it_as_if_no_named_one_ran(library_world):
    world = library_world
    world.move_on_account()
    before = _plan(world, run_id="report", record=False)
    area = _apply(_plan(world, "Deep House"))
    assert _steps(area)["mirror:Deep House"].state == NOTHING
    assert world.held("Deep House Low") == [] and world.held("Tech House Med") == ["r1"]
    assert area.facts[account_mirror.EDITS_FACT].startswith("1 edit(s) made on the account: 0 taken into")
    assert _identities(_plan(world, run_id="again", record=False)) == _identities(before)
    # And the library's side still takes the move whole.
    _area, step, _shared = world.plan()
    (change,) = [one for one in step.items if one.get("edit")]
    assert (change["leaves"], change["joins"]) == (["Deep House / Low"], ["Tech House / Med"])


def test_a_track_a_person_moved_away_is_not_put_on_where_rekordbox_moved_it_within_the_named_folder(library_world):
    world = library_world
    world.move_on_account()
    world.move_in_rekordbox("1", ("Deep House", "High"), "2026-11-05 10:00:00.000 +00:00")
    _apply(_plan(world, "Deep House"))
    assert world.held("Deep House High") == [] and world.held("Deep House Low") == []


def test_the_edits_line_says_nothing_of_the_folders_not_read(library_world):
    said = _plan(library_world, "Deep House").facts[account_mirror.EDITS_FACT]
    assert said.startswith("no mirrored playlist of the folders named was changed")
    whole = _plan(library_world, run_id="full").facts[account_mirror.EDITS_FACT]
    assert whole.startswith("no mirrored playlist was changed")


def _full(world, run_id: str = "full"):
    """What a full run decides of the account's edits, and the run made."""
    shared = account_mirror.Shared(world.cfg, lambda: world.account, _run(run_id=run_id))
    decisions = {one.track: one for one in shared.reading().decided.decisions}
    _apply(_plan(world, run_id=run_id))
    return decisions


def carried(decisions) -> list[str]:
    """Each track whose edit goes into rekordbox, which ``_full`` does not write."""
    return sorted(track for track, one in decisions.items() if one.outcome in edits.CARRIED)


def _put_there_and_moved_here(world) -> None:
    """Track 1 put in Tech House on the account, and moved within Deep House in rekordbox."""
    world.put_in("Tech House Med", "r1")
    world.move_in_rekordbox("1", ("Deep House", "High"), "2026-11-05 10:00:00.000 +00:00")
    _apply(_plan(world, "Deep House"))


def test_an_edit_a_named_run_could_not_read_is_never_taken_as_the_later_one(library_world):
    """Without the named run rekordbox's place stands; after it the edit is held and named, not taken."""
    world = library_world
    _put_there_and_moved_here(world)
    assert set(_record(world.cfg)["Deep House"]["partial"]) == {"r1"} and "partial" not in _record(world.cfg)["Tech House"]
    held = _full(world)["r1"]
    assert held.outcome == edits.HELD and "which came later is not known" in held.why
    assert world.held("Deep House High") == ["r1"] and world.held("Tech House Med") == ["r1"]
    # It waits on every full run, until a person settles it, and is then forgotten.
    assert _full(world, "again")["r1"].outcome == edits.HELD
    world.take_off("Tech House Med", "r1")
    assert "r1" not in _full(world, "settled") and "partial" not in _record(world.cfg)["Deep House"]


def test_a_later_edit_a_named_run_could_not_read_is_neither_lost_nor_taken(library_world):
    """A full run alone takes it as the later; after a named run it is held and named."""
    world = library_world
    _refile(world, ("Deep House", "Low"), ("Tech House", "High"), "2026-11-01 10:00:00.000 +00:00")
    world.take_off("Deep House Low", "r1")
    world.put_in("Deep House High", "r1", at="2026-11-09T10:00:00+00:00")
    _apply(_plan(world, "Tech House"))
    assert _full(world)["r1"].outcome == edits.HELD
    assert world.held("Deep House High") == world.held("Tech House High") == ["r1"]
    assert world.places("1") == {("Tech House", "High")}


@pytest.mark.parametrize("later", ["dated after it", "taken off where it put it"])
def test_an_edit_made_after_the_named_run_is_taken_as_ever(library_world, later):
    world = library_world
    _put_there_and_moved_here(world)
    if later == "dated after it":
        world.put_in("Tech House Med", "r1", at="2099-01-01T10:00:00+00:00")
    else:
        world.take_off("Deep House High", "r1")
    assert _full(world)["r1"].outcome in edits.CARRIED


@pytest.mark.parametrize("to", ["Tech House Med", None])
def test_an_edit_made_after_a_named_run_that_left_its_old_place_unread_is_never_undone(library_world, to):
    """The old place still lists it, so no date tells the edit from rekordbox's move: held, and named."""
    world = library_world
    _refile(world, ("Deep House", "Low"), ("Tech House", "High"))
    _apply(_plan(world, "Tech House"))
    world.take_off("Tech House High", "r1")
    world.take_off("Deep House Low", "r1")
    if to:
        world.put_in(to, "r1", at="2099-01-01T10:00:00+00:00")
    assert _full(world)["r1"].outcome == edits.HELD
    assert world.held("Tech House High") == [] and world.held("Tech House Med") == (["r1"] if to else [])
    assert world.places("1") == {("Tech House", "High")}


def test_a_with_vox_edit_a_named_run_could_not_read_is_held_too(library_world):
    """That playlist is no band's, so the track's bands say nothing changed."""
    world = library_world
    world.put_in("Tech House with vox", "r1", at="2026-11-09T10:00:00+00:00")
    _refile(world, ("Deep House", "Low"), ("Deep House", "High"))
    _apply(_plan(world, "Deep House"))
    assert _full(world)["r1"].outcome == edits.HELD
    assert world.held("Tech House with vox") == ["r1"]


@pytest.mark.parametrize("to", [("Tech House", "High"), ("Tech House", "Med")])
def test_filing_a_held_track_in_rekordbox_settles_it(library_world, to):
    """The way out its line gives, in a third place or where the account has it."""
    world = library_world
    _put_there_and_moved_here(world)
    assert _full(world)["r1"].outcome == edits.HELD
    world.sql("UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE ContentID = '1'")
    at = "2098-11-05 10:00:00.000 +00:00"
    world.sql(
        "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, rb_local_deleted, created_at, "
        "updated_at) VALUES ('settled', ?, '1', 1, 0, ?, ?)", world.playlists[to], at, at,
    )
    _full(world, "one")
    _full(world, "two")
    assert world.places("1") == {to} and world.held(" ".join(to)) == ["r1"]
    assert world.held("Deep House High") == []
    assert "partial" not in _record(world.cfg)["Deep House"]


def test_a_genre_playlist_always_listed_short_keeps_nothing_remembered(library_world, monkeypatch):
    """One track the account cannot play lists its playlist short on every read there is."""
    world = library_world
    world.move_in_rekordbox("1", ("Deep House", "High"), "2026-11-05 10:00:00.000 +00:00")
    _apply(_plan(world, "Deep House"))
    real = world.account.playlist_listing

    def short(playlist_id, **how):
        found = real(playlist_id, **how)
        hides = world.account.titles[playlist_id] == "Tech House Low"
        return replace(found, declared=found.listed + 1) if hides else found

    monkeypatch.setattr(world.account, "playlist_listing", short, raising=False)
    _plan(world, run_id="full")
    assert "partial" not in _record(world.cfg)["Deep House"]


def test_what_a_named_run_moves_is_remembered_before_its_first_write(library_world, monkeypatch):
    """A run killed between leaves it said, so the edit it did not read is still held."""
    world = library_world
    world.move_in_rekordbox("1", ("Deep House", "High"), "2026-11-05 10:00:00.000 +00:00")
    area, seen = _plan(world, "Deep House"), []
    real = mirror.apply

    def apply(*given, **how):
        seen.append(set(_record(world.cfg)["Deep House"].get("partial", {})))
        return real(*given, **how)

    monkeypatch.setattr(mirror, "apply", apply)
    _apply(area)
    assert seen == [{"r1"}]


def test_what_a_named_run_puts_in_a_folder_it_makes_is_remembered_too(world):
    """That folder has no record until its first write."""
    genre = [replace(folder(name, Low=(at,)), edits=edits.GENRE) for at, name in enumerate(("Techno", "Soul"), 1)]
    world.mirror(*genre)
    _apply(_plan(world, "Techno"))
    assert set(_record(world.cfg)["Techno"]["partial"]) == {"r1"}


@pytest.mark.parametrize("named", [("Tech House",), ("Deep House", "Tech House")])
def test_a_replaced_release_a_named_run_was_refused_is_followed_by_the_next_full_one(library_world, named):
    """The refusal is not remembered, or the row would lose its link before the swap is read."""
    world = library_world
    replaced(world, *HOLDING)
    world.account.unaddable.add("r1")
    world.account.withdrawn.add("r1")
    _refile(world, ("Deep House", "Low"), ("Tech House", "High"))
    _apply(_plan(world, *named))
    assert world.held("Tech House High") == []
    _full(world)
    assert world.held("Tech House High") == [NEW] and world.held("Deep House Low") == []
    assert world.held(SOURCE) == world.held(INBOX_A) == [NEW]
    assert ledger.mirror_links(world.cfg)["1"][0] == NEW


@pytest.mark.parametrize("sittings", [1, 2])
@pytest.mark.parametrize("named", [("Tech House",), ("Deep House", "Tech House")])
def test_a_replaced_release_a_named_run_put_on_is_held_until_it_is_settled_by_hand(library_world, named, sittings):
    """Listed there again, it is no certain swap: both stay and are named, and rekordbox's place too."""
    world = library_world
    replaced(world, *HOLDING)
    _refile(world, ("Deep House", "Low"), ("Tech House", "High"))
    _apply(_plan(world, *named))
    _full(world, "one")
    assert _full(world, "two")[NEW].outcome == edits.HELD
    assert world.held("Tech House High") == ["r1"] and world.held("Deep House Low") == [NEW]
    world.take_off("Deep House Low", NEW)
    if sittings == 2:
        assert carried(_full(world, "between")) == []
    world.take_off("Tech House High", "r1")
    world.put_in("Tech House High", NEW, at="2099-01-01T10:00:00+00:00")
    for run_id in ("three", "four", "five"):
        assert carried(_full(world, run_id)) == []
    assert world.held("Tech House High") == [NEW] and world.held("Deep House Low") == []


@pytest.mark.parametrize("times", [1, 2])
def test_an_edit_after_every_genre_folder_was_named_is_held_beside_a_replaced_release(library_world, times):
    """The old place its snapshot keeps would make the edit undated, and rekordbox's place undo it."""
    world = library_world
    replaced(world, *HOLDING)
    _refile(world, ("Deep House", "Low"), ("Tech House", "High"))
    for _time in range(times):
        _apply(_plan(world, "Deep House", "Tech House"))
    assert world.held("Tech House High") == ["r1"]
    world.take_off("Tech House High", "r1")
    world.put_in("Tech House Med", "r1", at="2099-01-01T10:00:00+00:00")
    assert _full(world, "one")["r1"].outcome == edits.HELD
    _full(world, "two")
    assert world.held("Tech House Med") == ["r1"] and world.held("Tech House High") == []
    assert world.places("1") == {("Tech House", "High")}


@pytest.mark.parametrize("to", ["Tech House Med", "Deep House Med"])
def test_an_edit_after_a_full_gate_nobody_answered_is_not_undone(library_world, to):
    """That run read every genre playlist and wrote none, so the old place still lists the track."""
    world = library_world
    _refile(world, ("Deep House", "Low"), ("Tech House", "High"))
    _apply(_plan(world, "Tech House"))
    _plan(world, run_id="gate")
    world.take_off("Tech House High", "r1")
    world.put_in(to, "r1", at="2099-01-01T10:00:00+00:00")
    assert _full(world)["r1"].outcome != edits.REKORDBOX
    assert "r1" in world.held(to) and "r1" not in world.held("Tech House High")


@pytest.mark.parametrize("beside", [False, True])
@pytest.mark.parametrize("to", ["Tech House Med", "Deep House Med"])
def test_an_edit_after_one_both_sides_made_beside_a_named_run_is_not_undone(library_world, to, beside):
    """The run found the track where rekordbox has it and wrote nothing for it, its snapshot following.

    ``beside`` is another track the run puts on the same playlist.
    """
    world = library_world
    _refile(world, ("Deep House", "Low"), ("Tech House", "High"))
    world.put_in("Tech House High", "r1", at="2026-12-01T10:00:00+00:00")
    if beside:
        world.sql(
            "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, rb_local_deleted, created_at, "
            "updated_at) VALUES ('beside', ?, '2', 2, 0, ?, ?)", world.playlists[("Tech House", "High")],
            "2026-11-05 10:00:00.000 +00:00", "2026-11-05 10:00:00.000 +00:00",
        )
    _apply(_plan(world, "Tech House"))
    world.take_off("Tech House High", "r1")
    world.put_in(to, "r1", at="2099-01-01T10:00:00+00:00")
    assert _full(world)["r1"].outcome != edits.REKORDBOX
    assert "r1" in world.held(to) and "r1" not in world.held("Tech House High")


def test_a_move_beside_a_replaced_release_is_carried_when_no_folder_was_named(library_world):
    """A run over every folder keeps no old name, so a person's later move is theirs."""
    world = library_world
    replaced(world, "Deep House Low")
    _refile(world, ("Deep House", "Low"), ("Tech House", "High"))
    _full(world, "one")
    _full(world, "two")
    world.take_off("Tech House High", "r1")
    world.put_in("Tech House Med", "r1", at="2099-01-01T10:00:00+00:00")
    assert _full(world, "three")["r1"].outcome == edits.MOVE
    assert world.held("Tech House Med") == ["r1"] and world.held("Tech House High") == []


@pytest.mark.parametrize("second", ["High", "with vox"])
def test_a_release_replaced_where_rekordbox_took_it_off_is_no_edit_after_a_named_run(library_world, second):
    """Its old name let go of the snapshot, the new one would read as put there by a person."""
    world = library_world
    title, at = f"Tech House {second}", "2026-11-02 10:00:00.000 +00:00"
    world.sql(
        "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, rb_local_deleted, created_at, "
        "updated_at) VALUES ('two', ?, '1', 1, 0, ?, ?)", world.playlists[("Tech House", second)], at, at,
    )
    _full(world, "one")
    _full(world, "two")
    assert world.held(title) == ["r1"]
    world.sql("UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE ID = 'two'")
    genre = world.genre_row("1")
    replaced(world, *HOLDING, title)
    _apply(_plan(world, "Tech House"))
    assert agreed(world, title) == {"r1"}
    assert _full(world) == {}
    assert world.genre_row("1") == genre and world.places("1") == {("Deep House", "Low")}
    assert world.held("Deep House Low") == [NEW] and world.held(title) == []


def test_a_release_swapped_by_hand_on_one_playlist_is_no_swap_after_a_named_run(library_world):
    """What the run put on another playlist says nothing of those it did not touch."""
    world = library_world
    world.take_off(MONTHLY, "r1")
    _apply(_plan(world, "Favorites"))
    replaced(world, "Deep House Low")
    before = {title: world.held(title) for title in (SOURCE, MONTHLY)}
    assert _full(world)["r1"].outcome == edits.HELD
    assert {title: world.held(title) for title in before} == before and before[SOURCE] == ["r1"]


def test_what_a_named_run_moved_is_kept_until_every_genre_playlist_is_read(library_world, monkeypatch):
    world = library_world
    world.move_in_rekordbox("1", ("Deep House", "High"), "2026-11-05 10:00:00.000 +00:00")
    _apply(_plan(world, "Deep House"))
    _apply(_plan(world, "Deep House", "Favorites", run_id="still"))
    assert set(_record(world.cfg)["Deep House"]["partial"]) == {"r1"}
    real = world.account.playlist_listing

    def unread(playlist_id, **how):
        if world.account.titles[playlist_id] == "Tech House Med":
            raise refuse("label-playlist-unreadable", "down", origin=("test",))
        return real(playlist_id, **how)

    with monkeypatch.context() as patched:
        patched.setattr(world.account, "playlist_listing", unread, raising=False)
        _plan(world, run_id="unread")
    assert set(_record(world.cfg)["Deep House"]["partial"]) == {"r1"}
    _plan(world, run_id="full")
    assert "partial" not in _record(world.cfg)["Deep House"]


def test_a_run_over_every_genre_folder_remembers_no_move(library_world):
    world = library_world
    world.move_in_rekordbox("1", ("Deep House", "High"), "2026-11-05 10:00:00.000 +00:00")
    _apply(_plan(world, *(one.name for one in account_mirror.read_library(world.cfg).folders if one.edits == edits.GENRE)))
    assert world.held("Deep House High") == ["r1"] and "partial" not in _record(world.cfg)["Deep House"]


@pytest.mark.parametrize("named", ["Deep House", "Favorites", "INBOX"])
def test_a_release_replaced_on_a_folder_left_out_too_is_not_followed_and_nothing_is_undone(library_world, named):
    """The next full run follows it everywhere, as if this one had not been (U1242)."""
    world = library_world
    replaced(world, *HOLDING)
    kept, wrote = _record(world.cfg), (list(world.account.added), list(world.account.removed))
    _apply(_plan(world, named))
    now = _record(world.cfg)
    assert {name: now[name] for name in now if name != named} == {name: kept[name] for name in kept if name != named}
    assert ledger.mirror_links(world.cfg)["1"][0] == "r1"
    assert (world.account.added, world.account.removed) == wrote
    _apply(_plan(world, run_id="full"))
    assert [agreed(world, title) for title in HOLDING] == [{NEW}] * 4
    assert (world.account.added, world.account.removed) == wrote
    untouched(world)
    world.plans_nothing()


def test_a_release_replaced_on_the_folders_named_alone_is_followed_there(library_world):
    world = library_world
    replaced(world, *HOLDING)
    kept = _record(world.cfg)
    _apply(_plan(world, "Deep House", "Favorites", "INBOX"))
    now = _record(world.cfg)
    assert [agreed(world, title) for title in HOLDING] == [{NEW}] * 4
    assert {name: now[name] for name in ("Tech House",)} == {name: kept[name] for name in ("Tech House",)}


def test_what_a_named_run_moved_follows_a_release_replaced_since(library_world):
    world = library_world
    world.move_in_rekordbox("1", ("Deep House", "High"), "2026-11-05 10:00:00.000 +00:00")
    _apply(_plan(world, "Deep House"))
    replaced(world, "Deep House High", SOURCE, MONTHLY, INBOX_A)
    world.put_in("Tech House Med", NEW)
    assert _full(world)[NEW].outcome == edits.HELD
    assert set(_record(world.cfg)["Deep House"]["partial"]) == {NEW}


def test_an_edit_in_a_whole_tree_is_decided_as_ever(library_world: Library):
    """Favorites is one folder, so a run that names it reads all an edit there is told by."""
    world = library_world
    world.put_in("All Favorites", "r2")
    shared = account_mirror.Shared(world.cfg, lambda: world.account, _run("Favorites"))
    (one,) = shared.reading().decided.decisions
    assert one.outcome == edits.FAVOURITE


def test_a_track_a_playlist_left_out_held_is_not_counted_for_download(library_world):
    world = library_world
    world.put_in("Deep House High", "r9")
    _apply(_plan(world))
    path = config.state_path("outbound_writes", world.cfg)
    document = json.loads(path.read_text(encoding="utf-8"))
    document["mirrors"]["Deep House"]["playlists"]["Deep House High"]["agreed"] = ["r9"]
    path.write_text(json.dumps(document), encoding="utf-8")
    world.put_in(INBOX_A, "r9")
    shared = account_mirror.Shared(world.cfg, lambda: world.account, _run("INBOX"))
    (one,) = shared.reading().decided.decisions
    assert (one.track, one.outcome, one.acquire) == ("r9", edits.HELD, False)


# The gate, its digest and the frozen plan


def test_the_digest_names_the_folders_so_two_runs_that_write_alike_are_two_plans(world):
    world.mirror(folder("Techno", Low=(1,)))
    whole, named = (_plan(world, *names, run_id="r", record=False) for names in ((), ("Techno",)))
    assert [one.identity() for one in whole.steps] == [one.identity() for one in named.steps]
    assert whole.digest() != named.digest()


def test_an_answer_rebuilds_the_named_plan_with_what_it_left_out(world):
    _moved(world)
    shown = _plan(world, "Techno")
    frozen, said = mirror_frozen.load(world.cfg, RUN)
    assert frozen is not None, said
    assert frozen.library.named == ("Techno",)
    assert frozen.library.folders == world.library.folders[:1] and frozen.library.left == world.library.folders[1:]
    answered = _plan(world, "Techno", decided=True)
    assert answered.digest() == shown.digest()
    assert answered.steps[0].detail == shown.steps[0].detail


@pytest.mark.parametrize("shown, asked", [(("Techno",), ()), (("Techno",), ("Techno", "Soul")), ((), ("Techno",))])
def test_an_answer_continued_over_other_folders_is_refused_before_the_account_is_asked(world, monkeypatch, shown, asked):
    _three(world)
    _plan(world, *shown)
    reached: list[str] = []
    monkeypatch.setattr(world.account, "folders", lambda: reached.append("asked"), raising=False)
    with pytest.raises(CratekitError) as caught:
        _plan(world, *asked, decided=True)
    assert caught.value.cause.reason == "decision-stale" and reached == []
    assert caught.value.cause.detail["shown"] == list(shown)


# Through the verb


def _settled(monkeypatch) -> list[str]:
    """Every write made, the rekordbox side never planned again, and one mirrored folder's name."""
    assert _answered()[0] == OK
    monkeypatch.setattr(rekordbox, "plan_area", _not_planned)
    return [*ONLY_MIRROR, "--folder"]


def _first_folder(cfg) -> str:
    return account_mirror.read_library(cfg).folders[0].name


def _shown(run_id: str) -> dict:
    code, envelope = drive(["run", "show", run_id])
    assert code == OK, envelope
    return envelope["data"]["summary"]["gate"]


def test_the_verb_plans_asks_and_writes_the_folder_named_and_the_gate_says_which(crate, monkeypatch):
    cfg, _fake, held, _inbox, _ids = crate
    argv = _settled(monkeypatch)
    name = _first_folder(cfg)
    _made_after(cfg)
    refused = _refused([*argv, name], ACCOUNT_GATE)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["only these mirrored folders"] == name
    assert [one["step"] for one in shown["items"]] == [f"mirror:{name}"]
    _decided(refused["run_id"], ACCOUNT_GATE)
    code, done = _again(refused["run_id"], [*argv, name])
    assert code == OK, done
    assert _on_account(held, "Made After The Gate")
    assert mirror_scope.CHANGED not in [one["code"] for one in done["warnings"]]


def test_a_run_continued_over_other_folders_is_refused_and_the_right_one_still_applies(crate, monkeypatch):
    cfg, _fake, held, _inbox, _ids = crate
    argv = _settled(monkeypatch)
    name = _first_folder(cfg)
    _made_after(cfg)
    run_id = _refused([*argv, name], ACCOUNT_GATE)["run_id"]
    _decided(run_id, ACCOUNT_GATE)
    code, envelope = _again(run_id, ONLY_MIRROR)
    assert code == STALE, envelope
    assert not _on_account(held, "Made After The Gate")
    assert _again(run_id, [*argv, name])[0] == OK
    assert _on_account(held, "Made After The Gate")


@pytest.mark.parametrize("beside", [[], ["--only", "file"], ["--only", "mirror", "--only", "file"]])
def test_folder_beside_any_step_but_the_mirror_is_refused(machine, beside):
    code, envelope = drive(["organize", *beside, "--folder", "Techno"])
    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == mirror_scope.USAGE_REASON


def test_an_unknown_folder_ends_the_run_with_no_gate(crate, monkeypatch):
    argv = _settled(monkeypatch)
    code, envelope = drive([*argv, "No Such Folder"])
    assert code == int(ExitCode.PRECONDITION), envelope
    assert envelope["cause"]["reason"] == mirror_scope.UNKNOWN_REASON
    with pytest.raises(CratekitError):
        gates.load(envelope["run_id"])


# A library written after the plan began


def test_a_library_written_since_is_said_by_the_gate_read_again_and_by_the_answer(crate, monkeypatch):
    cfg, _fake, held, _inbox, _ids = crate
    _settled(monkeypatch)
    refused = _refused(ONLY_MIRROR, ACCOUNT_GATE)
    run_id, name = refused["run_id"], _first_folder(cfg)
    assert mirror_scope.CHANGED_FACT not in refused["cause"]["detail"]["shown"]
    assert mirror_scope.CHANGED_FACT not in _shown(run_id)["shown"]
    _made_after(cfg)
    said = _shown(run_id)["shown"][mirror_scope.CHANGED_FACT]
    assert said.startswith(f"rekordbox holds {name} differently now")
    assert f"plan it again in place with: crate --run {run_id} {shlex.join(ONLY_MIRROR)}" in said
    _decided(run_id, ACCOUNT_GATE)
    code, done = _again(run_id, ONLY_MIRROR)
    assert code == OK, done
    (warned,) = [one["message"] for one in done["warnings"] if one["code"] == mirror_scope.CHANGED]
    assert name in warned and "The answer stands for what its gate showed" in warned and "--run" not in warned
    assert mirror_scope.CHANGED_FACT in _areas(done)["account"]["facts"]
    # IT APPLIED WHAT ITS GATE SHOWED (R-2809).
    assert not _on_account(held, "Made After The Gate")
    assert _account_steps(done)


def test_a_write_landing_while_the_plan_is_made_is_said_on_the_gate_it_shows(crate, monkeypatch):
    _settled(monkeypatch)
    real = account_mirror.read_library
    reads: list[int] = []

    def read(cfg, **how):
        reads.append(1)
        found = real(cfg, **how)
        if len(reads) == 1:
            _made_after(cfg)
        return found

    monkeypatch.setattr(account_mirror, "read_library", read)
    refused = _refused(ONLY_MIRROR, ACCOUNT_GATE)
    assert "differently now" in refused["cause"]["detail"]["shown"][mirror_scope.CHANGED_FACT]
    # Planned again in place, it is in the plan and nothing is said.
    monkeypatch.setattr(account_mirror, "read_library", real)
    code, again = _again(refused["run_id"], ONLY_MIRROR)
    assert code == ASKED
    assert mirror_scope.CHANGED_FACT not in again["cause"]["detail"]["shown"]


def test_a_library_put_back_as_planned_is_no_longer_said_to_have_changed(crate, monkeypatch):
    """The gate's own words were of the library as it stood then, so the read made now replaces them."""
    cfg = crate[0]
    _settled(monkeypatch)
    real, reads = account_mirror.read_library, []

    def read(cfg, **how):
        reads.append(1)
        found = real(cfg, **how)
        return replace(found, folders=found.folders[1:]) if len(reads) == 2 else found

    monkeypatch.setattr(account_mirror, "read_library", read)
    refused = _refused(ONLY_MIRROR, ACCOUNT_GATE)
    assert mirror_scope.CHANGED_FACT in refused["cause"]["detail"]["shown"]
    assert mirror_scope.CHANGED_FACT not in _shown(refused["run_id"])["shown"]
    _made_after(cfg)
    assert mirror_scope.CHANGED_FACT in _shown(refused["run_id"])["shown"]


def test_another_gate_read_again_reads_no_library():
    gate = {"name": "organize.rekordbox.approve", "shown": {"steps": 1}, "continue": "crate organize"}
    assert runs._since_shown(None, gate) is gate


def test_a_library_that_cannot_be_read_again_is_never_said_to_be_unchanged(crate, monkeypatch):
    _settled(monkeypatch)
    run_id = _refused(ONLY_MIRROR, ACCOUNT_GATE)["run_id"]

    def away(*_args, **_how):
        raise refuse("library-volume-not-mounted", "the volume is away", origin=("test",))

    monkeypatch.setattr(account_mirror, "read_library", away)
    assert _shown(run_id)["shown"][mirror_scope.CHANGED_FACT] == (
        "whether rekordbox was written since this plan began could not be read: the volume is away"
    )
    _decided(run_id, ACCOUNT_GATE)
    code, done = _again(run_id, ONLY_MIRROR)
    assert code == OK, done
    assert mirror_scope.CHANGED in [one["code"] for one in done["warnings"]]


def test_only_what_the_mirror_copies_of_the_folders_planned_counts_as_changed():
    whole = account_mirror.Library(folders=(folder("Techno", Low=(1, 2)), folder("Soul", Low=(3,))))
    named = mirror_scope.narrowed(whole, ["Techno"])

    def now(techno: mirror.Folder, soul: mirror.Folder) -> account_mirror.Library:
        return account_mirror.Library(folders=(techno, soul))

    techno, soul = whole.folders
    assert mirror_scope.differs(whole, now(folder("Techno", Low=(2, 1)), soul)) == ()
    assert mirror_scope.differs(whole, now(folder("Techno", Low=(1,)), soul)) == ("Techno",)
    assert mirror_scope.differs(whole, now(techno, folder("Soul", Low=()))) == ("Soul",)
    assert mirror_scope.differs(named, now(techno, folder("Soul", Low=()))) == ()
    assert mirror_scope.differs(named, account_mirror.Library(folders=(soul,))) == ("Techno",)
    cause = refuse("account-mirror-ambiguous", "two of them", origin=("test",)).cause
    assert mirror_scope.differs(whole, account_mirror.Library(folders=(soul,), refused={"Techno": cause})) == ("Techno",)

