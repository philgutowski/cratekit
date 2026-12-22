"""Every genre folder has a Favorites playlist that mirrors All Favorites (U119): the engine on a
disposable database with a cut over tree, the verb through the command line for its gate and
refusals. D1 applies."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from cratekit.adopt import apply_cli
from cratekit.core import active_taxonomy, convergence, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.favorites import refresh_cli
from cratekit.write import genre_favorites, rebuild, trees
from tests import _rehearsed_acts
from tests.cli_drive import drive
from tests.test_rb_writer_db import _build_disposable_database
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414

DECLARED = taxonomy.default_taxonomy()
TREE = DECLARED.tree.id
FAVORITES = DECLARED.sub_class("favorites")
SOURCE = FAVORITES.signal_playlist
#: Three genre folders of the shipped template, by their display names.
DEEP = DECLARED.bucket("deep_house")
AFRO = DECLARED.bucket("afro_house")
OTHER = DECLARED.bucket("electronica_other")
VERB = ["favorites", "refresh"]
APPROVE = refresh_cli.APPROVE_GATE
ROWS = ("1", "2", "3", "4", "5", "6")
#: The shipped taxonomy without the Favorites class.
UNDECLARED = replace(DECLARED, sub_classes=tuple(c for c in DECLARED.sub_classes if c.id != "favorites"))


@pytest.fixture
def db(cfg, monkeypatch):
    """A disposable database holding six content rows, opened through the gate."""
    path = Path(cfg.library.db_path)
    _build_disposable_database(path)
    with closing(sqlite3.connect(path)) as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO djmdContent (ID, Title, rb_local_deleted, created_at, "
            "updated_at) VALUES (?, ?, 0, '2026-01-01', '2026-01-01')",
            [(content_id, f"track {content_id}") for content_id in ROWS])
        conn.executemany(
            "UPDATE djmdContent SET FolderPath = ?, rb_local_deleted = 0 WHERE ID = ?",
            [(f"{cfg.library.root}/Music/track {row}.flac", row) for row in ROWS])
        conn.commit()
    real_integrity_ok = rb_writer.integrity_ok
    monkeypatch.setattr(rb_writer, "integrity_ok", lambda target, **kwargs: real_integrity_ok(target, unlock=False))
    handle = rb_writer.open_db(path, unlock=False, cfg=cfg)
    try:
        yield handle
    finally:
        rb_writer.close_db(handle)


class Tree:
    """The routing tree on the handle: its root, its folders and its playlists."""

    def __init__(self, cfg, db) -> None:
        self.cfg = cfg
        self.db = db
        self.root = rb_writer.ensure_folder(db, DECLARED.tree.display)
        db.session.commit()
        record = tree_registry.TreeRecord(
            tree_id=TREE, mode=tree_registry.Mode.DATABASE, cutover_on=date(2026, 10, 9),
            root_id=str(self.root.ID), source=tree_registry.DerivationSource.TAXONOMY)
        self.registry = tree_registry.Registry((record,))
        tree_registry.write(cfg, self.registry)
        self.folders: dict[str, object] = {}

    def folder(self, bucket: taxonomy.Bucket):
        if bucket.id not in self.folders:
            self.folders[bucket.id] = self.db.create_playlist_folder(bucket.display, parent=self.root)
            self.db.session.commit()
        return self.folders[bucket.id]

    def playlist(self, bucket: taxonomy.Bucket, name: str, *members: str, parent=None):
        row = self.db.create_playlist(name, parent=parent if parent is not None else self.folder(bucket))
        for content_id in members:
            self.db.add_to_playlist(row, content_id)
        self.db.session.commit()
        return row

    def source(self, *members: str):
        folder = self.db.create_playlist_folder("Favorites")
        row = self.db.create_playlist(SOURCE, parent=folder)
        for content_id in members:
            self.db.add_to_playlist(row, content_id)
        self.db.session.commit()
        return row


@pytest.fixture
def tree(cfg, gates_pass, db) -> Tree:
    """The routing tree on the fixture's handle, the gates passing."""
    return Tree(cfg, db)


def _members(db, playlist_id: str) -> set[str]:
    return {
        str(row.ContentID)
        for row in db.get_playlist_songs(PlaylistID=str(playlist_id))
        if not rb_writer.membership_removed(row)
    }


def _favorites_of(tree: Tree, bucket: taxonomy.Bucket):
    folder = tree.folder(bucket)
    rows = [r for r in tree.db.get_playlist(Name=FAVORITES.display)
            if str(r.ParentID) == str(folder.ID) and not rb_writer.node_removed(r)]
    assert len(rows) <= 1, "two live Favorites under one folder"
    return rows[0] if rows else None


def _favored(tree: Tree, bucket: taxonomy.Bucket) -> set[str]:
    """The members of the bucket's own Favorites."""
    return _members(tree.db, _favorites_of(tree, bucket).ID)


def _plan(tree: Tree, declared=DECLARED):
    return genre_favorites.plan_refresh(tree.cfg, tree.db, declared, tree.registry)


def _apply(tree: Tree, plan, *, remove=True):
    return genre_favorites.apply_refresh(
        tree.cfg, tree.db, plan, declared=DECLARED, registry=tree.registry,
        analysis_roots=[Path(tree.cfg.library.root)], remove=remove)


def _refresh(tree: Tree, *, remove=True):
    return _apply(tree, _plan(tree), remove=remove)


def _refused(call, *args, **kwargs):
    """The cause ``call`` refuses with."""
    with pytest.raises(CratekitError) as caught:
        call(*args, **kwargs)
    return caught.value.cause


def _hand_added(tree: Tree):
    """Med holding 1 and 2, its Favorites holding 2 by hand, and All Favorites holding 1."""
    tree.playlist(DEEP, "Med", "1", "2")
    favorites = tree.playlist(DEEP, FAVORITES.display, "2")
    tree.source("1")
    return favorites


def _content_table(cfg) -> list[tuple]:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return conn.execute("SELECT * FROM djmdContent ORDER BY ID").fetchall()


def _unmember(db, playlist, content_id: str) -> None:
    rb_writer.remove_memberships(db, playlist, [content_id])
    db.session.commit()


def _recorded_trees(cfg) -> dict[str, tuple[int, int]]:
    """The one refresh record's counts by tree."""
    (record,) = [r for r in session.records(cfg) if r.workflow == genre_favorites.WORKFLOW]
    return {c.tree: (c.created, c.updated) for c in record.change.trees}


def _two_acts(verb: list[str]) -> tuple[int, dict, dict]:
    code, refused = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == APPROVE and detail["explicit"] is True
    # Rehearsed where the rule asks it, as a removal always is (U1193).
    _rehearsed_acts.rehearsed_where_required(refused, verb)
    run_id = refused["run_id"]
    decided, envelope = drive(["run", "decide", run_id, APPROVE, "approve", "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    code, acted = drive(["--run", run_id, *verb])
    return code, acted, refused


def test_a_vocal_favourite_is_in_its_band_with_vox_and_favorites_under_one_genre(tree, cfg, db):
    """AE1. Favorites and "with vox" are independent memberships."""
    med = tree.playlist(DEEP, "Med", "1", "2")
    vox = tree.playlist(DEEP, DECLARED.sub_class("with_vox").display, "1")
    tree.source("1")
    plan = _plan(tree)
    (folder,) = plan.folders
    assert folder.bucket == DEEP.id and folder.members == ("1", "2")
    assert folder.wanted == ("1",) and folder.adds == ("1",) and folder.removes == ()
    assert plan.creates == 1
    refreshed = _refresh(tree)
    assert (refreshed.added, refreshed.removed, refreshed.created) == (1, 0, (DEEP.display,))
    favorites = _favorites_of(tree, DEEP)
    assert favorites is not None and _members(db, favorites.ID) == {"1"}
    assert _members(db, med.ID) == {"1", "2"} and _members(db, vox.ID) == {"1"}
    assert refreshed.disagreements == ()
    # The node is recorded under the class's own id, so the rebuild and the
    # check resolve this Favorites through it after a rename.
    recorded = convergence.read(cfg).tree(TREE)
    assert recorded is not None
    node = recorded.node(DEEP.id, FAVORITES.id)
    assert node is not None and node.playlist_id == str(favorites.ID)


def test_a_track_that_leaves_all_favorites_leaves_its_genre_favorites_and_keeps_its_band(tree, db):
    high = tree.playlist(AFRO, "High", "3", "4")
    source = tree.source("3", "4")
    _refresh(tree)
    assert _favored(tree, AFRO) == {"3", "4"}
    _unmember(db, source, "3")
    refreshed = _refresh(tree)
    assert (refreshed.added, refreshed.removed) == (0, 1)
    assert _favored(tree, AFRO) == {"4"}
    assert _members(db, high.ID) == {"3", "4"}


def test_a_favourite_with_no_genre_lands_only_in_the_folder_it_already_sits_in(tree):
    """AE3. By the folder, never by re-reading the tag."""
    tree.playlist(OTHER, "Low", "5")
    tree.playlist(DEEP, "Med", "1")
    tree.source("5", "1")
    assert _refresh(tree).added == 2
    assert _favored(tree, OTHER) == {"5"}
    assert _favored(tree, DEEP) == {"1"}


def test_a_favourite_in_two_folders_is_in_both_folders_favorites(tree):
    tree.playlist(DEEP, "Med", "2")
    tree.playlist(AFRO, "High", "2")
    tree.source("2")
    _refresh(tree)
    assert _favored(tree, DEEP) == {"2"}
    assert _favored(tree, AFRO) == {"2"}


def test_a_hand_added_track_not_in_all_favorites_is_removed_at_the_refresh(tree):
    _hand_added(tree)
    (folder,) = _plan(tree).folders
    assert folder.present == ("2",) and folder.adds == ("1",) and folder.removes == ("2",)
    refreshed = _refresh(tree)
    assert (refreshed.added, refreshed.removed, refreshed.created) == (1, 1, ())
    assert _favored(tree, DEEP) == {"1"}


def test_the_additive_half_adds_and_counts_what_it_leaves_owed(tree):
    """What the end of an adoption runs: nothing taken out, the removals counted."""
    _hand_added(tree)
    refreshed = _refresh(tree, remove=False)
    assert (refreshed.added, refreshed.removed, refreshed.removals_owed) == (1, 0, 1)
    assert _favored(tree, DEEP) == {"1", "2"}
    assert refreshed.disagreements == ()


def test_the_digest_covers_the_target_and_stands_still_across_a_partial_apply(tree, db):
    """The lesson of R-788: a plan whose apply changes what it reads digests what stays put."""
    _hand_added(tree)
    before = _plan(tree)
    _apply(tree, before, remove=False)
    after = _plan(tree)
    assert after.digest == before.digest
    assert after.adds == 0 and after.removes == 1
    # And it moves when the target moves.
    source = next(row for row in db.get_playlist(Name=SOURCE) if not rb_writer.is_folder(row))
    db.add_to_playlist(source, "2")
    db.session.commit()
    assert _plan(tree).digest != before.digest


def test_a_plan_that_moved_between_the_approval_and_the_write_is_refused(tree, db):
    tree.playlist(DEEP, "Med", "1", "2")
    source = tree.source("1")
    plan = _plan(tree)
    db.add_to_playlist(source, "2")
    db.session.commit()
    assert _refused(_apply, tree, plan).reason == "decision-stale"
    assert _favorites_of(tree, DEEP) is None


def test_a_library_with_no_source_playlist_refuses_by_name_and_empties_nothing(tree, db):
    tree.playlist(DEEP, "Med", "1")
    kept = tree.playlist(DEEP, FAVORITES.display, "1")
    assert _refused(_plan, tree).reason == genre_favorites.SOURCE_MISSING
    assert _members(db, kept.ID) == {"1"}


def test_two_source_playlists_are_refused_rather_than_one_chosen(tree, db):
    tree.playlist(DEEP, "Med", "1")
    tree.source("1")
    db.create_playlist(SOURCE)
    db.session.commit()
    cause = _refused(_plan, tree)
    assert cause.reason == genre_favorites.SOURCE_MISSING
    assert cause.detail["count"] == 2


def test_a_source_namesake_inside_deadca7s_folder_is_not_a_second_source(tree, db):
    """U185. A playlist another app pushed into its own folder is not the source."""
    tree.playlist(DEEP, "Med", "1")
    source = tree.source("1")
    db.create_playlist(SOURCE, parent=db.create_playlist_folder("DEADCA7"))
    db.session.commit()
    assert str(genre_favorites.source_playlist(db, SOURCE).ID) == str(source.ID)
    _plan(tree)


def test_a_folder_of_the_source_name_is_not_the_source(tree, db):
    """The live library's Favorites is a FOLDER; its child All Favorites is the playlist."""
    tree.playlist(DEEP, "Med", "1")
    db.create_playlist_folder(SOURCE)
    db.session.commit()
    assert _refused(_plan, tree).reason == genre_favorites.SOURCE_MISSING


def test_a_taxonomy_declaring_no_playlist_class_refuses_by_name(tree):
    tree.playlist(DEEP, "Med", "1")
    tree.source("1")
    assert _refused(_plan, tree, declared=UNDECLARED).reason == genre_favorites.CLASS_UNDECLARED
    assert genre_favorites.favorites_class(UNDECLARED) is None


def test_a_folder_nobody_declares_and_a_name_two_folders_carry_are_left_alone(tree, db):
    tree.playlist(DEEP, "Med", "1")
    own = db.create_playlist_folder("My Crate", parent=tree.root)
    db.session.commit()
    tree.playlist(DEEP, "Med", "2", parent=own)
    twin_a = db.create_playlist_folder(AFRO.display, parent=tree.root)
    twin_b = db.create_playlist_folder(AFRO.display, parent=tree.root)
    db.session.commit()
    db.add_to_playlist(db.create_playlist("High", parent=twin_a), "3")
    db.add_to_playlist(db.create_playlist("High", parent=twin_b), "4")
    db.session.commit()
    tree.source("1", "2", "3", "4")
    plan = _plan(tree)
    assert [folder.bucket for folder in plan.folders] == [DEEP.id]
    assert len(plan.unclaimed) == 3
    assert any("My Crate" in name for name in plan.unclaimed)
    assert _apply(tree, plan).added == 1
    assert [row for row in db.get_playlist(Name=FAVORITES.display)
            if str(row.ParentID) in {str(own.ID), str(twin_a.ID), str(twin_b.ID)}] == []


def test_a_renamed_folder_is_still_its_buckets_through_the_recorded_node(tree, db):
    tree.playlist(DEEP, "Med", "1", "2")
    tree.source("1", "2")
    _refresh(tree)
    tree.folder(DEEP).Name = "Deep Cuts!"
    db.session.commit()
    (planned,) = _plan(tree).folders
    assert planned.bucket == DEEP.id and planned.folder_display == "Deep Cuts!"
    assert planned.present == ("1", "2") and planned.adds == ()


def test_a_second_refresh_adds_and_removes_nothing(tree):
    tree.playlist(DEEP, "Med", "1", "2")
    tree.source("1")
    _refresh(tree)
    plan = _plan(tree)
    assert not plan.writes
    refreshed = _apply(tree, plan)
    assert (refreshed.added, refreshed.removed) == (0, 0)


def test_no_content_row_tempo_or_rating_is_written(tree, cfg):
    _hand_added(tree)
    before = _content_table(cfg)
    _refresh(tree)
    assert _content_table(cfg) == before


def _rows(cfg) -> list[trees.ContentRow]:
    return [
        trees.ContentRow(content_id, f"{cfg.library.root}/Music/track {content_id}.flac", deleted=False)
        for content_id in ROWS
    ]


def _placements(tree: Tree):
    return genre_favorites.placements(tree.cfg, tree.db, DECLARED, tree.registry, _rows(tree.cfg))


def _check(tree: Tree, placed, gaps):
    return rebuild.check(
        tree.cfg, tree.db, tree_id=TREE, registry=tree.registry, declared=DECLARED,
        placements=placed, rows=_rows(tree.cfg), root_exists=lambda _root: True, not_compared=gaps)


def _rebuild_track_one(tree: Tree):
    """The rebuild over track 1 alone, untagged, at the top of the energy scale."""
    cfg = tree.cfg
    truth = [rebuild.Truth(location=f"{cfg.library.root}/Music/track 1.flac", genre=None,
                           energy=DECLARED.energy.scale_max, voxlevel=None)]
    return rebuild.rebuild_tree(
        cfg, tree.db, tree_id=TREE, registry=tree.registry, declared=DECLARED, rows=_rows(cfg)[:1],
        root_exists=lambda _root: True, analysis_roots=[Path(cfg.library.root)],
        vocal_threshold=None, truth=truth)


def test_the_favourites_become_declared_placements_and_a_missing_source_a_gap(tree):
    tree.playlist(DEEP, "Med", "1", "2")
    placed, gaps = _placements(tree)
    assert placed == () and gaps == (genre_favorites.FAVORITES_DIMENSION,)
    tree.source("1")
    placed, gaps = _placements(tree)
    assert gaps == ()
    assert [(p.bucket, p.sub, Path(p.location).name) for p in placed] == [
        (DEEP.id, FAVORITES.id, "track 1.flac")
    ]


def test_the_check_reports_a_favourite_missing_from_its_favorites_and_not_a_hand_added_one_as_foreign(
    tree):
    """A favourite the folder lacks is missing, a Favorites non-favourite unexpected, neither foreign."""
    _hand_added(tree)
    report = _check(tree, *_placements(tree))
    missing = {(d.bucket, d.sub, d.content_id) for d in report.missing}
    unexpected = {(d.bucket, d.sub, d.content_id) for d in report.unexpected}
    assert (DEEP.id, FAVORITES.id, "1") in missing
    assert (DEEP.id, FAVORITES.id, "2") in unexpected
    assert not any(FAVORITES.display in name for name in report.foreign)


def test_with_favorites_leaves_another_tree_and_an_undeclared_class_alone(tree, cfg, db):
    placements, gaps = rebuild.with_favorites(
        cfg, db, DECLARED, tree.registry, _rows(cfg), (), ("vocal",), tree_id="another_tree")
    assert placements == () and gaps == ("vocal",)
    placements, gaps = rebuild.with_favorites(
        cfg, db, UNDECLARED, tree.registry, _rows(cfg), (), (), tree_id=TREE)
    assert placements == () and gaps == ()


def test_the_additive_refresh_at_an_adoptions_end_skips_what_it_cannot_read_and_says_why(tree, cfg):
    tree.playlist(DEEP, "Med", "1")
    roots = [Path(cfg.library.root)]
    rb_writer.close_db(tree.db)
    outcome = genre_favorites.refresh_additive(cfg, DECLARED, analysis_roots=roots)
    assert outcome.refreshed is None and "no live playlist" in outcome.skipped
    outcome = genre_favorites.refresh_additive(cfg, UNDECLARED, analysis_roots=roots)
    assert outcome.refreshed is None and "declares no sub class" in outcome.skipped
    tree_registry.write(cfg, tree_registry.Registry())
    outcome = genre_favorites.refresh_additive(cfg, DECLARED, analysis_roots=roots)
    assert outcome.refreshed is None and outcome.skipped
    tree_registry.write(cfg, tree.registry)


def test_the_resume_carries_the_removals_owed_as_a_note():
    summary = {"favorites": {"added": 2, "removals_owed": 3, "created": [], "skipped": ""}}
    (note,) = apply_cli.favorites_warnings(summary)
    assert note["code"] == apply_cli.FAVORITES_REMOVALS_OWED and "3 track(s)" in note["message"]
    assert apply_cli.favorites_warnings({"favorites": {"removals_owed": 0}}) == []
    assert apply_cli.favorites_warnings({}) == []


def _closed(db) -> None:
    """The verb opens handles of its own, so the fixture's is closed first."""
    rb_writer.close_db(db)


def test_the_verb_asks_its_explicit_gate_then_adds_and_removes_and_reads_back(tree, cfg, db):
    tree.playlist(DEEP, "Med", "1", "2")
    tree.playlist(DEEP, FAVORITES.display, "2")
    tree.playlist(AFRO, "High", "3")
    tree.source("1", "3")
    _closed(db)
    code, acted, refused = _two_acts(VERB)
    assert code == int(ExitCode.OK), acted
    shown = refused["cause"]["detail"]["shown"]
    assert shown["adds"] == 2 and shown["removes"] == 1 and shown["playlists to create"] == 1
    assert shown["digest"] == acted["data"]["digest"]
    totals = acted["data"]["totals"]
    assert (totals["added"], totals["removed"], totals["created"]) == (2, 1, 1)
    assert [w["code"] for w in acted["warnings"]] == [refresh_cli.REFRESHED]
    (record,) = [r for r in session.records(cfg) if r.workflow == genre_favorites.WORKFLOW]
    assert record.state is session.SessionState.CLOSED
    assert _recorded_trees(cfg) == {TREE: (2, 1)}


def test_the_verb_over_a_mirror_already_true_asks_and_then_writes_nothing(tree, db):
    tree.playlist(DEEP, "Med", "1")
    tree.playlist(DEEP, FAVORITES.display, "1")
    tree.source("1")
    _closed(db)
    code, acted, _ = _two_acts(VERB)
    assert code == int(ExitCode.OK) and acted["outcome"] == "no_op", acted
    assert [w["code"] for w in acted["warnings"]] == [refresh_cli.NOTHING_TO_REFRESH]


def test_with_no_acknowledgment_the_verb_refuses_before_the_gate(tree, cfg, db):
    tree.playlist(DEEP, "Med", "1")
    tree.source("1")
    _closed(db)
    session.ack_path(cfg).unlink()
    code, refused = drive(VERB)
    assert code == int(ExitCode.ACK_REQUIRED), refused
    assert "gate" not in (refused.get("cause") or {}).get("detail", {})


def test_a_tree_on_the_bridge_is_refused_before_the_gate(tree, cfg, db):
    tree.source("1")
    tree_registry.write(cfg, tree_registry.Registry())
    _closed(db)
    code, refused = drive(VERB)
    assert code != int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["reason"] == "tree-unconverged"


def test_a_source_that_went_between_the_two_acts_is_refused_by_the_gate(tree, cfg, db):
    tree.playlist(DEEP, "Med", "1", "2")
    source_id = str(tree.source("1").ID)
    _closed(db)
    code, refused = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    run_id = refused["run_id"]
    decided, _ = drive(["run", "decide", run_id, APPROVE, "approve", "--actor", "a-person"])
    assert decided == int(ExitCode.OK)
    handle = rb_writer.open_db(Path(cfg.library.db_path), unlock=False, cfg=cfg)
    try:
        handle.add_to_playlist(handle.get_playlist(ID=source_id), "2")
        handle.session.commit()
    finally:
        rb_writer.close_db(handle)
    code, acted = drive(["--run", run_id, *VERB])
    assert acted["cause"]["reason"] == "decision-stale", acted


def test_the_verb_refuses_an_undeclared_class_by_name(tree, db, monkeypatch):
    tree.source("1")
    _closed(db)
    monkeypatch.setattr(active_taxonomy, "load", lambda _cfg: UNDECLARED)
    code, refused = drive(VERB)
    assert refused["cause"]["reason"] == genre_favorites.CLASS_UNDECLARED, refused
    assert code != int(ExitCode.DECISION_REQUIRED)


def test_a_smart_playlist_or_an_emptied_playlist_of_the_source_name_is_not_the_source(tree, db):
    """A smart or emptied playlist reads as empty, and either would empty every genre Favorites."""
    tree.playlist(DEEP, "Med", "1")
    kept = tree.playlist(DEEP, FAVORITES.display, "1")
    smart = db.create_playlist(SOURCE)
    smart.Attribute = 4
    db.session.commit()
    assert _refused(_plan, tree).reason == genre_favorites.SOURCE_MISSING
    smart.Attribute = 0
    db.session.commit()
    cause = _refused(_plan, tree)
    assert cause.reason == genre_favorites.SOURCE_MISSING
    assert "no live track" in cause.message
    assert _members(db, kept.ID) == {"1"}


def test_a_folder_the_record_binds_to_one_bucket_is_not_bound_to_another_by_its_new_name(tree, db):
    """A folder recorded for Deep House and renamed to Afro House's name stays Deep House's alone."""
    tree.playlist(DEEP, "Med", "1", "2")
    tree.source("1", "2")
    _refresh(tree)
    tree.folder(DEEP).Name = AFRO.display
    db.session.commit()
    plan = _plan(tree)
    assert [folder.bucket for folder in plan.folders] == [DEEP.id]
    assert plan.unclaimed == ()
    assert _apply(tree, plan).added == 0
    recorded = convergence.read(tree.cfg).tree(TREE)
    assert recorded.node(AFRO.id, FAVORITES.id) is None
    assert recorded.node(DEEP.id, FAVORITES.id) is not None


def test_the_digest_moves_when_a_track_is_dragged_into_favorites_between_the_acts(tree, db):
    """A removal the gate never showed is another plan."""
    tree.playlist(DEEP, "Med", "1", "2", "3")
    favorites = tree.playlist(DEEP, FAVORITES.display, "1")
    tree.source("1")
    approved = _plan(tree)
    assert approved.removes == 0
    db.add_to_playlist(favorites, "3")
    db.session.commit()
    assert _refused(_apply, tree, approved).reason == "decision-stale"
    assert _members(db, favorites.ID) == {"1", "3"}


def test_the_rebuild_files_a_favourite_into_the_folder_it_moves_it_to(tree, cfg, db):
    """Favourites are derived after the rebuild's write, so the after check converges as left."""
    tree.source("1")
    bucket_id = rebuild.routing.resolve_bucket(DECLARED, None).bucket_id
    report = _rebuild_track_one(tree)
    nodes = {
        (node.folder_display, node.playlist_display): node for node in rebuild.read_tree(db, str(tree.root.ID))
    }
    folder = DECLARED.bucket(bucket_id).display
    assert (folder, FAVORITES.display) in nodes
    assert nodes[(folder, FAVORITES.display)].content_ids == frozenset({"1"})
    assert report.after.converged, report.after.summaries()
    assert any(p.sub == FAVORITES.id for p in [])  or report.membership.added >= 2
    recorded = convergence.read(cfg).tree(TREE)
    assert recorded.node(bucket_id, FAVORITES.id) is not None


def test_the_summary_keeps_the_removals_owed_past_an_attempt_that_filed_nothing():
    reports = [
        {"favorites": {"added": 1, "removals_owed": 3, "created": ["Deep House"], "skipped": ""}},
        {"favorites": {}},
    ]
    from cratekit.adopt import apply_cli as module

    class _Artifacts:
        @staticmethod
        def committed(_cfg, _job_id):
            return reports
    real = module.artifacts
    module.artifacts = _Artifacts  # type: ignore[assignment]
    try:
        summary = module._summary(None, "job")
    finally:
        module.artifacts = real
    assert summary["favorites"]["removals_owed"] == 3
    assert summary["favorites"]["added"] == 1
    (note,) = module.favorites_warnings(summary)
    assert note["code"] == module.FAVORITES_REMOVALS_OWED


def test_a_read_back_disagreement_at_an_adoptions_end_is_a_note_not_a_clean_count():
    summary = {"favorites": {"added": 1, "removals_owed": 0, "disagreements": ["Deep House: 1 planned track(s) not in Favorites"]}}
    (note,) = apply_cli.favorites_warnings(summary)
    assert note["code"] == apply_cli.FAVORITES_UNVERIFIED and "Deep House" in note["message"]


def test_the_additive_half_turns_any_refusal_into_a_skip_once_the_adoption_has_landed(
    tree, cfg, db, monkeypatch):
    tree.playlist(DEEP, "Med", "1")
    tree.source("1")
    rb_writer.close_db(db)

    def stale(*_args, **_kwargs):
        from cratekit.core.cause import refuse
        raise refuse("decision-stale", "the plan moved", origin=("test",))
    monkeypatch.setattr(genre_favorites, "plan_refresh", stale)
    roots = [Path(cfg.library.root)]
    outcome = genre_favorites.refresh_additive(cfg, DECLARED, analysis_roots=roots)
    assert outcome.refreshed is None and outcome.skipped == "the plan moved"


def test_a_favourite_sitting_only_in_favorites_after_leaving_its_band_is_removed(tree, db):
    """The folder's Favorites is not among its members, so a favourite moved out by hand leaves it."""
    tree.playlist(DEEP, "Med", "1")
    favorites = tree.playlist(DEEP, FAVORITES.display, "1", "2")
    tree.source("1", "2")
    plan = _plan(tree)
    (folder,) = plan.folders
    assert folder.members == ("1",) and folder.removes == ("2",)
    refreshed = _apply(tree, plan)
    assert (refreshed.added, refreshed.removed) == (0, 1)
    assert _members(db, favorites.ID) == {"1"}


def test_a_removed_favorites_under_the_folder_is_not_written_into(tree, db):
    tree.playlist(DEEP, "Med", "1")
    gone = tree.playlist(DEEP, FAVORITES.display)
    setattr(gone, rb_writer.SOFT_DELETE_COLUMN, 1)
    db.session.commit()
    tree.source("1")
    refreshed = _refresh(tree)
    assert refreshed.created == (DEEP.display,) and refreshed.added == 1
    live = _favorites_of(tree, DEEP)
    assert live is not None and str(live.ID) != str(gone.ID)
    assert _members(db, live.ID) == {"1"} and _members(db, gone.ID) == set()


def _record_band(cfg, bucket: taxonomy.Bucket, folder_id: str, playlist_id: str, sub: str) -> None:
    node = convergence.DestinationNode(
        bucket=bucket.id, sub=sub, folder_id=folder_id, playlist_id=playlist_id)
    convergence.record_nodes(cfg, TREE, [node])


def test_the_rebuild_puts_a_first_favorites_under_a_renamed_folder_its_record_binds(tree, cfg, db):
    """With the band recorded and the folder renamed, the first Favorites goes under the recorded folder."""
    bucket_id = rebuild.routing.resolve_bucket(DECLARED, None).bucket_id
    bucket = DECLARED.bucket(bucket_id)
    sub = rebuild.routing.energy_sub(DECLARED, bucket_id, DECLARED.energy.scale_max)
    folder = tree.folder(bucket)
    band = tree.playlist(bucket, DECLARED.bucket(bucket_id).energy.band_display.get(sub.id, sub.display), "1")
    _record_band(cfg, bucket, str(folder.ID), str(band.ID), sub.id)
    folder.Name = f"{bucket.display} ✦"
    db.session.commit()
    tree.source("1")
    report = _rebuild_track_one(tree)
    folders = {node.folder_display for node in rebuild.read_tree(db, str(tree.root.ID))}
    assert folders == {f"{bucket.display} ✦"}, folders
    favorites = _favorites_of(tree, bucket)
    assert favorites is not None and _members(db, favorites.ID) == {"1"}
    assert report.after.converged, report.after.summaries()
    # And the next refresh binds the bucket to the same folder and plans no removal.
    (planned,) = _plan(tree).folders
    assert planned.folder_id == str(folder.ID) and planned.removes == ()


def test_a_bucket_is_bound_by_its_band_entries_before_its_favorites_entry(tree, cfg, db):
    """A Favorites recorded under a parallel folder does not claim the bucket."""
    real = tree.folder(DEEP)
    band = tree.playlist(DEEP, "Med", "1", "2")
    tree.source("1", "2")
    twin = db.create_playlist_folder("Deep House (twin)", parent=tree.root)
    db.session.commit()
    stray = tree.playlist(DEEP, FAVORITES.display, parent=twin)
    _record_band(cfg, DEEP, str(real.ID), str(band.ID), "med")
    _record_band(cfg, DEEP, str(twin.ID), str(stray.ID), FAVORITES.id)
    plan = _plan(tree)
    assert [folder.bucket for folder in plan.folders] == []
    assert any("beside another folder" in name for name in plan.unclaimed)
    assert len(plan.unclaimed) == 2
    refreshed = _apply(tree, plan)
    assert (refreshed.added, refreshed.removed) == (0, 0)
    assert _members(db, band.ID) == {"1", "2"}


def test_a_check_with_no_source_leaves_the_recorded_favorites_out_and_names_the_gap(tree, cfg, db):
    tree.playlist(DEEP, "Med", "1")
    tree.source("1")
    _refresh(tree)
    source = next(row for row in db.get_playlist(Name=SOURCE) if not rb_writer.is_folder(row))
    setattr(source, rb_writer.SOFT_DELETE_COLUMN, 1)
    db.session.commit()
    placed, gaps = _placements(tree)
    assert placed == () and gaps == (genre_favorites.FAVORITES_DIMENSION,)
    # Track 1's own band, as a derivation places it: a run derives something or
    # refuses, and a band nothing derives into is compared since R-1949.
    band = rebuild.DeclaredPlacement(f"{cfg.library.root}/Music/track 1.flac", DEEP.id, "med")
    report = _check(tree, (band,), gaps)
    assert report.unexpected == ()
    assert not any(FAVORITES.display in name for name in report.foreign)
    assert genre_favorites.FAVORITES_DIMENSION in report.not_compared
    assert rebuild.left_behind(report, DECLARED) == ()


def _broken_removal(monkeypatch) -> None:
    def broken(*_args, **_kwargs):
        raise RuntimeError("the disk went away")
    monkeypatch.setattr(rb_writer, "remove_memberships", broken)


def test_a_removal_that_fails_after_the_additions_landed_says_what_landed(tree, db, monkeypatch):
    favorites = _hand_added(tree)
    plan = _plan(tree)
    _broken_removal(monkeypatch)
    with pytest.raises(genre_favorites.RefreshInterrupted) as caught:
        _apply(tree, plan)
    partial = caught.value.partial
    assert partial.added == 1 and partial.removed == 0 and partial.session_id
    assert isinstance(caught.value.__cause__, RuntimeError)
    assert _members(db, favorites.ID) == {"1", "2"}
    assert _recorded_trees(tree.cfg) == {TREE: (1, 0)}


def test_a_removal_commit_that_lands_and_then_raises_is_recorded_with_its_count(tree, monkeypatch):
    """An exception out of the removals' commit is not proof nothing was taken out."""
    db = tree.db
    favorites = _hand_added(tree)
    plan = _plan(tree)
    real_remove, real_commit = rb_writer.remove_memberships, db.commit
    removing: list[bool] = []

    def remove(*args, **kwargs):
        removing.append(True)
        return real_remove(*args, **kwargs)

    def lands_then_fails(*args, **kwargs):
        real_commit(*args, **kwargs)
        if removing:
            raise OSError("the playlist file could not be saved")
    monkeypatch.setattr(rb_writer, "remove_memberships", remove)
    monkeypatch.setattr(db, "commit", lands_then_fails)
    with pytest.raises(genre_favorites.RefreshInterrupted):
        _apply(tree, plan)
    assert _members(db, favorites.ID) == {"1"}, "the fixture did not land the removal"
    assert _recorded_trees(tree.cfg) == {TREE: (1, 1)}


def test_the_verb_reports_an_interrupted_refresh_with_the_additions_that_committed(
    tree, monkeypatch):
    _hand_added(tree)
    _closed(tree.db)
    _rehearsed_acts.rehearsed(VERB)
    _broken_removal(monkeypatch)
    code, acted, _ = _two_acts(VERB)
    assert code != int(ExitCode.OK)
    assert acted["cause"]["reason"] == "internal-error"
    assert acted["cause"]["detail"]["added"] == 1
    assert "nothing was taken out" in acted["cause"]["message"]


def test_the_additive_half_carries_the_additions_when_interrupted_past_them(tree, cfg, monkeypatch):
    tree.playlist(DEEP, "Med", "1")
    tree.source("1")
    rb_writer.close_db(tree.db)

    def broken(*_args, **_kwargs):
        raise RuntimeError("the record went away")
    monkeypatch.setattr(convergence, "record_nodes", broken)
    roots = [Path(cfg.library.root)]
    outcome = genre_favorites.refresh_additive(cfg, DECLARED, analysis_roots=roots)
    assert outcome.refreshed is not None and outcome.refreshed.added == 1
    assert "the record went away" in outcome.skipped


def test_a_skipped_refresh_at_an_adoptions_end_is_said():
    summary = {"favorites": {"added": 0, "removals_owed": 0, "disagreements": [], "skipped": "the taxonomy declares no sub class derived from a playlist"}}
    (note,) = apply_cli.favorites_warnings(summary)
    assert note["code"] == apply_cli.FAVORITES_SKIPPED and "declares no sub class" in note["message"]
    summary = {"favorites": {"added": 2, "skipped": "the record went away"}}
    (note,) = apply_cli.favorites_warnings(summary)
    assert "past 2 addition(s) that committed" in note["message"]


def test_the_undeclared_note_states_the_version_the_skip_saw():
    """U132: read back from the job's report, so a later upgrade does not change the note."""
    summary = {"favorites": {
        "skipped": "the taxonomy declares no sub class derived from a playlist",
        "cause": genre_favorites.CLASS_UNDECLARED, "schema_version": 2,
    }}
    (note,) = apply_cli.favorites_warnings(summary)
    assert note["code"] == genre_favorites.CLASS_UNDECLARED
    assert "states schema_version 2 and declares no sub class" in note["message"]


def test_a_removal_that_reports_success_and_takes_nothing_out_is_a_disagreement(
    tree, db, monkeypatch
):
    """R-2071. The read back is what catches it: the hand added track still in Favorites."""
    favorites = _hand_added(tree)
    plan = _plan(tree)
    monkeypatch.setattr(
        rb_writer, "remove_memberships", lambda _db, _playlist, removes: list(removes)
    )
    refreshed = _apply(tree, plan)
    assert refreshed.removed == 1
    assert _members(db, favorites.ID) == {"1", "2"}
    assert refreshed.disagreements == (f"{DEEP.display}: 1 track(s) still in Favorites",)
