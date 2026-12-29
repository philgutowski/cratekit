"""U1232: an archived INBOX playlist goes once another holds all its tracks, or after 90 days.

Phillip decided on 2026-12-29 that ``INBOX / Archive`` stops growing without
end. Every scenario the card names, driven through ``crate inbox rotate`` on a
disposable library and read back from SQL. D1 applies.
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from cratekit.core import rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import archive_removal, inbox_join, ingest, native, rotate, rotate_cli
from cratekit.modules.outbound import pairs
from tests import cutover_fixtures
from tests.cli_drive import drive
from tests.test_inbox_archive import ARCHIVE, _child, _names
from tests.test_inbox_rotate import (
    DECLARED,
    GATE,
    INTAKE,
    TODAY,
    VERB,
    _apply,
    _by_action,
    _content,
    _handle,
    _live_members,
    _memberships,
    _node,
    _node_row,
    _nodes,
    _plan,
    _query,
    _record_landing,
    _rotated,
)
from tests.test_inbox_rotate import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_inbox_rotate import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_inbox_rotate import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_inbox_rotate import machine as machine  # noqa: PLC0414
from tests.test_inbox_rotate import native_library as native_library  # noqa: PLC0414

OLD_ENOUGH = 90
WARMUP = "Sunset Warmup oct 26"


class Shelf:
    """A library with ``INBOX / Archive / 2026``, its folders made by name."""

    def __init__(self, cfg, root_id: str) -> None:
        self.cfg, self.root_id = cfg, root_id
        self.archive = _node(cfg, ARCHIVE, under=root_id, folder=True)
        self.year = _node(cfg, "2026", under=self.archive, folder=True)

    def archived(self, name: str, age: int, *tracks: str) -> str:
        """One playlist a landing made ``age`` days ago, in the year."""
        key = _node(self.cfg, name, under=self.year, age=age, tracks=tracks)
        _record_landing(self.cfg, key, name, TODAY - timedelta(days=age))
        return key

    def holds(self, name: str, *tracks: str, folder: str = "TOOLBOX") -> str:
        """A playlist of ``tracks`` in a folder at the top of the tree."""
        return _node(self.cfg, name, under=self.top(folder), tracks=tracks)

    def top(self, name: str) -> str:
        found = _query(
            self.cfg, "SELECT ID FROM djmdPlaylist WHERE Name = ? AND ParentID = 'root'", name)
        return str(found[0][0]) if found else cutover_fixtures.add_folder(self.cfg, name)

    def one(self, playlist_id: str) -> archive_removal.Archived:
        plan = _plan(self.cfg)
        (found,) = [
            one for one in (*plan.removals, *plan.archived) if one.playlist_id == playlist_id]
        return found

    def goes(self, playlist_id: str) -> bool:
        return self.one(playlist_id).action == archive_removal.REMOVE

    def removed(self, playlist_id: str) -> bool:
        return bool(_node_row(self.cfg, playlist_id)[2])


@pytest.fixture
def shelf(native_library) -> Shelf:
    return Shelf(*native_library)


def _raw(cfg, sql: str, *params) -> None:
    with contextlib.closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(sql, params)
        conn.commit()


# One playlist elsewhere holds every track of it

def test_a_duplicate_goes_at_any_age_and_only_its_row_and_memberships_change(shelf):
    cfg = shelf.cfg
    gone = shelf.archived(WARMUP, 3, "t1", "t2")
    kept = shelf.archived("Deep Cuts sep 26", 40, "t3")
    twin = shelf.holds("Warmups", "t2", "t5", "t1")
    content, others, nodes = _content(cfg), _memberships(cfg, outside=(gone,)), _nodes(cfg)
    acted, asked = _rotated(VERB)
    totals = acted["data"]["totals"]
    assert (totals["remove"], totals["removed"], totals["keep in archive"]) == (1, 1, 1)
    assert shelf.removed(gone) and _live_members(cfg, gone) == []
    assert _names(cfg, shelf.year) == ["Deep Cuts sep 26"]
    # NOTHING ELSE: no track, no other playlist's membership, no other row but the order's.
    assert _content(cfg) == content and _memberships(cfg, outside=(gone,)) == others
    assert _live_members(cfg, twin) == ["t1", "t2", "t5"]
    changed = {str(new[0]) for old, new in zip(nodes, _nodes(cfg), strict=True) if old != new}
    assert changed <= {gone, kept, shelf.archive}
    # THE GATE names it, why, and the playlist that holds its tracks.
    assert asked["cause"]["detail"]["shown"]["playlists removed"] == [
        f"{WARMUP} (2 track(s)): every track of it is on 'Warmups' in TOOLBOX"]
    (item,) = [one for one in asked["cause"]["detail"]["items"] if one["action"] == "remove"] \
        if "items" in asked["cause"]["detail"] else [
        one for one in acted["data"]["items"] if one["action"] == "remove"]
    assert item["held by"] == {"id": twin, "playlist": "Warmups", "in": "TOOLBOX"}
    # A SECOND RUN plans nothing and asks no removal.
    again, shown = _rotated(VERB)
    assert again["outcome"] == "no_op" and "remove" not in _by_action(again)
    assert shown["cause"]["detail"]["shown"]["playlists removed"] == "none"


def test_tracks_spread_over_two_playlists_are_no_duplicate_and_one_of_both_is(shelf):
    key = shelf.archived(WARMUP, 20, "t1", "t2")
    shelf.holds("Half", "t1", "t3")
    shelf.holds("Other half", "t2", "t4")
    one = shelf.one(key)
    assert one.action == archive_removal.STAY
    assert "no one playlist elsewhere holds every track" in one.why and "90 days" in one.why
    shelf.holds("Whole", "t2", "t1", folder="GIG READY")
    assert shelf.one(key).holder.name == "Whole"


def test_of_two_that_hold_it_the_first_by_folder_and_name_is_named(shelf):
    key = shelf.archived(WARMUP, 20, "t1")
    shelf.holds("Zenith", "t1", folder="GIG READY")
    shelf.holds("Alpha", "t1")
    shelf.holds("Beta", "t1", folder="GIG READY")
    assert (shelf.one(key).holder.folder, shelf.one(key).holder.name) == ("GIG READY", "Beta")


def test_a_playlist_at_the_top_of_the_tree_and_one_deep_in_folders_both_count(shelf):
    key = shelf.archived(WARMUP, 20, "t1")
    deep = _node(shelf.cfg, "Rooms", under=shelf.top("GIG READY"), folder=True)
    _node(shelf.cfg, "Late", under=deep, tracks=("t1",))
    assert shelf.one(key).holder.folder == "GIG READY / Rooms"
    with _handle(shelf.cfg) as db:
        db.add_to_playlist(db.create_playlist("Mine"), "t1")
        db.session.commit()
    assert (shelf.one(key).holder.folder, shelf.one(key).holder.name) == ("", "Mine")


@pytest.mark.parametrize("folder, name", [
    (DECLARED.tree.display, "Low"),
    (DECLARED.catalog.display, "2026"),
    ("Favorites", "All Favorites"),
    # A month of the Favorites, though the playlist of them all is gone or renamed.
    ("My hearts", "2026-10"),
    ("DEADCA7", "Pushed"),
    (DECLARED.tree.display.lower() + " ", "Low"),
])
def test_a_tree_of_cratekits_own_or_another_apps_is_never_the_one_that_holds_it(shelf, folder, name):
    key = shelf.archived(WARMUP, 20, "t1")
    with _handle(shelf.cfg) as db:
        under = db.create_playlist_folder(folder)
        inner = db.create_playlist_folder("House", parent=under)
        for parent, called in ((under, name), (inner, name if name[0] == "2" else f"{name} 2")):
            db.add_to_playlist(db.create_playlist(called, parent=parent), "t1")
        db.session.commit()
    assert not shelf.goes(key)


def test_a_genre_tree_renamed_since_its_cutover_is_known_by_its_root(shelf):
    key = shelf.archived(WARMUP, 20, "t1")
    root = shelf.top("My genres")
    _node(shelf.cfg, "House Low", under=root, tracks=("t1",))
    assert shelf.goes(key)
    record = tree_registry.TreeRecord(
        tree_id=DECLARED.tree.id, mode=tree_registry.Mode.DATABASE, cutover_on=TODAY,
        root_id=root, source=tree_registry.DerivationSource.TAXONOMY)
    held = tree_registry.read(shelf.cfg)
    tree_registry.write(shelf.cfg, held.with_record(record))
    assert not shelf.goes(key)
    # And by a root a reader found for it, with no record of a cutover.
    tree_registry.write(shelf.cfg, held.with_anchor(DECLARED.tree.id, root))
    assert not shelf.goes(key)


def test_the_months_beside_all_favorites_at_the_top_and_the_long_tracks_never_count(shelf):
    key = shelf.archived(WARMUP, 20, "t1")
    with _handle(shelf.cfg) as db:
        for name in ("All Favorites", "2026-09", "Undated", DECLARED.long_tracks.display):
            db.add_to_playlist(db.create_playlist(name), "t1")
        db.session.commit()
    assert not shelf.goes(key)


def test_another_inbox_or_archive_playlist_never_counts(shelf):
    key = shelf.archived(WARMUP, 20, "t1")
    shelf.archived("Sunset Warmup sep 26", 40, "t1")
    _node(shelf.cfg, "Sunset Warmup nov 26", under=shelf.root_id, tracks=("t1",))
    picks = _node(shelf.cfg, "Set picks", under=shelf.root_id, folder=True)
    _node(shelf.cfg, "Picked", under=picks, tracks=("t1",))
    assert not shelf.goes(key)


def test_the_inbox_the_plan_reads_is_known_by_its_row_whatever_its_name(shelf):
    held = shelf.holds("Warmups", "t1")
    with _handle(shelf.cfg) as db:
        for root, counts in ((shelf.root_id, True), (shelf.top("TOOLBOX"), False)):
            found = archive_removal.elsewhere(
                db, declared=DECLARED, registry=tree_registry.read(shelf.cfg), root_id=root)
            assert (held in found.holders) is counts


def test_a_playlist_nobody_can_see_or_a_smart_one_never_counts(shelf):
    cfg = shelf.cfg
    key = shelf.archived(WARMUP, 20, "t1")
    marker = rb_writer.SOFT_DELETE_COLUMN
    ways = {
        "removed": f"UPDATE djmdPlaylist SET {marker} = 1 WHERE ID = ?",
        "smart": "UPDATE djmdPlaylist SET Attribute = 4 WHERE ID = ?",
        "taken off": f"UPDATE djmdSongPlaylist SET {marker} = 1 WHERE PlaylistID = ?",
        "its folder gone": f"UPDATE djmdPlaylist SET {marker} = 1 WHERE ID = ("
                           "SELECT ParentID FROM djmdPlaylist WHERE ID = ?)",
        "in no folder there is": "UPDATE djmdPlaylist SET ParentID = '999999' WHERE ID = ?",
    }
    for folder, sql in ways.items():
        held = shelf.holds("Warmups", "t1", folder=folder)
        assert shelf.goes(key), folder
        _raw(cfg, sql, held)
        assert not shelf.goes(key), folder


# Its age

def test_the_89th_day_keeps_it_and_the_90th_removes_it(shelf):
    young = shelf.archived("Deep Cuts jul 26", OLD_ENOUGH - 1, "t1")
    old = shelf.archived(WARMUP, OLD_ENOUGH, "t2")
    assert not shelf.goes(young)
    gone = shelf.one(old)
    assert gone.action == archive_removal.REMOVE and gone.holder is None
    assert gone.why == "its newest landing was 90 days ago, 2026-07-05"
    _rotated(VERB)
    assert shelf.removed(old) and not shelf.removed(young)


def test_the_days_are_the_configured_ones(shelf, monkeypatch):
    from dataclasses import replace

    key = shelf.archived(WARMUP, 50, "t1")
    longer = replace(shelf.cfg, reports=replace(shelf.cfg.reports, intake_expired_days=50))
    assert not shelf.goes(key)
    shelf.cfg = longer
    assert shelf.goes(key) and _plan(longer).expired_days == 50


def _joined_again(cfg, playlist_id: str, name: str, landed: date) -> None:
    """A later landing's record that added a track to the playlist (U1217)."""
    started = datetime.combine(landed, datetime.min.time().replace(hour=12)).astimezone()
    record = session.SessionRecord(
        f"{started.strftime('%Y%m%dT%H%M%S')}-joined", native.WORKFLOW, started.isoformat(),
        session.SessionState.CLOSED)
    record.sources, record.ended = {INTAKE: str(session.SourceState.COMMITTED)}, started.isoformat()
    record.detail = {native.INBOX_PLAYLISTS_KEY: [{
        "id": playlist_id, "name": name, ingest.INBOX_ACCOUNT_KEY: "pl-a",
        inbox_join.JOINED_KEY: True, inbox_join.ADDED_KEY: ["t1"]}]}
    session.write_record(record, cfg)


def test_a_playlist_landed_again_since_counts_from_that_landing(shelf):
    key = shelf.archived(WARMUP, 200, "t1")
    assert shelf.goes(key)
    _joined_again(shelf.cfg, key, WARMUP, TODAY - timedelta(days=60))
    one = shelf.one(key)
    assert (one.action, one.batch.age_days) == (archive_removal.STAY, 60)


@pytest.mark.parametrize("state", [session.SessionState.CLOSED, session.SessionState.ABANDONED])
def test_a_batch_playlist_landed_into_again_counts_from_its_newest_landing(shelf, state):
    """U1162, U135: by the record's batch playlist, which no joined entry names."""
    key = shelf.archived("Sample Crate dec 26", 120, "t1")
    assert shelf.goes(key)
    _record_landing(shelf.cfg, key, "Sample Crate dec 26", TODAY - timedelta(days=1))
    (again,) = [r for r in session.records(shelf.cfg) if r.started[:10] == "2026-10-02"]
    again.state = state
    session.write_record(again, shelf.cfg)
    one = shelf.one(key)
    assert (one.action, one.batch.age_days) == (archive_removal.STAY, 1)
    assert "2026-10-02" in one.why


def test_one_whose_newest_landing_is_dated_ahead_is_kept(shelf):
    key = shelf.archived(WARMUP, 120, "t1")
    shelf.holds("Warmups", "t1")
    _record_landing(shelf.cfg, key, WARMUP, TODAY + timedelta(days=3))
    assert not shelf.goes(key) and "after today" in shelf.one(key).why


def test_an_empty_one_is_no_duplicate_and_waits_its_days(shelf):
    key = shelf.archived(WARMUP, 20)
    shelf.holds("Warmups", "t1")
    assert not shelf.goes(key)
    assert shelf.goes(shelf.archived("Deep Cuts jun 26", 100))


# Kept and listed

def test_one_made_by_hand_or_with_no_date_is_listed_and_left(shelf):
    cfg = shelf.cfg
    hand = _node(cfg, "listen later", under=shelf.year, age=300, tracks=("t1",))
    undated = _node(cfg, "2026-01-01T101010Z-1_inboxed", under=shelf.year, age=300, tracks=("t1",))
    ahead = _node(cfg, "2026-02-01T101010Z-1_inboxed", under=shelf.year, age=-5, tracks=("t1",))
    smart = _node(cfg, "2026-03-01T101010Z-1_inboxed", under=shelf.year, age=300)
    folder = _node(cfg, "Mine", under=shelf.year, folder=True)
    inside = _node(cfg, "2026-04-01T101010Z-1_inboxed", under=folder, age=300, tracks=("t1",))
    _raw(cfg, "UPDATE djmdPlaylist SET created_at = NULL WHERE ID = ?", undated)
    _raw(cfg, "UPDATE djmdPlaylist SET Attribute = 4 WHERE ID = ?", smart)
    shelf.holds("Whole", "t1")
    plan = _plan(cfg)
    assert plan.removals == plan.archived == ()
    kinds = {node.playlist_id: node.kind for node in plan.left if node.place.endswith("/ 2026")}
    assert kinds == {
        hand: rotate.LEFT_UNRECOGNISED, undated: rotate.LEFT_UNDATED, ahead: rotate.LEFT_UNDATED,
        smart: rotate.LEFT_SMART, folder: rotate.LEFT_FOLDER}
    _rotated(VERB)
    assert not any(map(shelf.removed, (hand, undated, ahead, smart, folder, inside)))


def test_one_there_before_the_first_landing_that_names_it_is_a_persons_and_kept(shelf):
    """A landing lands into a playlist it finds by name, and its record names it as one it made."""
    cfg = shelf.cfg
    shelf.holds("Whole", "t1")
    hand = _node(cfg, "Probe DJ may 26", under=shelf.year, age=300, tracks=("t1",))
    _record_landing(cfg, hand, "Probe DJ may 26", TODAY - timedelta(days=200))
    one = shelf.one(hand)
    assert one.action == archive_removal.STAY and "made by hand" in one.why
    # And one that cannot say when it was made may be one.
    undated = shelf.archived("Probe DJ jun 26", 150, "t1")
    assert shelf.goes(undated)
    _raw(cfg, "UPDATE djmdPlaylist SET created_at = NULL WHERE ID = ?", undated)
    assert "may be one made by hand" in shelf.one(undated).why
    _rotated(VERB)
    assert not shelf.removed(hand) and not shelf.removed(undated)


def test_one_known_by_its_recorded_name_alone_is_a_persons_when_it_was_there_before(shelf):
    """An intake file's record carries no identifier, so a playlist of that name may be any."""
    from tests.test_inbox_rotate_account_playlists import BATCH, _batch_folder, _intake_record

    hand = _node(shelf.cfg, "Late Set", under=shelf.year, age=300, tracks=("t1",))
    _batch_folder(shelf.cfg)
    _intake_record(shelf.cfg, TODAY - timedelta(days=200), [{"name": "Late Set", "batch": BATCH}])
    assert shelf.one(hand).batch.recognised_by == rotate.BY_RECORDED_NAME
    assert not shelf.goes(hand) and "made by hand" in shelf.one(hand).why
    _raw(shelf.cfg, "UPDATE djmdPlaylist SET created_at = '2026-06-20 13:00:00.000 +00:00' "
         "WHERE ID = ?", hand)
    assert shelf.goes(hand)


def test_a_damaged_row_keeps_the_playlist_and_stops_no_run(shelf):
    key = shelf.archived(WARMUP, 200, "t1")
    held = shelf.holds("Warmups", "t2")
    _raw(shelf.cfg, "UPDATE djmdPlaylist SET Attribute = 'x' WHERE ID = ?", shelf.holds("Odd", "t1"))
    assert shelf.one(key).holder is None
    for one in (key, held):
        _raw(shelf.cfg, "UPDATE djmdSongPlaylist SET ContentID = NULL WHERE PlaylistID = ?", one)
    assert "names no row" in shelf.one(key).why and not shelf.goes(key)


def test_a_session_record_that_cannot_be_read_keeps_every_one_and_says_so(shelf):
    duplicate = shelf.archived(WARMUP, 20, "t1")
    old = shelf.archived("Deep Cuts jan 26", 200, "t2")
    shelf.holds("Whole", "t1")
    assert shelf.goes(duplicate) and shelf.goes(old)
    (session.log_dir(shelf.cfg) / "9999-damaged.json").write_text("{")
    for key in (duplicate, old):
        assert shelf.one(key).why == (
            "1 session record(s) could not be read, and one of them may name a later landing of it")
    acted, _asked = _rotated(VERB)
    (warned,) = [w for w in acted["warnings"] if w["code"] == rotate_cli.RECORDS_UNREADABLE]
    assert "nothing is removed from the archive" in warned["message"]
    assert not shelf.removed(duplicate) and not shelf.removed(old)


def test_one_paired_with_an_account_playlist_is_the_pairs_and_so_is_one_when_pairs_are_unread(shelf):
    paired = shelf.archived(WARMUP, 200, "t1")
    other = shelf.archived("Deep Cuts jan 26", 201, "t2")
    shelf.holds("Whole", "t1")
    store = pairs.PairStore(shelf.cfg)
    store.mark("pl-a", paired, name="Sunset Warmup")
    assert not shelf.goes(paired) and "paired with an account playlist" in shelf.one(paired).why
    assert shelf.goes(other)
    store.path.write_text("{")
    assert not shelf.goes(other) and "could not be read" in shelf.one(other).why


def test_one_loose_in_archive_or_moved_by_this_run_is_judged_on_the_next(shelf):
    cfg = shelf.cfg
    shelf.holds("Whole", "t1", "t2")
    loose = _node(cfg, "Loose", under=shelf.archive, age=200, tracks=("t1",))
    _record_landing(cfg, loose, "Loose", TODAY - timedelta(days=200))
    stale = _node(cfg, "Stale", under=shelf.root_id, age=120, tracks=("t2",))
    _record_landing(cfg, stale, "Stale", TODAY - timedelta(days=120))
    acted, _asked = _rotated(VERB)
    assert (acted["data"]["totals"]["filed"], acted["data"]["totals"]["moved"]) == (1, 1)
    assert not shelf.removed(loose) and not shelf.removed(stale)
    assert shelf.goes(loose) and shelf.goes(stale)


def test_a_year_left_empty_is_listed_and_never_removed(shelf):
    key = shelf.archived(WARMUP, 100, "t1")

    def said() -> str:
        (year,) = [node for node in _plan(shelf.cfg).left if node.playlist_id == shelf.year]
        return year.reason
    assert said() == rotate.EMPTY_YEAR
    _rotated(VERB)
    assert shelf.removed(key) and not shelf.removed(shelf.year)
    assert _child(shelf.cfg, shelf.archive, "2026") == shelf.year and said() == rotate.EMPTY_YEAR
    shelf.archived("Deep Cuts sep 26", 5, "t1")
    assert said() != rotate.EMPTY_YEAR


# The gate and the write

def test_a_plan_holding_only_a_removal_is_refused_unrehearsed(shelf):
    key = shelf.archived(WARMUP, 100, "t1")
    plan = _plan(shelf.cfg)
    assert plan.writes and not plan.repositioned and not plan.moves
    classified = rotate_cli.classify(plan)
    assert (classified.adds, classified.changes) == (0, 1)
    assert classified.changed == (
        f"remove the playlist {WARMUP!r}: its newest landing was 100 days ago, 2026-06-25",)
    code, asked = drive([*VERB, "--if-writes"])
    assert code == int(ExitCode.DECISION_REQUIRED)
    run_id = asked["run_id"]
    drive(["run", "decide", run_id, GATE, "approve", "--actor", "a-person"])
    code, refused = drive(["--run", run_id, *VERB, "--if-writes"])
    assert code != int(ExitCode.OK) and refused["cause"]["reason"] == "rehearsal-required"
    assert not shelf.removed(key)


def test_the_holding_playlist_changed_after_the_answer_is_stale_and_nothing_goes(shelf):
    key = shelf.archived(WARMUP, 20, "t1", "t2")
    twin = shelf.holds("Warmups", "t1", "t2")
    assert drive([*VERB, "--rehearse"])[0] == int(ExitCode.OK)
    _code, asked = drive(VERB)
    drive(["run", "decide", asked["run_id"], GATE, "approve", "--actor", "a-person"])
    _raw(shelf.cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ? "
         "AND ContentID = 't2'", twin)
    code, stale = drive(["--run", asked["run_id"], *VERB])
    assert code == int(ExitCode.DECISION_STALE), stale
    assert not shelf.removed(key) and _live_members(shelf.cfg, key) == ["t1", "t2"]


def test_the_holding_playlist_is_read_again_inside_the_write_and_a_change_rolls_back(
        shelf, monkeypatch):
    """Changed after the plan was taken again, so only the reading at the write can see it."""
    key = shelf.archived(WARMUP, 20, "t1", "t2")
    twin = shelf.holds("Warmups", "t1", "t2")
    plan, nodes = _plan(shelf.cfg), _nodes(shelf.cfg)
    real = rotate.trees.attached_capture

    def changes(*args, **kwargs):
        captured = real(*args, **kwargs)
        _raw(shelf.cfg, "UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = ? "
             "AND ContentID = 't2'", twin)
        return captured
    monkeypatch.setattr(rotate.trees, "attached_capture", changes)
    with pytest.raises(CratekitError) as refused:
        _apply(shelf.cfg, plan)
    assert refused.value.cause.reason == "decision-stale"
    assert "'Warmups' in TOOLBOX" in str(refused.value)
    assert _nodes(shelf.cfg) == nodes and _live_members(shelf.cfg, key) == ["t1", "t2"]
    assert not [r for r in session.records(shelf.cfg) if inbox_join.MERGE_KEY in r.detail]


def test_a_commit_that_is_refused_takes_the_names_back_off_the_record(shelf, monkeypatch):
    key = shelf.archived(WARMUP, 100, "t1")
    plan = _plan(shelf.cfg)

    def refuses(*_args, **_kwargs):
        (named,) = [r for r in session.records(shelf.cfg) if inbox_join.MERGE_KEY in r.detail]
        assert named.workflow == rotate.WORKFLOW
        raise RuntimeError("no commit")
    monkeypatch.setattr(rb_writer, "commit_guarded", refuses)
    with pytest.raises(RuntimeError):
        _apply(shelf.cfg, plan)
    assert not shelf.removed(key)
    assert not [r for r in session.records(shelf.cfg) if inbox_join.MERGE_KEY in r.detail]


def test_a_removal_that_reaches_another_playlist_is_refused_and_rolled_back(shelf, monkeypatch):
    shelf.archived(WARMUP, 100, "t1")
    other = shelf.holds("Mine", "t2")
    plan, nodes, members = _plan(shelf.cfg), _nodes(shelf.cfg), _memberships(shelf.cfg)
    real = rb_writer.remove_playlist_node

    def reaches(db, playlist):
        real(db, db.get_playlist(ID=other))
        return real(db, playlist)
    monkeypatch.setattr(rb_writer, "remove_playlist_node", reaches)
    with pytest.raises(CratekitError) as refused:
        _apply(shelf.cfg, plan)
    assert refused.value.cause.reason == "whitelist-violation"
    assert (_nodes(shelf.cfg), _memberships(shelf.cfg)) == (nodes, members)


def test_a_commit_of_a_plan_that_removes_nothing_still_admits_no_removal(shelf, monkeypatch):
    asked: list = []
    real = rb_writer.commit_guarded

    def watched(db, *, removals=(), **kwargs):
        asked.append(tuple(removals))
        return real(db, removals=removals, **kwargs)
    monkeypatch.setattr(rb_writer, "commit_guarded", watched)
    _node(shelf.cfg, "Stale", under=shelf.root_id, age=40)
    _record_landing(shelf.cfg, _child(shelf.cfg, shelf.root_id, "Stale"), "Stale", TODAY - timedelta(days=40))
    _apply(shelf.cfg, _plan(shelf.cfg))
    shelf.archived(WARMUP, 100, "t1")
    _apply(shelf.cfg, _plan(shelf.cfg))
    assert asked == [(), archive_removal.REMOVALS]


def test_a_row_the_database_still_shows_is_no_clean_read_back(shelf):
    shelf.archived(WARMUP, 100, "t1")
    plan = _plan(shelf.cfg)
    with _handle(shelf.cfg) as db:
        (problem,) = [one for one in rotate._read_back(db, plan, {}) if "not removed" in one]
    assert WARMUP in problem


def test_the_digest_takes_a_removals_tracks_and_its_holder(shelf):
    key = shelf.archived(WARMUP, 100, "t1")
    before = _plan(shelf.cfg).digest
    shelf.holds("Whole", "t1", "t2")
    held = _plan(shelf.cfg).digest
    with _handle(shelf.cfg) as db:
        db.add_to_playlist(db.get_playlist(ID=key), "t2")
        db.session.commit()
    assert len({before, held, _plan(shelf.cfg).digest}) == 3


def test_the_record_names_each_removal_as_cratekits_own(shelf):
    held, old = shelf.archived(WARMUP, 20, "t1"), shelf.archived("Deep Cuts jan 26", 200, "t2")
    twin = shelf.holds("Whole", "t1")
    _rotated(VERB)
    (record,) = [r for r in session.records(shelf.cfg) if r.workflow == rotate.WORKFLOW]
    assert record.detail[inbox_join.MERGE_KEY] == {"groups": [
        {"keep": None, "expired": True,
         "pieces": [{"id": old, "name": "Deep Cuts jan 26", "rows": ["t2"]}]},
        {"keep": twin, "pieces": [{"id": held, "name": WARMUP, "rows": ["t1"]}]}]}
    read = inbox_join.removals(session.records(shelf.cfg))
    assert read.merged == {held, old} and not read.unread


def test_organize_shows_the_removal_and_counts_it_a_change(shelf):
    from cratekit.organize import rekordbox

    shelf.archived(WARMUP, 100, "t1")
    step = rekordbox._rotation_step(shelf.cfg, taxonomy.default_taxonomy(), _plan(shelf.cfg))
    assert step.counts["remove"] == 1 and "remove 1 archived playlist(s)" in step.detail
    assert [one for one in step.changes if one.startswith("remove the playlist")]
    done = step.apply()
    assert done["removed"] == 1


def test_the_item_a_gate_shows_says_what_happens_to_each(shelf):
    held = shelf.archived(WARMUP, 20, "t1")
    stays = shelf.archived("Deep Cuts sep 26", 21, "t2")
    shelf.holds("Whole", "t1")
    items = {one["id"]: one for one in rotate_cli.plan_payload(_plan(shelf.cfg))["items"]}
    assert json.loads(json.dumps(items[held])) == {
        "action": "remove", "id": held, "playlist": WARMUP, "in": "inbox_old / 2026",
        "recognised by": rotate.BY_RECORD, "landed": "2026-09-13",
        "aged from": rotate.AGED_FROM_RECORD, "age_days": 20, "tracks": 1,
        "why": "every track of it is on 'Whole' in TOOLBOX",
        "held by": {"id": items[held]["held by"]["id"], "playlist": "Whole", "in": "TOOLBOX"}}
    assert items[stays]["action"] == "keep in archive" and "held by" not in items[stays]
