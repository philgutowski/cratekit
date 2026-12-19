"""U1160: a folder or playlist renamed in rekordbox renames its mirror on the account.

Driven at :func:`account_mirror.add_steps` over the recording fake account, the
library handed in with the node ids rekordbox keeps through a rename. D1 applies.
"""

from __future__ import annotations

import json

import pytest

from cratekit.core import config, provider_gate
from cratekit.core.cause import CratekitError, Scope, refuse
from cratekit.modules.outbound import ledger, mirror, mirror_tie
from cratekit.organize import account_mirror
from cratekit.organize.steps import LISTED, NOTHING, PLANNED, REFUSED, Area
from tests import outbound_fakes
from tests.test_genre_favorites import db as db  # noqa: PLC0414 - fixture
from tests.test_label_workers import installed as installed  # noqa: PLC0414 - fixture
from tests.test_organize_mirror import World, row
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414

#: The rekordbox node ids of the made up library: one genre folder, its playlists.
SOUL, LOW, HIGH, VOX = "9001", "9101", "9102", "9103"
#: The Favorites folder, its source playlist and one month.
FAVES, ALL, MONTH = "9201", "9202", "9203"


def genre(name: str, node: str = SOUL, **playlists: tuple[str, tuple[int, ...]]) -> mirror.Folder:
    """A genre folder, each keyword a band's ``(node id, row numbers)``."""
    return mirror.Folder(
        name=name,
        node_id=node,
        playlists=tuple(
            mirror.Source(mirror.title(name, band), tuple(row(n) for n in numbers), node_id=pid)
            for band, (pid, numbers) in playlists.items()
        ),
    )


def soul(name: str = "Soul", **bands: tuple[str, tuple[int, ...]]) -> mirror.Folder:
    return genre(name, **(bands or {"Low": (LOW, (1, 2)), "High": (HIGH, (3,))}))


def favorites(name: str) -> mirror.Folder:
    """The Favorites folder as the library reads it: ``All Favorites`` keeps its title."""
    return mirror.Folder(
        name=name,
        node_id=FAVES,
        playlists=(
            mirror.Source("All Favorites", (row(1), row(2)), node_id=ALL),
            mirror.Source(mirror.title(name, "2026-11"), (row(2),), node_id=MONTH),
        ),
    )


@pytest.fixture
def world(installed, monkeypatch) -> World:
    return World(installed, monkeypatch)


def _step(area: Area, name: str):
    (found,) = [step for step in area.steps if step.key == f"mirror:{name}"]
    return found


def _titles(world: World, folder: str) -> dict[str, list[str]]:
    """Each playlist in the account folder of ``folder``, by title, with its tracks."""
    fid = world.folder_id(folder)
    return {
        world.account.titles[pid]: list(world.account.playlists[pid])
        for pid, held in world.account.placed.items()
        if held == fid
    }


def _ledger(world: World) -> dict:
    return json.loads(config.state_path("outbound_writes", world.cfg).read_text("utf-8"))["mirrors"]


def _no_create(account: outbound_fakes.FakeAccount) -> tuple[list, list]:
    return list(account.created), list(account.folders_created)


# ── the brief's scenarios ──


def test_a_genre_folder_renamed_plans_one_folder_rename_and_every_title_under_it(world):
    world.mirror(soul())
    world.run()
    before = _no_create(world.account)
    fid = world.folder_id("Soul")
    world.mirror(soul("Neo Soul"))
    area = world.plan()
    step = _step(area, "Neo Soul")
    assert step.state == PLANNED
    assert step.counts["rename"] == 3
    assert step.counts["create folder"] == 0 and step.counts["create playlist"] == 0
    assert step.counts["add"] == 0 and step.counts["remove"] == 0
    assert step.detail.startswith("rename the root folder 'Soul' to 'Neo Soul', rename 2 playlist(s)")
    assert step.items[0]["renamed from"] == "Soul"
    assert {item["playlist"]: item["renamed from"] for item in step.items[1:]} == {
        "Neo Soul High": "Soul High", "Neo Soul Low": "Soul Low",
    }
    # NO LEFTOVER LINE for the old name: the library holds it, renamed.
    assert [one.key for one in area.steps] == ["mirror:Neo Soul"]
    world.apply(area)
    assert _no_create(world.account) == before
    assert world.account.folders_renamed == [(fid, "Neo Soul")]
    assert world.folder_id("Neo Soul") == fid
    assert _titles(world, "Neo Soul") == {"Neo Soul Low": ["r1", "r2"], "Neo Soul High": ["r3"]}
    held = _ledger(world)
    assert set(held) == {"Neo Soul"}
    assert held["Neo Soul"]["node_id"] == SOUL and "account_name" not in held["Neo Soul"]
    assert {title: (one["node_id"], "account_title" in one) for title, one in held["Neo Soul"]["playlists"].items()} == {
        "Neo Soul Low": (LOW, False), "Neo Soul High": (HIGH, False),
    }
    # And the next run plans nothing.
    again = world.plan()
    assert _step(again, "Neo Soul").state == NOTHING
    assert [one.key for one in again.steps] == ["mirror:Neo Soul"]


def test_the_favorites_folder_renamed_renames_it_and_its_months_and_keeps_all_favorites(world):
    """The 2026-12-07 case: the folder renamed by hand, its months under it."""
    world.mirror(favorites("Favorites"))
    world.run()
    all_id = world.playlist_id("All Favorites")
    world.mirror(favorites("FAVORITES"))
    area = world.plan()
    step = _step(area, "FAVORITES")
    assert step.counts["rename"] == 2 and step.counts["create folder"] == 0
    assert step.counts["create playlist"] == 0
    world.apply(area)
    assert world.account.folders_created == ["Favorites"]
    assert _titles(world, "FAVORITES") == {"All Favorites": ["r1", "r2"], "FAVORITES 2026-11": ["r2"]}
    assert world.playlist_id("All Favorites") == all_id
    assert all_id not in {pid for pid, _name in world.account.renamed}
    assert set(_ledger(world)) == {"FAVORITES"}
    assert _step(world.plan(), "FAVORITES").state == NOTHING


def test_a_playlist_renamed_inside_a_folder_is_renamed_alone(world):
    world.mirror(soul())
    world.run()
    low = world.playlist_id("Soul Low")
    world.mirror(soul(Deep=(LOW, (1, 2)), High=(HIGH, (3,))))
    area = world.plan()
    step = _step(area, "Soul")
    assert step.counts["rename"] == 1 and step.counts["create playlist"] == 0
    assert "renamed from" not in step.items[0]
    world.apply(area)
    assert world.account.renamed == [(low, "Soul Deep")]
    assert world.account.folders_renamed == []
    assert _titles(world, "Soul") == {"Soul Deep": ["r1", "r2"], "Soul High": ["r3"]}
    assert set(_ledger(world)["Soul"]["playlists"]) == {"Soul Deep", "Soul High"}
    assert _step(world.plan(), "Soul").state == NOTHING


def test_a_folder_deleted_keeps_the_leftover_line_and_removes_nothing(world):
    world.mirror(soul(), genre("House", "9002", Low=("9111", (5,))))
    world.run()
    before = (dict(world.account.folder_names), dict(world.account.titles))
    world.mirror(genre("House", "9002", Low=("9111", (5,))))
    area = world.plan()
    left = _step(area, "Soul")
    assert left.state == LISTED
    assert left.detail == (
        "the library no longer holds a folder named 'Soul', so its mirror is left on the "
        "account as it is and nothing is removed"
    )
    world.apply(area)
    assert (dict(world.account.folder_names), dict(world.account.titles)) == before
    assert world.account.taken == [] and world.account.folders_renamed == []


def test_a_record_with_no_node_id_and_two_candidates_ties_none_and_is_named(world):
    # Mirrored before node ids were recorded.
    world.mirror(mirror.Folder(name="Soul", playlists=(mirror.Source("Soul Low", (row(1),)),)))
    world.run()
    assert "node_id" not in _ledger(world)["Soul"]
    # Two rekordbox folders now take the name, which the library refuses by name.
    twice = refuse(mirror.AMBIGUOUS_REASON, "two folders named Soul", scope=Scope.SOURCE).cause
    world.mirror(refused={"Soul": twice})
    world.library = account_mirror.Library(refused={"Soul": twice})
    area = world.plan()
    step = _step(area, "Soul")
    assert step.state == REFUSED and "two folders named Soul" in step.detail
    # Named once, never listed as one the library left, and given no node id.
    assert [one.key for one in area.steps] == ["mirror:Soul"]
    world.apply(area)
    assert "node_id" not in _ledger(world)["Soul"]


def test_a_node_two_records_hold_ties_none_and_is_named(world):
    world.mirror(soul(), genre("House", "9002", Low=("9111", (5,))))
    world.run()
    document = json.loads(config.state_path("outbound_writes", world.cfg).read_text("utf-8"))
    document["mirrors"]["House"]["node_id"] = SOUL
    config.state_path("outbound_writes", world.cfg).write_text(json.dumps(document), "utf-8")
    world.mirror(soul("Neo Soul"))
    area = world.plan()
    step = _step(area, "Neo Soul")
    assert step.state == REFUSED
    assert "the ledger records 2 mirrors, 'House', 'Soul'" in step.detail
    # Neither record is read as one the library left.
    assert [one.key for one in area.steps] == ["mirror:Neo Soul"]
    world.apply(area)
    assert world.account.folders_renamed == [] and set(_ledger(world)) == {"House", "Soul"}


def test_a_rename_and_a_membership_change_land_in_one_run(world):
    world.mirror(soul())
    world.run()
    world.mirror(soul("Neo Soul", Low=(LOW, (1,)), High=(HIGH, (3, 4))))
    area = world.plan()
    step = _step(area, "Neo Soul")
    assert step.counts["rename"] == 3 and step.counts["add"] == 1 and step.counts["remove"] == 1
    world.apply(area)
    assert _titles(world, "Neo Soul") == {"Neo Soul Low": ["r1"], "Neo Soul High": ["r3", "r4"]}
    assert _step(world.plan(), "Neo Soul").state == NOTHING


class HoursLine(outbound_fakes.StrictAccount):
    """An account whose hour's line is reached at the Nth playlist rename."""

    def __init__(self, *args, line: int, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.line = line

    def rename_playlist(self, playlist_id: str, name: str) -> None:
        if len(self.renamed) + 1 >= self.line:
            raise refuse(provider_gate.BUDGET, "the hour's line was reached", scope=Scope.RUN)
        super().rename_playlist(playlist_id, name)


def test_an_apply_stopped_at_the_hours_line_part_way_leaves_a_ledger_a_resume_finishes(installed, monkeypatch):
    world = World(installed, monkeypatch)
    world.mirror(soul())
    world.run()
    stopped = HoursLine(catalog=world.account.catalog, line=2)
    stopped.__dict__.update({k: v for k, v in world.account.__dict__.items() if k not in ("line",)})
    world.account = stopped
    world.mirror(soul("Neo Soul"))
    area = world.plan()
    with pytest.raises(CratekitError) as excinfo:
        world.apply(area)
    assert excinfo.value.cause.reason == provider_gate.BUDGET
    # THE FOLDER LANDED AND ITS NAME IS DROPPED; every title the account may
    # still carry is kept, so the resume renames again.
    held = _ledger(world)["Neo Soul"]
    assert "account_name" not in held
    assert {title: one.get("account_title") for title, one in held["playlists"].items()} == {
        "Neo Soul High": "Soul High", "Neo Soul Low": "Soul Low",
    }
    stopped.line = 99
    resumed = world.plan()
    step = _step(resumed, "Neo Soul")
    assert step.counts["rename"] == 2 and step.counts["create playlist"] == 0
    world.apply(resumed)
    assert _titles(world, "Neo Soul") == {"Neo Soul Low": ["r1", "r2"], "Neo Soul High": ["r3"]}
    assert _step(world.plan(), "Neo Soul").state == NOTHING


# ── what the tie refuses, and keeps apart ──


def test_two_playlists_swapping_titles_rename_both_and_keep_their_tracks(world):
    world.mirror(soul())
    world.run()
    world.mirror(soul(Low=(HIGH, (3,)), High=(LOW, (1, 2))))
    area = world.plan()
    assert _step(area, "Soul").counts["rename"] == 2
    world.apply(area)
    assert _titles(world, "Soul") == {"Soul High": ["r1", "r2"], "Soul Low": ["r3"]}
    assert _step(world.plan(), "Soul").state == NOTHING


def test_a_playlist_renamed_onto_a_deleted_ones_title_takes_its_mirror_as_before(world):
    world.mirror(soul(Low=(LOW, (1,)), High=(HIGH, (3,)), Vox=(VOX, (4,))))
    world.run()
    vox, low = world.playlist_id("Soul Vox"), world.playlist_id("Soul Low")
    # Vox deleted in rekordbox, then Low renamed Vox, and a track added to High.
    world.mirror(soul(Vox=(LOW, (1,)), High=(HIGH, (3, 5))))
    area = world.plan()
    step = _step(area, "Soul")
    assert step.state == PLANNED and step.counts["rename"] == 0
    assert any(line.startswith(f"Soul Low ({low})") for line in (i["playlist"] for i in step.items if i["action"] == mirror.LEFT))
    world.apply(area)
    assert world.account.renamed == []
    assert world.account.playlists[vox] == ["r1"] and world.account.playlists[low] == ["r1"]
    assert _titles(world, "Soul")["Soul High"] == ["r3", "r5"]
    held = _ledger(world)["Soul"]["playlists"]
    assert held["Soul Vox"]["node_id"] == LOW and "node_id" not in held["Soul Low"]
    again = world.plan()
    assert _step(again, "Soul").state == NOTHING


def test_a_folder_renamed_onto_a_deleted_folders_name_takes_its_mirror_as_before(world):
    world.mirror(soul(), genre("House", "9002", Low=("9111", (5,))))
    world.run()
    house = world.folder_id("House")
    world.mirror(genre("House", SOUL, Low=(LOW, (1, 2)), High=(HIGH, (3,))))
    area = world.plan()
    assert _step(area, "House").state == PLANNED and _step(area, "House").counts["rename"] == 0
    assert _step(area, "Soul").state == LISTED
    world.apply(area)
    assert world.account.folders_renamed == [] and world.folder_id("House") == house
    held = _ledger(world)
    assert held["House"]["node_id"] == SOUL and "node_id" not in held["Soul"]
    assert _step(world.plan(), "House").state == NOTHING


def test_two_folders_swapping_names_are_refused_and_named(world):
    world.mirror(soul(), genre("House", "9002", Low=("9111", (5,))))
    world.run()
    world.mirror(genre("House", SOUL, Low=(LOW, (1, 2))), genre("Soul", "9002", Low=("9111", (5,))))
    area = world.plan()
    assert _step(area, "House").state == REFUSED and _step(area, "Soul").state == REFUSED
    assert "swap" in _step(area, "House").detail
    assert [one.key for one in area.steps] == ["mirror:House", "mirror:Soul"]
    world.apply(area)
    assert world.account.folders_renamed == [] and world.account.renamed == []


def test_a_folder_renamed_while_a_new_one_takes_its_old_name_waits_a_run(world):
    world.mirror(soul())
    world.run()
    fid = world.folder_id("Soul")
    world.mirror(soul("Neo Soul"), genre("Soul", "9003", Low=("9121", (7,))))
    area = world.plan()
    assert _step(area, "Neo Soul").state == PLANNED
    assert _step(area, "Soul").state == REFUSED
    world.apply(area)
    assert world.account.folder_names[fid] == "Neo Soul"
    # The rename landed, so the new folder is made the next run, apart.
    again = world.plan()
    assert _step(again, "Soul").state == PLANNED and _step(again, "Soul").counts["create folder"] == 1
    world.apply(again)
    assert world.folder_id("Soul") != fid and _titles(world, "Soul") == {"Soul Low": ["r7"]}


def test_a_rename_onto_a_root_folder_a_person_made_is_refused(world):
    world.mirror(soul())
    world.run()
    world.account.folder_names["hand-1"] = "Neo Soul"
    world.mirror(soul("Neo Soul"))
    step = _step(world.plan(), "Neo Soul")
    assert step.state == REFUSED and "already holds 1 other root folder" in step.detail


def test_a_record_with_no_node_id_ties_by_name_and_is_given_its_node(world):
    world.mirror(mirror.Folder(name="Soul", playlists=(mirror.Source("Soul Low", (row(1),)),)))
    world.run()
    world.mirror(genre("Soul", Low=(LOW, (1,))))
    area = world.plan()
    assert _step(area, "Soul").state == NOTHING
    # A run that records keeps the tie before anything reads it.
    account_mirror.add_steps(world.cfg, Area(name="account"), lambda: world.account,
                             account_mirror.Run(run_id="r1", record=True))
    held = _ledger(world)["Soul"]
    assert held["node_id"] == SOUL and held["playlists"]["Soul Low"]["node_id"] == LOW


def test_a_report_ties_in_memory_and_writes_nothing(world):
    world.mirror(soul())
    world.run()
    before = _ledger(world)
    world.mirror(soul("Neo Soul"))
    area = Area(name="account")
    account_mirror.add_steps(world.cfg, area, lambda: world.account, account_mirror.Run(run_id="r2"))
    assert _step(area, "Neo Soul").counts["rename"] == 3
    assert _ledger(world) == before


def test_a_playlist_read_back_under_another_title_keeps_the_title_carried(world):
    world.mirror(soul())
    world.run()

    class Lagging(outbound_fakes.StrictAccount):
        def folder_playlists(self, folder_id):
            return {pid: "stale" for pid in super().folder_playlists(folder_id)}

    lagging = Lagging(catalog=world.account.catalog)
    lagging.__dict__.update(world.account.__dict__)
    world.account = lagging
    world.mirror(soul(Deep=(LOW, (1, 2)), High=(HIGH, (3,))))
    area = world.plan()
    with pytest.raises(CratekitError) as excinfo:
        world.apply(area)
    assert excinfo.value.cause.detail["problem"] == "read-back-differs"
    assert _ledger(world)["Soul"]["playlists"]["Soul Deep"]["account_title"] == "Soul Low"


# ── the ties the mutation table asked for ──


def test_a_folder_deleted_and_made_again_under_its_name_ties_by_name(world):
    """A record whose node is gone ties by name, as every record did before (today's behaviour)."""
    world.mirror(soul())
    world.run()
    fid = world.folder_id("Soul")
    world.mirror(genre("Soul", "9004", Low=("9131", (1, 2)), High=("9132", (3,))))
    area = world.plan()
    assert _step(area, "Soul").state == NOTHING
    world.run()
    assert world.account.folders_created == ["Soul"] and world.folder_id("Soul") == fid
    # A run that records gives the record the node it ties to now.
    account_mirror.add_steps(world.cfg, Area(name="account"), lambda: world.account,
                             account_mirror.Run(run_id="r3", record=True))
    held = _ledger(world)["Soul"]
    assert held["node_id"] == "9004" and held["playlists"]["Soul Low"]["node_id"] == "9131"


def test_two_playlist_records_of_one_node_tie_none_and_are_named(world):
    world.mirror(soul())
    world.run()
    path = config.state_path("outbound_writes", world.cfg)
    document = json.loads(path.read_text("utf-8"))
    document["mirrors"]["Soul"]["playlists"]["Soul High"]["node_id"] = LOW
    path.write_text(json.dumps(document), "utf-8")
    world.mirror(soul(Deep=(LOW, (1, 2)), High=(HIGH, (3,))))
    area = world.plan()
    step = _step(area, "Soul")
    assert step.state == REFUSED and "'Soul High', 'Soul Low'" in step.detail
    world.apply(area)
    assert world.account.renamed == [] and world.account.created == ["Soul Low", "Soul High"]


def test_a_playlist_renamed_while_a_new_one_takes_its_old_title_is_made_beside_it(world):
    world.mirror(soul())
    world.run()
    low = world.playlist_id("Soul Low")
    world.mirror(soul(Deep=(LOW, (1, 2)), Low=("9104", (5,)), High=(HIGH, (3,))))
    area = world.plan()
    step = _step(area, "Soul")
    assert step.counts["rename"] == 1 and step.counts["create playlist"] == 1 and step.counts["left"] == 0
    world.apply(area)
    assert world.playlist_id("Soul Deep") == low
    assert _titles(world, "Soul") == {"Soul Deep": ["r1", "r2"], "Soul Low": ["r5"], "Soul High": ["r3"]}
    assert _step(world.plan(), "Soul").state == NOTHING


def test_a_folder_holding_only_all_favorites_renamed_is_one_folder_rename(world):
    only = mirror.Folder(name="Favorites", node_id=FAVES, playlists=(mirror.Source("All Favorites", (row(1),), node_id=ALL),))
    world.mirror(only)
    world.run()
    world.mirror(mirror.Folder(name="FAVORITES", node_id=FAVES, playlists=only.playlists))
    area = world.plan()
    step = _step(area, "FAVORITES")
    assert step.state == PLANNED and step.counts["rename"] == 1
    world.apply(area)
    assert sorted(world.account.folders().values()) == ["FAVORITES"]
    assert _step(world.plan(), "FAVORITES").state == NOTHING


def test_a_rename_is_digested_and_a_plan_with_none_keeps_its_digest():
    from dataclasses import replace

    plain = mirror.FolderPlan(
        "Soul", mirror.REUSE, "f", playlists=(mirror.PlaylistPlan("Soul Low", mirror.REUSE, "p1"),)
    )
    assert plain.identity()["folder"] == ["Soul", mirror.REUSE, "f", ""]
    assert plain.identity()["playlists"] == [["Soul Low", mirror.REUSE, "p1", False, [], []]]
    assert replace(plain, renamed_from="Old").identity() != plain.identity()
    retitled = replace(plain, playlists=(replace(plain.playlists[0], renamed_from="Old Low"),))
    assert retitled.identity() != plain.identity()


def test_a_rename_whose_account_folder_was_deleted_makes_it_and_retitles_the_playlists_into_it(world):
    world.mirror(soul())
    world.run()
    old = world.folder_id("Soul")
    del world.account.folder_names[old]
    world.mirror(soul("Neo Soul"))
    area = world.plan()
    step = _step(area, "Neo Soul")
    assert step.counts["create folder"] == 1 and step.counts["rename"] == 2
    world.apply(area)
    assert world.folder_id("Neo Soul") != old
    assert _titles(world, "Neo Soul") == {"Neo Soul Low": ["r1", "r2"], "Neo Soul High": ["r3"]}
    assert _step(world.plan(), "Neo Soul").state == NOTHING


# ── the ledger's rekey ──


def _recorded(cfg, **records) -> None:
    path = config.state_path("outbound_writes", cfg)
    document = json.loads(path.read_text("utf-8")) if path.exists() else {}
    document.setdefault("mirrors", {}).update(records)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), "utf-8")


def _mirrors(cfg) -> dict:
    return json.loads(config.state_path("outbound_writes", cfg).read_text("utf-8"))["mirrors"]


def test_a_rekey_carries_the_placements_and_the_snapshot_to_the_new_title(installed):
    _recorded(installed, Soul={
        "folder_id": "f", "playlists": {"Soul Low": {"remote_id": "p1", "refused": [], "agreed": ["r1"]}},
        "placed": {"Soul Low": {"r9": "2026-12-01 10:00:00"}},
    })
    ledger.rekey_mirror(installed, "Soul", "Neo Soul", node_id=SOUL, account_name="Soul",
                        playlists={"Soul Low": ("Neo Soul Low", "p1", LOW, "Soul Low")})
    held = _mirrors(installed)["Neo Soul"]
    assert held["account_name"] == "Soul" and held["node_id"] == SOUL
    assert held["playlists"] == {"Neo Soul Low": {
        "remote_id": "p1", "refused": [], "agreed": ["r1"], "node_id": LOW, "account_title": "Soul Low",
    }}
    assert held["placed"] == {"Neo Soul Low": {"r9": "2026-12-01 10:00:00"}}
    # Again, idempotent.
    ledger.rekey_mirror(installed, "Soul", "Neo Soul", node_id=SOUL, account_name="Soul",
                        playlists={"Soul Low": ("Neo Soul Low", "p1", LOW, "Soul Low")})
    assert _mirrors(installed)["Neo Soul"] == held


def test_a_rekey_onto_a_name_or_title_another_record_holds_writes_nothing(installed):
    _recorded(installed, Soul={"folder_id": "f", "playlists": {
        "Soul Low": {"remote_id": "p1", "refused": []}, "Soul High": {"remote_id": "p2", "refused": []},
    }}, House={"folder_id": "g", "playlists": {}})
    before = _mirrors(installed)
    with pytest.raises(CratekitError):
        ledger.rekey_mirror(installed, "Soul", "House", node_id="", account_name="Soul", playlists={})
    with pytest.raises(CratekitError):
        ledger.rekey_mirror(installed, "Soul", "Soul", node_id="", account_name="",
                            playlists={"Soul Low": ("Soul High", "p1", "", "Soul Low")})
    assert _mirrors(installed) == before


def test_a_rekey_leaves_a_playlist_whose_record_names_another_remote(installed):
    _recorded(installed, Soul={"folder_id": "f", "playlists": {"Soul Low": {"remote_id": "p9", "refused": []}}})
    ledger.rekey_mirror(installed, "Soul", "Soul", node_id="", account_name="",
                        playlists={"Soul Low": ("Soul Deep", "p1", LOW, "Soul Low")})
    assert set(_mirrors(installed)["Soul"]["playlists"]) == {"Soul Low"}


class FolderLine(outbound_fakes.StrictAccount):
    """An account whose hour's line is reached at the folder rename."""

    def rename_folder(self, folder_id: str, name: str) -> None:
        raise refuse(provider_gate.BUDGET, "the hour's line was reached", scope=Scope.RUN)


def test_a_new_folder_of_a_pending_renames_old_name_never_adopts_its_account_folder(world):
    world.mirror(soul())
    world.run()
    fid = world.folder_id("Soul")
    stopped = FolderLine(catalog=world.account.catalog)
    stopped.__dict__.update(world.account.__dict__)
    world.account = stopped
    world.mirror(soul("Neo Soul"))
    with pytest.raises(CratekitError):
        world.apply(world.plan())
    # The account folder still carries Soul, and a new rekordbox folder takes the name.
    world.mirror(soul("Neo Soul"), genre("Soul", "9005", Vox=("9141", (6,))))
    area = world.plan()
    step = _step(area, "Soul")
    assert step.state == REFUSED and fid in step.detail
    assert world.account.folder_names[fid] == "Soul"


def test_inbox_reads_no_node_and_ties_by_name_as_before():
    recorded = {"INBOX": ledger.MirrorFolder(name="INBOX", folder_id="f", playlists={
        "INBOX A": ledger.MirrorPlaylist("INBOX A", "p1"),
    })}
    inbox = mirror.Folder(name="INBOX", playlists=(mirror.Source("INBOX B"),), retire=True)
    tied = mirror_tie.tie((inbox,), recorded)
    assert tied.ties["INBOX"].was == "INBOX" and tied.ties["INBOX"].titles == {}
    assert tied.ties["INBOX"].changed is False
    assert set(tied.view["INBOX"].playlists) == {"INBOX A"}


# ── the account's folder rename, read back from the root ──


class FolderClient:
    """A client whose root folders are ``root``; a rename lands unless ``ignores``."""

    def __init__(self, root: dict[str, str], *, ignores: bool = False, answer: object = True) -> None:
        self.root, self.ignores, self.answer = dict(root), ignores, answer
        self.sent: list[tuple[str, str]] = []

    def folder(self):
        client = self

        class Handle:
            id = trn = None

            def rename(self, name: str):
                client.sent.append((self.trn, name))
                if not client.ignores:
                    client.root[self.id] = name
                return client.answer

        return Handle()


@pytest.fixture
def root_listed(monkeypatch):
    from types import SimpleNamespace

    from cratekit.acquire import listing

    monkeypatch.setattr(
        listing, "account_folders",
        lambda session, **_: [SimpleNamespace(id=fid, name=name) for fid, name in session.root.items()],
    )


def _adapter(client: FolderClient):
    from cratekit.modules.outbound import tidal_account

    return tidal_account.TidalAccount(client, sleep=lambda _seconds: None)


def test_the_adapter_renames_a_folder_by_its_address_and_reads_the_root_back(root_listed):
    client = FolderClient({"f-1": "Soul", "f-2": "House"})
    _adapter(client).rename_folder("f-1", "Neo Soul")
    assert client.sent == [("trn:folder:f-1", "Neo Soul")]
    assert client.root == {"f-1": "Neo Soul", "f-2": "House"}


def test_a_folder_the_root_does_not_read_back_renamed_is_refused(root_listed):
    client = FolderClient({"f-1": "Soul"}, ignores=True)
    with pytest.raises(CratekitError) as excinfo:
        _adapter(client).rename_folder("f-1", "Neo Soul")
    cause = excinfo.value.cause
    assert cause.reason == "outbound-remove-refused" and cause.scope == Scope.RUN
    assert cause.detail["problem"] == "read-back-differs" and "'Soul'" in cause.message


def test_a_folder_rename_with_no_name_sends_nothing(root_listed):
    client = FolderClient({"f-1": "Soul"})
    with pytest.raises(CratekitError) as excinfo:
        _adapter(client).rename_folder("f-1", "  ")
    assert excinfo.value.cause.reason == "internal-error" and client.sent == []


def test_a_folder_rename_the_provider_refuses_is_raised(root_listed):
    client = FolderClient({"f-1": "Soul"}, answer=False)
    with pytest.raises(CratekitError):
        _adapter(client).rename_folder("f-1", "Neo Soul")


# ── the node ids frozen with the plan, and read from the library ──


def test_a_frozen_plan_keeps_every_node_id_and_an_older_one_reads_none(installed):
    from cratekit.organize import mirror_frozen

    library = account_mirror.Library(folders=(soul(),))
    mirror_frozen.freeze(installed, "run-1", library, {})
    frozen, _said = mirror_frozen.load(installed, "run-1")
    (folder,) = frozen.library.folders
    assert folder.node_id == SOUL and [one.node_id for one in folder.playlists] == [LOW, HIGH]
    path = config.state_path("mirror_plans", installed) / "run-1.json"
    document = json.loads(path.read_text("utf-8"))
    for one in document["library"]["folders"]:
        del one["node_id"]
        for source in one["playlists"]:
            del source["node_id"]
    path.write_text(json.dumps(document), "utf-8")
    older, _said = mirror_frozen.load(installed, "run-1")
    (folder,) = older.library.folders
    assert folder.node_id == "" and {one.node_id for one in folder.playlists} == {""}


def test_a_folder_renamed_in_the_database_is_tied_by_its_node_and_renamed_on_the_account(cfg, db, monkeypatch):
    from cratekit.core import rb_writer
    from tests.test_genre_favorites import DEEP, Tree

    tree = Tree(cfg, db)
    low = tree.playlist(DEEP, "Low", "1")
    monkeypatch.setattr(rb_writer, "open_db", lambda *args, **kwargs: db)
    monkeypatch.setattr(rb_writer, "close_db", lambda _db: None)
    read = account_mirror.read_library(cfg)
    (folder,) = [one for one in read.folders if one.name == DEEP.display]
    assert folder.node_id == str(tree.folder(DEEP).ID)
    assert [one.node_id for one in folder.playlists] == [str(low.ID)]
    account = outbound_fakes.StrictAccount()

    def run() -> Area:
        area = Area(name="account")
        account_mirror.add_steps(cfg, area, lambda: account)
        for step in area.steps:
            if step.apply is not None:
                step.applied = step.apply()
        return area

    run()
    tree.folder(DEEP).Name = "Deep Renamed"
    db.session.commit()
    area = run()
    (step,) = [one for one in area.steps if one.key == "mirror:Deep Renamed"]
    assert step.counts["rename"] == 2 and step.counts["create folder"] == 0
    assert sorted(account.folder_names.values()) == ["Deep Renamed"]
    assert sorted(account.titles.values()) == ["Deep Renamed Low"]
    assert [one.key for one in area.steps if one.state == LISTED and "no longer holds" in one.detail] == []
