"""U111, U1120: ``crate inbox rotate`` moves stale batches into Archive's years.

What it removes of Archive (U1232) is ``test_inbox_archive_removal``'s.

The content and membership tables are read from SQL before and after, since the
verb's one promise beyond its plan is that no track moves. D1 applies.
"""

from __future__ import annotations

import collections
import contextlib
import sqlite3
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from cratekit.core import config, preflight, rb_writer, session, taxonomy, tree_registry
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import native, rotate, rotate_cli
from tests import adopt_fixtures, cutover_fixtures
from tests.cli_drive import drive
from tests.test_config import valid_data
from tests.test_rb_writer_db import RECORDED_APP_VERSION

DECLARED = taxonomy.default_taxonomy()
INTAKE = DECLARED.intake.id
OLD = DECLARED.intake_old.display
GATE = rotate_cli.APPROVE_GATE
TODAY = date(2026, 10, 3)
VERB = ["inbox", "rotate", "--as-of", TODAY.isoformat()]

#: Eight tracks, two to a batch, every one also filed in a genre playlist.
TRACKS = tuple(
    adopt_fixtures.Track(content_id=f"t{n}", filename=f"track-{n}.flac", genre="House")
    for n in range(1, 9))


@pytest.fixture(autouse=True)
def _release_process_locks():
    yield
    session._HELD.clear()


@pytest.fixture(autouse=True)
def _platform_seams(monkeypatch):
    """What a temporary library cannot speak for, as the cutover suite patches it."""
    from pyrekordbox.db6 import database as binding
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: False)
    monkeypatch.setattr(rb_writer, "rekordbox_agent_running", lambda: False)
    monkeypatch.setattr(binding, "get_rekordbox_pid", lambda *args, **kwargs: 0)
    settings = {rb_writer.LIBRARY_SYNC_SETTING: 0}
    monkeypatch.setattr(rb_writer, "read_rekordbox_settings", lambda *args, **kwargs: settings)
    monkeypatch.setattr(rb_writer, "read_installed_app_version", lambda **_: RECORDED_APP_VERSION)
    real_integrity_ok = rb_writer.integrity_ok
    unlocked = lambda target, **kwargs: real_integrity_ok(target, unlock=False)
    monkeypatch.setattr(rb_writer, "integrity_ok", unlocked)


@pytest.fixture
def machine(tmp_path, monkeypatch):
    root = tmp_path / "library"
    (root / "db").mkdir(parents=True)
    (root / "Music").mkdir(parents=True)
    (tmp_path / "staging").mkdir()
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    pinned = {"pinned_app_version": RECORDED_APP_VERSION, "validated_on": "2026-08-01"}
    resolved = config.from_dict(valid_data(root, rekordbox=pinned))
    config.save(resolved)
    config.reset_cache()
    adopt_fixtures.build(resolved, TRACKS)
    identity = resolved.library.volume_id
    monkeypatch.setattr(preflight, "default_identity_provider", lambda: (lambda _path: identity))
    monkeypatch.setattr(preflight, "local_mount_points", lambda: ())
    return resolved


@pytest.fixture
def acknowledged(machine):
    session.record_acknowledgment(machine, terminal=lambda: True)
    return machine


def _cut_over_intake(cfg: config.Config) -> str:
    root_id = cutover_fixtures.add_folder(cfg, DECLARED.intake.display)
    record = tree_registry.TreeRecord(
        tree_id=INTAKE, mode=tree_registry.Mode.DATABASE, cutover_on=TODAY, root_id=root_id,
        source=tree_registry.DerivationSource.TAXONOMY)
    tree_registry.write(cfg, tree_registry.Registry().with_record(record))
    return root_id


@pytest.fixture
def native_library(acknowledged):
    """The acknowledged machine with its intake tree cut over. Answers (cfg, root id)."""
    return acknowledged, _cut_over_intake(acknowledged)


def _open(cfg: config.Config):
    return rb_writer.open_db(rb_writer.live_db_path(cfg), cfg=cfg)


@contextlib.contextmanager
def _handle(cfg: config.Config, **opened):
    handle = rb_writer.open_db(rb_writer.live_db_path(cfg), cfg=cfg, **opened)
    try:
        yield handle
    finally:
        rb_writer.close_db(handle)


def _node(
        cfg: config.Config, name: str, *, under: str, age: int | None = None,
        tracks: tuple[str, ...] = (), folder: bool = False, batch_folder: bool = False) -> str:
    """One playlist or folder under ``under``, created ``age`` days before TODAY."""
    with _handle(cfg) as handle:
        parent = handle.get_playlist(ID=under)
        make = handle.create_playlist_folder if folder else handle.create_playlist
        row = make(name, parent=parent)
        if age is not None:
            row.created_at = datetime.combine(
                TODAY - timedelta(days=age), datetime.min.time().replace(hour=13))
        for content_id in tracks:
            handle.add_to_playlist(row, content_id)
        handle.session.commit()
        playlist_id = str(row.ID)
    if batch_folder:
        (Path(cfg.library.root) / cfg.library.music_dir / name).mkdir(parents=True)
    return playlist_id


def _stale_set(cfg: config.Config, root_id: str) -> str:
    """A batch 44 days old with its folder, past the default stale band."""
    return _node(cfg, "2026-08-20 Set", under=root_id, age=44, tracks=("t1",), batch_folder=True)


def _genre_playlist(cfg: config.Config) -> str:
    """A playlist outside INBOX holding every track, as BY GENRE + ENERGY would."""
    folder = cutover_fixtures.add_folder(cfg, DECLARED.tree.display)
    return _node(cfg, "House Low", under=folder, tracks=tuple(t.content_id for t in TRACKS))


def _record_landing(
        cfg: config.Config, playlist_id: str, name: str, landed: date, *,
        source: session.SourceState = session.SourceState.COMMITTED) -> None:
    """A native landing's session record naming its batch playlist, closed."""
    started = datetime.combine(landed, datetime.min.time().replace(hour=12)).astimezone()
    ident, stamp = f"{started.strftime('%Y%m%dT%H%M%S')}-landing", started.isoformat()
    detail = {native.BATCH_PLAYLIST_KEY: {"id": playlist_id, "name": name}}
    record = session.SessionRecord(ident, native.WORKFLOW, stamp, session.SessionState.CLOSED)
    record.sources, record.ended, record.detail = {INTAKE: str(source)}, stamp, detail
    session.write_record(record, cfg)


def _query(cfg: config.Config, sql: str, *params) -> list[tuple]:
    with contextlib.closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return conn.execute(sql, params).fetchall()


def _content(cfg: config.Config) -> list[tuple]:
    return _query(cfg, "SELECT * FROM djmdContent ORDER BY ID")


def _memberships(cfg: config.Config, *, outside: tuple[str, ...] = ()) -> list[tuple]:
    marks = ",".join("?" for _ in outside) or "''"
    sql = f"SELECT * FROM djmdSongPlaylist WHERE PlaylistID NOT IN ({marks}) ORDER BY ID"
    return _query(cfg, sql, *outside)


def _nodes(cfg: config.Config) -> list[tuple]:
    return _query(cfg, "SELECT * FROM djmdPlaylist ORDER BY ID")


def _node_row(cfg: config.Config, playlist_id: str) -> tuple:
    sql = "SELECT Name, ParentID, rb_local_deleted, Attribute FROM djmdPlaylist WHERE ID = ?"
    (row,) = _query(cfg, sql, playlist_id)
    return row


def _ids(cfg: config.Config, sql: str, *params) -> list[str]:
    return [str(row[0]) for row in _query(cfg, sql, *params)]


def _live_members(cfg: config.Config, playlist_id: str) -> list[str]:
    sql = "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID = ? AND COALESCE(rb_local_deleted, 0) = 0"
    return _ids(cfg, sql + " ORDER BY ContentID", playlist_id)


def _olds(cfg: config.Config, root_id: str) -> list[str]:
    sql = "SELECT ID FROM djmdPlaylist WHERE Name = ? AND ParentID = ? AND Attribute = 1"
    return _ids(cfg, sql + " AND COALESCE(rb_local_deleted, 0) = 0", OLD, root_id)


def _two_acts(verb: list[str], *, gate: str = GATE, answer: str = "approve") -> tuple:
    """R34's two acts against an explicit gate, then the acting drive.

    An approval is rehearsed first, since every rotation that writes is (U1119).
    """
    if answer == "approve":
        rehearsed, envelope = drive([*verb, "--rehearse"])
        assert rehearsed == int(ExitCode.OK), envelope
    code, refused = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    detail = refused["cause"]["detail"]
    assert detail["gate"] == gate and detail["explicit"] is True
    run_id = refused["run_id"]
    decided, envelope = drive(["run", "decide", run_id, gate, answer, "--actor", "a-person"])
    assert decided == int(ExitCode.OK), envelope
    code, acted = drive(["--run", run_id, *verb])
    return code, acted, refused


def _rotated(verb: list[str], **asked) -> tuple[dict, dict]:
    """``_two_acts``, its acting drive held to success."""
    code, acted, refused = _two_acts(verb, **asked)
    assert code == int(ExitCode.OK), acted
    return acted, refused


def _by_action(envelope: dict) -> dict[str, list[str]]:
    found: dict[str, list[str]] = collections.defaultdict(list)
    for item in envelope["data"]["items"]:
        found[item["action"]].append(item["playlist"])
    return dict(found)


@pytest.fixture
def four_batches(native_library):
    """Three batches in INBOX, one in Old, a person's playlist and folder beside them."""
    cfg, root_id = native_library
    genre = _genre_playlist(cfg)
    old_id = _node(cfg, OLD, under=root_id, folder=True)

    def batch(age: int, *tracks: str) -> dict:
        return {"under": root_id, "age": age, "tracks": tracks}
    ids = {
        "10": _node(cfg, "2026-09-23 Tidal playlists", **batch(10, "t1", "t2"), batch_folder=True),
        "40": _node(cfg, "2026-08-24 Favorites", **batch(40, "t3", "t4"), batch_folder=True),
        "100": _node(cfg, "2026-06-25T101010Z-1_inboxed", **batch(100, "t5", "t6")),
        # Recognised and aged by its run record: the row itself says today.
        "120": _node(cfg, "a batch named by hand", under=old_id, age=0, tracks=("t7", "t8")),
        "mine": _node(cfg, "listen later", under=root_id, age=200, tracks=("t1", "t8")),
        "dated but mine": _node(cfg, "2026-01-01 my list", under=root_id, age=275),
        "folder": _node(cfg, "Lisa picks", under=root_id, folder=True),
    }
    _record_landing(cfg, ids["120"], "a batch named by hand", TODAY - timedelta(days=120))
    return cfg, root_id, old_id, genre, ids


def test_the_forty_and_the_hundred_move_the_one_hundred_twenty_is_filed_and_nothing_goes(
        four_batches):
    cfg, root_id, old_id, genre, ids = four_batches
    # EACH BATCH SAYS HOW IT WAS RECOGNISED AND WHAT IT WAS AGED FROM, on an abort.
    envelope, _ = _rotated(VERB, answer="abort")
    assert envelope["outcome"] == "no_op"
    shown = {item["playlist"]: item for item in envelope["data"]["items"]}
    assert shown["2026-06-25T101010Z-1_inboxed"]["recognised by"] == rotate.BY_SUFFIX
    assert shown["2026-08-24 Favorites"]["recognised by"] == rotate.BY_NAME
    assert shown["2026-08-24 Favorites"]["aged from"] == rotate.AGED_FROM_CREATED
    assert shown["2026-08-24 Favorites"]["tracks"] == 2
    assert shown["2026-08-24 Favorites"]["year"] == 2026
    # IN ARCHIVE A PLAYLIST IS FILED BY ITS YEAR, never aged, whatever its record says.
    assert shown["a batch named by hand"]["action"] == rotate.FILE
    assert shown["a batch named by hand"]["year"] == 2026
    assert shown["listen later"]["kind"] == "playlist"
    assert shown["Lisa picks"]["kind"] == "folder"
    # A dated name with no batch folder is somebody's playlist.
    assert shown["2026-01-01 my list"]["action"] == rotate_cli.LEAVE
    content_before = _content(cfg)
    members_before = _memberships(cfg)
    genre_before = _live_members(cfg, genre)
    removed_before = _ids(cfg, "SELECT ID FROM djmdPlaylist WHERE COALESCE(rb_local_deleted, 0) != 0")
    acted, refused = _rotated(VERB)
    assert refused["cause"]["detail"]["shown"]["digest"] == acted["data"]["digest"]
    actions = _by_action(acted)
    assert actions["move"] == ["2026-06-25T101010Z-1_inboxed", "2026-08-24 Favorites"]
    assert actions["file"] == ["a batch named by hand"]
    assert actions["keep"] == ["2026-09-23 Tidal playlists"]
    assert "remove" not in actions
    left = sorted(actions[rotate_cli.LEAVE])
    assert left == sorted(["2026-01-01 my list", "Lisa picks", OLD, "listen later"])
    # The moves and the filing: parent is Archive's 2026, still live, every track still in it.
    (year,) = _ids(cfg, "SELECT ID FROM djmdPlaylist WHERE ParentID = ? AND Name = '2026'", old_id)
    for key, members in (("40", ["t3", "t4"]), ("100", ["t5", "t6"]), ("120", ["t7", "t8"])):
        name, parent, deleted, _attribute = _node_row(cfg, ids[key])
        assert (str(parent), int(deleted or 0)) == (year, 0), name
        assert _live_members(cfg, ids[key]) == members
    # Kept and left alone exactly as they were.
    assert str(_node_row(cfg, ids["10"])[1]) == root_id
    for key in ("mine", "dated but mine", "folder"):
        assert str(_node_row(cfg, ids[key])[1]) == root_id and not _node_row(cfg, ids[key])[2]
    # NO TRACK WENT ANYWHERE AND NOTHING WAS REMOVED: every content row and
    # every membership, every column, as before.
    assert _content(cfg) == content_before
    assert _memberships(cfg) == members_before
    assert _live_members(cfg, genre) == genre_before
    assert _ids(cfg, "SELECT ID FROM djmdPlaylist WHERE COALESCE(rb_local_deleted, 0) != 0") == (
        removed_before)
    totals = acted["data"]["totals"]
    assert (totals["moved"], totals["filed"], totals["years created"]) == (2, 1, 1)
    assert totals["archive created"] is False
    (record,) = [r for r in session.records(cfg) if r.workflow == rotate.WORKFLOW]
    assert record.state is session.SessionState.CLOSED
    assert record.sources == {INTAKE: "committed"}
    assert record.snapshot_path
    # THE NEXT RUN MOVES NOTHING, and removes the two past their 90 days (U1232).
    acted, _ = _rotated(VERB)
    assert "move" not in _by_action(acted) and "file" not in _by_action(acted)
    assert _by_action(acted)["remove"] == ["a batch named by hand", "2026-06-25T101010Z-1_inboxed"]
    assert _content(cfg) == content_before
    # AND THE ONE AFTER IT DOES NOTHING.
    acted, _ = _rotated(VERB)
    assert acted["outcome"] == "no_op" and "remove" not in _by_action(acted)
    assert rotate_cli.NOTHING_TO_ROTATE in [w["code"] for w in acted["warnings"]]


def test_archive_is_created_once_a_second_run_plans_nothing_and_still_asks_and_it_is_reused(
        native_library):
    cfg, root_id = native_library
    first = _stale_set(cfg, root_id)
    assert _olds(cfg, root_id) == []
    acted, _ = _rotated(VERB)
    assert acted["data"]["totals"]["archive created"] is True
    (old_id,) = _olds(cfg, root_id)
    (year,) = _ids(cfg, "SELECT ID FROM djmdPlaylist WHERE ParentID = ?", old_id)
    assert str(_node_row(cfg, first)[1]) == year
    assert int(_node_row(cfg, old_id)[3]) == 1
    # A SECOND RUN PLANS NOTHING AND STILL ASKS.
    content, members, nodes = _content(cfg), _memberships(cfg), _nodes(cfg)
    acted, refused = _rotated(VERB)
    assert acted["outcome"] == "no_op"
    assert refused["cause"]["detail"]["gate"] == GATE
    # The batch it moved, and Archive and its year, which the first run made, named (U214, U1120).
    shown = [(item["action"], item["playlist"]) for item in acted["data"]["items"]]
    assert shown == [("keep in archive", "2026-08-20 Set"), (rotate_cli.LEAVE, OLD), (rotate_cli.LEAVE, "2026")]
    assert (acted["data"]["totals"]["move"], acted["data"]["totals"]["file"]) == (0, 0)
    assert (_content(cfg), _memberships(cfg)) == (content, members)
    assert _nodes(cfg) == nodes
    # THE NEXT STALE BATCH reuses Archive and its year.
    second = _node(cfg, "2026-08-21 Set", under=root_id, age=43, tracks=("t2",), batch_folder=True)
    acted, _ = _rotated(VERB)
    assert acted["data"]["totals"]["archive created"] is False
    assert acted["data"]["totals"]["years created"] == 0
    assert _olds(cfg, root_id) == [old_id]
    assert str(_node_row(cfg, second)[1]) == year


def _refused_before_the_gate(cfg: config.Config, code: int, envelope: dict, reason: str) -> None:
    assert code != int(ExitCode.OK) and code != int(ExitCode.DECISION_REQUIRED), envelope
    assert envelope["cause"]["reason"] == reason, envelope
    assert not [r for r in session.records(cfg) if r.workflow == rotate.WORKFLOW]


def test_an_intake_tree_on_the_bridge_is_refused_naming_the_cutover(acknowledged):
    code, envelope = drive(VERB)
    _refused_before_the_gate(acknowledged, code, envelope, "tree-unconverged")
    assert any("tree cutover" in step for step in envelope["cause"]["remediation"]["steps"])


def test_an_empty_inbox_still_asks_then_no_old_declared_or_two_olds_are_refused_by_name(
        native_library, monkeypatch):
    from dataclasses import replace

    from cratekit.core import active_taxonomy
    cfg, root_id = native_library
    acted, refused = _rotated(VERB)
    assert acted["outcome"] == "no_op"
    assert refused["cause"]["detail"]["shown"]["items"] == []
    assert _olds(cfg, root_id) == []
    # A TAXONOMY WITH NO OLD FOLDER is refused by name.
    load = active_taxonomy.load
    monkeypatch.setattr(active_taxonomy, "load", lambda _cfg: replace(DECLARED, intake_old=None))
    code, envelope = drive(VERB)
    _refused_before_the_gate(cfg, code, envelope, "intake-old-undeclared")
    monkeypatch.setattr(active_taxonomy, "load", load)
    # TWO OLD FOLDERS are refused rather than one chosen.
    _node(cfg, OLD, under=root_id, folder=True)
    _node(cfg, OLD, under=root_id, folder=True)
    code, envelope = drive(VERB)
    _refused_before_the_gate(cfg, code, envelope, "intake-old-undeclared")


def test_an_inbox_changed_after_the_approval_is_refused_and_nothing_is_written(native_library):
    cfg, root_id = native_library
    batch = _stale_set(cfg, root_id)
    code, refused = drive(VERB)
    run_id = refused["run_id"]
    drive(["run", "decide", run_id, GATE, "approve", "--actor", "a-person"])
    _node(cfg, "2026-08-19 Set", under=root_id, age=45, tracks=("t2",), batch_folder=True)
    nodes = _nodes(cfg)
    code, envelope = drive(["--run", run_id, *VERB])
    assert code == int(ExitCode.DECISION_STALE), envelope
    assert _nodes(cfg) == nodes
    # THE ENGINE REFUSES A PLAN INBOX NO LONGER MATCHES, below the verb.
    plan = _plan(cfg)
    with _handle(cfg) as handle:
        handle.get_playlist(ID=batch).Name = "2026-08-20 Set renamed"
        handle.session.commit()
    nodes = _nodes(cfg)
    with pytest.raises(CratekitError) as raised:
        _apply(cfg, plan)
    assert raised.value.cause.reason == "decision-stale"
    assert _nodes(cfg) == nodes


def _plan(cfg: config.Config) -> rotate.RotationPlan:
    with _handle(cfg) as handle:
        registry = tree_registry.read(cfg)
        return rotate.plan_rotation(cfg, handle, declared=DECLARED, registry=registry, today=TODAY)


def _apply(cfg: config.Config, plan: rotate.RotationPlan) -> rotate.Rotated:
    with _handle(cfg, require_closed=True) as handle:
        roots = [Path(cfg.library.root)]
        return rotate.apply_rotation(cfg, handle, plan, declared=DECLARED, analysis_roots=roots)


def test_a_removal_or_a_move_beyond_the_plan_is_refused_and_rolled_back(four_batches, monkeypatch):
    """The commit admits no removal since U1120, so a membership marker is refused outright."""
    cfg, root_id, _old, genre, _ids = four_batches
    moving = rb_writer.move_playlist_node

    def reaches_further(db, playlist, parent):
        moving(db, playlist, parent)
        rb_writer.remove_memberships(db, db.get_playlist(ID=genre), ["t1"])
    monkeypatch.setattr(rb_writer, "move_playlist_node", reaches_further)
    plan = _plan(cfg)
    content, members, nodes = _content(cfg), _memberships(cfg), _nodes(cfg)
    with pytest.raises(rb_writer.RekordboxUnavailable) as raised:
        _apply(cfg, plan)
    assert raised.value.cause.reason == "whitelist-violation"
    assert genre in raised.value.cause.message
    assert (_content(cfg), _memberships(cfg)) == (content, members)
    assert _nodes(cfg) == nodes
    # A MOVE THAT LANDS SOMEWHERE ELSE is refused and rolled back too.

    def misplaces(db, playlist, parent):
        moving(db, playlist, parent)
        playlist.ParentID = root_id
    monkeypatch.setattr(rb_writer, "move_playlist_node", misplaces)
    # U1119: the order of a year names rows not live there, so the renumbering
    # refuses before the confinement check would, and everything rolls back.
    with pytest.raises(CratekitError) as raised:
        _apply(cfg, plan)
    assert raised.value.cause.reason == "whitelist-violation"
    assert "not its live children each once" in raised.value.cause.message
    assert _nodes(cfg) == nodes


def test_the_writer_refuses_a_folder_a_parent_not_a_folder_and_a_removed_playlist(native_library):
    """The membership move names its own table only, so a node marker is refused there."""
    cfg, root_id = native_library
    folder = _node(cfg, "Lisa picks", under=root_id, folder=True)
    target = _node(cfg, "elsewhere", under=root_id, folder=True)
    batch = _node(cfg, "2026-08-20 Set", under=root_id, age=44)
    plain = _node(cfg, "a playlist", under=root_id)
    with _handle(cfg) as handle:
        row = handle.get_playlist(ID=folder)
        with pytest.raises(CratekitError) as moved:
            rb_writer.move_playlist_node(handle, row, handle.get_playlist(ID=target))
        with pytest.raises(CratekitError) as removed:
            rb_writer.remove_playlist_node(handle, row)
        with pytest.raises(CratekitError) as raised:
            under_plain = handle.get_playlist(ID=plain)
            rb_writer.move_playlist_node(handle, handle.get_playlist(ID=batch), under_plain)
    assert "folder" in moved.value.cause.message and "folder" in removed.value.cause.message
    assert "not a live folder" in raised.value.cause.message
    with _handle(cfg) as handle:
        setattr(handle.get_playlist(ID=batch), rb_writer.SOFT_DELETE_COLUMN, 1)
        with pytest.raises(rb_writer.RekordboxUnavailable) as raised:
            rb_writer.commit_guarded(handle, removals=(rb_writer.MEMBERSHIP_TABLE,))
    assert "djmdPlaylist" in raised.value.cause.message
    assert not _node_row(cfg, batch)[2]


def _tables(**changes) -> rb_writer.NodeTables:
    base = {
        "content": {"c1": "a digest"},
        "playlists": {
            "root": ("root", "INBOX", "", 1, 0), "old": ("old", "Old", "root", 2, 0),
            "b1": ("b1", "batch", "root", 3, 0), "b2": ("b2", "batch two", "old", 1, 0),
            "sib": ("sib", "sibling", "root", 4, 0),
        },
        "memberships": {"m1": ("m1", "b2", "c1", 0), "m2": ("m2", "g", "c1", 0)},
    }
    for key, value in changes.items():
        base[key] = {**base[key], **value}
    return rb_writer.NodeTables(
        content=base["content"], playlists=base["playlists"], memberships=base["memberships"],
        playlist_columns=("ID", "Name", "ParentID", "Seq", rb_writer.SOFT_DELETE_COLUMN),
        membership_columns=("ID", "PlaylistID", "ContentID", rb_writer.SOFT_DELETE_COLUMN))


def _judge(after: rb_writer.NodeTables, **kwargs) -> list[str]:
    plan = {"moved": {"b1": "old"}, "removed": ["b2"], "created": ()}
    plan.update(kwargs)
    return rb_writer.node_change_violations(_tables(), after, **plan)


#: The reading after exactly the planned change: b1 moved to the end of Old,
#: its INBOX sibling closed up, b2 and its membership marked removed.
ADMITTED = {
    "playlists": {
        "b1": ("b1", "batch", "old", 2, 0),
        "b2": ("b2", "batch two", "old", 1, 1),
        "sib": ("sib", "sibling", "root", 3, 0),
    },
    "memberships": {"m1": ("m1", "b2", "c1", 1)},
}


def _after(**changes) -> rb_writer.NodeTables:
    merged = {key: dict(value) for key, value in ADMITTED.items()}
    for key, value in changes.items():
        merged[key] = {**merged.get(key, {}), **value}
    return _tables(**merged)


def test_the_judge_admits_exactly_the_planned_change_and_refuses_one_never_made_or_a_renumbering():
    assert _judge(_after()) == []
    # Asked whether it changed or not: a move or a removal that did nothing is a refusal.
    assert sorted(_judge(_tables())) == [
        "the djmdSongPlaylist row 'm1' of the removed playlist 'b2' is still live",
        "the moved playlist 'b1' is not live under the planned 'old'",
        "the removed playlist 'b2' does not carry the marker",
    ]
    # The binding renumbers INBOX and Old; a position moved anywhere else is not that.
    base = _tables(playlists={"g1": ("g1", "genre", "genre-root", 1, 0)})
    after = _after(playlists={"g1": ("g1", "genre", "genre-root", 2, 0)})
    violations = rb_writer.node_change_violations(base, after, moved={"b1": "old"}, removed=["b2"])
    assert len(violations) == 1 and "['Seq']" in violations[0], violations


@pytest.mark.parametrize(
    "after, expected",
    [
        (_after(content={"c1": "another digest"}), "djmdContent"),
        (_after(memberships={"m2": ("m2", "g", "c1", 1)}), "only a removed playlist"),
        (_after(memberships={"m1": ("m1", "b2", "c9", 1)}), "only its marker may go on"),
        (_after(memberships={"m1": ("m1", "b2", "c1", 0)}), "is still live"),
        (_after(memberships={"m3": ("m3", "g", "c1", 0)}), "added or disappeared"),
        (_after(playlists={"b1": ("b1", "batch", "sib", 2, 0)}), "not live under the planned"),
        (_after(playlists={"b1": ("b1", "batch", "root", 3, 0)}), "not live under the planned"),
        (_after(playlists={"b1": ("b1", "renamed", "old", 2, 0)}), "['Name']"),
        (_after(playlists={"b2": ("b2", "batch two", "old", 1, 0)}), "does not carry the marker"),
        (_after(playlists={"sib": ("sib", "sibling", "old", 3, 0)}), "['ParentID']"),
        (_after(playlists={"sib": ("sib", "sibling", "root", 3, 1)}), "rb_local_deleted"),
        (_after(playlists={"x": ("x", "x", "root", 9, 0)}), "unplanned"),
    ])
def test_the_judge_refuses_every_change_the_plan_does_not_explain(after, expected):
    violations = _judge(after)
    assert len(violations) == 1 and expected in violations[0], violations


def test_a_commit_that_admits_no_removal_refuses_either_marker():
    """U1120, U1232: a rotation that plans no removal asks its commit to admit none."""
    removal = {rb_writer.SOFT_DELETE_COLUMN, "updated_at"}

    def judged(table: str) -> list[str]:
        return rb_writer.guard_violations([], [(table, removal)], [], removals=())
    for table in (rb_writer.PLAYLIST_TABLE, rb_writer.MEMBERSHIP_TABLE):
        refused = judged(table)
        assert len(refused) == 1 and table in refused[0], refused


def _removal_callers() -> dict[str, list[str]]:
    """Every ``removals=`` handed to the guarded commit or the whitelist in ``src``."""
    import ast
    src = Path(rb_writer.__file__).resolve().parents[1]
    found: dict[str, list[str]] = {}
    for path in sorted(src.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        # No ``removals`` keyword in the text, none in the tree, so it is not parsed.
        if "_vendor" in path.parts or "removals" not in unicodedata.normalize("NFKC", text):
            continue
        for node in ast.walk(ast.parse(text)):
            if not isinstance(node, ast.Call):
                continue
            called = node.func
            name = called.attr if isinstance(called, ast.Attribute) else getattr(called, "id", "")
            if name not in {"commit_guarded", "assert_session_whitelisted", "guard_violations"}:
                continue
            for keyword in node.keywords:
                if keyword.arg == "removals":
                    held = found.setdefault(path.relative_to(src).as_posix(), [])
                    held.append(ast.unparse(keyword.value))
    return found


def test_only_the_two_splits_and_the_rotation_ask_their_commit_to_admit_a_removed_playlist():
    """The playlist table is in the removable set, so who names it is held here.

    The INBOX split names it (U1171), for the one batch playlist it empties, and
    the rotation the same value (U1232), only when its plan removes one.
    """
    assert _removal_callers() == {
        "core/rb_writer.py": ["removals", "removals"],
        "write/trees.py": ["(rb_writer.MEMBERSHIP_TABLE,)"],
        # U119, U130, U166, U201: the membership table alone, each behind its explicit gate.
        "write/genre_favorites.py": ["(rb_writer.MEMBERSHIP_TABLE,)"],
        # U1095: admitted only when the change removes, so an adds only handle carries it.
        "write/playlist_pair.py": ["(rb_writer.MEMBERSHIP_TABLE,) if change.removes else ()"],
        # U145. The month split retires emptied quarters, the rotation's pair.
        "favorites/split.py": ["REMOVALS"],
        "intake/analyzed.py": ["(rb_writer.MEMBERSHIP_TABLE,)"],
        # U1171. The split takes rows out of a batch and removes it once emptied,
        # behind its explicit gate and always rehearsed.
        "intake/split.py": ["REMOVALS"],
        "intake/rotate.py": ["archive_removal.REMOVALS if plan.removals else ()"],
        "organize/mirror_edits.py": ["(rb_writer.MEMBERSHIP_TABLE,)"],
        # U1003. Liked and Disliked, behind swipe apply's explicit gate.
        "swipe/marks.py": ["(rb_writer.MEMBERSHIP_TABLE,)"],
    }
    from cratekit.favorites import split
    from cratekit.intake import split as inbox_split
    assert set(split.REMOVALS) == {rb_writer.PLAYLIST_TABLE, rb_writer.MEMBERSHIP_TABLE}
    assert set(inbox_split.REMOVALS) == {rb_writer.PLAYLIST_TABLE, rb_writer.MEMBERSHIP_TABLE}


def _template_with(section: str) -> str:
    template = Path(taxonomy.__file__).resolve().parents[1] / "templates" / "taxonomy.default.toml"
    text = template.read_text(encoding="utf-8")
    start = text.index("[intake_old]")
    end = text.index("\n\n", start)
    return text[:start] + section + text[end:]


@pytest.mark.parametrize(
    "declared, expected",
    [
        ("Old", "must be a table"),
        ({"id": "inbox", "display": "Old"}, "must differ from [intake]"),
        ({"id": "inbox_old", "display": "INBOX"}, "must differ from [intake]"),
    ])
def test_an_old_folder_declared_wrongly_is_a_taxonomy_problem_and_not_a_traceback(
        declared, expected):
    import tomllib
    data = tomllib.loads(_template_with(""))
    data["intake_old"] = declared
    with pytest.raises(taxonomy.TaxonomyError) as raised:
        taxonomy.build_taxonomy(data)
    assert any(expected in problem for problem in raised.value.problems), raised.value.problems
    # A template without the section declares no Old folder.
    assert taxonomy.build_taxonomy(tomllib.loads(_template_with(""))).intake_old is None
    assert DECLARED.intake_old == taxonomy.Node("inbox_old", "Archive")


def test_the_name_a_landing_gives_is_the_rotations_shape(machine, monkeypatch):
    """One owner of the shape: what ``readable`` names, ``is_default_shape`` knows."""
    from cratekit.intake import batch_name
    monkeypatch.setattr(batch_name, "today", lambda: TODAY)
    for words in (batch_name.PLAYLISTS, batch_name.DOWNLOADS, "Sudbeat"):
        name = batch_name.free(machine, f"{batch_name.today().isoformat()} {words}")
        assert batch_name.is_default_shape(name), name
    assert batch_name.is_default_shape("2026-10-03 Tidal playlists 2")
    for name in ("listen later", "2026-10-03", "2026-10-03T101010Z-1_inboxed", "3_9_26 phil"):
        assert not batch_name.is_default_shape(name), name


def test_with_no_acknowledgment_the_verb_refuses_before_the_gate(machine):
    _cut_over_intake(machine)
    code, envelope = drive(VERB)
    assert code == int(ExitCode.ACK_REQUIRED), envelope
    assert "gate" not in (envelope.get("cause") or {}).get("detail", {})


def test_a_batch_created_late_in_the_evening_is_aged_from_its_local_day(
        native_library, monkeypatch):
    """The row stores UTC. A batch made at 23:30 local is that day's, not tomorrow's."""
    cfg, root_id = native_library
    monkeypatch.setenv("TZ", "America/New_York")
    import time
    time.tzset()
    try:
        batch = _node(cfg, "2026-10-02 Set", under=root_id, batch_folder=True)
        with _handle(cfg) as handle:
            row = handle.get_playlist(ID=batch)
            local = datetime(2026, 10, 2, 23, 30).astimezone()
            row.created_at = local
            handle.session.commit()
        stored = _query(cfg, "SELECT created_at FROM djmdPlaylist WHERE ID = ?", batch)[0][0]
        assert stored.startswith("2026-10-03"), stored
        (kept,) = _plan(cfg).kept
        assert (kept.landed, kept.age_days) == (date(2026, 10, 2), 1)
    finally:
        monkeypatch.delenv("TZ")
        time.tzset()


def test_a_landing_record_that_committed_nothing_dates_nothing(native_library):
    """A record naming a playlist whose commit never landed is not the batch's landing."""
    cfg, root_id = native_library
    batch = _node(cfg, "2026-09-30 Set", under=root_id, age=3, tracks=("t1",), batch_folder=True)
    refused = [state for state in session.SourceState if state is not session.SourceState.COMMITTED]
    _record_landing(cfg, batch, "2026-09-30 Set", TODAY - timedelta(days=60), source=refused[0])
    (kept,) = _plan(cfg).kept
    assert (kept.aged_from, kept.age_days) == (rotate.AGED_FROM_CREATED, 3)


def test_an_empty_analysis_watch_is_refused_for_every_write_that_shares_it():
    """The one home of the roots guard: a watch over no roots would pass any grid change."""
    with pytest.raises(ValueError, match="analysis_roots is empty"):
        rotate.watched_roots([])
    assert rotate.watched_roots(["/a", Path("/b")]) == [Path("/a"), Path("/b")]


def test_a_change_pending_before_the_write_is_refused_by_its_own_check_after_a_flushing_recheck(
    four_batches, monkeypatch
):
    """U1174: the plan taken again flushes on SQLAlchemy 2.1, forced here on every version.

    A reading before taken after it held the pending rename, so the rotation's
    own check saw no change; it is taken first, without the flush.
    """
    cfg, _root_id, _old, genre, _ids = four_batches
    plan = _plan(cfg)
    real = rotate.plan_rotation

    def flushing(cfg, db, **kwargs):
        db.session.flush()
        return real(cfg, db, **kwargs)

    monkeypatch.setattr(rotate, "plan_rotation", flushing)
    nodes = _nodes(cfg)
    with _handle(cfg, require_closed=True) as handle, pytest.raises(CratekitError) as raised:
        handle.get_playlist(ID=genre).Name = "Renamed Pending"
        rotate.apply_rotation(
            cfg, handle, plan, declared=DECLARED, analysis_roots=[Path(cfg.library.root)]
        )
    assert raised.value.cause.reason == "whitelist-violation", raised.value.cause
    assert genre in raised.value.cause.message, raised.value.cause.message
    assert _nodes(cfg) == nodes
