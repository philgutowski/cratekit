"""R-3329: the answer a deal says a track has now is the one the library files it under, and an
answer a person set is dealt as set by hand wherever they set it.

Driven on U1024's disposable library with the routing tree cut over, the files real containers.
Every name is synthesized (D1).
"""

from __future__ import annotations

import dataclasses
import json
import sqlite3
import uuid
from contextlib import closing

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from cratekit.core import rb_writer, tags, tree_registry
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import deal_cli
from cratekit.write import metadata_cli, row_baseline, vox_tag
from tests.cli_drive import drive
from tests.test_genre_favorites import AFRO, DECLARED, DEEP
from tests.test_swipe_apply import _answer, _file, _gated
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_energy import FLAT, _record
from tests.test_swipe_apply_energy import banded as banded  # noqa: PLC0414
from tests.test_swipe_apply_genres import silence as silence  # noqa: PLC0414
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414
from tests.test_swipe_vocals import _put_on_by_hand, _tag, _take_off_by_hand
from tests.test_tag_energy import _applied as _tag_energy

VOX = metadata_cli.VALUE_VOX
#: A level the file carries, and a cut it clears.
SCORE, CLEARED = 60, 50.0


def _deal(row: str = "1") -> dict:
    """The row as a phone never dealt to before is given it."""
    code, out = drive(["swipe", "deal", f"phone-{uuid.uuid4()}"])
    assert code == int(ExitCode.OK), out
    (item,) = [one for one in out["data"]["items"] if one["content_id"] == row]
    return item


def _energy(row: str = "1") -> tuple:
    item = _deal(row)
    return item["energy_band"], item["hand_energy"]


def _vocals(row: str = "1") -> tuple:
    item = _deal(row)
    return item["vocals"], item["hand_vocals"]


def _sql(cfg, statement: str, *values) -> None:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
        assert conn.execute(statement, values).rowcount, statement


def _move(cfg, row: str, held: str, to: str) -> None:
    """A person's move in rekordbox: the one membership in another playlist, no file touched."""
    _sql(cfg, f"UPDATE {rb_writer.MEMBERSHIP_TABLE} SET PlaylistID = ? WHERE ContentID = ? AND PlaylistID = ?",
         to, row, held)


def _beside(cfg, name: str, held: str, *, folder: str | None = None) -> str:
    """A playlist beside the one named ``held``, or in ``folder``, made in rekordbox."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
        names = [one[1] for one in conn.execute("PRAGMA table_info(djmdPlaylist)")]
        row = dict(zip(names, conn.execute("SELECT * FROM djmdPlaylist WHERE ID = ?", (held,)).fetchone(), strict=True))
        made = f"made-{name}"
        row.update(ID=made, Name=name, UUID=made, **({"ParentID": folder} if folder else {}))
        conn.execute(f"INSERT INTO djmdPlaylist VALUES ({', '.join('?' * len(names))})", list(row.values()))
    return made


def _also_in(cfg, row: str, playlist: str) -> None:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
        names = [one[1] for one in conn.execute(f"PRAGMA table_info({rb_writer.MEMBERSHIP_TABLE})")]
        held = conn.execute(f"SELECT * FROM {rb_writer.MEMBERSHIP_TABLE} WHERE ContentID = ?", (row,)).fetchone()
        made = {**dict(zip(names, held, strict=True)), "ID": f"also-{row}-{playlist}", "PlaylistID": playlist}
        made["UUID"] = made["ID"]
        conn.execute(f"INSERT INTO {rb_writer.MEMBERSHIP_TABLE} VALUES ({', '.join('?' * len(names))})", list(made.values()))


def _applied(tmp_path, cfg, *rows, **more) -> None:
    _record(tmp_path, cfg, *rows, **more)
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out


# ── the band playlist that holds the track ───────────────────────────────────

def test_a_track_moved_by_hand_in_rekordbox_is_dealt_the_band_that_holds_it(banded):
    cfg, ids = banded
    assert _energy() == ("medium", None)
    _move(cfg, "1", ids["Med"], ids["High"])
    assert tags.read_energy_from_file(_file(cfg, "1")) == 5
    assert _energy() == ("high", None)
    assert _energy("2") == ("medium", None), "no other track is read as moved"


def test_a_band_set_by_the_verb_is_dealt_by_hand_until_the_track_is_moved_on(banded):
    cfg, ids = banded
    _tag_energy("high", "1")
    assert _energy() == ("high", "high")
    _move(cfg, "1", ids["High"], ids["Low"])
    assert _energy() == ("low", None), "the mark names a band that no longer holds the track"


def test_a_phones_band_is_by_hand_once_applied_until_the_track_is_moved_on(banded, tmp_path, offline):
    cfg, ids = banded
    _record(tmp_path, cfg, ("1", "energy", "low"))
    assert _energy() == ("medium", "low"), "still waiting, so shown as sent"
    code, out = _answer(_gated())
    assert code == int(ExitCode.OK), out
    assert _energy() == ("low", "low")
    _move(cfg, "1", ids["Low"], ids["High"])
    assert _energy() == ("high", None)


def test_a_band_set_by_the_verb_outranks_the_phones_older_answer(banded, tmp_path, offline):
    cfg, _ids = banded
    _applied(tmp_path, cfg, ("1", "energy", "low"))
    _tag_energy("high", "1")
    assert _energy() == ("high", "high")
    _sql(cfg, f"DELETE FROM {rb_writer.MEMBERSHIP_TABLE} WHERE ContentID = '1'")
    assert _energy() == ("high", "high"), "in no band, the file's level and its mark stand"


def test_a_track_in_no_band_playlist_or_in_two_is_dealt_the_files_band(banded):
    cfg, ids = banded
    _move(cfg, "1", ids["Med"], ids["High"])
    _also_in(cfg, "1", ids["Low"])
    assert _energy() == ("medium", None)
    _also_in(cfg, "2", ids["High"])
    _sql(cfg, f"UPDATE {rb_writer.MEMBERSHIP_TABLE} SET rb_local_deleted = 1 WHERE ContentID = '2' "
              "AND PlaylistID = ?", ids["Med"])
    assert _energy("2") == ("high", None), "a membership taken off holds nothing"
    _sql(cfg, "UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", ids["High"])
    assert _energy("2") == ("medium", None), "nor does a playlist deleted"


def test_only_the_genres_own_folder_and_its_bands_name_a_band(banded):
    cfg, ids = banded
    _move(cfg, "1", ids["Med"], _beside(cfg, "with vox", ids["Med"]))
    assert _energy() == ("medium", None)
    assert tags.write_tags(_file(cfg, "2"), {"energylevel": 9})
    _sql(cfg, "UPDATE djmdGenre SET Name = ? WHERE Name = ?", AFRO.display, DEEP.display)
    assert _energy("2") == ("high", None), "Deep House's Med says nothing of an Afro House track"


def test_the_peak_playlist_is_dealt_by_hand_and_a_marked_track_moved_out_is_not(banded):
    cfg, ids = banded
    peak = _beside(cfg, DECLARED.energy.peak.display, ids["Med"])
    _move(cfg, "1", ids["Med"], peak)
    assert _energy() == ("medium", "peak"), "no level files a track there, so a person did"
    assert tags.write_tags(_file(cfg, "2"), {"peakhand": "2026-12-02"})
    assert _energy("2") == ("medium", None), "the mark is there and Med holds the track"
    _sql(cfg, f"DELETE FROM {rb_writer.MEMBERSHIP_TABLE} WHERE ContentID = '2'")
    assert _energy("2") == ("medium", "peak")


def test_a_folder_of_the_genres_name_outside_the_tree_or_deleted_holds_nothing(banded):
    cfg, ids = banded
    outside = _beside(cfg, DEEP.display, ids["Med"], folder="root")
    _move(cfg, "1", ids["Med"], _beside(cfg, "High", ids["Med"], folder=outside))
    assert _energy() == ("medium", None)
    _move(cfg, "2", ids["Med"], ids["High"])
    _sql(cfg, "UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE Name = ? AND ID != ?", DEEP.display, outside)
    assert _energy("2") == ("medium", None)


def test_a_phones_applied_band_is_by_hand_with_its_mark_gone(banded, tmp_path, offline):
    cfg, _ids = banded
    _applied(tmp_path, cfg, ("1", "energy", "low"))
    assert tags.write_tags(_file(cfg, "1"), {}, clear=["energyhand"])
    assert _energy() == ("low", "low")


def test_a_name_two_bands_share_names_neither():
    assert deal_cli.bands_of(DECLARED, DEEP.display) == (
        DEEP.display, {"Low": "low", "Med": "medium", "High": "high", "Peak": "peak"})
    shared = dataclasses.replace(DECLARED, energy=dataclasses.replace(DECLARED.energy, bands=tuple(
        dataclasses.replace(band, display="Med") if band.id == "low" else band for band in DECLARED.energy.bands)))
    assert deal_cli.bands_of(shared, DEEP.display)[1] == {"High": "high", "Peak": "peak"}


def test_a_genre_with_no_split_is_dealt_no_band_whatever_holds_the_track(banded):
    cfg, _ids = banded
    _sql(cfg, "UPDATE djmdGenre SET Name = ? WHERE Name = ?", FLAT.display, DEEP.display)
    item = _deal()
    assert (item["energy_band"], item["energy_split"], item["hand_energy"]) == (None, False, None)


def test_a_tree_that_cannot_be_read_deals_what_the_file_says(banded, monkeypatch):
    cfg, ids = banded
    _move(cfg, "1", ids["Med"], ids["High"])

    def refuses(*_args, **_more):
        raise tree_registry.RegistrySkew("made up", tree_id="t", root_id=None)

    monkeypatch.setattr(tree_registry, "anchored_root", refuses)
    assert _energy() == ("medium", None)


def test_the_playlists_are_asked_for_once_however_many_tracks_are_dealt(banded):
    seen: list[str] = []

    def saw(_conn, _cursor, statement, *_rest):
        seen.append(statement)

    event.listen(Engine, "before_cursor_execute", saw)
    try:
        code, out = drive(["swipe", "deal", "phone-a"])
    finally:
        event.remove(Engine, "before_cursor_execute", saw)
    assert code == int(ExitCode.OK) and len(out["data"]["items"]) >= 3
    assert sum(rb_writer.MEMBERSHIP_TABLE in one and "IN (" in one for one in seen) == 1


# ── the vox My Tag ───────────────────────────────────────────────────────────

@pytest.fixture
def scored(banded, monkeypatch):
    """Row 1 scored Vocals by its file and row 2 No vocals, no row tagged."""
    cfg, _ids = banded
    assert tags.write_tags(_file(cfg, "1"), {"voxlevel": SCORE})
    assert tags.write_tags(_file(cfg, "2"), {"voxlevel": 10})
    monkeypatch.setattr(deal_cli, "_cut", lambda _cfg: CLEARED)
    return cfg


def _seen(cfg) -> None:
    """Cratekit records each row's vocal tags as it leaves them (U1026)."""
    handle = rb_writer.open_db(cfg.library.db_path, unlock=False, cfg=cfg)
    try:
        carried = vox_tag.vocal_carriers(handle) or {}
        row_baseline.record(cfg, handle, row_baseline.VOCALS, {row: carried.get(row, ()) for row in ("1", "2", "3")})
    finally:
        rb_writer.close_db(handle)


def test_a_library_with_no_vox_tag_is_dealt_the_files_score(scored):
    assert _vocals("1") == ("yes", None) and _vocals("2") == ("no", None) and _vocals("3") == (None, None)


def test_the_tag_and_not_the_score_is_the_answer_and_an_unjudged_one_is_not_by_hand(scored):
    _put_on_by_hand(scored, "2")
    assert _vocals("2") == ("yes", None)
    assert _vocals("1") == ("no", None), "scored Vocals and carrying no tag, so not filed with vox"
    assert _vocals("3") == (None, None), "neither scored nor tagged"


def test_a_vox_changed_by_hand_in_rekordbox_is_dealt_by_hand(scored):
    _put_on_by_hand(scored, "1")
    _seen(scored)
    assert _vocals("1") == ("yes", None)
    _take_off_by_hand(scored.library.db_path, "1", VOX)
    _put_on_by_hand(scored, "2")
    assert _vocals("1") == ("no", "no") and _vocals("2") == ("yes", "yes")


def test_a_hand_change_outranks_the_phones_older_answer_and_a_waiting_one_is_as_sent(
    scored, tmp_path, offline
):
    _applied(tmp_path, scored, ("1", "vocals", "yes"))
    assert _vocals("1") == ("yes", "yes")
    _take_off_by_hand(scored.library.db_path, "1")
    assert _vocals("1") == ("no", "no")
    row_baseline.path_of(scored).unlink()
    assert _vocals("1") == ("no", None), "the tag contradicts the answer and nobody can say who moved it"
    _record(tmp_path, scored, ("1", "vocals", "yes"), prefix="later", second=1)
    assert _vocals("1") == ("no", "yes")


def test_an_unreadable_record_of_the_tags_never_refuses_a_deal(scored):
    _put_on_by_hand(scored, "2")
    row_baseline.path_of(scored).parent.mkdir(parents=True, exist_ok=True)
    row_baseline.path_of(scored).write_text("not json", encoding="utf-8")
    assert _vocals("2") == ("yes", None)


def test_a_gender_alone_changed_by_hand_answers_nothing(scored):
    _put_on_by_hand(scored, "1")
    _seen(scored)
    handle = rb_writer.open_db(scored.library.db_path, unlock=False, cfg=scored)
    try:
        _tag(handle, "1", metadata_cli.VALUE_MALE)
    finally:
        rb_writer.close_db(handle)
    assert _vocals("1") == ("yes", None)


def test_a_database_put_back_from_an_older_copy_names_no_hand_change(scored):
    _put_on_by_hand(scored, "1")
    _seen(scored)
    path = row_baseline.path_of(scored)
    kept = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**kept, "local_usn": kept["local_usn"] + 1000}), encoding="utf-8")
    _take_off_by_hand(scored.library.db_path, "1", VOX)
    assert _vocals("1") == ("no", None)
