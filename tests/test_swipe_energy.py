"""U1023: a Low, Med or High energy answer from the phone, kept until a person applies it (U1024).

Every name here is synthesized (D1): no real phone, track or path.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import datetime, timezone

import pytest

from cratekit.core import taxonomy
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, apply, auto_apply, deal_cli, store
from cratekit.swipe.answers import Kind, State
from tests.test_swipe_deck import _drive, _set_location, library  # noqa: F401 - the disposable library
from tests.test_swipe_service import API, _get, _pair, _post, served  # noqa: F401


def _raw(answer_id, kind="energy", *, phone="phone-a", content_id="101", value=None,
         at="2026-12-01T10:00:00Z") -> dict:
    raw = {"phone": phone, "id": answer_id, "content_id": content_id, "artist": "An Artist",
           "title": "A Title", "location": "Music/a.flac", "kind": kind, "phone_time": at}
    if value is not None:
        raw["value"] = value
    return raw


def _batch(*raws) -> str:
    return json.dumps({"version": 1, "answers": list(raws)})


def _parse(*raws):
    return answers.parse_batch(_batch(*raws), lambda _genre: False)


@pytest.fixture
def held(tmp_path):
    with store.open_store(path=tmp_path / "swipe" / store.STORE_FILENAME) as opened:
        yield opened


def _record(held, *raws):
    return store.record(held, _parse(*raws), now="2026-12-01T12:00:00+00:00")


def _default() -> taxonomy.Taxonomy:
    return taxonomy.load_taxonomy(taxonomy.shipped_template_text("default"))


# ── the answer ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("value", ["low", "medium", "high"])
def test_each_band_is_recorded_and_waits(held, value):
    replies = _record(held, _raw("e1", value=value))
    assert [r.outcome for r in replies] == [store.RECORDED]
    (one,) = store.history(held)
    assert (one.answer.kind, one.answer.value, one.state) == (Kind.ENERGY, value, State.WAITING)
    assert store.standing(held)["101"].energy.answer.value == value


@pytest.mark.parametrize(("value", "says"), [
    ("med", "not low, medium, high or peak"), ("Low", "not low, medium, high or peak"),
    ("Peak", "not low, medium, high or peak"),
    ("yes", "not low, medium, high or peak"), (None, "no value"),
])
def test_any_other_value_refuses_the_whole_batch(held, value, says):
    with pytest.raises(CratekitError, match=says) as caught:
        _record(held, _raw("a1", "like"), _raw("e1", value=value))
    assert caught.value.cause.reason == "swipe-batch-invalid"
    assert caught.value.cause.detail["answer"] == 1
    assert store.history(held) == (), "nothing half recorded"


def test_the_refused_answer_alone_is_refused_and_the_rest_record_one_at_a_time(held):
    # What the phone does with a 400: it sends the batch again one answer at a time.
    good, bad = _raw("a1", "like"), _raw("e1", value="extreme")
    with pytest.raises(CratekitError):
        _record(held, good, bad)
    assert [r.outcome for r in _record(held, good)] == [store.RECORDED]
    with pytest.raises(CratekitError, match="not low, medium, high or peak"):
        _record(held, bad)
    assert [one.answer.answer_id for one in store.history(held)] == ["a1"]


def test_the_latest_energy_answer_stands_across_two_phones(held):
    _record(held,
            _raw("e1", phone="phone-a", value="low", at="2026-12-01T10:00:00Z"),
            _raw("e2", phone="phone-b", value="high", at="2026-12-01T10:05:00Z"),
            _raw("e3", phone="phone-a", value="medium", at="2026-12-01T10:02:00Z"))
    assert store.standing(held)["101"].energy.answer.answer_id == "e2"


def test_energy_keeps_its_own_latest_beside_the_swipe_and_vocals(held):
    _record(held, _raw("s1", "like"), _raw("v1", "vocals", value="yes"),
            _raw("e1", value="high", at="2026-12-01T10:01:00Z"))
    one = store.standing(held)["101"]
    assert (one.swipe.answer.answer_id, one.vocals.answer.answer_id,
            one.energy.answer.answer_id) == ("s1", "v1", "e1")


def test_an_energy_answer_alone_starts_no_wait(held):
    from cratekit.swipe import deck

    _record(held, _raw("e1", value="high"))
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    assert deck.order(["101"], store.history(held), store.dealt(held), phone="phone-a",
                      now=now, waits=deck.Waits()) == ["101"]


def test_an_undo_leaves_an_energy_answer_alone(held):
    _record(held, _raw("e1", value="low"),
            _raw("u1", "undo", at="2026-12-01T10:01:00Z"))
    assert store.history(held)[0].state is State.WAITING
    assert store.standing(held)["101"].energy.answer.answer_id == "e1"


# ── a person's pass applies it, the unattended one never (U1024) ─────────────

def test_an_energy_answer_waits_for_a_person_at_the_gate():
    for last in (None, store.UnattendedRun(run_id="r", outcome=auto_apply.APPLIED)):
        for on in (True, False):
            assert auto_apply.said(last, on=on, kind="energy") == auto_apply.BY_A_PERSON
    assert Kind.ENERGY in auto_apply.APPLIED_KINDS
    assert Kind.ENERGY not in apply.UNATTENDED_KINDS


def test_an_energy_answer_is_work_for_a_person_and_none_for_the_unattended_pass(held):
    _record(held, _raw("e1", value="medium"))
    assert apply.waiting_work(store.history(held), ()) is True
    assert apply.unattended(store.history(held)) == ()


def test_verdicts_list_an_energy_answer_waiting_with_its_reason(library):  # noqa: F811 - the fixture imported above
    with store.open_store(library) as opened:
        _record(opened, _raw("e1", value="high"))
    code, out, err = _drive(["swipe", "verdicts"])
    assert code == int(ExitCode.OK), err or out
    (item,) = json.loads(out)["data"]["items"]
    assert (item["kind"], item["value"], item["state"]) == ("energy", "high", "waiting")
    assert item["waits"] == auto_apply.BY_A_PERSON


def test_swipe_plan_leaves_an_energy_answer_waiting(library):  # noqa: F811 - the fixture imported above
    with store.open_store(library) as opened:
        _record(opened, _raw("e1", value="low"))
    code, out, err = _drive(["swipe", "plan"])
    assert code == int(ExitCode.OK), err or out
    assert json.loads(out)["data"]["items"] == []
    with store.open_store(library) as opened:
        assert store.history(opened)[0].state is State.WAITING


def test_the_phone_history_says_why_an_energy_answer_waits(served):  # noqa: F811 - the fixture imported above
    phone, token = _pair(served)
    sent = _post(served, f"{API}/answers", {"version": 1, "answers": [
        {**_raw("e1", phone=phone, content_id="1", value="medium")}]}, token)
    assert sent.status == 200, sent.body
    (shown,) = _get(served, f"{API}/history", token).json()["answers"]
    assert (shown["kind"], shown["value"], shown["state"]) == ("energy", "medium", "waiting")
    assert shown["reason"] == auto_apply.BY_A_PERSON


# ── the band the deal marks ──────────────────────────────────────────────────

@pytest.mark.parametrize(("level", "band"), [
    (1, "low"), (3, "low"), (4, "medium"), (6, "medium"), (7, "high"), (10, "high"),
])
def test_the_band_is_the_files_level_through_routing(level, band):
    assert deal_cli.energy_of(_default(), "Deep House", level) == (band, True)


def test_a_bucket_that_splits_with_no_reading_marks_no_band():
    assert deal_cli.energy_of(_default(), "Deep House", None) == (None, True)


@pytest.mark.parametrize("genre", ["Chill / Ambient", "Chillout"])
def test_a_bucket_with_no_energy_split_has_none(genre):
    assert deal_cli.energy_of(_default(), genre, 9) == (None, False)


def test_a_bucket_routing_by_source_genre_has_no_split():
    declared = _default()
    routed = next(b for b in declared.buckets if b.sub_by_source is not None)
    assert deal_cli.energy_of(declared, routed.display, 9) == (None, False)


def test_source_routing_alone_is_no_split_even_with_energy_on():
    # The shipped source routed bucket also turns energy off, so this drops that
    # line: routing then files every level by source genre, never by band.
    text = taxonomy.shipped_template_text("default")
    lines = text.splitlines(keepends=True)
    start = lines.index('id = "non_electronic"\n')
    at = next(i for i in range(start, len(lines)) if lines[i] == "energy = { enabled = false }\n")
    declared = taxonomy.load_taxonomy("".join(lines[:at] + lines[at + 1:]))
    assert declared.bucket("non_electronic").energy.enabled
    assert deal_cli.energy_of(declared, "NonElectronic", 9) == (None, False)


def test_a_taxonomy_without_three_bands_splits_nothing_and_an_unread_one_is_unknown():
    declared = _default()
    two = dataclasses.replace(
        declared, energy=dataclasses.replace(declared.energy, bands=declared.energy.bands[1:]))
    assert deal_cli.energy_of(two, "Deep House", 9) == (None, False)
    assert deal_cli.energy_of(None, "Deep House", 9) == (None, None), "unread is unknown, not no split"


def test_a_single_sub_named_like_a_band_is_still_no_split():
    declared = _default()
    text = taxonomy.shipped_template_text("default").replace(
        'single_sub = { id = "chill_ambient_all"', 'single_sub = { id = "low"')
    assert text != taxonomy.shipped_template_text("default")
    assert deal_cli.energy_of(taxonomy.load_taxonomy(text), "Chill / Ambient", 2) == (None, False)
    assert deal_cli.energy_of(declared, "Chill / Ambient", 2) == (None, False)


def test_an_unreadable_taxonomy_deals_the_split_unknown(library):  # noqa: F811 - the fixture imported above
    from cratekit.core import config as core_config

    _set_genre("2", "Deep House")
    active = core_config.state_path("taxonomy_active", library)
    active.parent.mkdir(parents=True, exist_ok=True)
    active.write_text("this is [not toml", encoding="utf-8")
    code, out, err = _drive(["swipe", "deal", "phone-a", "--playlist", "21"])
    assert code == int(ExitCode.OK), err or out
    (item,) = json.loads(out)["data"]["items"]
    assert (item["energy_band"], item["energy_split"]) == (None, None)


def _set_genre(content_id, genre):
    from pyrekordbox.db6 import tables
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from cratekit.core import rb_writer

    engine = create_engine(f"sqlite:///{rb_writer.live_db_path()}")
    with Session(engine) as session:
        genre_row = tables.DjmdGenre(ID="901", Name=genre)
        session.add(genre_row)
        session.query(tables.DjmdContent).filter_by(ID=content_id).update({"GenreID": "901"})
        session.commit()
    engine.dispose()


def test_the_deal_carries_the_band_and_the_hand_answer(library, monkeypatch):  # noqa: F811 - the fixture imported above
    track = library.library.root / "Music" / "a.flac"
    track.write_bytes(b"synthesized")
    _set_location(library, "2", str(track))
    _set_genre("2", "Deep House")
    monkeypatch.setattr(deal_cli.tags, "read_energy_from_file", lambda path: 8)
    with store.open_store(library) as opened:
        _record(opened, _raw("e1", content_id="2", value="low"))
    code, out, err = _drive(["swipe", "deal", "phone-a", "--playlist", "21"])
    assert code == int(ExitCode.OK), err or out
    (item,) = json.loads(out)["data"]["items"]
    assert (item["energy_band"], item["energy_split"], item["hand_energy"]) == ("high", True, "low")


def test_a_track_with_no_file_marks_no_band(library):  # noqa: F811 - the fixture imported above
    _set_genre("2", "Deep House")
    code, out, err = _drive(["swipe", "deal", "phone-a", "--playlist", "21"])
    assert code == int(ExitCode.OK), err or out
    (item,) = json.loads(out)["data"]["items"]
    assert (item["energy_band"], item["energy_split"], item["hand_energy"]) == (None, True, None)


@pytest.mark.parametrize("taxonomy_text", [None, "this is [not toml"])
def test_the_deal_shows_a_marked_track_peak_by_hand_the_split_known_or_not(
    library, monkeypatch, taxonomy_text  # noqa: F811 - the fixture imported above
):
    """U1126: a file carrying the Peak mark deals ``hand_energy`` peak, read wherever the buttons
    are live, a taxonomy the Mac could not read included (review round one)."""
    from cratekit.core import config as core_config

    track = library.library.root / "Music" / "a.flac"
    track.write_bytes(b"synthesized")
    _set_location(library, "2", str(track))
    _set_genre("2", "Deep House")
    if taxonomy_text is not None:
        active = core_config.state_path("taxonomy_active", library)
        active.parent.mkdir(parents=True, exist_ok=True)
        active.write_text(taxonomy_text, encoding="utf-8")
    monkeypatch.setattr(deal_cli.tags, "read_energy_from_file", lambda path: 8)
    monkeypatch.setattr(deal_cli.tags, "read_tag", lambda path, field: "2026-12-10" if field == "peakhand" else None)
    code, out, err = _drive(["swipe", "deal", "phone-a", "--playlist", "21"])
    assert code == int(ExitCode.OK), err or out
    (item,) = json.loads(out)["data"]["items"]
    assert item["hand_energy"] == "peak"
    assert item["energy_band"] != "peak", "the level's band is never dealt as Peak"
