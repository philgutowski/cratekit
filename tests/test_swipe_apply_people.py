"""U1066: ``crate swipe apply`` colours a favourite by whose it is, Blue for Phil, Purple for Lisa.

Driven through the verb on U992's disposable database, behind the one gate, the
rehearsal on a copy reaching the same digest before anything live is written."""

from __future__ import annotations

import dataclasses
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.favorites import colour
from cratekit.swipe import answers, favourites, phones, status, store
from tests.cli_drive import drive
from tests.test_genre_favorites import SOURCE
from tests.test_swipe_apply import _answer, _gated, _states
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_favourites import _live, _ready
from tests.test_swipe_apply_favourites import home as home  # noqa: PLC0414
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
COLOURS = {"Pink": "91", "Red": "92", "Blue": "93", "Purple": "94"}
APPLIED = (str(answers.State.APPLIED), "")


def _table(cfg) -> None:
    """The colour table as rekordbox ships it, the four colours these tests read."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("DELETE FROM djmdColor")
        for code, (name, colour_id) in enumerate(COLOURS.items(), start=1):
            conn.execute(
                "INSERT INTO djmdColor (ID, ColorCode, SortKey, Commnt, rb_local_deleted) "
                "VALUES (?, ?, ?, ?, 0)", (colour_id, code, code, name),
            )
        conn.commit()


def _paint(cfg, row: str, name: str) -> None:
    """A colour a person set in rekordbox."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET ColorID = ? WHERE ID = ?", (COLOURS[name], row))
        conn.commit()


def _colour(cfg, row: str) -> str | None:
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        (value,) = conn.execute("SELECT ColorID FROM djmdContent WHERE ID = ?", (row,)).fetchone()
    return {colour_id: name for name, colour_id in COLOURS.items()}.get(str(value))


def _phone(cfg, person: str | None) -> str:
    """A phone paired with this library, for ``person`` or for nobody."""
    with store.open_store(cfg) as held:
        code, _expires = phones.new_code(held, NOW, cap="mark", person=person)
        phone, _token = phones.exchange(held, code, f"{person}'s phone", NOW)
    return phone


def _swipe(tmp_path, cfg, phone: str, *rows: str, ids: str = "a", when: str = "2026-12-01T10:00:00Z") -> None:
    """Each row swiped up by ``phone``, in one batch, its ids opening ``ids``."""
    path = tmp_path / f"{phone}-{ids}.json"
    path.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [
        {"phone": phone, "id": f"{ids}{index}", "content_id": row, "artist": "",
         "title": f"track {row}", "location": f"{cfg.library.root}/Music/track {row}.flac",
         "kind": "favorite", "phone_time": when}
        for index, row in enumerate(rows)
    ]}), encoding="utf-8")
    code, out = drive(["swipe", "record", str(path)])
    assert code == int(ExitCode.OK), out


def _applied(cfg) -> dict:
    refused = _gated()
    rehearsed = refused["cause"]["detail"]["shown"]["rehearsal"]
    assert rehearsed["rehearsed"] is True, rehearsed
    assert rehearsed["digest"] == refused["cause"]["detail"]["shown"]["digest"]
    code, out = _answer(refused)
    assert code == int(ExitCode.OK), out
    assert out["data"]["digest"] == refused["cause"]["detail"]["shown"]["digest"]
    return refused


def _record(cfg) -> dict[str, set[str]]:
    with store.open_store(cfg) as held:
        rows = held.conn.execute("SELECT content_id, person FROM favourite_people").fetchall()
    found: dict[str, set[str]] = {}
    for row in rows:
        found.setdefault(row["content_id"], set()).add(row["person"])
    return found


@pytest.fixture
def ready(home, db):
    _ready(db, home)
    _table(home)
    return home


# The scenarios the brief names


def test_an_uncoloured_row_favourited_by_phils_phone_turns_blue(ready, tmp_path, offline):
    cfg = ready
    _swipe(tmp_path, cfg, _phone(cfg, colour.PHIL), "1")
    refused = _applied(cfg)
    assert refused["cause"]["detail"]["shown"]["favourites"][0].endswith(", Blue)")
    assert _colour(cfg, "1") == "Blue"
    assert "1" in _live(cfg, SOURCE) and _live(cfg, "2026-12") == {"1"}
    assert _record(cfg) == {"1": {colour.PHIL}}


def test_a_pink_row_favourited_by_lisas_phone_turns_purple(ready, tmp_path, offline):
    cfg = ready
    _paint(cfg, "1", "Pink")
    _swipe(tmp_path, cfg, _phone(cfg, colour.LISA), "1")
    _applied(cfg)
    assert _colour(cfg, "1") == "Purple"
    assert _record(cfg) == {"1": {colour.LISA, colour.GENERAL}}


def test_a_blue_row_then_favourited_by_lisa_turns_pink_and_stays_pink_on_a_repeat(
    ready, tmp_path, offline
):
    cfg = ready
    phil, lisa = _phone(cfg, colour.PHIL), _phone(cfg, colour.LISA)
    _swipe(tmp_path, cfg, phil, "1")
    _applied(cfg)
    assert _colour(cfg, "1") == "Blue"
    _swipe(tmp_path, cfg, lisa, "1", ids="b", when="2026-12-02T10:00:00Z")
    _applied(cfg)
    assert _colour(cfg, "1") == "Pink"
    assert _record(cfg) == {"1": {colour.PHIL, colour.LISA}}
    # Phil favouriting it again leaves a favourite of both Pink: the record says whose it is.
    _swipe(tmp_path, cfg, phil, "1", ids="c", when="2026-12-03T10:00:00Z")
    refused = _gated()
    assert refused["cause"]["detail"]["shown"]["rehearsal"]["rehearsed"] is False
    assert _answer(refused)[0] == int(ExitCode.OK)
    assert _colour(cfg, "1") == "Pink"


def test_both_phones_favouriting_in_one_pass_make_it_pink(ready, tmp_path, offline):
    cfg = ready
    _swipe(tmp_path, cfg, _phone(cfg, colour.PHIL), "1")
    _swipe(tmp_path, cfg, _phone(cfg, colour.LISA), "1", ids="b", when="2026-12-01T10:05:00Z")
    _applied(cfg)
    assert _colour(cfg, "1") == "Pink"


def test_a_row_painted_purple_by_hand_is_lisas_so_phils_favourite_makes_it_pink(
    ready, tmp_path, offline
):
    cfg = ready
    _paint(cfg, "1", "Purple")
    _swipe(tmp_path, cfg, _phone(cfg, colour.PHIL), "1")
    _applied(cfg)
    assert _colour(cfg, "1") == "Pink" and "1" in _live(cfg, SOURCE)
    assert _record(cfg) == {"1": {colour.PHIL, colour.LISA}}


def test_a_red_row_favourited_by_phil_stays_red_and_is_placed(ready, tmp_path, offline):
    cfg = ready
    _paint(cfg, "1", "Red")
    _swipe(tmp_path, cfg, _phone(cfg, colour.PHIL), "1")
    _applied(cfg)
    assert _colour(cfg, "1") == "Red"
    assert "1" in _live(cfg, SOURCE) and _states(cfg)["1"] == APPLIED


def test_a_phone_with_no_person_writes_pink(ready, tmp_path, offline):
    cfg = ready
    _swipe(tmp_path, cfg, _phone(cfg, None), "1")
    _swipe(tmp_path, cfg, "phone-never-paired", "2", ids="b")
    _applied(cfg)
    assert (_colour(cfg, "1"), _colour(cfg, "2")) == ("Pink", "Pink")
    assert _record(cfg) == {"1": {colour.GENERAL}, "2": {colour.GENERAL}}


def test_a_phone_assigned_while_its_favourite_waits_colours_by_its_person(ready, tmp_path, offline):
    cfg = ready
    phone = _phone(cfg, None)
    _swipe(tmp_path, cfg, phone, "1")
    code, out = drive(["swipe", "phones", "--person", phone, colour.LISA])
    assert code == int(ExitCode.OK), out
    assert [one["person"] for one in out["data"]["items"]] == [colour.LISA]
    _applied(cfg)
    assert _colour(cfg, "1") == "Purple"


def test_a_person_assigned_between_the_gate_and_the_write_refuses_with_nothing_written(
    ready, tmp_path, offline
):
    cfg = ready
    phone = _phone(cfg, colour.PHIL)
    _swipe(tmp_path, cfg, phone, "1")
    refused = _gated()
    with store.open_store(cfg) as held:
        phones.set_person(held, phone, colour.LISA)
    code, out = _answer(refused)
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "decision-stale", out
    assert _colour(cfg, "1") is None and "1" not in _live(cfg, SOURCE)


def test_a_favourite_of_both_stays_pink_by_the_record_alone(ready, tmp_path, offline):
    """Painted Purple by hand, then Phil's: Pink, and the record keeps Lisa, so Phil's repeat,
    with the row's colour now saying nobody, still finds both."""
    cfg = ready
    phil = _phone(cfg, colour.PHIL)
    _paint(cfg, "1", "Purple")
    _swipe(tmp_path, cfg, phil, "1")
    _applied(cfg)
    assert _colour(cfg, "1") == "Pink" and _record(cfg) == {"1": {colour.PHIL, colour.LISA}}
    _swipe(tmp_path, cfg, phil, "1", ids="b", when="2026-12-02T10:00:00Z")
    assert _answer(_gated())[0] == int(ExitCode.OK)
    assert _colour(cfg, "1") == "Pink"


def test_assigning_a_phone_later_leaves_whose_its_applied_favourite_was(ready, tmp_path, offline):
    """A general favourite applied before its phone was Phil's stays general: Lisa's then
    makes the row Purple, not Pink."""
    cfg = ready
    phone = _phone(cfg, None)
    _swipe(tmp_path, cfg, phone, "1")
    _applied(cfg)
    assert _colour(cfg, "1") == "Pink"
    with store.open_store(cfg) as held:
        phones.set_person(held, phone, colour.PHIL)
    _swipe(tmp_path, cfg, _phone(cfg, colour.LISA), "1", ids="b", when="2026-12-02T10:00:00Z")
    _applied(cfg)
    assert _colour(cfg, "1") == "Purple"
    assert _record(cfg) == {"1": {colour.GENERAL, colour.LISA}}


def test_a_replaced_favourite_settles_with_the_one_placed_so_a_later_assignment_reads_nothing(
    ready, tmp_path, offline
):
    """Round two's producer: a general phone and Lisa's favourite row 1 in one pass, Lisa's
    standing. Both settle, so assigning the general phone to Phil later never re-reads its
    favourite, and Lisa's repeat keeps the row Purple."""
    cfg = ready
    general, lisa = _phone(cfg, None), _phone(cfg, colour.LISA)
    _swipe(tmp_path, cfg, general, "1")
    _swipe(tmp_path, cfg, lisa, "1", ids="b", when="2026-12-01T10:05:00Z")
    _applied(cfg)
    assert _colour(cfg, "1") == "Purple"
    assert _record(cfg) == {"1": {colour.GENERAL, colour.LISA}}
    with store.open_store(cfg) as held:
        states = {(one.answer.phone, one.state, one.reason) for one in store.history(held)}
        last = status.read(cfg)["last_apply"]
    assert states == {
        (general, answers.State.APPLIED, favourites.JOINED_WHY),
        (lisa, answers.State.APPLIED, ""),
    }
    assert last["favourited"] == 1, last
    code, out = drive(["swipe", "phones", "--person", general, colour.PHIL])
    assert code == int(ExitCode.OK), out
    _swipe(tmp_path, cfg, lisa, "1", ids="c", when="2026-12-02T10:00:00Z")
    assert _answer(_gated())[0] == int(ExitCode.OK)
    assert _colour(cfg, "1") == "Purple"
    assert _record(cfg) == {"1": {colour.GENERAL, colour.LISA}}


# Pairing and assigning


def test_pairing_records_the_person_and_a_phone_paired_before_is_general(ready):
    cfg = ready
    code, out = drive(["swipe", "pair", "--cap", "mark", "--person", colour.PHIL])
    assert code == int(ExitCode.OK), out and out["data"]["summary"]["person"] == colour.PHIL
    with store.open_store(cfg) as held:
        phone, _token = phones.exchange(held, out["data"]["summary"]["code"], "Phil", NOW)
        held.conn.execute(
            "INSERT INTO phones (phone, name, token_hash, paired_at) VALUES ('phone-old', 'old', 'x', ?)",
            (phones.stamp(NOW),),
        )
        held.conn.commit()
        listed = {one.phone: one.person for one in phones.listed(held)}
        context = store.read_context(held, cfg)
    assert listed == {phone: colour.PHIL, "phone-old": colour.GENERAL}
    assert dict(context.people) == {phone: colour.PHIL}
    code, out = drive(["swipe", "pair", "--cap", "mark"])
    assert code == int(ExitCode.OK) and out["data"]["summary"]["person"] == colour.GENERAL


def test_a_person_that_is_none_of_the_three_is_refused_by_name(ready):
    cfg = ready
    phone = _phone(cfg, None)
    code, out = drive(["swipe", "phones", "--person", phone, "bob"])
    assert code != int(ExitCode.OK) and out["cause"]["reason"] == "swipe-person-invalid", out
    with store.open_store(cfg) as held:
        assert [one.person for one in phones.listed(held)] == [colour.GENERAL]
        with pytest.raises(Exception, match="swipe-phone-unknown|no phone"):
            phones.set_person(held, "phone-nobody", colour.PHIL)


# The rule's inputs, pure


def test_a_favourite_another_phone_replaced_still_says_whose_and_one_taken_back_does_not():
    def one(arrival, phone, kind, retracts=None):
        return answers.Recorded(
            arrival=arrival,
            answer=answers.Answer(phone, f"i{arrival}", "1", "", "", "", answers.Kind(kind), "",
                                  f"2026-12-01T10:0{arrival}:00.000000Z"),
            state=answers.State.WAITING, retracts=retracts,
        )

    history = [one(1, "p", "favorite"), one(2, "l", "favorite"), one(3, "x", "favorite"),
               one(4, "x", "dislike")]
    assert favourites.favouring(history) == {"1": frozenset({"p", "l"})}
    applied = dataclasses.replace(history[1], state=answers.State.APPLIED)
    assert favourites.favouring([history[0], applied]) == {"1": frozenset({"p"})}, (
        "an applied favourite is the record's, never read again through its phone"
    )


# The readers that take a favourite from its colour


def test_sifts_highlight_and_the_leaving_favourites_read_blue_and_purple(ready):
    from cratekit.core import rb_writer, taxonomy
    from cratekit.swipe import apply as engine
    from cratekit.swipe import deal_cli

    cfg = ready
    for row, name in (("1", "Blue"), ("2", "Purple"), ("4", "Red")):
        _paint(cfg, row, name)
    declared = taxonomy.default_taxonomy()
    with rb_writer.read_only_copy(cfg.library.db_path, cfg=cfg) as handle:
        shown = deal_cli.favourites(handle, None)
        leaving = engine.favourites_among(handle, declared, ["1", "2", "4"])
    assert {"1", "2"} <= shown and "4" not in shown
    assert leaving == {"1", "2"}


def test_the_status_spells_the_joined_favourite_as_the_pass_settles_it():
    assert status.JOINED_FAVOURITE == favourites.JOINED_WHY
