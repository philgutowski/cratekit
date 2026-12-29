"""U1229: a deal on a large library reads its rows in one statement and looks for few files.

The rows, artists, genres and clips are made up here (D1). The old way of
reading, a mapped row and its linked names one at a time, is kept below so the
new one is held to it over many made up libraries.
"""

from __future__ import annotations

import json
import random
import shutil
import sqlite3
import threading
from contextlib import closing
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from cratekit.core import rb_writer
from cratekit.favorites import colour
from cratekit.swipe import clips, deal_cli, deck, service, store
from cratekit.write import trees
from tests.test_swipe_deck import NOW, library  # noqa: F401 - the disposable library
from tests.test_swipe_deck import held as held  # noqa: PLC0414
from tests.test_swipe_service import API, _get, _pair
from tests.test_swipe_service import served as served  # noqa: PLC0414

TODAY = date(2026, 12, 3)


def _fill(rows, artists=(), genres=()) -> None:
    """Put made up rows into the disposable library, each a copy of row 1 with its own
    values, and the artists and genres they name."""
    with closing(sqlite3.connect(rb_writer.live_db_path())) as conn, conn:
        def put(table: str, made) -> None:
            names = [one[1] for one in conn.execute(f"PRAGMA table_info({table})")]
            seed = conn.execute("SELECT * FROM djmdContent WHERE ID = '1'").fetchone()
            base = dict(zip([one[1] for one in conn.execute("PRAGMA table_info(djmdContent)")], seed, strict=True))
            conn.executemany(
                f"INSERT OR REPLACE INTO {table} VALUES ({', '.join('?' for _ in names)})",  # noqa: S608
                [[{"created_at": base["created_at"], "updated_at": base["updated_at"], "rb_local_deleted": 0,
                   **(base if table == "djmdContent" else {}), "ColorID": None, **one}.get(name)
                  for name in names] for one in made],
            )

        put("djmdArtist", artists)
        put("djmdGenre", genres)
        put("djmdContent", rows)


def _plain(count: int, artists: int) -> None:
    _fill(
        [{"ID": str(1000 + n), "Title": f"track {n}", "ArtistID": str(n % artists), "GenreID": str(n % 40),
          "FolderPath": f"/made up/{n}.flac", "StockDate": f"2026-{n % 12 + 1:02d}-{n % 28 + 1:02d}"}
         for n in range(count)],
        [{"ID": str(n), "Name": f"artist {n}"} for n in range(artists)],
        [{"ID": str(n), "Name": f"genre {n}"} for n in range(40)],
    )


@pytest.fixture
def statements():
    """Every statement the database is asked while the test runs."""
    seen: list[str] = []

    def saw(_conn, _cursor, statement, *_rest):
        seen.append(statement)

    event.listen(Engine, "before_cursor_execute", saw)
    yield seen
    event.remove(Engine, "before_cursor_execute", saw)


# ── one statement ────────────────────────────────────────────────────────────

def test_a_deal_of_twenty_thousand_rows_asks_the_database_what_a_deal_of_two_does(
        library, statements):  # noqa: F811 - the fixture imported above
    deal_cli.deal_items(library, "phone-a", count=6, playlist=None, seed=1)
    small = list(statements)
    statements.clear()
    _plain(20_000, artists=7_000)
    items, left = deal_cli.deal_items(library, "phone-b", count=6, playlist=None, seed=1)
    assert len(items) == 6 and left == 20_002 - 6
    assert len(statements) == len(small)
    assert sum("djmdArtist" in one for one in statements) == 1
    assert sum("djmdGenre" in one for one in statements) == 1


def _one_at_a_time(db):
    """The rows as they were read before U1229: mapped, their names asked one by one."""
    return {str(row.ID): row for row in db.get_content() if not trees.soft_delete_marker(row)}


def _colours_read_apart(new):
    def favourites(db, declared, live=None):
        return frozenset(colour.favourite_content_ids(db)) | (new(db, declared, {}) if declared else frozenset())
    return favourites


def _made_up(rng: random.Random) -> None:
    """One made up library: names missing, linked to nothing or marked removed, days
    missing or unreadable, creation times either side of midnight, colours and removed rows."""
    artists = [{"ID": str(n), "Name": rng.choice([f"artist {n}", "", None]),
                "rb_local_deleted": int(rng.random() < 0.2)} for n in range(8)]
    genres = [{"ID": str(n), "Name": f"genre {n}", "rb_local_deleted": int(rng.random() < 0.2)}
              for n in range(4)]
    rows = [{
        "ID": str(100 + n), "Title": rng.choice([f"track {n}", "", None]),
        "ArtistID": rng.choice([*map(str, range(8)), "", None, "404"]),
        "GenreID": rng.choice([*map(str, range(4)), "", None]),
        "FolderPath": rng.choice([f"/made up/{n}.flac", None]),
        "StockDate": rng.choice(["2026-11-20", "2025-01-02", "2026-11-03 10:00", "", None, "soon"]),
        "created_at": rng.choice(["2026-11-10 23:30:00.000 +00:00", "2026-11-03 00:30:00.000 +00:00",
                                  "2024-02-01 12:00:00.000 +00:00", None]),
        "ColorID": rng.choice(["1", "2", "", None]),
        "rb_local_deleted": int(rng.random() < 0.2),
    } for n in range(rng.randrange(1, 30))]
    with closing(sqlite3.connect(rb_writer.live_db_path())) as conn, conn:
        conn.execute("DELETE FROM djmdContent WHERE ID NOT IN ('1', '2', '3')")
    _fill(rows, artists, genres)


def test_the_tracks_dealt_and_what_is_said_of_them_are_the_ones_dealt_before(library, monkeypatch):  # noqa: F811 - the fixture imported above
    new, apart = deal_cli._live_rows, _colours_read_apart(deal_cli.favourites)
    whole = deal_cli.favourites
    asked = [(None, None, None), (None, None, "newest"), (None, None, "oldest"), ("21", None, None),
             (None, "new", None), (None, "new", "oldest")]
    dealt = 0
    for number in range(40):
        rng = random.Random(number)
        _made_up(rng)
        playlist, source, order = asked[number % len(asked)]
        count = rng.randrange(1, 12)
        answers = []
        for rows, favourites in ((_one_at_a_time, apart), (new, whole)):
            shutil.rmtree(store.store_path(library).parent, ignore_errors=True)
            monkeypatch.setattr(deal_cli, "_live_rows", rows)
            monkeypatch.setattr(deal_cli, "favourites", favourites)
            answers.append(deal_cli.deal_items(
                library, "phone-a", count=count, playlist=playlist, seed=number, order=order,
                source=source, today=TODAY))
        assert answers[0] == answers[1], f"library {number}"
        dealt += len(answers[1][0])
    assert dealt > 100


# ── the files ────────────────────────────────────────────────────────────────

def test_a_file_is_looked_for_only_until_the_deal_is_full(held):
    asked = []
    rows = [str(n) for n in range(100, 200)]
    items, left, _standing = store.deal(
        held, phone="phone-a", rows=rows, now=NOW, waits=deck.Waits(), count=6, seed=4,
        present=lambda row: not asked.append(row))
    assert asked == items and len(items) == 6 and left == 94


def test_a_row_whose_file_is_missing_is_passed_over_never_recorded_and_another_taken(held):
    rows = [str(n) for n in range(100, 120)]
    gone = set(rows[::2])
    items, left, _standing = store.deal(
        held, phone="phone-a", rows=rows, now=NOW, waits=deck.Waits(), count=10, seed=4,
        present=lambda row: row not in gone)
    assert sorted(items) == rows[1::2] and left == 0
    assert {one.content_id for one in store.dealt(held)} == set(items)


def test_fewer_tracks_than_a_deal_are_all_dealt_and_none_is_said_to_be_left(held):
    items, left, _standing = store.deal(
        held, phone="phone-a", rows=["100", "101", "102"], now=NOW, waits=deck.Waits(), count=6,
        seed=4, present=lambda row: row != "101")
    assert sorted(items) == ["100", "102"] and left == 0


def _clips(app, rows, *, missing=()) -> None:
    index = {row: {"clip": f"{row}.m4a", "cover": None} for row in rows}
    for row in rows:
        if row not in missing:
            (app.folder / f"{row}.m4a").write_bytes(b"clip")
    clips.write_index(app.folder, index)


def test_the_service_looks_for_the_files_of_the_tracks_it_sends_alone(served, monkeypatch):
    _plain(400, artists=10)
    rows = [str(1000 + n) for n in range(400)]
    _clips(served, rows)
    _phone, token = _pair(served)
    looked = []
    found = service.cached
    monkeypatch.setattr(service, "cached", lambda folder, row, which, index=None: (
        looked.append((row, which)), found(folder, row, which, index))[1])
    reply = _get(served, f"{API}/deal?count=6", token).json()
    sent = [one["content_id"] for one in reply["tracks"]]
    assert len(sent) == 6 and reply["left"] == 394
    assert sorted(looked) == sorted((row, which) for row in sent for which in ("clip", "cover"))


def test_the_service_deals_a_full_deal_past_the_missing_files_in_order(served):
    _plain(40, artists=10)
    rows = [str(1000 + n) for n in range(40)]
    _clips(served, rows, missing=set(rows[:30]))
    _phone, token = _pair(served)
    reply = _get(served, f"{API}/deal?count=6&order=newest", token).json()
    days = [(one["added"], one["content_id"]) for one in reply["tracks"]]
    assert len(days) == 6 and {row for _day, row in days} <= set(rows[30:])
    assert [day for day, _row in days] == sorted((day for day, _row in days), reverse=True)


# ── how many at once ─────────────────────────────────────────────────────────

@pytest.fixture
def held_deals(served, monkeypatch):
    """The service with each deal held inside until it is let go: how many are inside,
    the deals asked, and the way to let them go."""
    inside, go = threading.Semaphore(0), threading.Event()
    asked: list[str] = []

    def dealing(_cfg, phone, **_more):
        asked.append(phone)
        inside.release()
        assert go.wait(10)
        return [], 0

    monkeypatch.setattr(deal_cli, "deal_items", dealing)
    yield served, inside, go, asked
    go.set()


def _ask(app, token, replies: list) -> threading.Thread:
    one = threading.Thread(target=lambda: replies.append(_get(app, f"{API}/deal", token)))
    one.start()
    return one


def test_a_third_deal_is_told_to_try_again_and_one_after_a_place_frees_is_dealt(held_deals, monkeypatch):
    app, inside, go, asked = held_deals
    monkeypatch.setattr(service, "DEAL_WAIT_SECONDS", 0.05)
    _phone, token = _pair(app)
    replies: list = []
    two = [_ask(app, token, replies) for _ in range(2)]
    assert inside.acquire(timeout=10) and inside.acquire(timeout=10)
    third = _get(app, f"{API}/deal?released=1", token)
    assert third.status == 503 and len(asked) == 2
    error = json.loads(third.body)["error"]
    # The shape today's page reads: a code, and words it shows before it asks again.
    assert error["code"] == "swipe-deal-busy" and "try again" in error["message"]
    go.set()
    for one in two:
        one.join(10)
    assert [one.status for one in replies] == [200, 200]
    assert _get(app, f"{API}/deal", token).status == 200


def test_a_third_deal_takes_the_first_place_that_frees(held_deals, monkeypatch):
    app, inside, go, _asked = held_deals
    monkeypatch.setattr(service, "DEAL_WAIT_SECONDS", 10)
    _phone, token = _pair(app)
    replies: list = []
    three = [_ask(app, token, replies) for _ in range(3)]
    assert inside.acquire(timeout=10) and inside.acquire(timeout=10)
    # Two are inside and the third is not, until one of them ends.
    assert not inside.acquire(timeout=0.2)
    go.set()
    assert inside.acquire(timeout=10)
    for one in three:
        one.join(10)
    assert [one.status for one in replies] == [200, 200, 200]


def test_a_deal_that_fails_lets_its_place_go(served, monkeypatch):
    monkeypatch.setattr(service, "DEAL_WAIT_SECONDS", 0.05)
    _phone, token = _pair(served)
    real = deal_cli.deal_items

    def broken(*_args, **_more):
        raise RuntimeError("made up")

    monkeypatch.setattr(deal_cli, "deal_items", broken)
    assert [_get(served, f"{API}/deal", token).status for _ in range(3)] == [500, 500, 500]
    monkeypatch.setattr(deal_cli, "deal_items", real)
    assert _get(served, f"{API}/deal", token).status == 200


def test_the_contract_names_the_busy_deal():
    contract = json.loads((Path(service.__file__).parent / "web" / "contract.json").read_text())
    assert service.DEAL_BUSY in contract["routes"]["deal"]["refusals"]["503"]
