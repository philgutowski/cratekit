"""U990: ``crate swipe plan`` offers a disliked track for removal unless a playlist made by hand holds it.

Driven on the genre favourites suite's disposable database with the routing
tree cut over, so a row sits in genre folders, their Favorites, All Favorites
and its month as Cratekit files them, beside playlists a person made. The plan
writes nothing. D1 applies."""

from __future__ import annotations

import dataclasses
import json
import socket
import sqlite3
from contextlib import closing
from datetime import date
from types import MappingProxyType

import pytest

from cratekit.core import config, rb_writer, session, tree_registry
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.favorites import placement
from cratekit.intake import ingest
from cratekit.swipe import answers, plan, store
from cratekit.sync import removed, twins
from tests.cli_drive import drive
from tests.test_genre_favorites import DECLARED, DEEP, FAVORITES, SOURCE, TREE, _closed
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


def _plan(tree, *dislikes, records=(), registry=None):
    return plan.plan_swipe(
        tree.cfg, tree.db, declared=DECLARED, registry=tree.registry if registry is None else registry,
        records=records, dislikes=dislikes,
    )


def _one(tree, content_id: str = "1", **kwargs) -> plan.Planned:
    (answered,) = _plan(tree, _dislike(tree.cfg, content_id), **kwargs).answers
    return answered


def _hand_made(db, name: str, *members: str, parent=None):
    row = db.create_playlist(name, parent=parent)
    for content_id in members:
        db.add_to_playlist(row, content_id)
    db.session.commit()
    return row


def _month(tree, source, name: str, *members: str):
    folder = tree.db.get_playlist(ID=str(source.ParentID))
    return _hand_made(tree.db, name, *members, parent=folder)


def _sql(cfg, statement: str, *params) -> None:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(statement, params)
        conn.commit()


def _landing(twin_id: str) -> session.SessionRecord:
    """A closed landing that recorded ``twin_id`` as the twin of an account playlist."""
    return session.SessionRecord(
        session_id="landing-1", workflow=ingest.INTAKE_WORKFLOW, started="2026-11-01T10:00:00Z",
        state=session.SessionState.CLOSED,
        detail={twins.RECORD_KEY: [{"id": twin_id, "account": ACCOUNT}]},
    )


def _placed(*months, created=None) -> session.SessionRecord:
    """A closed backfill that recorded placing into ``months``, each a playlist row, made unless ``created`` says."""
    names = [str(row.Name) for row in months]
    return session.SessionRecord(
        session_id="placed-1", workflow="favorites-backfill", started="2026-11-01T10:00:00Z",
        state=session.SessionState.CLOSED,
        detail={placement.PLACED_KEY: {
            "months": [{"name": str(row.Name), "id": str(row.ID), "added": 1} for row in months],
            "created": names if created is None else list(created),
        }},
    )


def _root_source(db, *members: str):
    """All Favorites at the playlist root, outside any folder."""
    return _hand_made(db, SOURCE, *members)


# The kept reasons and the offer


def test_a_row_only_in_its_genre_folder_is_offered(tree):
    tree.playlist(DEEP, "Med", "1")
    answered = _one(tree)
    assert (answered.answer, answered.why, answered.kept_by) == (plan.OFFERED, "", ())


def test_a_row_also_in_a_hand_made_playlist_is_kept_and_the_playlist_named(tree, db):
    tree.playlist(DEEP, "Med", "1")
    _hand_made(db, "Warmup", "1")
    answered = _one(tree)
    assert (answered.answer, answered.why, answered.kept_by) == (plan.KEPT, plan.IN_YOURS, ("Warmup",))


def test_a_favourite_in_all_favorites_its_month_and_genre_favorites_only_is_offered(tree):
    tree.playlist(DEEP, "Med", "1")
    tree.playlist(DEEP, FAVORITES.display, "1")
    source = tree.source("1")
    made = (_month(tree, source, "2026-11", "1"), _month(tree, source, "Undated", "1"),
            _month(tree, source, "2025-Q3", "1"))
    assert _one(tree, records=(_placed(*made),)).answer == plan.OFFERED


# R-2239: a dated name alone proves nothing; only a recorded making does


@pytest.mark.parametrize("name", ["2019-06", "Undated", "2019-Q2"])
def test_a_hand_made_dated_playlist_beside_a_folder_all_favorites_keeps(tree, name):
    tree.playlist(DEEP, FAVORITES.display, "1")
    source = tree.source("1")
    _month(tree, source, name, "1")
    answered = _one(tree)
    assert (answered.answer, answered.why, answered.kept_by) == (plan.KEPT, plan.IN_YOURS, (name,))


@pytest.mark.parametrize("name", ["2019-06", "Undated", "2019-Q2"])
def test_a_hand_made_dated_playlist_beside_a_root_all_favorites_keeps(tree, db, name):
    _root_source(db, "1")
    _hand_made(db, name, "1")
    answered = _one(tree)
    assert (answered.answer, answered.kept_by) == (plan.KEPT, (name,))


@pytest.mark.parametrize("name", ["2019-06", "Undated", "2019-Q2"])
def test_a_dated_playlist_a_placement_made_at_the_root_keeps_nothing(tree, db, name):
    _root_source(db, "1")
    made = _hand_made(db, name, "1")
    assert _one(tree, records=(_placed(made),)).answer == plan.OFFERED


def test_a_month_a_placement_filed_into_but_did_not_make_keeps(tree):
    source = tree.source("1")
    found = _month(tree, source, "2019-06", "1")
    answered = _one(tree, records=(_placed(found, created=()),))
    assert (answered.answer, answered.kept_by) == (plan.KEPT, ("2019-06",))


def test_a_recorded_month_keeps_nothing_only_for_its_own_row(tree):
    """A month recorded made in one record does not vouch for a twin of its name elsewhere."""
    source = tree.source("1", "2")
    made = _month(tree, source, "2026-11", "1")
    _hand_made(tree.db, "2026-11", "2")
    assert _one(tree, records=(_placed(made),)).answer == plan.OFFERED
    assert _one(tree, "2", records=(_placed(made),)).answer == plan.KEPT


@pytest.mark.parametrize("detail", [
    {},
    {placement.PLACED_KEY: "not a mapping"},
    {placement.PLACED_KEY: {"months": [{"name": "2019-06", "id": "9"}]}},
    {placement.PLACED_KEY: {"created": ["2019-06"], "months": "nine"}},
    {placement.PLACED_KEY: {"created": ["2019-06"], "months": ["nine", {"name": "2019-06"}]}},
    {placement.PLACED_KEY: {"created": "2019-06", "months": [{"name": "2", "id": "9"}]}},
])
def test_a_placement_record_that_cannot_be_read_names_nothing(detail):
    record = session.SessionRecord(
        session_id="s", workflow="w", started="2026-11-01T10:00:00Z",
        state=session.SessionState.CLOSED, detail=detail,
    )
    assert plan.recorded_months((record,)) == frozenset()


def test_recorded_months_reads_only_the_made_ones_by_row():
    record = session.SessionRecord(
        session_id="s", workflow="w", started="2026-11-01T10:00:00Z",
        state=session.SessionState.CLOSED,
        detail={placement.PLACED_KEY: {"created": ["2019-06"], "months": [
            {"name": "2019-06", "id": "9", "added": 1}, {"name": "2019-07", "id": "10", "added": 1},
        ]}},
    )
    assert plan.recorded_months((record,)) == frozenset({"9"})


def test_a_favourite_also_in_a_hand_made_playlist_is_kept(tree, db):
    tree.playlist(DEEP, FAVORITES.display, "1")
    source = tree.source("1")
    made = _month(tree, source, "2026-11", "1")
    _hand_made(db, "Sunday", "1")
    answered = _one(tree, records=(_placed(made),))
    assert (answered.answer, answered.kept_by) == (plan.KEPT, ("Sunday",))


def test_a_playlist_beside_all_favorites_that_is_not_dated_is_a_persons(tree):
    source = tree.source("1")
    _month(tree, source, "Best of", "1")
    answered = _one(tree)
    assert (answered.answer, answered.kept_by) == (plan.KEPT, ("Best of",))


def test_a_favourites_home_that_cannot_be_resolved_names_nothing(tree, db):
    """Two playlists of the source's name: neither is Cratekit's, so both keep the row."""
    tree.source("1")
    tree.source("1")
    answered = _one(tree)
    assert (answered.answer, answered.kept_by) == (plan.KEPT, (FAVORITES.signal_playlist,))


def test_a_row_in_a_recorded_twin_only_is_offered_and_an_unrecorded_copy_keeps(tree, db):
    twin = _hand_made(db, "Account Copy", "1")
    assert _one(tree, records=(_landing(str(twin.ID)),)).answer == plan.OFFERED
    answered = _one(tree)
    assert (answered.answer, answered.kept_by) == (plan.KEPT, ("Account Copy",))


def test_a_row_in_a_label_year_playlist_is_kept(tree, db):
    """R-1823: a label year playlist is not yet told from a person's."""
    labels = db.create_playlist_folder("Labels")
    _hand_made(db, "Defected 2025", "1", parent=labels)
    answered = _one(tree)
    assert (answered.answer, answered.kept_by) == (plan.KEPT, ("Defected 2025",))


def test_a_routing_tree_on_the_bridge_keeps_the_row(tree):
    tree.playlist(DEEP, "Med", "1")
    bridge = tree_registry.Registry((
        tree_registry.TreeRecord(tree_id=TREE, mode=tree_registry.Mode.XML),
    ))
    answered = _one(tree, registry=bridge)
    assert (answered.answer, answered.kept_by) == (plan.KEPT, ("Med",))


def test_a_routing_root_that_is_gone_keeps_the_row(tree):
    tree.playlist(DEEP, "Med", "1")
    moved = tree_registry.Registry((
        tree_registry.TreeRecord(
            tree_id=TREE, mode=tree_registry.Mode.DATABASE, cutover_on=date(2026, 10, 9),
            root_id="999999", source=tree_registry.DerivationSource.TAXONOMY),
    ))
    assert _one(tree, registry=moved).answer == plan.KEPT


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
    gone = _hand_made(db, "Old", "1")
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


def test_a_row_only_under_a_native_intake_root_is_offered(tree, db, cfg):
    intake = rb_writer.ensure_folder(db, DECLARED.intake.display)
    db.session.commit()
    _hand_made(db, "Batch", "1", parent=intake)
    both = tree_registry.Registry((
        tree.registry.record(TREE),
        tree_registry.TreeRecord(
            tree_id=DECLARED.intake.id, mode=tree_registry.Mode.DATABASE, cutover_on=date(2026, 10, 9),
            root_id=str(intake.ID), source=tree_registry.DerivationSource.TAXONOMY),
    ))
    assert _one(tree, registry=both).answer == plan.OFFERED
    assert _one(tree).answer == plan.KEPT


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
    _hand_made(db, "Warmup", "2")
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
    held_by = (("10", "Mine"), ("11", ""), ("12", "Cratekit's"), ("10", "Mine"))
    assert removed.in_yours(held_by, frozenset({"12"})) == ("Mine", "11")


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
        tree.cfg, tree.db, declared=DECLARED, registry=tree.registry, records=(),
        dislikes=plan.waiting_dislikes(history), joined=plan.joined_dislikes(history),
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
        tree.cfg, tree.db, declared=DECLARED, registry=tree.registry, records=(),
        dislikes=(dislike,), joined=plan.joined_dislikes((dislike,)),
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
