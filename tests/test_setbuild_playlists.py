"""U1143: ``crate setbuild --from-playlist`` orders a set from named playlists to a
target length, continuing a playlist already begun.

The order is pure (``cratekit.setbuilder.order``) and is driven here on made up
pools; the command is driven on a disposable database with made up playlist and
track names, and the database reads byte for byte the same after every run. D1
applies: nothing here writes a tempo, a BPM or a grid."""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest

from cratekit.core import config, rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.setbuilder import order, playlists
from cratekit.write import playlist_add
from tests.cli_drive import drive
from tests.test_config import valid_data
from tests.test_genre_favorites import _closed
from tests.test_genre_favorites import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_genre_favorites import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_genre_favorites import db as db  # noqa: PLC0414
from tests.test_genre_favorites import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_genre_favorites import library as library  # noqa: PLC0414
from tests.test_rebuild import RECORDED_APP_VERSION

VERB = ["setbuild"]
BEGUN = "Sets / Begun"
DEEP = "Crates / Deep Pool"
PEAK = "Crates / Peak Pool"


@pytest.fixture
def cfg(library, monkeypatch):
    """The disposable library's configuration, on the full profile, so setbuild is on."""
    resolved = config.from_dict(valid_data(
        library, profile={"name": "full"},
        rekordbox={"pinned_app_version": RECORDED_APP_VERSION, "validated_on": "2026-08-01"},
    ))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: resolved)
    monkeypatch.setattr(rb_writer, "read_installed_app_version", lambda **_: RECORDED_APP_VERSION)
    return resolved


def _track(row: str, key: str = "8A", tempo: float = 124.0, seconds: int = 300,
           strong: bool = False, vocal: str = "proven") -> order.Candidate:
    return order.Candidate(
        row=row, title=f"Tune {row}", artist="Made Up Act", key=key, tempo=tempo,
        seconds=seconds, vocal=vocal, strong=strong,
    )


# The order, pure


def test_the_length_lands_within_the_margin_and_never_past_it():
    pool = [_track(str(n), seconds=300) for n in range(1, 11)] + [_track("99", seconds=3000)]
    made = order.order(pool, target=1800, margin=120, shape="level")
    assert made.seconds == 1800 and made.lands and made.short == 0
    assert "99" not in made.rows
    assert len(made.rows) == 6


def test_a_pool_that_cannot_fill_the_target_says_by_how_much():
    made = order.order([_track("1"), _track("2")], target=1800, margin=120, shape="level")
    assert made.rows == ("1", "2")
    assert not made.lands
    assert made.short == 1680 - 600


def test_an_empty_pool_is_short_by_the_whole_floor():
    made = order.order([], target=600, margin=60, shape="climb")
    assert made.rows == () and made.short == 540


def test_each_step_keeps_the_key_or_moves_one_place_while_one_is_left():
    pool = [_track("1", "10A"), _track("2", "9A"), _track("3", "11A"), _track("4", "3B")]
    opening = order.Opening(key="8A", tempo=124.0, strong=False, display="Made Up Act - Opener")
    made = order.order(pool, target=900, margin=0, shape="level", opening=opening)
    # 8A to 9A, then on round the wheel; 3B, off every step, is never placed.
    assert made.rows == ("2", "1", "3")
    assert [step.tier for step in made.steps] == ["perfect", "perfect", "perfect"]
    assert "4" not in made.rows
    assert made.broken == ()


def test_a_kept_key_wins_over_a_closer_tempo_off_the_wheel():
    # By score alone the 10A boost at the wanted tempo beats the 9A ten beats away.
    opening = order.Opening(key="8A", tempo=124.0, strong=False, display="Opener")
    pool = [_track("1", "9A", tempo=134.0), _track("2", "10A", tempo=124.0)]
    made = order.order(pool, target=300, margin=0, shape="level", opening=opening)
    assert made.rows == ("1",) and made.broken == ()


def test_a_pool_with_no_key_path_names_the_broken_step():
    pool = [_track("1", "9A"), _track("2", "3B")]
    opening = order.Opening(key="8A", tempo=124.0, strong=False, display="Opener")
    made = order.order(pool, target=600, margin=0, shape="level", opening=opening)
    assert made.rows == ("1", "2")
    assert [(step.position, step.tier) for step in made.broken] == [(2, "none")]
    assert made.broken[0].broken_by == order.BROKEN_NO_PATH
    # The engine's own tiers: 10A is the boost from 8A, a step still named broken.
    boost = order.order([_track("1", "10A")], target=300, margin=0, shape="level", opening=opening)
    assert boost.broken[0].tier == "boost"


def test_a_step_broken_by_the_vocal_rule_says_so_and_not_that_no_path_was_left():
    opening = order.Opening(key="8A", tempo=124.0, strong=True, display="Opener")
    pool = [_track("1", "8A", strong=True), _track("2", "3B")]
    made = order.order(pool, target=300, margin=0, shape="level", opening=opening)
    assert made.rows == ("2",)
    assert made.broken[0].broken_by == order.BROKEN_BY_VOCALS
    assert made.clashes == ()


def test_a_short_order_tells_a_pool_too_small_from_an_order_that_stopped():
    # 6 then 5 and 5 minutes: the greedy order takes the 6 and nothing else fits 10 exactly.
    pool = [_track("1", seconds=360), _track("2", seconds=300), _track("3", seconds=300)]
    stopped = order.order(pool, target=600, margin=0, shape="level")
    assert stopped.rows == ("1",)
    assert not stopped.lands and not stopped.pool_short
    assert stopped.pool_seconds == 960
    small = order.order(pool, target=1200, margin=0, shape="level")
    assert small.pool_short and small.short == 240


def test_two_strong_vocals_are_never_neighbours_while_another_order_exists():
    # Two clean tracks nearer the wanted tempo would be placed first by tempo
    # alone, leaving the two strong vocals side by side at the end.
    pool = [
        _track("1", tempo=124.0), _track("2", tempo=124.0),
        _track("3", tempo=126.0, strong=True), _track("4", tempo=126.0, strong=True),
    ]
    made = order.order(pool, target=1200, margin=0, shape="level")
    strong = [step.track.strong for step in made.steps]
    assert len(strong) == 4
    assert not any(a and b for a, b in zip(strong, strong[1:], strict=False))
    assert made.clashes == ()


def test_a_strong_vocal_after_a_strong_opening_is_named_when_nothing_else_fits():
    opening = order.Opening(key="8A", tempo=124.0, strong=True, display="Opener")
    made = order.order([_track("1", strong=True)], target=300, margin=0, shape="level",
                       opening=opening)
    assert [step.position for step in made.clashes] == [1]


def test_a_climb_rises_and_the_largest_step_is_shown():
    pool = [_track(str(n), tempo=tempo) for n, tempo in enumerate((128, 120, 126, 122, 124), 1)]
    made = order.order(pool, target=1500, margin=0, shape="climb")
    assert [step.track.tempo for step in made.steps] == [120, 122, 124, 126, 128]
    assert made.largest_tempo_step.position == 2
    assert made.largest_tempo_step.tempo_step == 2.0


def test_each_shape_asks_its_own_tempo():
    level = order.Shape("level", 124, 120, 130)
    assert level.at(0) == level.at(1) == 124
    climb = order.Shape("climb", 124, 120, 130)
    assert (climb.at(0), climb.at(0.5), climb.at(1)) == (124, 127, 130)
    dip = order.Shape("dip", 124, 120, 130)
    assert (dip.at(0), dip.at(order.DIP_LOW_AT), dip.at(1)) == (124, 120, 130)
    with pytest.raises(ValueError):
        order.Shape("wave", 124, 120, 130)


def test_the_order_is_the_same_on_every_run():
    pool = [_track(str(n)) for n in range(9, 0, -1)]
    first = order.order(pool, target=900, margin=0, shape="level")
    assert first.rows == ("1", "2", "3")
    assert order.order(list(reversed(pool)), target=900, margin=0, shape="level").rows == first.rows


# The vocal reading


def test_a_level_with_no_detector_is_unproven_and_still_strong_over_the_cut(tmp_path):
    song = tmp_path / "song.flac"
    song.write_bytes(b"x")
    assert playlists.vocal(song, 12.0, lambda path: (40, None)) == ("unproven", True)
    assert playlists.vocal(song, 12.0, lambda path: (0, None)) == ("unproven", False)
    assert playlists.vocal(song, 12.0, lambda path: (40, "panns-cnn14")) == ("proven", True)
    assert playlists.vocal(song, 12.0, lambda path: (None, None)) == ("unmeasured", False)


def test_a_file_not_there_or_not_readable_is_unread(tmp_path):
    def broken(path):
        raise OSError("unreadable")

    song = tmp_path / "song.flac"
    assert playlists.vocal(song, 12.0, lambda path: (40, None)) == ("unread", False)
    assert playlists.vocal(None, 12.0, lambda path: (40, None)) == ("unread", False)
    song.write_bytes(b"x")
    assert playlists.vocal(song, 12.0, broken) == ("unread", False)


def test_a_recorded_path_under_an_old_volume_name_is_mapped(cfg, tmp_path):
    from dataclasses import replace

    from cratekit.core.config_schema import PrefixMapping

    root = str(cfg.library.root)
    earlier = str(tmp_path / "Made Up Old Name")
    old = PrefixMapping(from_prefix=earlier, to_prefix=root)
    mapped = replace(cfg, library=replace(cfg.library, location_prefix_map=(old,)))
    assert playlists.local_file(f"{earlier}/Music/a.flac", mapped) == (
        playlists.Path(f"{root}/Music/a.flac"))
    assert playlists.local_file(f"{root}/Music/a.flac", cfg) == playlists.Path(f"{root}/Music/a.flac")
    # A path no rule maps is no file, never a guess.
    assert playlists.local_file(f"{earlier}/Music/a.flac", cfg) is None
    assert playlists.local_file("", cfg) is None


# The command, on a disposable database


def _query(cfg, statement: str, *params) -> list[tuple]:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        return conn.execute(statement, params).fetchall()


def _run(cfg, statement: str, *params) -> None:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute(statement, params)
        conn.commit()


def _everything(cfg) -> tuple:
    return tuple(
        tuple(_query(cfg, f"SELECT * FROM {table} ORDER BY ID"))
        for table in ("djmdContent", "djmdPlaylist", "djmdSongPlaylist", "djmdKey")
    )


#: Row: (key id, tempo in hundredths, length in seconds); a key id of None is no key.
TRACKS = {
    "1": ("11", 12400, 300), "2": ("11", 12400, 300), "3": ("11", 12450, 360),
    "4": ("13", 12500, 360), "5": ("12", 12600, 360), "6": ("14", 12700, 360),
    "7": ("15", 12800, 360), "8": (None, 12800, 360),
}


@pytest.fixture
def sets(cfg, db, gates_pass):
    """Begun (1, 2) under Sets, Deep Pool (3, 4, 5, 6, 2) and Peak Pool (7, 8, 3) under Crates."""
    for content_id in ("7", "8"):
        _run(cfg, "INSERT OR IGNORE INTO djmdContent (ID, Title, rb_local_deleted, created_at, "
             "updated_at) VALUES (?, ?, 0, '2026-01-01', '2026-01-01')",
             content_id, f"track {content_id}")
    folder = db.create_playlist_folder("Sets")
    begun = db.create_playlist("Begun", parent=folder)
    for content_id in ("1", "2"):
        db.add_to_playlist(begun, content_id)
    crates = db.create_playlist_folder("Crates")
    deep = db.create_playlist("Deep Pool", parent=crates)
    for content_id in ("3", "4", "5", "6", "2"):
        db.add_to_playlist(deep, content_id)
    peak = db.create_playlist("Peak Pool", parent=crates)
    for content_id in ("7", "8", "3"):
        db.add_to_playlist(peak, content_id)
    db.session.commit()
    ids = {"crates": str(crates.ID), "deep": str(deep.ID)}
    _closed(db)
    for key_id, name in (("11", "Am"), ("12", "Em"), ("13", "9A"), ("14", "10A"), ("15", "3B")):
        _run(cfg, "INSERT INTO djmdKey (ID, ScaleName, Seq) VALUES (?, ?, 1)", key_id, name)
    for content_id, (key_id, tempo, seconds) in TRACKS.items():
        _run(cfg, "UPDATE djmdContent SET KeyID = ?, BPM = ?, Length = ? WHERE ID = ?",
             key_id, tempo, seconds, content_id)
    return ids


def _ordered(verb: list[str], cfg) -> dict:
    before = _everything(cfg)
    code, envelope = drive([*VERB, *verb])
    assert code == int(ExitCode.OK), envelope
    assert _everything(cfg) == before
    return envelope


def _refused(verb: list[str], reason: str, cfg) -> dict:
    before = _everything(cfg)
    code, envelope = drive([*VERB, *verb])
    assert code not in (int(ExitCode.OK), int(ExitCode.DECISION_REQUIRED)), envelope
    assert envelope["cause"]["reason"] == reason, envelope
    assert _everything(cfg) == before
    return envelope


def _codes(envelope: dict) -> list[str]:
    return [one["code"] for one in envelope["warnings"]]


def test_the_pool_is_the_named_playlists_continuing_from_the_last_track(sets, cfg, tmp_path):
    rows_out = tmp_path / "set.txt"
    envelope = _ordered(
        ["--from-playlist", DEEP, "--from-playlist", PEAK, "--continue", BEGUN,
         "--minutes", "24", "--margin", "3", "--rows-out", str(rows_out)], cfg)
    data = envelope["data"]
    totals = data["totals"]
    # 1 and 2 are on Begun, 8 has no key: none is a candidate. 3 is in both pools, once.
    assert [item["row"] for item in data["items"]] == ["3", "4", "5", "6"]
    ((title,),) = _query(cfg, "SELECT Title FROM djmdContent WHERE ID = '2'")
    assert totals["opening"] == title
    assert totals["continued"] == BEGUN and totals["playlists"] == [DEEP, PEAK]
    assert totals["left_out"]["continued"] == 1 and totals["left_out"]["no_key"] == 1
    assert totals["shared"] == 1 and totals["pool"] == 5
    assert (totals["minutes"], totals["lands"], totals["short_minutes"]) == (24.0, True, 0.0)
    # Am and Em read as 8A and 9A: every step keeps the key or moves one place.
    assert [item["key"] for item in data["items"]] == ["8A", "9A", "9A", "10A"]
    assert [item["key_step"] for item in data["items"]] == ["perfect"] * 4
    assert totals["broken_key_steps"] == []
    # 124 then 124.5, 125, 126 and 127: two steps of one, the earlier shown.
    assert totals["largest_tempo_step"] == {"position": 3, "change": 1.0}
    # No file is there to read a vocal from: each is said unread, never as no vocal.
    assert totals["vocals"]["unread"] == 4
    assert "setbuild-vocal-unproven" in _codes(envelope)
    # The row id file, as crate playlist add reads it.
    assert playlist_add.row_ids(None, str(rows_out)) == ("3", "4", "5", "6")
    assert totals["rows_out"] == str(rows_out)


def test_a_pool_placed_whole_names_the_step_off_the_wheel(sets, cfg):
    envelope = _ordered(
        ["--from-playlist", DEEP, "--from-playlist", PEAK, "--continue", BEGUN,
         "--minutes", "30", "--margin", "0"], cfg)
    totals = envelope["data"]["totals"]
    assert sorted(item["row"] for item in envelope["data"]["items"]) == ["3", "4", "5", "6", "7"]
    assert [(one["to"], one["tier"]) for one in totals["broken_key_steps"]] == [("3B", "none")]
    assert "setbuild-key-step-broken" in _codes(envelope)
    assert "rows_out" not in totals


def test_a_pool_that_cannot_fill_the_set_says_so(sets, cfg):
    envelope = _ordered(["--from-playlist", DEEP, "--minutes", "120"], cfg)
    totals = envelope["data"]["totals"]
    assert totals["lands"] is False
    # Deep Pool holds 29 minutes, track 2 among them with no playlist continued.
    assert totals["short_minutes"] == 115 - 29
    assert "setbuild-pool-short" in _codes(envelope)


def test_a_playlist_found_by_its_row_id(sets, cfg):
    envelope = _ordered(["--from-playlist", sets["deep"], "--minutes", "12"], cfg)
    assert envelope["data"]["totals"]["playlists"] == [DEEP]


@pytest.mark.parametrize(
    ("verb", "reason"),
    [
        (["--from-playlist", "Crates", "--minutes", "30"], "setbuild-playlist-refused"),
        (["--from-playlist", "Crates / Nowhere", "--minutes", "30"], "playlist-add-unknown"),
        (["--from-playlist", DEEP, "--continue", "Crates", "--minutes", "30"],
         "setbuild-playlist-refused"),
        (["--from-playlist", DEEP], "setbuild-playlists-minutes-missing"),
        (["--from-playlist", DEEP, "--minutes", "30", "--count", "3"],
         "setbuild-playlists-flag-unused"),
        (["--from-playlist", DEEP, "--minutes", "30", "--named", "Tune"],
         "setbuild-playlists-flag-unused"),
        (["--minutes", "30", "--named", "Tune"], "setbuild-playlists-flag-unused"),
    ],
)
def test_each_refusal_names_its_reason_and_reads_nothing_wrong(sets, cfg, verb, reason):
    _refused(verb, reason, cfg)


def test_a_smart_or_removed_playlist_is_refused(sets, cfg):
    _run(cfg, "UPDATE djmdPlaylist SET Attribute = 4 WHERE Name = 'Peak Pool'")
    said = _refused(["--from-playlist", PEAK, "--minutes", "30"], "setbuild-playlist-refused", cfg)
    assert "a smart playlist" in said["cause"]["message"]
    _run(cfg, "UPDATE djmdPlaylist SET Attribute = 0, rb_local_deleted = 1 WHERE Name = 'Deep Pool'")
    said = _refused(["--from-playlist", sets["deep"], "--minutes", "30"],
                    "setbuild-playlist-refused", cfg)
    assert "removed" in said["cause"]["message"]


def test_an_existing_rows_file_is_refused_and_left_as_it_was(sets, cfg, tmp_path):
    kept = tmp_path / "kept.txt"
    kept.write_text("held\n")
    _refused(["--from-playlist", DEEP, "--minutes", "12", "--rows-out", str(kept)],
             "setbuild-rows-file-exists", cfg)
    assert kept.read_text() == "held\n"


def test_an_order_that_stopped_short_does_not_say_the_pool_cannot_fill_it(sets, cfg):
    # Begun's 1 and 2 make 10 minutes exactly; the order takes 3's six and stops.
    envelope = _ordered(
        ["--from-playlist", DEEP, "--from-playlist", BEGUN, "--minutes", "10", "--margin", "0"],
        cfg)
    codes = _codes(envelope)
    assert "setbuild-order-short" in codes and "setbuild-pool-short" not in codes
    assert envelope["data"]["totals"]["lands"] is False


def test_a_removed_track_is_left_out_and_the_opening_is_the_last_live_one(sets, cfg):
    _run(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID IN ('2', '4')")
    envelope = _ordered(
        ["--from-playlist", DEEP, "--continue", BEGUN, "--minutes", "12"], cfg)
    totals = envelope["data"]["totals"]
    assert totals["left_out"]["removed"] == 1
    assert "4" not in totals["rows"]
    ((title,),) = _query(cfg, "SELECT Title FROM djmdContent WHERE ID = '1'")
    assert totals["opening"] == title
    assert "setbuild-opening-unread" not in _codes(envelope)


def test_a_continued_playlist_with_no_live_track_says_the_set_starts_fresh(sets, cfg):
    _run(cfg, "UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID IN ('1', '2')")
    envelope = _ordered(["--from-playlist", DEEP, "--continue", BEGUN, "--minutes", "12"], cfg)
    assert envelope["data"]["totals"]["opening"] is None
    assert "setbuild-opening-unread" in _codes(envelope)


def test_a_rows_file_in_no_folder_is_refused(sets, cfg, tmp_path):
    _refused(["--from-playlist", DEEP, "--minutes", "12", "--rows-out",
              str(tmp_path / "nowhere" / "set.txt")], "setbuild-rows-file-exists", cfg)
    assert not (tmp_path / "nowhere").exists()


def test_an_order_placing_nothing_says_the_rows_file_was_not_written(sets, cfg, tmp_path):
    rows_out = tmp_path / "set.txt"
    envelope = _ordered(["--from-playlist", DEEP, "--minutes", "5", "--rows-out", str(rows_out)],
                        cfg)
    assert envelope["data"]["items"] == []
    assert "setbuild-rows-not-written" in _codes(envelope)
    assert not rows_out.exists()


def _said(envelope: dict, code: str) -> list[str]:
    return [one["message"] for one in envelope["warnings"] if one["code"] == code]


def test_each_short_answer_and_each_broken_cause_says_its_own_reason(sets, cfg, monkeypatch):
    stopped = _ordered(
        ["--from-playlist", DEEP, "--from-playlist", BEGUN, "--minutes", "10", "--margin", "0"],
        cfg)
    (said,) = _said(stopped, "setbuild-order-short")
    assert "cannot fill" not in said and "a wider --margin lets it land" in said
    small = _ordered(["--from-playlist", DEEP, "--minutes", "120"], cfg)
    (said,) = _said(small, "setbuild-pool-short")
    assert "29.0 minutes of music in all" in said and "no order can fill the set" in said
    # Rows 2 and 3 strong: from Begun's strong 2, 3 keeps the key and is set aside.
    monkeypatch.setattr(playlists, "vocal", lambda path, cut, reader: ("proven", False))
    monkeypatch.setattr(
        playlists, "pool",
        lambda found, judge, real=playlists.pool: real(
            found, lambda row: ("proven", row.row in ("2", "3"))))
    vocals = _ordered(["--from-playlist", PEAK, "--continue", BEGUN, "--minutes", "6",
                       "--margin", "0"], cfg)
    (said,) = _said(vocals, "setbuild-key-step-broken")
    assert "the rule that keeps two strong vocals apart set it aside" in said
    assert "place 1, 8A to 3B" in said
    whole = _ordered(["--from-playlist", DEEP, "--from-playlist", PEAK, "--continue", BEGUN,
                      "--minutes", "30", "--margin", "0"], cfg)
    said = _said(whole, "setbuild-key-step-broken")
    assert len(said) == 1 and "no track left that fits keeps the key" in said[0]


def test_an_opening_with_no_tempo_says_its_tempo_step_is_not_judged(sets, cfg):
    _run(cfg, "UPDATE djmdContent SET BPM = 0 WHERE ID = '2'")
    envelope = _ordered(["--from-playlist", DEEP, "--continue", BEGUN, "--minutes", "12"], cfg)
    assert "setbuild-opening-untimed" in _codes(envelope)
    assert envelope["data"]["items"][0]["tempo_step"] is None
