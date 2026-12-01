"""U1000: a genre chosen on the phone is written by ``tag set``'s engine in the same ``swipe apply`` pass.

Driven on U992's disposable database with the routing tree cut over, the rows
given a genre carrying real containers, behind the one gate the removals and the
favourites use. D1 applies."""

from __future__ import annotations

import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from cratekit.adopt import genre_moves
from cratekit.core import tags
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, genres, plan, store
from tests._containers import synth_container
from tests.cli_drive import drive
from tests.test_genre_favorites import AFRO, DECLARED, DEEP, FAVORITES, _closed
from tests.test_swipe_apply import VERB, _answer, _database, _file, _gated, _rows, _sized, _states
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_favourites import _live
from tests.test_swipe_plan import _hand_made
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

APPLIED = (str(answers.State.APPLIED), "")

#: A second genre the shipped taxonomy declares exactly.
TECH = DECLARED.bucket("tech_house")
WAITING = str(answers.State.WAITING)


@pytest.fixture(scope="module")
def silence(tmp_path_factory) -> Path:
    return synth_container(tmp_path_factory.mktemp("silence"), ".flac")


def _prepare(tree, db, cfg, silence, *, favourites: bool = False, yours: bool = False):
    """Rows 1 to 3 in Deep House's Med, each file a real container carrying Deep House; with
    ``favourites``, row 3 already in All Favorites and Deep House's Favorites."""
    tree.playlist(DEEP, "Med", "1", "2", "3")
    if favourites:
        tree.playlist(DEEP, FAVORITES.display, "3")
        tree.source("3")
    if yours:
        _hand_made(db, "Warmup", "2")
    genre = db.add_genre(DEEP.display)
    for row in ("1", "2", "3"):
        shutil.copyfile(silence, _file(cfg, row))
        assert tags.write_genre(_file(cfg, row), DEEP.display)
        db.get_content(ID=row).GenreID = genre.ID
    db.session.commit()
    _closed(db)
    _sized(cfg)
    return cfg


@pytest.fixture
def home(tree, db, on, silence):
    return _prepare(tree, db, on, silence)


@pytest.fixture
def favoured(tree, db, on, silence):
    return _prepare(tree, db, on, silence, favourites=True)


@pytest.fixture
def kept(tree, db, on, silence):
    """Row 2 also in a playlist a person made, so a dislike of it is kept."""
    return _prepare(tree, db, on, silence, yours=True)


def _record(tmp_path, cfg, *rows: tuple[str, str, str]) -> None:
    """Each ``(row, kind, value)`` as one phone sent it, in one batch."""
    path = tmp_path / "batch.json"
    path.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [
        {"phone": "phone-a", "id": f"g{index}", "content_id": row, "artist": "",
         "title": f"track {row}", "location": f"{cfg.library.root}/Music/track {row}.flac",
         "kind": kind, "value": value, "phone_time": f"2026-11-20T10:00:{index:02d}Z"}
        for index, (row, kind, value) in enumerate(rows)
    ]}), encoding="utf-8")
    code, out = drive(["swipe", "record", str(path)])
    assert code == int(ExitCode.OK), out


def _genre(cfg, row: str) -> str | None:
    return tags.read_tag(_file(cfg, row), "genre")


def _row_genre(cfg, row: str) -> str:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        found = conn.execute(
            "SELECT g.Name FROM djmdContent c LEFT JOIN djmdGenre g ON g.ID = c.GenreID WHERE c.ID = ?",
            (row,),
        ).fetchone()
    return str(found[0] or "")


def _genre_states(cfg) -> dict[str, tuple[str, str]]:
    with store.open_store(cfg) as held:
        return {
            one.answer.content_id: (str(one.state), one.reason)
            for one in store.history(held) if one.answer.kind is answers.Kind.GENRE
        }


def test_two_rows_to_two_genres_are_one_plan_one_gate_and_land_on_file_and_row(home, tmp_path, offline):
    cfg = home
    _record(tmp_path, cfg, ("1", "genre", AFRO.display), ("2", "genre", TECH.display))

    refused = _gated()

    shown = refused["cause"]["detail"]["shown"]
    assert len(shown["genres"]) == 2, shown
    items = {item["content_id"]: item for item in shown["items"]}
    assert (items["1"]["action"], items["1"]["chosen"]) == (genres.GENRE, AFRO.display)
    assert (items["2"]["action"], items["2"]["chosen"]) == (genres.GENRE, TECH.display)
    assert shown["rehearsal"]["rehearsed"] is True
    assert shown["rehearsal"]["genres compared, not written there"] == 2
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert out["data"]["digest"] == shown["digest"]
    assert out["data"]["totals"][genres.GENRE] == 2
    assert (_genre(cfg, "1"), _row_genre(cfg, "1")) == (AFRO.display, AFRO.display)
    assert (_genre(cfg, "2"), _row_genre(cfg, "2")) == (TECH.display, TECH.display)
    assert (_genre(cfg, "3"), _row_genre(cfg, "3")) == (DEEP.display, DEEP.display)
    assert _genre_states(cfg) == {"1": APPLIED, "2": APPLIED}
    assert any(
        "2 genre(s) chosen applied, 2 file(s) and 2 row(s) written" in one["message"]
        for one in out["warnings"]
    ), out
    # The move out of the old genre folder is recorded, as tag set records it, for adopt move.
    assert genre_moves.read(cfg) == {"1": frozenset({DEEP.id}), "2": frozenset({DEEP.id})}


def test_a_verified_answer_alone_makes_no_pass_and_writes_nothing(home, tmp_path, offline):
    cfg = home
    _record(tmp_path, cfg, ("1", "genre", answers.GENRE_VERIFIED))
    before = _database(cfg), _file(cfg, "1").read_bytes()

    code, out = drive(VERB)

    assert code == int(ExitCode.OK), out
    assert out["outcome"] == "no_op"
    assert (_database(cfg), _file(cfg, "1").read_bytes()) == before
    assert _genre_states(cfg) == {"1": (WAITING, "")}


def test_a_file_out_of_reach_leaves_the_genre_waiting_and_a_favourite_still_lands(
    favoured, tmp_path, offline
):
    cfg = favoured
    _record(tmp_path, cfg, ("1", "genre", AFRO.display), ("2", "favorite", ""),
            ("3", "genre", answers.GENRE_VERIFIED))
    _file(cfg, "1").unlink()

    refused = _gated()

    items = {item["content_id"]: item for item in refused["cause"]["detail"]["shown"]["items"]
             if item["arrival"] != 2}
    assert items["1"]["action"] == plan.LEFT and items["1"]["why"].startswith(genres.UNREADABLE)
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert _live(cfg, "2026-11") == {"2"}
    assert _row_genre(cfg, "1") == DEEP.display
    assert _states(cfg)["2"] == APPLIED
    assert _genre_states(cfg) == {
        "1": (WAITING, ""), "3": (str(answers.State.NO_EFFECT), genres.VERIFIED)
    }


def test_a_disliked_rows_genre_is_no_effect_and_the_row_is_removed(home, tmp_path, offline):
    cfg = home
    _record(tmp_path, cfg, ("1", "dislike", ""), ("1", "genre", AFRO.display),
            ("2", "genre", AFRO.display))

    refused = _gated()

    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert "1" not in _rows(cfg)
    assert _genre_states(cfg) == {
        "1": (str(answers.State.NO_EFFECT), genres.DISLIKED), "2": APPLIED
    }
    assert _row_genre(cfg, "2") == AFRO.display


def test_a_genre_the_taxonomy_dropped_is_kept_with_that_reason(home, tmp_path, offline, monkeypatch):
    cfg = home
    _record(tmp_path, cfg, ("1", "genre", AFRO.display), ("2", "genre", TECH.display))
    monkeypatch.setattr(
        genres.suggest, "suggestable", lambda declared, word: word != AFRO.display
    )

    code, out = _answer(_gated())

    assert code == int(ExitCode.OK), out
    assert _genre_states(cfg) == {
        "1": (str(answers.State.KEPT), genres.UNDECLARED), "2": APPLIED
    }
    assert _row_genre(cfg, "1") == DEEP.display and _genre(cfg, "1") == DEEP.display


def test_a_refusal_of_tag_sets_stops_the_pass_before_any_row_leaves(home, tmp_path, offline, monkeypatch):
    cfg = home
    _record(tmp_path, cfg, ("2", "dislike", ""), ("1", "genre", AFRO.display))
    refused = _gated()

    def wrong(written):
        raise refuse("internal-error", "a row given its genre does not read back with it")

    monkeypatch.setattr(genres.genre_set, "assert_read_back", wrong)
    code, out = _answer(refused)

    assert code != int(ExitCode.OK), out
    assert "2" in _rows(cfg) and _file(cfg, "2").exists()
    assert _states(cfg) == {"2": (WAITING, ""), "1": (WAITING, "")}


def test_a_dislike_kept_by_a_playlist_of_yours_does_not_hold_the_genre_back(kept, tmp_path, offline):
    cfg = kept
    _record(tmp_path, cfg, ("2", "dislike", ""), ("2", "genre", AFRO.display),
            ("1", "genre", TECH.display))

    code, out = _answer(_gated())

    assert code == int(ExitCode.OK), out
    assert "2" in _rows(cfg)
    assert (_genre(cfg, "2"), _row_genre(cfg, "2")) == (AFRO.display, AFRO.display)
    assert _genre_states(cfg) == {"2": APPLIED, "1": APPLIED}
    with store.open_store(cfg) as held:
        (dislike,) = [one for one in store.history(held) if one.answer.kind is answers.Kind.DISLIKE]
    assert dislike.state is answers.State.KEPT


def test_a_genre_chosen_after_the_gate_refuses_the_pass_and_writes_nothing(home, tmp_path, offline):
    cfg = home
    _record(tmp_path, cfg, ("1", "genre", AFRO.display))
    refused = _gated()
    path = tmp_path / "later.json"
    path.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [
        {"phone": "phone-b", "id": "later", "content_id": "2", "artist": "", "title": "track 2",
         "location": f"{cfg.library.root}/Music/track 2.flac", "kind": "genre",
         "value": TECH.display, "phone_time": "2026-11-21T10:00:00Z"}
    ]}), encoding="utf-8")
    assert drive(["swipe", "record", str(path)])[0] == int(ExitCode.OK)
    before = _database(cfg), _file(cfg, "1").read_bytes(), _file(cfg, "2").read_bytes()

    code, out = _answer(refused)

    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "decision-stale", out
    assert (_database(cfg), _file(cfg, "1").read_bytes(), _file(cfg, "2").read_bytes()) == before
    assert _genre_states(cfg) == {"1": (WAITING, ""), "2": (WAITING, "")}


def test_a_file_already_carrying_the_genre_is_not_counted_as_written(home, tmp_path, offline):
    cfg = home
    # CARRYING IT AS A GENRE A PERSON SET (U1025), so its file is not written.
    assert tags.write_tags(_file(cfg, "1"), {"genre": AFRO.display, "genrehand": "2026-11-30"})
    _sized(cfg)
    _record(tmp_path, cfg, ("1", "genre", AFRO.display), ("2", "genre", TECH.display))

    code, out = _answer(_gated())

    assert code == int(ExitCode.OK), out
    assert (_row_genre(cfg, "1"), _row_genre(cfg, "2")) == (AFRO.display, TECH.display)
    assert any(
        "2 genre(s) chosen applied, 1 file(s) and 2 row(s) written" in one["message"]
        for one in out["warnings"]
    ), out
