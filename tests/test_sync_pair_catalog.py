"""U1118: a sync never offers the label catalogue tree in rekordbox as new account playlists.

The catalogue tree is found by the roots the registry records for it, by the
year playlists a native landing's record names, and by its declared display,
so whatever rekordbox calls it, its playlists are listed as not paired with
the reason that ``crate label playlists`` keeps them on the account.
"""

from __future__ import annotations

import pytest

from cratekit.core import rb_writer, session, tree_registry
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import label_filing
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_cli, pair_discover, pair_model
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import _codes, sync
from tests.test_sync_pair_discover import _items, _said, plan_only
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414

#: The default taxonomy's catalogue tree.
CATALOG = "record_labels"


def _label_tree(world, top: str = "LABELS", *, years=("2026", "2025")) -> tuple[str, dict[str, str]]:
    """A catalogue tree as a landing files it: the top folder and each year playlist's id."""
    tree = world.folder(top)
    puls = world.folder("PULS", under=tree)
    held = {year: world.playlist(f"PULS {year}", "1", under=puls) for year in years}
    return tree, held


def _landed(cfg, *filed: tuple[str, str, int]) -> None:
    """A native landing's record naming the year playlists it filed into, before U1118."""
    record = session.open_session(cfg, workflow="intake.land")
    record.detail[label_filing.RECORD_KEY] = [
        {"id": playlist_id, "name": f"{label} {year}", "label": label, "year": year, "tracks": 1}
        for playlist_id, label, year in filed
    ]
    session.write_record(record, cfg)


def _skipped(plan) -> list[str]:
    return [item["where"] for item in _items(plan, "discovery", pair_discover.SKIPPED)]


# The catalogue tree, by its declared name, by its recorded root and by its landings


def test_the_catalogue_tree_under_its_declared_name_is_listed_and_never_made(world):
    _label_tree(world, "Record Labels")
    world.in_gig_ready("Opener", "2")
    plan = plan_only()
    assert _skipped(plan) == ["Record Labels / PULS / PULS 2026", "Record Labels / PULS / PULS 2025"]
    envelope = exited(sync())
    assert "Record Labels" not in world.account.folder_names.values()
    assert list(world.in_folder("GIG READY")) == ["GIG READY Opener"]
    said = _said(envelope, pair_cli.NOT_DISCOVERED)
    assert "2 playlist(s) skipped" in said and "crate label playlists" in said
    assert "'Record Labels'" in said


def test_a_renamed_catalogue_tree_with_its_root_recorded_is_listed_and_never_made(world, cfg):
    tree, _held = _label_tree(world)
    tree_registry.record_anchor(cfg, CATALOG, tree)
    world.playlist("Loose", "2")
    plan = plan_only()
    assert _skipped(plan) == ["LABELS / PULS / PULS 2026", "LABELS / PULS / PULS 2025"]
    envelope = exited(sync())
    assert "LABELS" not in world.account.folder_names.values()
    assert not any("PULS" in name for name in world.account.titles.values())
    assert list(world.in_folder("Playlists")) == ["Playlists Loose"]
    assert "crate label playlists" in _said(envelope, pair_cli.NOT_DISCOVERED)


def test_a_renamed_tree_no_landing_named_is_still_offered(world):
    """The brief's reach: a tree nothing recorded and no name declares is the author's own."""
    _label_tree(world)
    plan = plan_only()
    assert _skipped(plan) == []
    assert any("LABELS PULS PULS 2026" in str(item) for item in plan["items"])


def test_a_renamed_tree_a_landing_filed_into_is_found_by_its_record(world, cfg):
    _tree, held = _label_tree(world)
    _landed(cfg, (held["2025"], "PULS", 2025))
    plan = plan_only()
    assert _skipped(plan) == ["LABELS / PULS / PULS 2026", "LABELS / PULS / PULS 2025"]
    exited(sync())
    assert "LABELS" not in world.account.folder_names.values()


def test_a_native_landings_filing_records_the_catalogue_root(world, cfg):
    """U156's seam: the commit's record names the tree's folder, so a rename stops mattering."""
    tree, held = _label_tree(world, "Record Labels")
    written = label_filing.Written(
        tree_id=CATALOG,
        tree_folder=tree,
        tree_created=False,
        folders_created=(),
        years=(label_filing.WrittenYear("PULS", 2026, held["2026"], False, ("1",), added=1),),
        left=(),
    )
    record = session.open_session(cfg, workflow="intake.land")
    label_filing.record_commit(record, written, cfg)
    assert tree_registry.read(cfg).anchored(CATALOG) == frozenset({tree})
    world.sql("UPDATE djmdPlaylist SET Name = 'LABELS' WHERE ID = ?", tree)
    assert _skipped(plan_only()) == ["LABELS / PULS / PULS 2026", "LABELS / PULS / PULS 2025"]


def test_a_landing_that_filed_nothing_records_no_root(cfg):
    written = label_filing.Written(CATALOG, "41", False, (), (), ())
    label_filing.record_commit(session.open_session(cfg, workflow="intake.land"), written, cfg)
    assert tree_registry.read(cfg).anchored(CATALOG) == frozenset()


def test_a_commit_naming_no_tree_folder_records_no_root(cfg):
    year = label_filing.WrittenYear("PULS", 2026, "7", False, ("1",), added=1)
    written = label_filing.Written(CATALOG, "", False, (), (year,), ())
    label_filing.record_commit(session.open_session(cfg, workflow="intake.land"), written, cfg)
    assert tree_registry.read(cfg) == tree_registry.EMPTY


# What the record's read refuses to take for the catalogue


def test_a_label_folder_moved_into_a_keep_folder_never_makes_it_the_catalogue(world, cfg):
    gig = world.folder("GIG READY")
    puls = world.folder("PULS", under=gig)
    moved = world.playlist("PULS 2026", "1", under=puls)
    _landed(cfg, (moved, "PULS", 2026))
    exited(sync())
    assert list(world.in_folder("GIG READY")) == ["GIG READY PULS PULS 2026"]


def test_a_label_folder_dragged_into_an_authors_own_top_never_hides_that_top(world, cfg):
    """Round one's finding: SETS holds the author's own Opener beside the dragged PULS."""
    tree = world.folder("Record Labels")
    puls = world.folder("PULS", under=tree)
    year = world.playlist("PULS 2026", "1", under=puls)
    _landed(cfg, (year, "PULS", 2026))
    sets = world.folder("SETS")
    world.sql("UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", sets, puls)
    world.playlist("Opener", "2", under=sets)
    assert _skipped(plan_only()) == ["SETS / PULS / PULS 2026"]
    envelope = exited(sync())
    assert list(world.in_folder("SETS")) == ["SETS Opener"]
    assert "a label folder of the label catalogue" in _said(envelope, pair_cli.NOT_DISCOVERED)


def test_an_authors_year_titled_folder_beside_a_dragged_label_folder_is_still_theirs(world, cfg):
    """Round two's finding: GIGS / Berlin / Berlin 2025 is the author's, whatever its titles."""
    gigs = world.folder("GIGS")
    berlin = world.folder("Berlin", under=gigs)
    world.playlist("Berlin 2025", "2", under=berlin)
    tree = world.folder("Record Labels")
    puls = world.folder("PULS", under=tree)
    year = world.playlist("PULS 2026", "1", under=puls)
    _landed(cfg, (year, "PULS", 2026))
    world.sql("UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", gigs, puls)
    assert _skipped(plan_only()) == ["GIGS / PULS / PULS 2026"]
    exited(sync())
    assert list(world.in_folder("GIGS")) == ["GIGS Berlin Berlin 2025"]


def test_a_pair_under_an_authors_top_a_label_folder_was_dragged_into_keeps_syncing(world, cfg):
    sets = world.folder("SETS")
    opener = world.playlist("Opener", "1", under=sets)
    theirs = world.account.create_playlist("SETS Opener")
    world.account.playlists[theirs] = ["t1", "t2"]
    pairs.PairStore(cfg).mark(theirs, opener, name="SETS Opener")
    exited(sync())
    tree = world.folder("Record Labels")
    puls = world.folder("PULS", under=tree)
    year = world.playlist("PULS 2026", "3", under=puls)
    _landed(cfg, (year, "PULS", 2026))
    world.sql("UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", sets, puls)
    world.account.playlists[theirs] = [*world.account.playlists[theirs], "t4"]
    envelope = exited(sync())
    assert pair_cli.LEFT_OUT not in _codes(envelope)
    assert world.held(opener) == ["1", "2", "4"]


def test_a_renamed_tree_holding_more_than_label_folders_leaves_out_every_label_folder(world, cfg):
    """Round two's finding: a node of the author's own in the tree never brings the label playlists back."""
    from cratekit.label import registry as labels

    tree, held = _label_tree(world)
    puls = world.sql("SELECT ParentID FROM djmdPlaylist WHERE ID = ?", held["2026"])[0][0]
    world.playlist("PULS Favourites", "2", under=puls)
    anjuna = world.folder("Anjunadeep", under=tree)
    world.playlist("Anjunadeep 2025", "3", under=anjuna)
    other = world.folder("Unfollowed", under=tree)
    world.playlist("Unfollowed 2024", "4", under=other)
    world.playlist("To file", "5", under=tree)
    labels.RegistryStore().add("Anjunadeep")
    _landed(cfg, (held["2026"], "PULS", 2026))
    assert sorted(_skipped(plan_only())) == [
        "LABELS / Anjunadeep / Anjunadeep 2025",
        "LABELS / PULS / PULS 2025",
        "LABELS / PULS / PULS 2026",
        "LABELS / PULS / PULS Favourites",
    ]
    exited(sync())
    assert sorted(world.in_folder("LABELS")) == ["LABELS To file", "LABELS Unfollowed Unfollowed 2024"]


def test_a_followed_label_is_no_label_folder_under_a_top_no_landing_named(world, cfg):
    from cratekit.label import registry as labels

    gigs = world.folder("GIGS")
    anjuna = world.folder("Anjunadeep", under=gigs)
    world.playlist("Anjunadeep 2025", "1", under=anjuna)
    labels.RegistryStore().add("Anjunadeep")
    _tree, held = _label_tree(world, "Record Labels", years=("2026",))
    _landed(cfg, (held["2026"], "PULS", 2026))
    assert _skipped(plan_only()) == ["Record Labels / PULS / PULS 2026"]


def test_a_year_playlist_under_a_folder_of_another_name_makes_no_top_a_catalogue(world, cfg):
    """The label folder is named for the record's label, or its top is no candidate."""
    mine = world.folder("MINE")
    other = world.folder("Other", under=mine)
    year = world.playlist("PULS 2026", "1", under=other)
    puls = world.folder("PULS", under=mine)
    world.playlist("Warmup", "2", under=puls)
    _landed(cfg, (year, "PULS", 2026))
    assert _skipped(plan_only()) == []


def test_a_pair_under_a_tree_only_the_records_name_is_left(world, cfg):
    """Round one's: the records' roots are in the tops a marked pair is scoped by."""
    _tree, held = _label_tree(world, years=("2026",))
    _landed(cfg, (held["2026"], "PULS", 2026))
    theirs = world.account.create_playlist("PULS 2026")
    world.account.playlists[theirs] = ["t3"]
    pairs.PairStore(cfg).mark(theirs, held["2026"], name="PULS 2026")
    envelope = exited(sync())
    assert pair_cli.LEFT_OUT in _codes(envelope)
    assert world.held(held["2026"]) == ["1"]
    assert world.account.playlists[theirs] == ["t3"]


@pytest.mark.parametrize(
    "shape",
    ["renamed", "loose", "nested", "label folder renamed", "deleted"],
)
def test_a_year_playlist_no_longer_where_a_landing_filed_it_names_no_root(world, cfg, shape):
    mine = world.folder("MINE")
    puls = world.folder("PULS", under=mine)
    year = world.playlist("PULS 2026", "1", under=puls)
    if shape == "renamed":
        world.sql("UPDATE djmdPlaylist SET Name = 'Warmup' WHERE ID = ?", year)
    elif shape == "loose":
        world.sql("UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", mine, year)
    elif shape == "nested":
        deeper = world.folder("Deeper", under=mine)
        world.sql("UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", deeper, puls)
    elif shape == "label folder renamed":
        world.sql("UPDATE djmdPlaylist SET Name = 'Other' WHERE ID = ?", puls)
    else:
        world.delete_rekordbox(year)
    _landed(cfg, (year, "PULS", 2026))
    handle = world.open()
    try:
        assert label_filing.filed_folders(cfg, handle, keep=cfg.library.keep_folders) == frozenset()
    finally:
        rb_writer.close_db(handle)


def test_the_records_read_folds_names_as_the_landing_does(world, cfg):
    import unicodedata

    composed = unicodedata.normalize("NFC", "Röyksopp")
    tree = world.folder("labels")
    label = world.folder(unicodedata.normalize("NFD", composed), under=tree)
    year = world.playlist(f"{composed} 2026", "1", under=label)
    _landed(cfg, (year, composed, 2026))
    handle = world.open()
    try:
        assert label_filing.filed_folders(cfg, handle, keep=()) == frozenset({label})
        assert label_filing.filed_folders(cfg, handle, keep=("labels",)) == frozenset()
    finally:
        rb_writer.close_db(handle)


# A pair marked under the catalogue, the skip list and the rest of discovery


def test_a_pair_marked_under_the_catalogue_is_left_named_and_kept(world, cfg):
    tree, held = _label_tree(world)
    tree_registry.record_anchor(cfg, CATALOG, tree)
    theirs = world.account.create_playlist("PULS 2026")
    world.account.playlists[theirs] = ["t3"]
    pairs.PairStore(cfg).mark(theirs, held["2026"], name="PULS 2026")
    envelope = exited(sync())
    assert pair_cli.LEFT_OUT in _codes(envelope)
    assert "LABELS" in _said(envelope, pair_cli.LEFT_OUT)
    assert pairs.PairStore(cfg).get(theirs) is not None
    assert world.held(held["2026"]) == ["1"]
    assert world.account.playlists[theirs] == ["t3"]


def test_the_skip_list_still_skips_archive_beside_the_catalogue(world):
    _label_tree(world, "Record Labels", years=("2026",))
    archive = world.folder("ARCHIVE")
    world.playlist("Old", "1", under=archive)
    world.playlist("Loose", "2")
    assert sorted(_skipped(plan_only())) == ["ARCHIVE / Old", "Record Labels / PULS / PULS 2026"]
    envelope = exited(sync())
    said = _said(envelope, pair_cli.NOT_DISCOVERED)
    assert "outbound.pair_skip_folders" in said and "crate label playlists" in said
    assert list(world.in_folder("Playlists")) == ["Playlists Loose"]
    assert "ARCHIVE" not in world.account.folder_names.values()


def test_the_catalogue_tops_hold_its_recorded_roots_and_its_display():
    from cratekit.core import taxonomy

    declared = taxonomy.default_taxonomy()
    registry = tree_registry.EMPTY.with_anchor(CATALOG, "9").with_anchor("other", "7")
    assert pair_model.catalog_tree(declared, registry, frozenset({"5"})) == (
        frozenset({"9", "5"}),
        "Record Labels",
    )
    roots, names = pair_model.generated_tops(declared, registry)
    assert {"9", "7"} <= roots and "Record Labels" in names


def test_no_declared_catalogue_has_no_catalogue_tree():
    from dataclasses import replace

    from cratekit.core import taxonomy

    declared = replace(taxonomy.default_taxonomy(), catalog=None)
    assert pair_model.catalog_tree(declared, tree_registry.EMPTY.with_anchor(CATALOG, "9"), frozenset({"5"})) == (
        frozenset(),
        "",
    )


def test_a_sync_after_the_landing_plans_nothing_again(world, cfg):
    _tree, held = _label_tree(world)
    _landed(cfg, (held["2026"], "PULS", 2026))
    world.in_gig_ready("Opener", "2")
    assert sync()[0] == int(ExitCode.OK)
    assert exited(sync())["outcome"] == "no_op"
