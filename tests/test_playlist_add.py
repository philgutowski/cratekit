"""U1142: ``crate playlist add`` puts named tracks on a playlist made by hand, or
makes a new one beside it in the order given, and a small add goes straight to
its gate with no rehearsal.

On a disposable database with made up playlist and track names. D1 applies:
nothing here writes a tempo, a BPM or a grid, and the content table is read
unchanged across every write."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date
from types import SimpleNamespace

import pytest

from cratekit.core import rb_writer, session
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import playlist_add_cli, rehearsal_rule
from cratekit.write import playlist_add
from tests.cli_drive import drive
from tests.test_genre_favorites import DECLARED, DEEP, SOURCE, _closed
from tests.test_genre_favorites import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_genre_favorites import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_genre_favorites import cfg as cfg  # noqa: PLC0414
from tests.test_genre_favorites import db as db  # noqa: PLC0414
from tests.test_genre_favorites import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_genre_favorites import library as library  # noqa: PLC0414
from tests.test_genre_favorites import tree as tree  # noqa: PLC0414

VERB = ["playlist", "add"]
GATE = playlist_add_cli.APPROVE_GATE
WARMUP = "Sets / Warmup"


def _query(cfg, statement: str, *params) -> list[tuple]:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return conn.execute(statement, params).fetchall()


def _run(cfg, statement: str, *params) -> None:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(statement, params)
        conn.commit()


def _order(cfg, playlist_id: str) -> list[str]:
    """The live tracks of one playlist, in its order."""
    return [
        str(one)
        for (one,) in _query(
            cfg, "SELECT ContentID FROM djmdSongPlaylist WHERE PlaylistID = ? AND "
            "rb_local_deleted = 0 ORDER BY TrackNo", playlist_id)
    ]


def _places(cfg, playlist_id: str) -> list[int]:
    return [
        int(one)
        for (one,) in _query(
            cfg, "SELECT TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ? AND "
            "rb_local_deleted = 0 ORDER BY TrackNo", playlist_id)
    ]


def _rows_of(cfg, playlist_id: str) -> list[tuple]:
    """Every column of the playlist's row and of each of its memberships, byte for byte."""
    node = _query(cfg, "SELECT * FROM djmdPlaylist WHERE ID = ?", playlist_id)
    members = _query(
        cfg, "SELECT * FROM djmdSongPlaylist WHERE PlaylistID = ? ORDER BY ID", playlist_id)
    return [*node, *members]


def _everything(cfg) -> tuple:
    """The three tables a playlist add could reach, whole."""
    return tuple(
        tuple(_query(cfg, f"SELECT * FROM {table} ORDER BY ID"))
        for table in ("djmdContent", "djmdPlaylist", "djmdSongPlaylist")
    )


def _id_of(cfg, name: str) -> str:
    ((found,),) = _query(cfg, "SELECT ID FROM djmdPlaylist WHERE Name = ?", name)
    return str(found)


@pytest.fixture
def hand(tree, cfg, db):
    """A folder made by hand, Sets, holding Warmup (1, 2) and Peak (3), and a key and tempo on 3.

    Answers Warmup's row id. The routing tree's root is the fixture's ``tree``.
    """
    folder = db.create_playlist_folder("Sets")
    warmup = db.create_playlist("Warmup", parent=folder)
    for content_id in ("1", "2"):
        db.add_to_playlist(warmup, content_id)
    peak = db.create_playlist("Peak", parent=folder)
    db.add_to_playlist(peak, "3")
    db.session.commit()
    answered = str(warmup.ID)
    _closed(db)
    _run(cfg, "INSERT INTO djmdKey (ID, ScaleName, Seq) VALUES ('7', 'Fm', 7)")
    _run(cfg, "UPDATE djmdContent SET KeyID = '7', BPM = 12400, Length = 371 WHERE ID = '3'")
    return answered


def _asked(verb: list[str]) -> dict:
    code, refused = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    return refused


def _answered(refused: dict, verb: list[str], actor: str = "session") -> tuple[int, dict]:
    run_id = refused["run_id"]
    decided, envelope = drive(["run", "decide", run_id, GATE, "approve", "--actor", actor])
    assert decided == int(ExitCode.OK), envelope
    return drive(["--run", run_id, *verb])


def _codes(envelope: dict) -> list[str]:
    return [one["code"] for one in envelope["warnings"]]


def _said(envelope: dict, code: str) -> str:
    return next(one["message"] for one in envelope["warnings"] if one["code"] == code)


def _rows_file(tmp_path, *rows: str) -> str:
    path = tmp_path / "rows.txt"
    path.write_text("\n".join(rows) + "\n")
    return str(path)


def _refused(verb: list[str], reason: str, cfg) -> dict:
    before = _everything(cfg)
    code, envelope = drive(verb)
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), envelope
    assert envelope["cause"]["reason"] == reason, envelope
    assert _everything(cfg) == before
    return envelope


# The append


@pytest.mark.rehearsal_unproven
def test_an_append_keeps_every_held_row_and_place_and_adds_in_order(hand, cfg, tmp_path):
    held = _rows_of(cfg, hand)
    content = _query(cfg, "SELECT * FROM djmdContent ORDER BY ID")
    verb = [*VERB, WARMUP, "--rows", _rows_file(tmp_path, "4", "3")]
    refused = _asked(verb)
    shown = refused["cause"]["detail"]["shown"]
    # NO PROOF RECORDED AND STILL SKIPPED: the small add exemption (U1142).
    assert rehearsal_rule.last_proven(playlist_add_cli.VERB.name) is None
    assert shown["plan writes"] == {"adds": 2, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    assert shown["playlist"] == WARMUP
    assert shown["length"] == "2 track(s) before, 4 after"
    # The key and the tempo as read, in playing order with each place.
    assert shown["tracks in order"][0].startswith("3. track 4")
    assert "4. track 3, key Fm, tempo 124.00, length 6:11 (row 3)" in shown["tracks in order"]
    code, acted = _answered(refused, verb)
    assert code == int(ExitCode.OK), acted
    assert _order(cfg, hand) == ["1", "2", "4", "3"]
    assert _places(cfg, hand) == [1, 2, 3, 4]
    # The two held memberships byte for byte, and no track row touched.
    assert [row for row in _rows_of(cfg, hand)[1:] if str(row[2]) in ("1", "2")] == held[1:]
    assert _query(cfg, "SELECT * FROM djmdContent ORDER BY ID") == content
    said = _said(acted, playlist_add_cli.ADDED)
    assert "2 track(s) before, 4 after" in said and "restore of session" in said


def test_a_track_already_there_is_skipped_and_said_never_moved_or_doubled(hand, cfg, tmp_path):
    verb = [*VERB, WARMUP, "--rows", _rows_file(tmp_path, "2", "5")]
    refused = _asked(verb)
    assert refused["cause"]["detail"]["shown"]["already there, skipped"] == ["2"]
    code, acted = _answered(refused, verb)
    assert code == int(ExitCode.OK), acted
    assert _order(cfg, hand) == ["1", "2", "5"]
    assert "2" in _said(acted, playlist_add_cli.ALREADY)


def test_rows_all_there_already_write_nothing_and_ask_nothing(hand, cfg):
    before = _everything(cfg)
    code, envelope = drive([*VERB, hand, "1"])
    assert code == int(ExitCode.OK), envelope
    assert playlist_add_cli.NOTHING in _codes(envelope)
    assert _everything(cfg) == before


def test_one_row_by_the_playlists_row_id_appends_it(hand, cfg):
    verb = [*VERB, hand, "6"]
    code, acted = _answered(_asked(verb), verb)
    assert code == int(ExitCode.OK), acted
    assert _order(cfg, hand) == ["1", "2", "6"]


# The new playlist


@pytest.mark.rehearsal_unproven
def test_a_new_playlist_reads_back_in_the_order_given_and_the_one_beside_is_unchanged(
        hand, cfg, tmp_path):
    beside = _rows_of(cfg, hand)
    peak = _rows_of(cfg, _id_of(cfg, "Peak"))
    verb = [*VERB, "--new", "Warmup Plus", "--beside", WARMUP,
            "--rows", _rows_file(tmp_path, "5", "1", "6", "2")]
    refused = _asked(verb)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["plan writes"] == {"adds": 5, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == "skipped"
    assert shown["playlist"] == "Sets / Warmup Plus"
    code, acted = _answered(refused, verb)
    assert code == int(ExitCode.OK), acted
    made = _id_of(cfg, "Warmup Plus")
    assert _order(cfg, made) == ["5", "1", "6", "2"]
    assert _places(cfg, made) == [1, 2, 3, 4]
    ((parent,),) = _query(cfg, "SELECT ParentID FROM djmdPlaylist WHERE ID = ?", made)
    assert str(parent) == _id_of(cfg, "Sets")
    # The playlist beside, and its sibling, byte for byte.
    assert _rows_of(cfg, hand) == beside
    assert _rows_of(cfg, _id_of(cfg, "Peak")) == peak


def test_a_name_already_taken_in_the_folder_is_refused(hand, cfg):
    envelope = _refused(
        [*VERB, "--new", "Peak", "--beside", WARMUP, "1"], playlist_add.REFUSED, cfg)
    assert "taken" in envelope["cause"]["message"]


# Refused, with nothing written


def test_a_name_that_reaches_two_playlists_lists_each_and_refuses(hand, cfg, db):
    db2 = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        folder = db2.get_playlist(ID=_id_of(cfg, "Sets"))
        db2.create_playlist("Warmup", parent=folder)
        db2.session.commit()
    finally:
        rb_writer.close_db(db2)
    envelope = _refused([*VERB, WARMUP, "4"], playlist_add.AMBIGUOUS, cfg)
    message = envelope["cause"]["message"]
    assert message.count("Sets / Warmup (row ") == 2 and hand in message


@pytest.mark.parametrize(
    ("attribute", "said"),
    [(1, "a folder"), (4, "a smart playlist"), (None, "no recorded kind")],
)
def test_a_folder_a_smart_playlist_and_a_row_of_no_kind_are_refused_by_name(
        hand, cfg, attribute, said):
    _run(cfg, "UPDATE djmdPlaylist SET Attribute = ? WHERE ID = ?", attribute, _id_of(cfg, "Peak"))
    envelope = _refused([*VERB, "Sets / Peak", "4"], playlist_add.REFUSED, cfg)
    assert said in envelope["cause"]["message"]


def test_a_removed_playlist_named_by_its_row_id_is_refused(hand, cfg):
    _run(cfg, "UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", hand)
    envelope = _refused([*VERB, hand, "4"], playlist_add.REFUSED, cfg)
    assert "removed" in envelope["cause"]["message"]


def test_a_removed_playlist_is_no_path(hand, cfg):
    _run(cfg, "UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", hand)
    _refused([*VERB, WARMUP, "4"], playlist_add.UNKNOWN, cfg)


@pytest.fixture
def governed(tree, db):
    """Med, a playlist inside the routing tree the registry governs, made before ``hand`` closes."""
    tree.playlist(DEEP, "Med", "1")
    return tree


def test_a_playlist_in_a_governed_tree_is_refused(governed, hand, cfg):
    del governed
    path = f"{DECLARED.tree.display} / {DEEP.display} / Med"
    envelope = _refused([*VERB, path, "4"], playlist_add.REFUSED, cfg)
    assert "undo" in envelope["cause"]["message"]


def test_a_new_playlist_beside_one_in_a_governed_tree_is_refused(governed, hand, cfg):
    del governed
    path = f"{DECLARED.tree.display} / {DEEP.display} / Med"
    _refused([*VERB, "--new", "Mine", "--beside", path, "4"], playlist_add.REFUSED, cfg)


def test_an_unknown_row_and_a_removed_row_refuse_naming_every_one(hand, cfg, tmp_path):
    _run(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '6'")
    envelope = _refused(
        [*VERB, WARMUP, "--rows", _rows_file(tmp_path, "4", "999", "6", "998")],
        playlist_add.ROW_UNKNOWN, cfg)
    detail = envelope["cause"]["detail"]
    assert detail["unknown"] == ["999", "998"] and detail["removed"] == ["6"]


def test_a_row_named_twice_refuses(hand, cfg, tmp_path):
    _refused([*VERB, WARMUP, "--rows", _rows_file(tmp_path, "4", "5", "4")],
             playlist_add.INVALID, cfg)


def test_beside_without_new_and_new_without_beside_refuse(hand, cfg):
    _refused([*VERB, WARMUP, "4", "--beside", WARMUP], playlist_add.INVALID, cfg)
    _refused([*VERB, "--new", "Mine", "4"], playlist_add.INVALID, cfg)


# The rehearsal rule


def _gap(cfg, playlist_id: str) -> None:
    """Warmup's second track moved to place 3, so closing the playlist up moves it."""
    _run(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = ? AND ContentID = '2'",
         playlist_id)


@pytest.mark.rehearsal_unproven
def test_an_add_to_a_playlist_with_a_gap_requires_a_rehearsal_then_lands(hand, cfg):
    _gap(cfg, hand)
    verb = [*VERB, WARMUP, "4"]
    refused = _asked(verb)
    shown = refused["cause"]["detail"]["shown"]
    assert shown["plan writes"] == {"adds": 1, "changes": 1}
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    before = _everything(cfg)
    code, failed = _answered(refused, verb)
    assert failed["cause"]["reason"] == "rehearsal-required", failed
    assert _everything(cfg) == before

    code, rehearsed = drive([*verb, "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed
    assert playlist_add_cli.REHEARSED in _codes(rehearsed)
    assert _everything(cfg) == before

    refused = _asked(verb)
    assert refused["cause"]["detail"]["shown"]["rehearsal_verdict"]["verdict"] == "equal"
    code, acted = _answered(refused, verb)
    assert code == int(ExitCode.OK), acted
    assert _order(cfg, hand) == ["1", "2", "4"] and _places(cfg, hand) == [1, 2, 3]


def test_if_required_on_a_small_add_copies_nothing_and_says_skipped(hand, cfg):
    before = _everything(cfg)
    code, envelope = drive([*VERB, WARMUP, "4", "--if-required"])
    assert code == int(ExitCode.OK), envelope
    said = envelope["data"]["totals"]["rehearsal"]
    assert said["verdict"] == "skipped" and said["reason"].startswith("adds only")
    assert _everything(cfg) == before


def test_a_small_adds_only_plan_with_no_proof_is_skipped_and_one_over_the_threshold_is_not(cfg):
    small = rehearsal_rule.Classified(adds=3, changes=0)
    most = rehearsal_rule.threshold(cfg)
    large = rehearsal_rule.Classified(adds=most + 1, changes=0)
    from cratekit.intake import rehearsal_verbs

    assert not rehearsal_verbs.requirement(playlist_add_cli.VERB, small, cfg).required
    over = rehearsal_verbs.requirement(playlist_add_cli.VERB, large, cfg)
    assert over.required and any("gates.rehearsal_threshold" in one for one in over.reasons)


def test_classify_reads_each_track_and_the_new_playlist_as_an_add(hand, cfg):
    from cratekit.favorites import spine

    with spine.handle(cfg) as handle:
        planned = playlist_add.plan(cfg, handle, playlist=WARMUP, ids=("4", "5"), new="Fresh")
    assert playlist_add_cli.classify(planned).counts() == {"adds": 3, "changes": 0}


# The guards on the write


def test_a_commit_that_would_change_a_held_row_is_refused_by_the_adds_only_mark(
        hand, cfg, monkeypatch):
    real = rb_writer.add_memberships

    def and_moves_one(db, playlist, content_ids):
        inserted = real(db, playlist, content_ids)
        for song in db.get_playlist_songs(PlaylistID=str(playlist.ID)):
            if str(song.ContentID) == "1":
                song.TrackNo = 9
        return inserted

    monkeypatch.setattr(rb_writer, "add_memberships", and_moves_one)
    monkeypatch.setattr(playlist_add, "_confined", lambda *args, **kwargs: None)
    verb = [*VERB, WARMUP, "4"]
    refused = _asked(verb)
    before = _everything(cfg)
    code, failed = _answered(refused, verb)
    assert failed["cause"]["reason"] == "adds-only-violated", failed
    assert _everything(cfg) == before


def test_a_write_that_reaches_another_playlist_is_refused_before_the_commit(
        hand, cfg, monkeypatch):
    real = rb_writer.add_memberships

    def and_another(db, playlist, content_ids):
        db.add_to_playlist(db.get_playlist(ID=_id_of(cfg, "Peak")), "5")
        return real(db, playlist, content_ids)

    monkeypatch.setattr(rb_writer, "add_memberships", and_another)
    verb = [*VERB, WARMUP, "4"]
    refused = _asked(verb)
    before = _everything(cfg)
    code, failed = _answered(refused, verb)
    assert failed["cause"]["reason"] == "whitelist-violation", failed
    assert _everything(cfg) == before


def test_a_playlist_changed_between_the_gate_and_the_write_refuses_as_stale(hand, cfg):
    from cratekit.favorites import spine

    with spine.handle(cfg) as handle:
        approved = playlist_add.plan(cfg, handle, playlist=WARMUP, ids=("4",))
    _run(cfg, "UPDATE djmdSongPlaylist SET ContentID = '5' WHERE PlaylistID = ? AND "
         "ContentID = '2'", hand)
    before = _everything(cfg)
    with spine.handle(cfg, write=True) as handle:
        with pytest.raises(Exception) as raised:
            playlist_add.apply(cfg, handle, approved, analysis_roots=[cfg.library.root],
                               playlist=WARMUP)
    assert raised.value.cause.reason == "decision-stale"
    assert _everything(cfg) == before


def test_rekordbox_open_refuses_and_writes_nothing(hand, cfg, monkeypatch):
    verb = [*VERB, WARMUP, "4"]
    refused = _asked(verb)
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    before = _everything(cfg)
    code, failed = _answered(refused, verb)
    assert code != int(ExitCode.OK)
    assert "rekordbox" in failed["cause"]["reason"], failed
    assert _everything(cfg) == before


def test_a_paired_playlist_is_written_and_the_answer_names_the_next_pair_pass(
        hand, cfg, monkeypatch):
    from cratekit.modules.outbound import pairs

    class Store:
        def __init__(self, _cfg) -> None:
            pass

        def all(self):
            return {"acct-1": SimpleNamespace(rekordbox_id=hand)}

    monkeypatch.setattr(pairs, "PairStore", Store)
    verb = [*VERB, WARMUP, "4"]
    refused = _asked(verb)
    assert "acct-1" in refused["cause"]["detail"]["shown"]["paired"]
    code, acted = _answered(refused, verb)
    assert code == int(ExitCode.OK), acted
    assert playlist_add_cli.PAIRED in _codes(acted)
    assert "next crate sync pair pass" in _said(acted, playlist_add_cli.ADDED)
    assert _order(cfg, hand) == ["1", "2", "4"]


def test_with_no_acknowledgment_the_verb_refuses_before_the_gate(hand, cfg):
    session.ack_path(cfg).unlink()
    before = _everything(cfg)
    code, refused = drive([*VERB, WARMUP, "4"])
    assert code == int(ExitCode.ACK_REQUIRED), refused
    assert "gate" not in (refused.get("cause") or {}).get("detail", {})
    assert _everything(cfg) == before


@pytest.fixture
def owned(tree, db):
    """A twin folder, another app's folder and INBOX, each holding Inside, and the favourites."""
    from cratekit.core import foreign_tree

    for top in ("Custom Playlists 2026", sorted(foreign_tree.FOREIGN_ROOT_NAMES)[0],
                DECLARED.intake.display):
        folder = db.create_playlist_folder(top)
        db.create_playlist("Inside", parent=folder)
    db.session.commit()
    tree.source("1")
    return tree


@pytest.mark.parametrize(
    "path",
    [
        "Custom Playlists 2026 / Inside",
        "{foreign} / Inside",
        "{inbox} / Inside",
        "Favorites / {source}",
    ],
    ids=["twin-folder", "another-app", "inbox", "favourites"],
)
def test_a_playlist_in_a_folder_cratekit_writes_is_refused(owned, hand, cfg, path):
    from cratekit.core import foreign_tree

    del owned
    named = path.format(
        foreign=sorted(foreign_tree.FOREIGN_ROOT_NAMES)[0], inbox=DECLARED.intake.display,
        source=SOURCE,
    )
    envelope = _refused([*VERB, named, "4"], playlist_add.REFUSED, cfg)
    assert "would undo" in envelope["cause"]["message"]


def test_an_order_the_database_does_not_hold_is_refused_after_the_commit(
        hand, cfg, monkeypatch, tmp_path):
    real = rb_writer.add_memberships
    monkeypatch.setattr(
        rb_writer, "add_memberships",
        lambda db, playlist, ids: real(db, playlist, list(reversed(list(ids)))),
    )
    verb = [*VERB, WARMUP, "--rows", _rows_file(tmp_path, "4", "5")]
    code, failed = _answered(_asked(verb), verb)
    assert code != int(ExitCode.OK)
    assert failed["cause"]["reason"] == "session-committed-unverified", failed


# Round one of the review (U1142)


def _liked(cfg, role: str = "liked") -> str:
    """A playlist at the top the swipe app's answers store records for ``role``. Answers its id."""
    from cratekit.swipe import marks, store

    db = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        liked = db.create_playlist(marks.NAMES[role])
        db.add_to_playlist(liked, "1")
        db.session.commit()
        made = str(liked.ID)
    finally:
        rb_writer.close_db(db)
    with store.open_store(cfg) as held:
        store.record_playlist(held, role, made, now="2026-12-17T00:00:00+00:00")
    return made


@pytest.mark.parametrize(("role", "name"), [("liked", "Liked"), ("disliked", "Disliked")])
def test_the_swipe_apps_two_playlists_are_refused_by_the_id_its_store_records(
        hand, cfg, role, name):
    made = _liked(cfg, role)
    for named in (name, made):
        envelope = _refused([*VERB, named, "4"], playlist_add.REFUSED, cfg)
        message = envelope["cause"]["message"]
        assert f"is the swipe app's {name} playlist" in message
        assert message.count("a person made") == 1
    _refused([*VERB, "--new", "Mine", "--beside", made, "4"], playlist_add.REFUSED, cfg)


def test_with_no_answers_store_none_is_made_and_a_playlist_named_liked_is_a_persons(hand, cfg):
    from cratekit.swipe import store

    assert not store.store_path(cfg).exists()
    assert playlist_add_cli.elsewhere(cfg).playlists == ()
    assert not store.store_path(cfg).exists()


def test_the_favourites_are_refused_by_the_favourites_verbs_chooser_with_no_class_declared(
        owned, hand, cfg, monkeypatch):
    from cratekit.core import active_taxonomy
    from tests.test_genre_favorites import UNDECLARED

    del owned
    monkeypatch.setattr(active_taxonomy, "load", lambda *_args, **_kwargs: UNDECLARED)
    envelope = _refused([*VERB, f"Favorites / {SOURCE}", "4"], playlist_add.REFUSED, cfg)
    assert "favourites" in envelope["cause"]["message"]


def test_a_live_playlist_in_a_removed_folder_named_by_its_id_is_refused(hand, cfg):
    _run(cfg, "UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", _id_of(cfg, "Sets"))
    envelope = _refused([*VERB, hand, "4"], playlist_add.REFUSED, cfg)
    assert "removed folder" in envelope["cause"]["message"]


def test_a_root_the_registry_records_and_one_it_anchors_are_each_refused(hand, cfg):
    from cratekit.core import tree_registry

    sets = _id_of(cfg, "Sets")
    tree_registry.record_anchor(cfg, "some_tree", sets)
    envelope = _refused([*VERB, WARMUP, "4"], playlist_add.REFUSED, cfg)
    assert "'some_tree' Cratekit governs" in envelope["cause"]["message"]
    record = tree_registry.TreeRecord(
        tree_id="other_tree", mode=tree_registry.Mode.DATABASE, cutover_on=date(2026, 12, 1),
        root_id=sets,
        source=tree_registry.DerivationSource.TAXONOMY)
    tree_registry.write(cfg, tree_registry.Registry((record,)))
    envelope = _refused([*VERB, WARMUP, "4"], playlist_add.REFUSED, cfg)
    assert "'other_tree' Cratekit governs" in envelope["cause"]["message"]


def test_rehearse_with_no_acknowledgment_refuses_before_the_plan_is_built(
        hand, cfg, monkeypatch):
    session.ack_path(cfg).unlink()
    built: list[str] = []
    real = playlist_add.plan
    monkeypatch.setattr(
        playlist_add, "plan", lambda *args, **kwargs: built.append("plan") or real(*args, **kwargs))
    code, refused = drive([*VERB, WARMUP, "4", "--rehearse"])
    assert code == int(ExitCode.ACK_REQUIRED), refused
    assert built == []


def _stray(kind: str, cfg):
    """One thing a write could reach beside its plan, done on the write handle before the commit."""
    def reach(db, _playlist):
        from sqlalchemy import text

        if kind == "content":
            db.session.execute(text("UPDATE djmdContent SET Commnt = 'x' WHERE ID = '5'"))
        elif kind == "held-membership":
            db.session.execute(text(
                "UPDATE djmdSongPlaylist SET TrackNo = 7 WHERE ContentID = '3'"))
        elif kind == "playlist-row":
            db.session.execute(text(
                "UPDATE djmdPlaylist SET Name = 'Peak Two' WHERE Name = 'Peak'"))
        elif kind == "unplanned-playlist":
            db.create_playlist("Stray", parent=db.get_playlist(ID=_id_of(cfg, "Sets")))
        elif kind == "playlist-gone":
            db.session.execute(text("DELETE FROM djmdPlaylist WHERE Name = 'Peak'"))
        elif kind == "membership-gone":
            db.session.execute(text("DELETE FROM djmdSongPlaylist WHERE ContentID = '3'"))
    return reach


@pytest.mark.parametrize(
    "kind",
    ["content", "held-membership", "playlist-row", "unplanned-playlist", "playlist-gone",
     "membership-gone"],
)
def test_each_reach_beside_the_plan_is_refused_read_from_sql_before_the_commit(
        hand, cfg, monkeypatch, kind):
    """On a handle not marked adds only, as a plan with a gap writes, the confinement alone stands."""
    from cratekit.favorites import spine

    with spine.handle(cfg) as handle:
        approved = playlist_add.plan(cfg, handle, playlist=WARMUP, ids=("4",))
    real = rb_writer.add_memberships
    reach = _stray(kind, cfg)

    def and_strays(db, playlist, content_ids):
        inserted = real(db, playlist, content_ids)
        reach(db, playlist)
        return inserted

    monkeypatch.setattr(rb_writer, "add_memberships", and_strays)
    before = _everything(cfg)
    with spine.handle(cfg, write=True) as handle, pytest.raises(Exception) as raised:
        playlist_add.apply(cfg, handle, approved, analysis_roots=[cfg.library.root],
                           playlist=WARMUP)
    assert raised.value.cause.reason == "whitelist-violation"
    assert "read from SQL before the commit" in raised.value.cause.message
    assert _everything(cfg) == before


def test_the_read_back_names_a_playlist_beside_that_changed_and_places_not_one_to_n(
        hand, cfg, tmp_path):
    verb = [*VERB, "--new", "Fresh", "--beside", WARMUP, "--rows", _rows_file(tmp_path, "4", "5")]
    code, acted = _answered(_asked(verb), verb)
    assert code == int(ExitCode.OK), acted
    made = _id_of(cfg, "Fresh")
    from cratekit.favorites import spine

    with spine.handle(cfg) as handle:
        planned = playlist_add.plan(cfg, handle, playlist=WARMUP, ids=("4", "5"), new="Other")
        assert playlist_add.read_back(handle, planned, made) == ()
    _run(cfg, "UPDATE djmdSongPlaylist SET TrackNo = 3 WHERE PlaylistID = ? AND ContentID = '5'",
         made)
    _run(cfg, "UPDATE djmdSongPlaylist SET ContentID = '6' WHERE PlaylistID = ? AND "
         "ContentID = '2'", hand)
    with spine.handle(cfg) as handle:
        said = playlist_add.read_back(handle, planned, made)
    assert any("places [1, 3]" in one for one in said)
    assert any("beside it changed" in one for one in said)
