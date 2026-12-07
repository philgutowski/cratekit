"""U990, U1059: ``crate swipe plan`` offers a disliked track for removal unless a playlist
under a keep folder holds it.

Driven on the genre favourites suite's disposable database with the routing
tree cut over, so a row sits in genre folders, their Favorites, All Favorites
and its month as Cratekit files them, beside playlists a person made and the
four keep folders every disposable database carries. The plan writes nothing.
D1 applies."""

from __future__ import annotations

import dataclasses
import json
import socket
import sqlite3
import unicodedata
from contextlib import closing
from types import MappingProxyType

import pytest

from cratekit.core import config, rb_writer
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.swipe import answers, plan, rules, store
from cratekit.sync import removed
from tests.cli_drive import drive
from tests.test_config import valid_data
from tests.test_genre_favorites import DECLARED, DEEP, _closed
from tests.test_genre_favorites import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_genre_favorites import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_genre_favorites import cfg as cfg  # noqa: PLC0414
from tests.test_genre_favorites import db as db  # noqa: PLC0414
from tests.test_genre_favorites import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_genre_favorites import library as library  # noqa: PLC0414
from tests.test_genre_favorites import tree as tree  # noqa: PLC0414

ACCOUNT = "acct-1"


@pytest.fixture(autouse=True)
def titled(request):
    """Each row titled ``track N``, as the phone is dealt it here, when the test has a database."""
    if "db" not in request.fixturenames:
        return
    db = request.getfixturevalue("db")
    for content_id in ("1", "2", "3", "4", "5", "6"):
        db.get_content(ID=content_id).Title = f"track {content_id}"
    db.session.commit()
    keep_folders(db)


def keep_folders(db) -> None:
    """The shipped keep folders, empty, at the root, as a library holds them (U1059)."""
    for name in config.DEFAULT_KEEP_FOLDERS:
        db.create_playlist_folder(name)
    db.session.commit()


@pytest.fixture
def swipe_on(cfg, monkeypatch):
    """The configuration with the swipe module on, as the verb reads it."""
    explicit = MappingProxyType({**cfg.modules.explicit, "swipe": True})
    on = dataclasses.replace(cfg, modules=dataclasses.replace(cfg.modules, explicit=explicit))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: on)
    return on


def _dislike(cfg, content_id: str, *, arrival: int = 1, title: str | None = None,
             kind: answers.Kind = answers.Kind.DISLIKE,
             state: answers.State = answers.State.WAITING) -> answers.Recorded:
    """A dislike of ``content_id`` as the phone was dealt it."""
    return answers.Recorded(
        arrival=arrival,
        answer=answers.Answer(
            phone="phone-a", answer_id=f"a{arrival}", content_id=content_id, artist="",
            title=f"track {content_id}" if title is None else title,
            location=f"{cfg.library.root}/Music/track {content_id}.flac", kind=kind, value="",
            phone_time=f"2026-12-01T10:00:{arrival:02d}.000000Z",
        ),
        state=state,
    )


def _plan(tree, *dislikes, keep=None):
    """The plan, ``keep`` the keep folders when the test sets them."""
    cfg = tree.cfg if keep is None else _keeping(tree.cfg, *keep)
    return plan.plan_swipe(cfg, tree.db, dislikes=dislikes)


def _keeping(cfg, *folders):
    return dataclasses.replace(cfg, library=dataclasses.replace(cfg.library, keep_folders=folders))


def _one(tree, content_id: str = "1", **kwargs) -> plan.Planned:
    (answered,) = _plan(tree, _dislike(tree.cfg, content_id), **kwargs).answers
    return answered


def _hand_made(db, name: str, *members: str, parent=None):
    row = db.create_playlist(name, parent=parent)
    for content_id in members:
        db.add_to_playlist(row, content_id)
    db.session.commit()
    return row


def _sql(cfg, statement: str, *params) -> None:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(statement, params)
        conn.commit()


def _keep_folder(db, name: str):
    """One of the keep folders :func:`keep_folders` made at the root."""
    (folder,) = [
        row for row in db.get_playlist(Name=name)
        if str(row.ParentID or "") in rb_writer.ROOT_PARENT_SENTINELS and not rb_writer.node_removed(row)
    ]
    return folder


def _kept_by(db, name: str, *members: str):
    """A playlist made by hand under GIG READY, so it keeps its rows."""
    return _hand_made(db, name, *members, parent=_keep_folder(db, "GIG READY"))


def _nested(db, path: tuple[str, ...], name: str, *members: str, under=None):
    """A playlist made by hand at the end of ``path``, each folder made at the root or ``under``."""
    parent = under
    for folder in path:
        parent = db.create_playlist_folder(folder, parent=parent)
    return _hand_made(db, name, *members, parent=parent)


# The keep folders (U1059)


def test_a_row_only_in_its_genre_folder_is_offered(tree):
    tree.playlist(DEEP, "Med", "1")
    answered = _one(tree)
    assert (answered.answer, answered.why, answered.kept_by) == (plan.OFFERED, "", ())


def test_a_row_also_in_a_playlist_under_a_keep_folder_is_kept_and_the_playlist_named(tree, db):
    tree.playlist(DEEP, "Med", "1")
    _hand_made(db, "Warmup", "1", parent=_keep_folder(db, "WIP"))
    answered = _one(tree)
    assert (answered.answer, answered.why, answered.kept_by) == (plan.KEPT, plan.IN_YOURS, ("Warmup",))


#: Every place outside a keep folder a row can sit in, by folder path and playlist name.
ELSEWHERE = {
    "INBOX": (("INBOX",), "Sunset 2026-11-01"),
    "genre Favorites": (("BY GENRE + ENERGY", "Deep House"), "Favorites"),
    "INSPIRATION": (("INSPIRATION",), "Late night"),
    "a label year playlist": (("Record Labels", "Defected"), "Defected 2025"),
    "MOODS": (("MOODS",), "Rainy"),
    "TOOLBOX": (("TOOLBOX",), "Edits"),
    "Genre Trivia!": (("Genre Trivia!",), "Speaker Tests"),
    "Custom Playlists 2026": (("Custom Playlists 2026",), "Summer"),
    "a root playlist": ((), "Warmup"),
    "Liked": ((), "Liked"),
    "Disliked": ((), "Disliked"),
    "All Favorites": ((), "All Favorites"),
}


@pytest.mark.parametrize("where", sorted(ELSEWHERE))
def test_a_row_held_only_outside_the_keep_folders_is_offered(tree, db, where):
    path, name = ELSEWHERE[where]
    _nested(db, path, name, "1")
    answered = _one(tree)
    assert (answered.answer, answered.kept_by) == (plan.OFFERED, ())
    assert answered.held_in


def test_a_playlist_two_levels_under_gig_ready_keeps_and_is_named_alone(tree, db):
    _nested(db, ("2026", "Sets"), "Closing", "1", under=_keep_folder(db, "GIG READY"))
    _nested(db, ("INSPIRATION",), "Late night", "1")
    answered = _one(tree)
    assert (answered.answer, answered.why, answered.kept_by) == (plan.KEPT, plan.IN_YOURS, ("Closing",))


def test_a_playlist_under_bandcamp_purchases_or_archive_keeps(tree, db):
    _hand_made(db, "2026-11", "1", parent=_keep_folder(db, "Bandcamp Purchases"))
    _hand_made(db, "Old Sets", "2", parent=_keep_folder(db, "ARCHIVE"))
    assert _one(tree).kept_by == ("2026-11",)
    assert _one(tree, "2").kept_by == ("Old Sets",)


def test_a_keep_folder_that_is_a_playlist_at_the_root_keeps_its_own_rows(tree, db):
    _hand_made(db, "Purchased", "1")
    answered = _plan(tree, _dislike(tree.cfg, "1"), keep=("Purchased",)).answers[0]
    assert (answered.answer, answered.kept_by) == (plan.KEPT, ("Purchased",))


def test_the_setting_at_one_folder_keeps_only_that_folder(tree, db):
    _hand_made(db, "Warmup", "1", parent=_keep_folder(db, "GIG READY"))
    _hand_made(db, "Old Sets", "2", parent=_keep_folder(db, "ARCHIVE"))
    only = _plan(tree, _dislike(tree.cfg, "1"), _dislike(tree.cfg, "2", arrival=2), keep=("ARCHIVE",))
    assert [(one.answer, one.kept_by) for one in only.answers] == [
        (plan.OFFERED, ()), (plan.KEPT, ("Old Sets",)),
    ]


def test_a_keep_folder_is_named_as_written_and_only_at_the_root(tree, db):
    _hand_made(db, "Warmup", "1", parent=_keep_folder(db, "WIP"))
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"), keep=("wip",))
    assert caught.value.cause.detail == {"folder": "wip", "found": 0, "near": "WIP"}
    _nested(db, ("INSPIRATION", "Nested"), "Mine", "1")
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"), keep=("Nested",))
    assert caught.value.cause.detail == {"folder": "Nested", "found": 0}


@pytest.mark.parametrize("found", [0, 2])
def test_a_keep_folder_missing_or_doubled_refuses_with_nothing_offered(tree, db, found):
    tree.playlist(DEEP, "Med", "1")
    if found:
        db.create_playlist_folder("GIG READY")
    keep = ("WIP", "GIG READY") if found else ("WIP", "Sets To Play")
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"), keep=keep)
    cause = caught.value.cause
    assert cause.reason == removed.KEEP_UNRESOLVED == "keep-folder-unresolved"
    assert cause.detail == {"folder": keep[1], "found": found, **({"named": [keep[1]] * 2} if found else {})}
    assert repr(keep[1]) in cause.message


def test_a_keep_folder_marked_removed_is_not_found(tree, db):
    folder = _keep_folder(db, "WIP")
    folder.rb_local_deleted = 1
    db.session.commit()
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"))
    assert caught.value.cause.detail == {"folder": "WIP", "found": 0}


@pytest.mark.parametrize("shape", ["parent missing", "parent marked removed"])
def test_a_playlist_whose_parents_do_not_reach_the_root_keeps(tree, db, cfg, shape):
    """Review round one: where such a playlist sits is unknown, so it keeps, as a missing row does."""
    lost = _nested(db, ("2026",), "Lost", "1", under=_keep_folder(db, "GIG READY"))
    _nested(db, ("INSPIRATION",), "Late night", "2")
    if shape == "parent missing":
        _sql(cfg, "UPDATE djmdPlaylist SET ParentID = '999999' WHERE ID = ?", str(lost.ID))
    else:
        _sql(cfg, "UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", str(lost.ParentID))
    db.session.expire_all()
    answered = _plan(tree, _dislike(tree.cfg, "1"), _dislike(tree.cfg, "2", arrival=2)).answers
    assert [(one.answer, one.kept_by) for one in answered] == [
        (plan.KEPT, ("Lost",)), (plan.OFFERED, ()),
    ]


def test_a_keep_folder_name_is_read_in_one_unicode_form(tree, db, cfg):
    """A name the Mac stored decomposed matches the setting written composed."""
    decomposed = unicodedata.normalize("NFD", "Café")
    folder = db.create_playlist_folder(decomposed)
    _hand_made(db, "Mine", "1", parent=folder)
    answered = _plan(tree, _dislike(tree.cfg, "1"), keep=(unicodedata.normalize("NFC", "Café"),)).answers[0]
    assert answered.kept_by == ("Mine",)


@pytest.mark.parametrize("parent", ["", "0", "None"])
def test_a_keep_folder_under_any_root_marker_is_found(tree, db, cfg, parent):
    _hand_made(db, "Warmup", "1", parent=_keep_folder(db, "WIP"))
    _sql(cfg, "UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?", parent, str(_keep_folder(db, "WIP").ID))
    db.session.expire_all()
    assert _one(tree).kept_by == ("Warmup",)


# A stray space around a keep folder's name (U1075)


def _renamed(db, name: str, to: str):
    """The keep folder ``name`` stored as ``to``, as rekordbox holds a name typed with a space."""
    folder = _keep_folder(db, name)
    folder.Name = to
    db.session.commit()
    return folder


@pytest.mark.parametrize("stored", ["WIP ", " WIP", "\tWIP  "])
def test_a_keep_folder_stored_with_spaces_around_it_keeps_and_the_rest_is_offered(tree, db, stored):
    _hand_made(db, "Warmup", "1", parent=_renamed(db, "WIP", stored))
    _nested(db, ("INSPIRATION",), "Late night", "2")
    answered = _plan(tree, _dislike(tree.cfg, "1"), _dislike(tree.cfg, "2", arrival=2)).answers
    assert [(one.answer, one.kept_by) for one in answered] == [
        (plan.KEPT, ("Warmup",)), (plan.OFFERED, ()),
    ]


def test_a_setting_written_with_spaces_finds_the_folder_as_stored(tree, db):
    _hand_made(db, "Warmup", "1", parent=_keep_folder(db, "WIP"))
    assert _one(tree, keep=(" WIP ", "GIG READY")).kept_by == ("Warmup",)


@pytest.mark.parametrize("stored", ["wip ", "GIG  READY"])
def test_a_keep_folder_differing_in_case_or_inner_spaces_refuses_naming_the_near_miss(tree, db, stored):
    folder = "WIP" if stored.strip().lower() == "wip" else "GIG READY"
    _renamed(db, folder, stored)
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"))
    cause = caught.value.cause
    assert cause.reason == removed.KEEP_UNRESOLVED
    assert cause.detail == {"folder": folder, "found": 0, "near": stored}
    assert repr(stored) in cause.message
    assert any(repr(stored) in step for step in cause.remediation.steps)


def test_a_folder_and_its_spaced_twin_at_the_root_refuse_as_two_naming_both(tree, db):
    db.create_playlist_folder("WIP ")
    db.session.commit()
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"))
    cause = caught.value.cause
    assert cause.detail == {"folder": "WIP", "found": 2, "named": ["WIP", "WIP "]}
    assert "is 2 times ('WIP', 'WIP ')" in cause.message


def test_a_spaced_keep_folder_only_below_the_root_still_refuses(tree, db):
    _nested(db, ("INSPIRATION", "Nested "), "Mine", "1")
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"), keep=("Nested",))
    assert caught.value.cause.detail == {"folder": "Nested", "found": 0}


def test_a_misspelt_keep_folder_names_the_closest_root_folder(tree, db):
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"), keep=("Bandcamp Purchase",))
    assert caught.value.cause.detail["near"] == "Bandcamp Purchases"


def test_a_blank_keep_folder_never_matches_a_blank_root_name(tree, db):
    """The configuration check refuses a blank name; the lookup refuses it too."""
    _hand_made(db, " ", "1")
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"), keep=("  ",))
    assert caught.value.cause.detail["found"] == 0


@pytest.mark.parametrize("mark", ["\u200b", "\ufeff", "\u2060"])
def test_a_keep_folder_beside_a_twin_one_invisible_mark_away_refuses_as_two(tree, db, mark):
    """Review round one: the real folder carries a mark, an empty spaced twin does not."""
    _hand_made(db, "Warmup", "1", parent=_renamed(db, "WIP", f"WIP{mark}"))
    db.create_playlist_folder("WIP ")
    db.session.commit()
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"))
    assert caught.value.cause.detail == {"folder": "WIP", "found": 2, "named": ["WIP ", f"WIP{mark}"]}


def test_a_keep_folder_one_invisible_mark_away_alone_is_not_found_and_is_named(tree, db):
    _renamed(db, "WIP", "WIP\u200b")
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"))
    assert caught.value.cause.detail == {"folder": "WIP", "found": 0, "near": "WIP\u200b"}


def test_a_name_only_loosely_like_a_root_folder_names_no_near_miss(tree, db):
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"), keep=("Purchases",))
    assert caught.value.cause.detail == {"folder": "Purchases", "found": 0}


def test_a_keep_folder_the_setting_names_twice_is_refused_once(tree, db):
    assert [one.detail["folder"] for one in removed.keep_refusals(db, ("Gone", "Gone"))] == ["Gone"]


def test_every_unnamed_keep_folder_is_listed_from_one_read(tree, db):
    _renamed(db, "WIP", "WIP ")
    _renamed(db, "ARCHIVE", "Archive")
    db.create_playlist_folder("GIG READY ")
    db.session.commit()
    told = removed.keep_refusals(db, (*config.DEFAULT_KEEP_FOLDERS, "WIP"))
    assert [(one.detail["folder"], one.detail["found"]) for one in told] == [
        ("GIG READY", 2), ("ARCHIVE", 0),
    ]
    assert removed.keep_refusals(db, ("WIP", "Bandcamp Purchases")) == ()


def _doctor_row(cfg):
    from cratekit.cli import doctor, doctor_model
    from tests import doctor_machines

    probes = doctor_machines.green(keep_survey=doctor_model._survey_keep)
    return next(f for f in doctor.run(cfg, probes=probes).findings if f.key == "library.keep_folders_found")


def test_doctor_passes_when_every_keep_folder_resolves_off_a_copy(db, cfg):
    _renamed(db, "WIP", "WIP ")
    row = _doctor_row(cfg)
    assert row.status.value == "ok"
    assert "every keep folder the setting names ('WIP', 'GIG READY'" in row.detail


def test_doctor_names_each_keep_folder_it_cannot_find_and_the_verbs_it_stops(db, cfg):
    _renamed(db, "WIP", "wip")
    _renamed(db, "ARCHIVE", "Old")
    row = _doctor_row(cfg)
    assert row.status.value == "fail"
    assert row.remedy is Remedy.FIX_CONFIG_VALUES
    assert row.cause.reason == removed.KEEP_UNRESOLVED
    assert "2 of the 4 keep folders the setting names cannot be found" in row.detail
    assert "'WIP'" in row.detail and "'wip'" in row.detail and "'ARCHIVE'" in row.detail
    assert "sync removed that would remove a track refuses" in row.detail


def test_doctor_reads_no_database_file_as_unknown_never_as_found(cfg, tmp_path):
    from cratekit.cli import doctor_model

    gone = dataclasses.replace(cfg, library=dataclasses.replace(cfg.library, db_path=tmp_path / "none.db"))
    assert doctor_model._survey_keep(gone) is None
    row = _doctor_row(gone)
    assert row.status.value == "info"
    assert "nothing was asserted about the keep folders" in row.detail


def test_doctor_takes_no_copy_while_rekordbox_runs(cfg):
    from cratekit.cli import doctor
    from tests import doctor_machines

    def survey(_cfg):
        raise AssertionError("a copy was taken under a running rekordbox")

    probes = doctor_machines.green(keep_survey=survey, process_lister=lambda: ("rekordbox",))
    row = next(f for f in doctor.run(cfg, probes=probes).findings if f.key == "library.keep_folders_found")
    assert row.status.value == "fail"
    assert row.remedy is Remedy.QUIT_REKORDBOX


@pytest.mark.parametrize("verb", ["sync.removed", "swipe.plan", "swipe.apply"])
def test_each_verb_a_keep_folder_stops_declares_the_doctor_row(verb):
    from cratekit.cli import registry

    assert "library.keep_folders_found" in registry.entry(verb).doctor_checks


def test_doctor_s_two_machines_answer_the_keep_row_opposite_ways(cfg):
    from cratekit.cli import doctor
    from tests import doctor_machines

    def row(probes):
        return next(f for f in doctor.run(cfg, probes=probes).findings if f.key == "library.keep_folders_found")

    assert row(doctor_machines.green()).status.value == "ok"
    assert row(doctor_machines.hostile()).status.value == "fail"
    missing = row(doctor_machines.green(keep_survey=doctor_machines.hostile().keep_survey))
    assert missing.status.value == "fail" and "'wip '" in missing.detail


def test_a_marked_dislike_never_reads_the_keep_folders(tree):
    """The cap's mark still marks, and asks nothing of a missing keep folder."""
    planned = plan.plan_swipe(
        _keeping(tree.cfg, "Sets To Play"), tree.db, dislikes=(_dislike(tree.cfg, "1"),),
        context=rules.Context(settings=rules.Settings(dislike=rules.MARK)),
    )
    assert [one.answer for one in planned.answers] == [plan.MARKED]


def test_the_digest_moves_when_the_setting_moves(tree, db):
    tree.playlist(DEEP, "Med", "1")
    shipped = _plan(tree, _dislike(tree.cfg, "1"))
    narrowed = _plan(tree, _dislike(tree.cfg, "1"), keep=("ARCHIVE", "WIP"))
    assert shipped.keep == config.DEFAULT_KEEP_FOLDERS and narrowed.keep == ("ARCHIVE", "WIP")
    assert [one.identity() for one in shipped.answers] == [one.identity() for one in narrowed.answers]
    assert shipped.digest != narrowed.digest
    assert plan.identity(narrowed)["keep"] == ["ARCHIVE", "WIP"]


def test_a_row_a_table_the_removal_never_measured_names_is_kept(tree, cfg):
    tree.playlist(DEEP, "Med", "1")
    _sql(cfg, 'INSERT INTO "djmdSongSampler" (ID, ContentID) VALUES (?, ?)', "ss-1", "1")
    answered = _one(tree)
    assert (answered.answer, answered.why) == (plan.KEPT, plan.UNMEASURED)
    assert answered.kept_by == ("djmdSongSampler",)


def test_a_row_its_live_my_tag_link_alone_names_is_offered(tree, cfg):
    """U1051: rekordbox's removal deletes a live link outright (A252), so it keeps nothing."""
    tree.playlist(DEEP, "Med", "1")
    _sql(
        cfg,
        'INSERT INTO "djmdSongMyTag" (ID, MyTagID, ContentID, rb_local_deleted) VALUES (?, ?, ?, 0)',
        "mt-1", "vox", "1",
    )
    assert _one(tree).answer == plan.OFFERED


def test_a_playlist_marked_removed_keeps_nothing_and_a_missing_playlist_row_keeps(tree, db, cfg):
    gone = _hand_made(db, "Old", "1", parent=_keep_folder(db, "WIP"))
    gone.rb_local_deleted = 1
    db.session.commit()
    assert _one(tree).answer == plan.OFFERED
    _sql(cfg, "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, rb_local_deleted) "
              "VALUES ('orphan', '424242', '1', 1, 0)")
    answered = _one(tree)
    assert (answered.answer, answered.kept_by) == (plan.KEPT, ("424242",))


# What leaves the row alone


def test_a_drifted_row_is_left(tree, cfg):
    (answered,) = _plan(tree, _dislike(cfg, "1", title="another track")).answers
    assert (answered.answer, answered.why) == (plan.LEFT, plan.NOT_SHOWN)
    _sql(cfg, "UPDATE djmdContent SET FolderPath = ? WHERE ID = '2'", f"{cfg.library.root}/Music/moved.flac")
    (answered,) = _plan(tree, _dislike(cfg, "2")).answers
    assert (answered.answer, answered.why) == (plan.LEFT, plan.NOT_SHOWN)


def test_a_removed_or_missing_row_is_no_effect(tree, cfg):
    _sql(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '1'")
    shown = _plan(tree, _dislike(cfg, "1"), _dislike(cfg, "77", arrival=2)).answers
    assert [(one.answer, one.why) for one in shown] == [("no effect", plan.ALREADY_REMOVED)] * 2


def test_a_row_whose_artist_moved_is_left_and_edge_whitespace_is_not_a_move(tree, db, cfg):
    dealt = _dislike(cfg, "1")
    moved = dataclasses.replace(dealt, answer=dataclasses.replace(dealt.answer, artist="Someone"))
    (answered,) = _plan(tree, moved).answers
    assert (answered.answer, answered.why) == (plan.LEFT, plan.NOT_SHOWN)
    db.get_content(ID="1").Title = "track 1 "
    db.session.commit()
    assert _one(tree).answer == plan.OFFERED


def test_a_row_whose_file_is_outside_the_library_is_left(tree, cfg):
    _sql(cfg, "UPDATE djmdContent SET FolderPath = '/elsewhere/track 1.flac' WHERE ID = '1'")
    dealt = _dislike(cfg, "1")
    outside = dataclasses.replace(dealt, answer=dataclasses.replace(dealt.answer, location="/elsewhere/track 1.flac"))
    (answered,) = _plan(tree, outside).answers
    assert (answered.answer, answered.why) == (plan.LEFT, plan.NOT_ITS_FILE)


def test_a_row_under_the_native_intake_root_or_the_bridge_is_offered_alike(tree, db):
    """The tree a node sits in no longer matters: only a keep folder keeps (U1059)."""
    intake = rb_writer.ensure_folder(db, DECLARED.intake.display)
    db.session.commit()
    _hand_made(db, "Batch", "1", parent=intake)
    assert _one(tree).answer == plan.OFFERED


def test_a_row_whose_file_a_second_row_claims_is_left(tree, cfg):
    _sql(cfg, "UPDATE djmdContent SET FolderPath = ? WHERE ID = '2'", f"{cfg.library.root}/Music/track 1.flac")
    (answered,) = _plan(tree, _dislike(cfg, "1")).answers
    assert (answered.answer, answered.why) == (plan.LEFT, plan.TWO_ROWS)


# The walk, proved complete


class _Short:
    """The membership query, its declared count one above what it yields."""

    def __init__(self, rows, extra: int = 1) -> None:
        self.rows, self.extra = list(rows), extra

    def __iter__(self):
        return iter(self.rows)

    def count(self) -> int:
        return len(self.rows) + self.extra


def test_a_short_membership_walk_refuses_the_plan(tree, db, monkeypatch):
    tree.playlist(DEEP, "Med", "1")
    _hand_made(db, "Warmup", "1")
    real = db.get_playlist_songs
    whole = list(real())
    kept = [row for row in whole if str(row.ContentID) != "1" or row.Playlist.Name != "Warmup"]
    monkeypatch.setattr(db, "get_playlist_songs", lambda *a, **k: _Short(kept, len(whole) - len(kept)))
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"))
    assert caught.value.cause.reason == plan.INCOMPLETE


class _Uncounted:
    """A walk the database gives no count for."""

    def __init__(self, rows) -> None:
        self.rows = rows

    def __iter__(self):
        return iter(self.rows)


class _Broken(_Short):
    """A walk that fails after its first row."""

    def __iter__(self):
        yield self.rows[0]
        raise OSError("the disk went away")


class _Nameless:
    """A membership naming no collection row."""

    ContentID = None
    PlaylistID = "1"
    rb_local_deleted = 0


@pytest.mark.parametrize("shape", ["long", "uncounted", "broken", "no row"])
def test_a_walk_that_cannot_be_proved_whole_refuses(tree, db, monkeypatch, shape):
    tree.playlist(DEEP, "Med", "1")
    rows = list(db.get_playlist_songs())
    served = {
        "long": lambda: _Short(rows, -1),
        "uncounted": lambda: _Uncounted(rows),
        "broken": lambda: _Broken(rows, 0),
        "no row": lambda: [*rows, _Nameless()],
    }[shape]
    monkeypatch.setattr(db, "get_playlist_songs", lambda *a, **k: served())
    with pytest.raises(CratekitError) as caught:
        _plan(tree, _dislike(tree.cfg, "1"))
    assert caught.value.cause.reason == plan.INCOMPLETE


# The digest and the renumbering


def test_a_removed_membership_naming_no_row_is_counted_and_refuses_nothing(tree, cfg):
    tree.playlist(DEEP, "Med", "1")
    _sql(cfg, "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, rb_local_deleted) "
              "VALUES ('husk', '424242', NULL, 1, 1)")
    assert _one(tree).answer == plan.OFFERED


def test_the_digest_reads_the_memberships_not_the_order_they_were_walked(tree, db):
    first = tree.playlist(DEEP, "Med", "1")
    tree.playlist(DEEP, "High", "1")
    before = _plan(tree, _dislike(tree.cfg, "1")).digest
    (held,) = [row for row in db.get_playlist_songs(PlaylistID=str(first.ID))]
    db.session.delete(held)
    db.session.commit()
    db.add_to_playlist(first, "1")
    db.session.commit()
    assert _plan(tree, _dislike(tree.cfg, "1")).digest == before


def test_the_digest_covers_the_renumbering():
    assert plan.digested(plan.SwipePlan(renumbered=1)).digest != plan.digested(plan.SwipePlan()).digest


def test_the_digest_is_stable_and_moves_when_a_membership_moves(tree, db):
    tree.playlist(DEEP, "Med", "1", "2")
    first = _plan(tree, _dislike(tree.cfg, "1")).digest
    assert _plan(tree, _dislike(tree.cfg, "1")).digest == first
    tree.playlist(DEEP, "High", "1")
    moved = _plan(tree, _dislike(tree.cfg, "1"))
    assert moved.digest != first and moved.answers[0].answer == plan.OFFERED


def test_the_plan_counts_the_memberships_a_removal_would_renumber(tree):
    tree.playlist(DEEP, "Med", "1", "2", "3")
    offered = _plan(tree, _dislike(tree.cfg, "1"))
    assert offered.renumbered == 2
    kept = _plan(tree, _dislike(tree.cfg, "3"))
    assert kept.renumbered == 0


def test_only_a_standing_dislike_still_waiting_is_planned(cfg):
    disliked = _dislike(cfg, "1", arrival=1)
    liked_after = _dislike(cfg, "1", arrival=2, kind=answers.Kind.LIKE)
    applied = _dislike(cfg, "2", arrival=3, state=answers.State.APPLIED)
    waiting = _dislike(cfg, "3", arrival=4)
    assert plan.waiting_dislikes([disliked, liked_after, applied, waiting]) == (waiting,)


# The verb


@pytest.fixture
def offline(monkeypatch):
    def refused(*_args, **_kwargs):
        raise AssertionError("swipe plan opened a network connection")

    monkeypatch.setattr(socket.socket, "connect", refused)
    monkeypatch.setattr(socket, "create_connection", refused)


def _batch(tmp_path, cfg, *rows: tuple[str, str]) -> str:
    path = tmp_path / "batch.json"
    path.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [
        {"phone": "phone-a", "id": f"a{index}", "content_id": content_id, "artist": "",
         "title": f"track {content_id}", "location": f"{cfg.library.root}/Music/track {content_id}.flac",
         "kind": kind, "phone_time": f"2026-12-01T10:00:0{index}Z"}
        for index, (content_id, kind) in enumerate(rows)
    ]}), encoding="utf-8")
    return str(path)


def _database(cfg) -> bytes:
    with open(cfg.library.db_path, "rb") as handle:
        return handle.read()


def test_the_verb_answers_each_waiting_dislike_and_writes_nothing(tree, db, swipe_on, tmp_path, offline):
    cfg = swipe_on
    tree.playlist(DEEP, "Med", "1", "2", "3")
    _hand_made(db, "Warmup", "2", parent=_keep_folder(db, "GIG READY"))
    _closed(db)
    code, out = drive(["swipe", "record", _batch(tmp_path, cfg, ("1", "dislike"), ("2", "dislike"),
                                                  ("3", "like"))])
    assert code == int(ExitCode.OK), out
    before = _database(cfg)
    with store.open_store(cfg) as held:
        history = store.history(held)
    code, out = drive(["swipe", "plan"])
    assert code == int(ExitCode.OK), out
    items = {item["content_id"]: item for item in out["data"]["items"]}
    assert set(items) == {"1", "2"}
    assert (items["1"]["action"], items["2"]["action"]) == (plan.OFFERED, plan.KEPT)
    assert items["2"]["kept_by"] == ["Warmup"]
    totals = out["data"]["totals"]
    assert (totals[plan.OFFERED], totals[plan.KEPT], totals["memberships renumbered"]) == (1, 1, 2)
    assert out["data"]["digest"]
    again = drive(["swipe", "plan"])[1]
    assert again["data"]["digest"] == out["data"]["digest"]
    assert _database(cfg) == before
    with store.open_store(cfg) as held:
        assert store.history(held) == history


def test_the_verb_with_nothing_waiting_says_so_and_opens_no_database(swipe_on, offline, monkeypatch):
    def opened(*_args, **_kwargs):
        raise AssertionError("a plan with nothing waiting opened the database")

    monkeypatch.setattr(rb_writer, "read_only_copy", opened)
    code, out = drive(["swipe", "plan"])
    assert code == int(ExitCode.OK), out
    assert out["outcome"] == "no_op" and out["data"]["items"] == []


def test_the_shared_kept_reason_reads_the_same_for_both_planners():
    """A keep folder's node keeps by name, a row the table lacks keeps by id, every other keeps nothing."""
    held_by = (("10", "Mine"), ("11", ""), ("12", "Cratekit's"), ("10", "Mine"), ("13", "Gone"))
    keep = removed.Keeping(nodes=frozenset({"10"}), known=frozenset({"10", "11", "12"}))
    assert removed.in_yours(held_by, keep) == ("Mine", "Gone")
    assert removed.in_yours((("11", ""),), removed.Keeping(nodes=frozenset(), known=frozenset())) == ("11",)


# ── several phones (U1058) ───────────────────────────────────────────────────

#: Every field one answer's identity carried in the build before U1058, read off
#: that build, so a one phone plan is held to digesting the same fields.
ONE_PHONE_FIELDS = frozenset({
    "arrival", "phone", "id", "content_id", "artist", "title", "location", "answer", "why",
    "kept_by", "held_in",
})

def _on(recorded: answers.Recorded, phone: str, at: str | None = None) -> answers.Recorded:
    """The answer as ``phone`` sent it, at ``at`` when given."""
    sent = dataclasses.replace(recorded.answer, phone=phone)
    if at is not None:
        sent = dataclasses.replace(sent, phone_time=at)
    return dataclasses.replace(recorded, answer=sent)


def test_two_waiting_dislikes_of_one_row_from_two_phones_plan_as_one_removal(tree):
    tree.playlist(DEEP, "Med", "1")
    first = _on(_dislike(tree.cfg, "1", arrival=1), "phone-a")
    second = _on(_dislike(tree.cfg, "1", arrival=2), "phone-b")
    history = (first, second)
    assert plan.waiting_dislikes(history) == (second,)
    assert plan.joined_dislikes(history) == {2: (1,)}
    swiped = plan.plan_swipe(
        tree.cfg, tree.db, dislikes=plan.waiting_dislikes(history), joined=plan.joined_dislikes(history),
    )
    (one,) = swiped.answers
    assert (one.answer, one.arrival, one.joined) == (plan.OFFERED, 2, (1,))
    assert one.identity()["joined"] == [1]
    alone = _plan(tree, second)
    assert alone.digest != swiped.digest


def test_a_settled_or_undone_dislike_joins_nothing(tree):
    first = _on(_dislike(tree.cfg, "1", arrival=1, state=answers.State.KEPT), "phone-a")
    second = _on(_dislike(tree.cfg, "1", arrival=2), "phone-b")
    like = _on(_dislike(tree.cfg, "1", arrival=3, kind=answers.Kind.LIKE), "phone-c",
               at="2026-12-01T09:00:00.000000Z")
    assert plan.joined_dislikes((first, second, like)) == {}
    other_row = _on(_dislike(tree.cfg, "2", arrival=4), "phone-a")
    assert plan.joined_dislikes((second, other_row)) == {}


def test_a_plan_with_no_joined_dislike_digests_as_it_did_before(tree):
    """A plan with no joined dislike digests the fields the build before U1058 digested."""
    tree.playlist(DEEP, "Med", "1")
    dislike = _dislike(tree.cfg, "1")
    planned = plan.plan_swipe(
        tree.cfg, tree.db, dislikes=(dislike,), joined=plan.joined_dislikes((dislike,)),
    )
    assert set(planned.answers[0].identity()) == ONE_PHONE_FIELDS
    assert planned.digest == _plan(tree, dislike).digest


def test_a_like_from_another_phone_after_a_dislike_keeps_the_track(tree):
    dislike = _on(_dislike(tree.cfg, "1", arrival=1), "phone-b", at="2026-12-01T10:00:00.000000Z")
    like = _on(_dislike(tree.cfg, "1", arrival=2, kind=answers.Kind.LIKE), "phone-a",
               at="2026-12-01T10:05:00.000000Z")
    assert plan.waiting_dislikes((dislike, like)) == ()
    # The dislike arriving after the like changes nothing: phone time ranks them.
    assert plan.waiting_dislikes((dataclasses.replace(like, arrival=1), dataclasses.replace(dislike, arrival=2))) == ()


def test_a_dislike_from_another_phone_after_a_like_plans_the_removal(tree):
    tree.playlist(DEEP, "Med", "1")
    like = _on(_dislike(tree.cfg, "1", arrival=1, kind=answers.Kind.LIKE), "phone-a",
               at="2026-12-01T10:00:00.000000Z")
    dislike = _on(_dislike(tree.cfg, "1", arrival=2), "phone-b", at="2026-12-01T10:05:00.000000Z")
    (standing,) = plan.waiting_dislikes((like, dislike))
    assert standing.arrival == 2
    assert [one.answer for one in _plan(tree, standing).answers] == [plan.OFFERED]
    assert answers.reversals((like, dislike)) == {2: like}


# ── the keep folders setting (U1059) ─────────────────────────────────────────


@pytest.mark.parametrize("value", [[], [""], ["WIP", "  "], "WIP", ["WIP", 1], {"WIP": 1}], ids=repr)
def test_a_keep_list_naming_no_folder_is_refused_at_load(tmp_path, value):
    data = valid_data(tmp_path / "library")
    data["library"]["keep_folders"] = value
    assert any("library.keep_folders must be a list of one" in one for one in config.validate(data))


def test_the_keep_folders_ship_as_the_four_and_load_as_written(tmp_path):
    shipped = config.from_dict(valid_data(tmp_path / "library")).library.keep_folders
    assert shipped == ("WIP", "GIG READY", "ARCHIVE", "Bandcamp Purchases")
    data = valid_data(tmp_path / "library")
    data["library"]["keep_folders"] = ["GIG READY", "Bandcamp Purchases"]
    assert config.validate(data) == []
    loaded = config.from_dict(data)
    assert loaded.library.keep_folders == ("GIG READY", "Bandcamp Purchases")
    assert isinstance(loaded.library.keep_folders, tuple)
