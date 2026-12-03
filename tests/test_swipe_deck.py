"""U986: a phone is dealt never judged tracks first, then those whose wait lapsed.

Every name here is synthesized (D1): no real phone, track or path.
"""

from __future__ import annotations

import dataclasses
import io
import json
from datetime import datetime, timedelta, timezone

import pytest

from cratekit.core import config, rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, deck, store
from cratekit.swipe.answers import Kind, State
from tests.test_config import valid_data

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
ROWS = [str(n) for n in range(101, 111)]


def _answer(answer_id, kind="like", *, phone="phone-a", content_id="101", value="",
            at=NOW) -> answers.Answer:
    return answers.Answer(
        phone=phone, answer_id=answer_id, content_id=content_id, artist="An Artist",
        title="A Title", location="Music/a.flac", kind=Kind(kind), value=value,
        phone_time=answers.phone_instant(at.isoformat()),
    )


@pytest.fixture
def held(tmp_path):
    with store.open_store(path=tmp_path / "swipe" / store.STORE_FILENAME) as opened:
        yield opened


def _record(held, *made):
    return store.record(held, made, now=NOW.isoformat())


def _order(held, phone="phone-a", *, now=NOW, rows=ROWS, waits=deck.Waits(), **more):
    return deck.order(rows, store.history(held), store.dealt(held), phone=phone, now=now,
                      waits=waits, **more)


# ── the order, with no database ──────────────────────────────────────────────

def test_never_answered_rows_precede_lapsed_ones_and_the_longest_lapsed_leads(held):
    _record(held, _answer("a", "skip", content_id="101", at=NOW - timedelta(days=30)),
            _answer("b", "skip", content_id="102", at=NOW - timedelta(days=8)),
            _answer("c", "skip", content_id="103", at=NOW - timedelta(days=60)))
    dealt = _order(held, rows=["101", "102", "103", "104", "105"])
    assert sorted(dealt[:2]) == ["104", "105"]
    assert dealt[2:] == ["103", "101", "102"]


def test_the_shuffle_is_fixed_by_its_seed_and_moved_by_another(held):
    first = _order(held, seed=7)
    assert first == _order(held, seed=7)
    assert sorted(first) == ROWS
    assert any(_order(held, seed=s) != first for s in range(8, 12))


@pytest.mark.parametrize(("kind", "days"), [
    ("skip", 7), ("like", 180), ("favorite", 365), ("dislike", 365),
])
def test_each_wait_holds_a_row_to_the_day_and_releases_it_after(held, kind, days):
    _record(held, _answer("a", kind, at=NOW))
    if kind == "dislike":
        store.settle(held, [store.history(held)[0].arrival], State.KEPT, "a playlist holds it")
    rows = ["101"]
    assert _order(held, rows=rows, now=NOW + timedelta(days=days) - timedelta(seconds=1)) == []
    assert _order(held, rows=rows, now=NOW + timedelta(days=days)) == ["101"]


def test_a_vocals_or_genre_answer_alone_starts_no_wait(held):
    _record(held, _answer("a", "vocals", value="yes"), _answer("b", "genre", value="verified"))
    assert _order(held, rows=["101"]) == ["101"]


def test_two_phones_keep_their_own_decks(held):
    _record(held, _answer("a", "like", phone="phone-a"))
    assert _order(held, "phone-a", rows=["101"]) == []
    assert _order(held, "phone-b", rows=["101"]) == ["101"]


def test_a_removed_row_and_a_waiting_or_applied_dislike_are_never_dealt(held):
    _record(held, _answer("a", "dislike", phone="phone-b", content_id="102"),
            _answer("b", "dislike", phone="phone-b", content_id="103"))
    store.settle(held, [store.history(held)[1].arrival], State.APPLIED)
    far = NOW + timedelta(days=4000)
    assert _order(held, "phone-a", rows=["101", "102", "103"], removed={"101"}, now=far) == []


def test_a_later_answer_on_another_phone_lifts_a_waiting_dislike(held):
    _record(held, _answer("a", "dislike", phone="phone-b"),
            _answer("b", "skip", phone="phone-c", at=NOW + timedelta(minutes=1)))
    assert _order(held, "phone-a", rows=["101"]) == ["101"]


def test_an_undone_swipe_starts_no_wait(held):
    _record(held, _answer("a", "like"), _answer("u", "undo", at=NOW + timedelta(seconds=1)))
    assert _order(held, rows=["101"]) == ["101"]


def test_a_dealt_row_is_not_dealt_again_inside_its_hold_and_is_after(held):
    store.deal(held, phone="phone-a", rows={"101": {}}, now=NOW, waits=deck.Waits(),
               count=5, seed=1)
    assert _order(held, rows=["101"], now=NOW + timedelta(days=14, seconds=-1)) == []
    assert _order(held, rows=["101"], now=NOW + timedelta(days=14)) == ["101"]
    assert _order(held, "phone-b", rows=["101"]) == ["101"]


def test_a_swipe_arriving_after_the_deal_answers_it(held):
    store.deal(held, phone="phone-a", rows={"101": {}}, now=NOW, waits=deck.Waits(),
               count=5, seed=1)
    _record(held, _answer("a", "skip", at=NOW - timedelta(days=30)))
    assert _order(held, rows=["101"]) == ["101"]


def test_a_swipe_from_before_the_deal_does_not_answer_it(held):
    _record(held, _answer("a", "skip", at=NOW - timedelta(days=30)))
    store.deal(held, phone="phone-a", rows={"101": {}}, now=NOW, waits=deck.Waits(),
               count=5, seed=1)
    assert _order(held, rows=["101"]) == []


def test_an_empty_deck_answers_empty(held):
    assert _order(held, rows=[]) == []
    chosen, left, _standing = store.deal(held, phone="phone-a", rows={}, now=NOW,
                                         waits=deck.Waits(), count=5, seed=1)
    assert (chosen, left) == ([], 0)


def test_a_changed_wait_is_honoured(held):
    _record(held, _answer("a", "skip"))
    short = deck.Waits(skip=2)
    assert _order(held, rows=["101"], now=NOW + timedelta(days=2), waits=short) == ["101"]
    assert _order(held, rows=["101"], now=NOW + timedelta(days=2)) == []


def test_a_deal_takes_the_count_and_says_how_many_are_left(held):
    rows = {cid: {} for cid in ROWS}
    chosen, left, _ = store.deal(held, phone="phone-a", rows=rows, now=NOW,
                                 waits=deck.Waits(), count=3, seed=1)
    assert len(chosen) == 3 and left == 7
    again, left, _ = store.deal(held, phone="phone-a", rows=rows, now=NOW,
                                waits=deck.Waits(), count=30, seed=1)
    assert sorted(again) == sorted(set(ROWS) - set(chosen)) and left == 0


# ── a source switched (U1027) ────────────────────────────────────────────────

def _deal(held, rows, phone="phone-a", *, now=NOW, released=(), count=100):
    chosen, _left, _ = store.deal(held, phone=phone, rows={cid: {} for cid in rows}, now=now,
                                  waits=deck.Waits(), count=count, seed=1, released=released)
    return sorted(chosen)


def test_rows_let_go_at_a_switch_are_dealt_again_at_once_and_again_after_switching_back(held):
    assert _deal(held, ROWS) == sorted(ROWS)
    assert _deal(held, ROWS) == []
    assert _deal(held, ROWS, released=ROWS) == sorted(ROWS)
    assert _deal(held, ROWS) == []
    assert _deal(held, ROWS, released=ROWS) == sorted(ROWS)


def test_a_release_never_sent_leaves_the_fourteen_day_hold(held):
    _deal(held, ROWS)
    later = NOW + timedelta(days=14, seconds=-1)
    assert _deal(held, ROWS, now=later) == []
    assert _deal(held, ROWS, now=NOW + timedelta(days=14)) == sorted(ROWS)


def test_a_released_row_the_phone_answered_keeps_its_wait(held):
    _deal(held, ["101", "102"])
    _record(held, _answer("a", "skip", content_id="101"))
    assert _deal(held, ["101", "102"], released=["101", "102"]) == ["102"]
    assert _order(held, rows=["101"], now=NOW + timedelta(days=7)) == ["101"]


def test_a_released_row_whose_dislike_waits_is_still_never_dealt(held):
    _deal(held, ["101"], phone="phone-b")
    _record(held, _answer("a", "dislike", phone="phone-b"))
    assert _deal(held, ["101"], phone="phone-b", released=["101"]) == []


def test_a_release_naming_a_row_never_dealt_to_that_phone_changes_nothing(held):
    _deal(held, ["101"], phone="phone-b")
    _deal(held, ["102"])
    before = store.dealt(held)
    assert _deal(held, ["102"], released=["101", "999"]) == []
    assert store.dealt(held) == before
    assert _deal(held, ["101"], phone="phone-b") == []


def test_a_release_is_dropped_before_the_deal_is_recorded_in_one_transaction(held):
    _deal(held, ["101", "102"])
    assert _deal(held, ["101", "102"], released=["101"], count=1) == ["101"]
    after = {d.content_id: d.dealt_at for d in store.dealt(held) if d.phone == "phone-a"}
    assert set(after) == {"101", "102"}


# ── the settings ─────────────────────────────────────────────────────────────

def test_the_settings_default_to_the_cards_waits_and_refuse_a_day_below_one():
    held = config.SwipeConfig()
    assert (held.skip_days, held.like_days, held.favorite_days, held.dislike_kept_days,
            held.unanswered_days) == (7, 180, 365, 365, 14)
    assert config._validate_swipe({"swipe": {"skip_days": 0}})
    assert config._validate_swipe({"swipe": {"like_days": True}})
    assert config._validate_swipe({"swipe": {"skip_days": 3650}}) == []
    assert config._validate_swipe({"swipe": {"skip_days": 3651}})


# ── the verbs, on a disposable database built by the test ────────────────────

@pytest.fixture
def library(tmp_path, monkeypatch):
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from tests.test_rb_writer_db import _build_disposable_database, _row

    root = tmp_path / "library"
    (root / "db").mkdir(parents=True)
    (root / "Music").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    on_disk = config.from_dict(valid_data(root, profile={"name": "custom"},
                                          modules={"swipe": True}))
    on_disk = dataclasses.replace(on_disk, swipe=config.SwipeConfig(skip_days=3))
    config.save(on_disk)
    config.reset_cache()
    target = root / "disposable" / "master.db"
    _build_disposable_database(target)
    engine = create_engine(f"sqlite:///{target}")
    with Session(engine) as session:
        session.add(_row(tables.DjmdColor, ID="1", ColorCode=1, SortKey=1, Commnt="Pink"))
        session.add(_row(tables.DjmdContent, ID="3", Title="gone", rb_local_deleted=1))
        session.query(tables.DjmdContent).filter_by(ID="1").update({"ColorID": "1"})
        session.add(_row(tables.DjmdPlaylist, ID="20", Name="Crates", Attribute=1,
                         ParentID="root", Seq=1, rb_local_deleted=0))
        session.add(_row(tables.DjmdPlaylist, ID="21", Name="Warm", Attribute=0,
                         ParentID="20", Seq=1, rb_local_deleted=0))
        session.add(_row(tables.DjmdSongPlaylist, ID="31", PlaylistID="21", ContentID="2",
                         TrackNo=1, rb_local_deleted=0))
        session.add(_row(tables.DjmdSongPlaylist, ID="32", PlaylistID="21", ContentID="3",
                         TrackNo=2, rb_local_deleted=0))
        session.commit()
    engine.dispose()
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: False)
    monkeypatch.setattr(rb_writer, "rekordbox_agent_running", lambda: False)
    monkeypatch.setattr(rb_writer, "live_db_path", lambda cfg=None: target)
    yield on_disk
    config.reset_cache()


def _drive(argv):
    from cratekit import cli
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", *argv], stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


def test_playlists_gives_the_tree_with_live_counts(library):
    code, out, err = _drive(["swipe", "playlists"])
    assert code == int(ExitCode.OK), err or out
    items = json.loads(out)["data"]["items"]
    crates = next(item for item in items if item["id"] == "20")
    assert crates["kind"] == "folder" and crates["tracks"] is None
    assert crates["children"] == [{"id": "21", "name": "Warm", "kind": "playlist",
                                   "tracks": 1, "children": []}]
    # The verb keeps its tree short: only the service's route names members (U1045).
    assert "members" not in crates["children"][0]


def test_deal_gives_every_live_row_once_with_its_facts(library):
    code, out, err = _drive(["swipe", "deal", "phone-a", "--seed", "3"])
    assert code == int(ExitCode.OK), err or out
    data = json.loads(out)["data"]
    by_id = {item["content_id"]: item for item in data["items"]}
    assert sorted(by_id) == ["1", "2"] and data["unresolved"] == 0
    assert by_id["1"]["favorite"] is True and by_id["2"]["favorite"] is False
    assert by_id["1"]["title"] == "a track" and by_id["1"]["hand_vocals"] is None
    assert set(by_id["1"]) == {"content_id", "artist", "title", "genre", "location",
                               "vocals", "hand_vocals", "energy_band", "energy_split",
                               "hand_energy", "favorite", "added"}
    code, out, _err = _drive(["swipe", "deal", "phone-a"])
    assert json.loads(out)["data"]["items"] == []
    code, out, _err = _drive(["swipe", "deal", "phone-b", "--count", "1"])
    data = json.loads(out)["data"]
    assert len(data["items"]) == 1 and data["unresolved"] == 1


def _all_favorites(*rows: str, name: str = "All Favorites", playlist: str = "40") -> None:
    """A favourites home on the disposable library holding these rows live."""
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from tests.test_rb_writer_db import _row

    engine = create_engine(f"sqlite:///{rb_writer.live_db_path()}")
    with Session(engine) as session:
        session.add(_row(tables.DjmdPlaylist, ID=playlist, Name=name, Attribute=0,
                         ParentID="root", Seq=2, rb_local_deleted=0))
        for n, row in enumerate(rows):
            session.add(_row(tables.DjmdSongPlaylist, ID=f"{playlist}{n}", PlaylistID=playlist,
                             ContentID=row, TrackNo=n + 1, rb_local_deleted=0))
        session.commit()
    engine.dispose()


def _favourite_flags(phone: str = "phone-a") -> dict[str, bool]:
    code, out, err = _drive(["swipe", "deal", phone, "--seed", "3"])
    assert code == int(ExitCode.OK), err or out
    return {item["content_id"]: item["favorite"] for item in json.loads(out)["data"]["items"]}


def test_a_row_in_all_favorites_deals_as_a_favourite_beside_a_pink_one(library):
    """U1063. Row 1 is Pink, row 2 is in All Favorites: both deal as favourites."""
    _all_favorites("2")
    assert _favourite_flags() == {"1": True, "2": True}


def test_a_membership_marked_removed_names_no_favourite(library):
    """U1063. A row whose All Favorites membership rekordbox marked removed is no favourite."""
    _all_favorites("2")
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(rb_writer.live_db_path())) as conn:
        conn.execute("UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE PlaylistID = '40'")
        conn.commit()
    assert _favourite_flags() == {"1": True, "2": False}


def test_a_doubled_home_names_no_member_and_refuses_no_deal(library):
    """U1063. Two playlists named All Favorites resolve no home: only the Pink row is a
    favourite, and the deal is not refused."""
    _all_favorites("2")
    _all_favorites("2", playlist="41")
    assert _favourite_flags() == {"1": True, "2": False}


def test_an_unreadable_taxonomy_reads_favourites_by_colour_alone(library, monkeypatch):
    """U1063. The home is named by the taxonomy; with none readable the deal still deals."""
    from cratekit.core import active_taxonomy
    from cratekit.core.cause import refuse

    def unreadable(_cfg):
        raise refuse("config-unusable", "no taxonomy", origin=("test", "deck"))

    _all_favorites("2")
    monkeypatch.setattr(active_taxonomy, "load", unreadable)
    assert _favourite_flags() == {"1": True, "2": False}


def test_a_favourite_does_not_move_a_row_in_the_deal(library):
    """U1063. The flag is read beside the deal: one seed deals one order either way."""
    code, out, _err = _drive(["swipe", "deal", "phone-a", "--seed", "11"])
    before = [item["content_id"] for item in json.loads(out)["data"]["items"]]
    _all_favorites("2")
    code, out, _err = _drive(["swipe", "deal", "phone-b", "--seed", "11"])
    assert [item["content_id"] for item in json.loads(out)["data"]["items"]] == before


def test_a_playlist_deal_holds_only_its_live_rows(library):
    code, out, err = _drive(["swipe", "deal", "phone-a", "--playlist", "21"])
    assert code == int(ExitCode.OK), err or out
    assert [item["content_id"] for item in json.loads(out)["data"]["items"]] == ["2"]


@pytest.mark.parametrize("playlist", ["20", "99"])
def test_a_folder_or_an_unknown_id_refuses(library, playlist):
    code, out, _err = _drive(["swipe", "deal", "phone-a", "--playlist", playlist])
    assert code != int(ExitCode.OK)
    assert json.loads(out)["cause"]["reason"] == "swipe-playlist-unknown"


def test_deal_carries_the_hand_vocals_answer(library):
    with store.open_store(library) as opened:
        _record(opened, _answer("v", "vocals", content_id="2", value="no"))
    code, out, _err = _drive(["swipe", "deal", "phone-a", "--playlist", "21"])
    assert json.loads(out)["data"]["items"][0]["hand_vocals"] == "no"


def test_the_deal_verbs_open_the_database_only_through_a_read_only_copy():
    import ast
    from pathlib import Path

    from cratekit.swipe import deal_cli
    tree = ast.parse(Path(deal_cli.__file__).read_text())
    called = {node.attr for node in ast.walk(tree)
              if isinstance(node, ast.Attribute)
              and isinstance(node.value, ast.Name) and node.value.id == "rb_writer"}
    assert called == {"read_only_copy", "live_db_path", "playlist_kind", "node_removed"}


def test_the_settings_waits_reach_the_deal(library):
    # The fixture's settings hold a skip for 3 days, not the default 7.
    with store.open_store(library) as opened:
        _record(opened,
                _answer("a", "skip", content_id="1", at=datetime.now(timezone.utc) - timedelta(days=4)),
                _answer("b", "skip", content_id="2", at=datetime.now(timezone.utc) - timedelta(days=2)))
    code, out, err = _drive(["swipe", "deal", "phone-a"])
    assert code == int(ExitCode.OK), err or out
    assert [item["content_id"] for item in json.loads(out)["data"]["items"]] == ["1"]


def _set_location(library, content_id, location):
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    engine = create_engine(f"sqlite:///{rb_writer.live_db_path()}")
    with Session(engine) as session:
        session.query(tables.DjmdContent).filter_by(ID=content_id).update(
            {"FolderPath": location})
        session.commit()
    engine.dispose()


@pytest.mark.parametrize(("above", "said"), [(0, "yes"), (-1, "no")])
def test_the_model_vocals_answer_is_the_files_level_against_the_cut(
        library, monkeypatch, above, said):
    from cratekit.write.metadata_cli import vocal_cut

    track = library.library.root / "Music" / "a.flac"
    track.write_bytes(b"synthesized")
    _set_location(library, "2", str(track))
    cut = vocal_cut(library)
    from cratekit.write import metadata_cli

    monkeypatch.setattr(metadata_cli, "read_vocal_level", lambda path: (int(cut) + above, None))
    code, out, err = _drive(["swipe", "deal", "phone-a", "--playlist", "21"])
    assert code == int(ExitCode.OK), err or out
    assert json.loads(out)["data"]["items"][0]["vocals"] == said


def test_a_location_that_will_not_decode_answers_no_vocals_reading(library):
    _set_location(library, "2", "file://nas/Music/x.flac")
    code, out, err = _drive(["swipe", "deal", "phone-a", "--playlist", "21"])
    assert code == int(ExitCode.OK), err or out
    assert json.loads(out)["data"]["items"][0]["vocals"] is None


def test_a_removed_playlist_is_not_listed_and_not_dealt_from(library):
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    engine = create_engine(f"sqlite:///{rb_writer.live_db_path()}")
    with Session(engine) as session:
        session.query(tables.DjmdPlaylist).filter_by(ID="21").update({"rb_local_deleted": 1})
        session.commit()
    engine.dispose()
    code, out, _err = _drive(["swipe", "playlists"])
    crates = next(i for i in json.loads(out)["data"]["items"] if i["id"] == "20")
    assert crates["children"] == []
    code, out, _err = _drive(["swipe", "deal", "phone-a", "--playlist", "21"])
    assert json.loads(out)["cause"]["reason"] == "swipe-playlist-unknown"


# ── U1046: the deal by the day added ─────────────────────────────────────────

ADDED = {"101": "2026-03-01", "102": "2026-01-15", "103": "2026-03-01", "104": "2025-12-31",
         "105": "2026-02-10", "106": "2026-03-01"}


@pytest.mark.parametrize(("sort", "dated"), [
    (deck.NEWEST, ["101", "103", "106", "105", "102", "104"]),
    (deck.OLDEST, ["104", "102", "105", "101", "103", "106"]),
])
def test_a_deal_by_day_added_runs_in_date_order_ties_by_row_and_no_day_last(held, sort, dated):
    rows = [str(n) for n in range(101, 109)]
    for seed in (0, 7):
        assert _order(held, rows=rows, sort=sort, added=ADDED, seed=seed) == [*dated, "107", "108"]


def test_rows_with_no_day_keep_row_id_order_in_number_order():
    assert deck.by_day(["20", "3", "100"], {}, newest=True) == ["3", "20", "100"]
    assert deck.by_day(["20", "3"], {"20": "2026-01-01"}, newest=False) == ["20", "3"]


def test_by_day_added_never_judged_rows_still_lead_and_lapsed_follow_in_date_order(held):
    _record(held, _answer("a", "skip", content_id="101", at=NOW - timedelta(days=30)),
            _answer("b", "skip", content_id="104", at=NOW - timedelta(days=60)),
            _answer("c", "skip", content_id="105", at=NOW - timedelta(days=1)))
    rows = ["101", "102", "103", "104", "105"]
    assert _order(held, rows=rows, sort=deck.NEWEST, added=ADDED) == ["103", "102", "101", "104"]
    assert _order(held, rows=rows, sort=deck.OLDEST, added=ADDED) == ["102", "103", "104", "101"]


def test_the_shuffle_is_unchanged_by_the_days_and_is_the_default(held):
    plain = _order(held, seed=5)
    assert _order(held, seed=5, sort=deck.SHUFFLE, added=ADDED) == plain
    assert plain != sorted(plain)


def test_an_unknown_order_is_refused(held):
    with pytest.raises(ValueError, match="newest"):
        _order(held, sort="random")


def _set_added(content_id, day):
    """The disposable database's day added for one row; an empty day clears the
    creation time too, so the row has no day at all."""
    import sqlite3

    with sqlite3.connect(rb_writer.live_db_path()) as conn:
        conn.execute("UPDATE djmdContent SET StockDate = ? WHERE ID = ?", (day, content_id))
        if not day:
            conn.execute("UPDATE djmdContent SET created_at = NULL WHERE ID = ?", (content_id,))
    conn.close()


@pytest.mark.parametrize(("order", "ids"), [("newest", ["2", "1"]), ("oldest", ["1", "2"])])
def test_the_deal_verb_deals_by_day_added_and_carries_the_day(library, order, ids):
    _set_added("1", "2025-06-01")
    _set_added("2", "2026-02-03")
    code, out, err = _drive(["swipe", "deal", "phone-a", "--order", order])
    assert code == int(ExitCode.OK), err or out
    items = json.loads(out)["data"]["items"]
    assert [item["content_id"] for item in items] == ids
    assert {item["content_id"]: item["added"] for item in items} == {
        "1": "2025-06-01", "2": "2026-02-03"}


def test_a_row_with_no_day_added_is_dealt_last_with_a_null_day(library):
    _set_added("1", "")
    _set_added("2", "2026-02-03")
    for order in ("newest", "oldest"):
        code, out, err = _drive(["swipe", "deal", f"phone-{order}", "--order", order])
        assert code == int(ExitCode.OK), err or out
        items = json.loads(out)["data"]["items"]
        assert [(item["content_id"], item["added"]) for item in items] == [
            ("2", "2026-02-03"), ("1", None)]


def test_the_deal_verb_refuses_an_unknown_order(library):
    code, _out, _err = _drive(["swipe", "deal", "phone-a", "--order", "random"])
    assert code != int(ExitCode.OK)


def test_rows_of_one_day_are_dealt_in_row_id_number_order(held):
    """A row id of fewer digits is the earlier row: text order would put 20 after 100."""
    days = {"20": "2026-03-01", "100": "2026-03-01", "3": "2026-03-01", "7": "2026-01-01"}
    for sort, ids in ((deck.NEWEST, ["3", "20", "100", "7"]), (deck.OLDEST, ["7", "3", "20", "100"])):
        assert _order(held, rows=list(days), sort=sort, added=days) == ids


# ── several phones on one library (U1058) ────────────────────────────────────

def _dealt_to(held, phone, rows, *, count, now=NOW, seed=1):
    chosen, _left, _ = store.deal(held, phone=phone, rows={cid: {} for cid in rows}, now=now,
                                  waits=deck.Waits(), count=count, seed=seed)
    return chosen


def test_two_phones_dealt_in_turn_get_disjoint_deals_until_the_library_runs_out(held):
    first = _dealt_to(held, "phone-a", ROWS, count=4)
    second = _dealt_to(held, "phone-b", ROWS, count=4)
    assert not set(first) & set(second)
    third = _dealt_to(held, "phone-a", ROWS, count=2)
    assert not set(third) & (set(first) | set(second))
    assert len(set(first) | set(second) | set(third)) == 10
    # The library ran out: the other phone's held rows are dealt last, never withheld.
    last = _dealt_to(held, "phone-b", ROWS, count=10)
    assert sorted(last) == sorted(set(first) | set(third))


def test_a_pack_filled_on_one_phone_is_dealt_last_to_another(held):
    packed = _dealt_to(held, "phone-a", ROWS, count=6)
    order = _order(held, "phone-b")
    assert set(order[:4]) == set(ROWS) - set(packed)
    assert set(order[4:]) == set(packed)
    # Answered on the phone that packed them, they are held no longer.
    _record(held, *(_answer(f"s{cid}", "skip", phone="phone-a", content_id=cid,
                            at=NOW - timedelta(days=30)) for cid in packed))
    assert len(_order(held, "phone-b")) == 10


def test_a_row_another_phone_answered_inside_its_wait_is_dealt_after_unanswered_and_lapsed(held):
    _record(held, _answer("a", "like", phone="phone-a", content_id="101"),
            _answer("b", "skip", phone="phone-b", content_id="102", at=NOW - timedelta(days=30)))
    order = _order(held, "phone-b", rows=["101", "102", "103"])
    assert order == ["103", "102", "101"]
    # Its wait lapsed: the like no longer puts the row after the others.
    later = _order(held, "phone-b", rows=["101", "102", "103"], now=NOW + timedelta(days=180))
    assert set(later[:2]) == {"101", "103"} and later[2] == "102"


def test_a_held_row_is_dealt_after_one_another_phone_answered(held):
    _dealt_to(held, "phone-a", ["101"], count=1)
    _record(held, _answer("a", "like", phone="phone-c", content_id="102"))
    assert _order(held, "phone-b", rows=["101", "102", "103"]) == ["103", "102", "101"]


def test_one_phone_alone_gets_the_same_order_as_before_for_a_fixed_seed(held):
    _record(held, _answer("a", "skip", content_id="101", at=NOW - timedelta(days=30)),
            _answer("b", "like", content_id="102"))
    _dealt_to(held, "phone-a", ["103", "104"], count=2, now=NOW - timedelta(days=20))
    for sort in deck.ORDERS:
        for seed in (1, 7, 99):
            alone = _order(held, rows=ROWS, seed=seed, sort=sort)
            assert alone == _before(held, seed=seed, sort=sort)


def _before(held, *, seed, sort):
    """The one phone order as it was before U1058, written out: never judged rows by the
    seed's shuffle or by day, then lapsed waits, the longest lapsed first."""
    import random

    history = store.history(held)
    mine = answers.latest(r for r in history if r.answer.phone == "phone-a")
    fresh, lapsed = [], []
    for cid in sorted(ROWS):
        own = mine.get(cid)
        if own is None or own.swipe is None:
            fresh.append(cid)
            continue
        until = deck.instant(own.swipe.answer.phone_time) + timedelta(
            days=deck.Waits().days(own.swipe.answer.kind))
        if NOW >= until:
            lapsed.append((until, cid))
    later = [cid for _until, cid in sorted(lapsed)]
    if sort == deck.SHUFFLE:
        random.Random(seed).shuffle(fresh)
        return fresh + later
    return deck.by_day(fresh, {}, newest=sort == deck.NEWEST) + deck.by_day(later, {}, newest=sort == deck.NEWEST)


def test_a_revoked_phones_held_deals_and_answers_stop_counting(held):
    from cratekit.swipe import phones

    code, _ = phones.new_code(held, NOW)
    gone, _token = phones.exchange(held, code, "Old phone", NOW)
    _dealt_to(held, gone, ["101"], count=1)
    _record(held, _answer("a", "like", phone=gone, content_id="102"))
    assert _order(held, "phone-b", rows=["101", "102", "103"]) == ["103", "102", "101"]
    phones.revoke(held, gone, NOW)
    rows = _dealt_to(held, "phone-b", ["101", "102", "103"], count=3, seed=5)
    assert rows == deck.order(["101", "102", "103"], (), (), phone="phone-b", now=NOW, seed=5)
    assert gone not in store.holding(held.conn, now=NOW, waits=deck.Waits())


def test_holding_names_each_phones_unanswered_unexpired_deals(held):
    _dealt_to(held, "phone-a", ["101", "102"], count=2)
    _dealt_to(held, "phone-b", ["103"], count=1, now=NOW - timedelta(days=14))
    _record(held, _answer("a", "skip", phone="phone-a", content_id="101"))
    found = deck.holding(store.history(held), store.dealt(held), now=NOW)
    assert found == {"phone-a": frozenset({"102"})}


def test_a_row_held_by_one_phone_and_answered_on_another_is_dealt_last(held):
    """Held outranks answered elsewhere: the row another phone still holds comes last."""
    _dealt_to(held, "phone-a", ["101"], count=1)
    _record(held, _answer("a", "like", phone="phone-c", content_id="101"),
            _answer("b", "like", phone="phone-c", content_id="102"))
    for seed in range(8):
        assert _order(held, "phone-b", rows=["101", "102", "103"], seed=seed) == ["103", "102", "101"]
