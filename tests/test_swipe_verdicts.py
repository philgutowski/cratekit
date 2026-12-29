"""U985: the library keeps what each phone answered about each track, the latest winning.

Every name here is synthesized (D1): no real phone, track or path.
"""

from __future__ import annotations

import ast
import io
import json
import sqlite3
from pathlib import Path

import pytest

from cratekit.core import config
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, store
from cratekit.swipe.answers import State
from tests.test_config import valid_data

PACKAGE = Path(__file__).resolve().parent.parent / "src" / "cratekit" / "swipe"
DECLARED = {"Synth Genre"}


def _is_genre(word: str) -> bool:
    return word in DECLARED


def _answer(answer_id, kind="like", *, phone="phone-a", content_id="101", value=None,
            at="2026-12-01T10:00:00Z", **more) -> dict:
    raw = {"phone": phone, "id": answer_id, "content_id": content_id, "artist": "An Artist",
           "title": "A Title", "location": "Music/a.flac", "kind": kind,
           "phone_time": at, **more}
    if value is not None:
        raw["value"] = value
    return raw


def _batch(*raws, version=1) -> str:
    return json.dumps({"version": version, "answers": list(raws)})


@pytest.fixture
def held(tmp_path):
    with store.open_store(path=tmp_path / "swipe" / store.STORE_FILENAME) as opened:
        yield opened


def _record(held, *raws, now="2026-12-01T12:00:00+00:00"):
    return store.record(held, answers.parse_batch(_batch(*raws), _is_genre), now=now)


def _id_of(recorded):
    return recorded.answer.answer_id if recorded is not None else None


# ── recording ────────────────────────────────────────────────────────────────

def test_a_batch_recorded_twice_is_one_set_of_answers(held):
    raws = (_answer("a1", "like"), _answer("a2", "vocals", value="yes"))
    first = _record(held, *raws)
    again = _record(held, *raws)
    assert [r.outcome for r in first] == [store.RECORDED, store.RECORDED]
    assert [r.outcome for r in again] == [store.ALREADY_RECORDED, store.ALREADY_RECORDED]
    assert [r.detail for r in again] == ["", ""]
    assert len(store.history(held)) == 2


def test_an_id_reused_for_a_different_answer_refuses_the_batch_whole(held):
    _record(held, _answer("a1", "like"))
    with pytest.raises(CratekitError) as caught:
        _record(held, _answer("a9", "skip"), _answer("a1", "dislike"))
    assert caught.value.cause.reason == "swipe-batch-invalid"
    assert [r.answer.answer_id for r in store.history(held)] == ["a1"]


def test_one_id_naming_two_answers_inside_one_batch_refuses_it():
    with pytest.raises(CratekitError, match="two different answers"):
        answers.parse_batch(_batch(_answer("a1", "like"), _answer("a1", "dislike")), _is_genre)


def test_the_same_id_on_two_phones_is_two_answers(held):
    _record(held, _answer("a1", phone="phone-a"), _answer("a1", phone="phone-b"))
    assert len(store.history(held)) == 2


# ── latest wins ──────────────────────────────────────────────────────────────

def test_two_phones_answer_one_row_and_the_later_phone_time_wins(held):
    # The later time arrives first, so arrival order alone would pick wrongly.
    _record(held, _answer("b1", "dislike", phone="phone-b", at="2026-12-01T10:05:00Z"))
    _record(held, _answer("a1", "favorite", phone="phone-a", at="2026-12-01T10:00:00Z"))
    assert _id_of(store.standing(held)["101"].swipe) == "b1"


def test_phone_times_in_two_zones_are_ranked_as_instants(held):
    _record(held, _answer("a1", "like", at="2026-12-01T11:00:00+02:00"))  # 09:00 UTC
    _record(held, _answer("b1", "skip", phone="phone-b", at="2026-12-01T09:30:00Z"))
    assert _id_of(store.standing(held)["101"].swipe) == "b1"


def test_equal_phone_times_go_to_the_later_arrival(held):
    _record(held, _answer("a1", "like", at="2026-12-01T10:00:00Z"))
    _record(held, _answer("b1", "skip", phone="phone-b", at="2026-12-01T10:00:00Z"))
    assert _id_of(store.standing(held)["101"].swipe) == "b1"


def test_a_vocals_answer_does_not_disturb_the_swipe_on_the_same_row(held):
    _record(held, _answer("a1", "dislike", at="2026-12-01T10:00:00Z"),
            _answer("a2", "vocals", value="no", at="2026-12-01T10:01:00Z"),
            _answer("a3", "genre", value="Synth Genre", at="2026-12-01T10:02:00Z"))
    stands = store.standing(held)["101"]
    assert (_id_of(stands.swipe), _id_of(stands.vocals), _id_of(stands.genre)) == ("a1", "a2", "a3")


def test_vocals_and_genre_each_keep_their_own_latest(held):
    _record(held, _answer("a1", "vocals", value="yes", at="2026-12-01T10:00:00Z"),
            _answer("a2", "vocals", value="no", at="2026-12-01T10:03:00Z"),
            _answer("a3", "genre", value="verified", at="2026-12-01T10:04:00Z"),
            _answer("a4", "genre", value="Synth Genre", at="2026-12-01T10:01:00Z"))
    stands = store.standing(held)["101"]
    assert (_id_of(stands.swipe), _id_of(stands.vocals), _id_of(stands.genre)) == (None, "a2", "a3")


def test_rows_are_ranked_apart(held):
    _record(held, _answer("a1", "like", content_id="1"), _answer("a2", "skip", content_id="2"))
    stands = store.standing(held)
    assert (_id_of(stands["1"].swipe), _id_of(stands["2"].swipe)) == ("a1", "a2")


# ── undo ─────────────────────────────────────────────────────────────────────

def test_an_undo_retracts_a_waiting_swipe(held):
    _record(held, _answer("a0", "like", at="2026-12-01T09:00:00Z"),
            _answer("a1", "dislike", at="2026-12-01T10:00:00Z"))
    reply = _record(held, _answer("a2", "undo", at="2026-12-01T10:01:00Z"))
    assert reply[0].outcome == store.UNDONE
    assert _id_of(store.standing(held)["101"].swipe) == "a0"
    undone = {r.answer.answer_id: r for r in store.history(held)}["a1"]
    assert (undone.state, undone.reason) == (State.NO_EFFECT, store.UNDONE_ON_PHONE)
    assert len(store.history(held)) == 3, "history is kept whole"


def test_an_undo_refuses_an_applied_swipe_and_says_so(held):
    _record(held, _answer("a1", "dislike"))
    store.settle(held, [store.history(held)[0].arrival], State.APPLIED)
    reply = _record(held, _answer("a2", "undo", at="2026-12-01T10:01:00Z"))
    assert reply[0].outcome == store.NOT_UNDONE
    assert "already applied" in reply[0].detail and "cannot be undone" in reply[0].detail
    assert _id_of(store.standing(held)["101"].swipe) == "a1"
    assert store.history(held)[0].state is State.APPLIED


def test_an_undo_retracts_only_its_own_phones_swipe(held):
    _record(held, _answer("b1", "dislike", phone="phone-b", at="2026-12-01T10:00:00Z"))
    reply = _record(held, _answer("a1", "undo", at="2026-12-01T10:01:00Z"))
    assert (reply[0].outcome, reply[0].detail) == (store.NOT_UNDONE, store.NOTHING_TO_UNDO)
    assert _id_of(store.standing(held)["101"].swipe) == "b1"


def test_an_undo_leaves_vocals_and_genre_alone(held):
    _record(held, _answer("a1", "vocals", value="yes"))
    reply = _record(held, _answer("a2", "undo", at="2026-12-01T10:01:00Z"))
    assert reply[0].outcome == store.NOT_UNDONE
    assert _id_of(store.standing(held)["101"].vocals) == "a1"


def test_an_undo_never_retracts_a_swipe_made_after_it(held):
    """Round one's finding: the favorite came later, so the dislike is what was undone."""
    _record(held, _answer("f1", "favorite", at="2026-12-01T10:10:00Z"))
    reply = _record(held, _answer("d1", "dislike", at="2026-12-01T10:03:00Z"),
                    _answer("u1", "undo", at="2026-12-01T10:05:00Z"))
    assert reply[1].detail == "retracted 'd1'"
    assert _id_of(store.standing(held)["101"].swipe) == "f1"


def test_a_batch_is_taken_in_the_phones_time_order(held):
    reply = _record(held, _answer("u1", "undo", at="2026-12-01T10:05:00Z"),
                    _answer("d1", "dislike", at="2026-12-01T10:03:00Z"))
    assert [r.answer_id for r in reply] == ["u1", "d1"], "replies keep the batch's order"
    assert reply[0].outcome == store.UNDONE
    assert store.standing(held) == {}


def test_a_swipe_arriving_after_its_undo_is_recorded_as_undone(held):
    _record(held, _answer("u1", "undo", at="2026-12-01T10:05:00Z"))
    reply = _record(held, _answer("d1", "dislike", at="2026-12-01T10:03:00Z"))
    assert (reply[0].outcome, reply[0].detail) == (store.RECORDED, store.UNDONE_BEFORE_ARRIVAL)
    undone = store.history(held)[1]
    assert (undone.state, undone.undone_by) == (State.NO_EFFECT, store.history(held)[0].arrival)
    assert store.standing(held) == {}
    # The undo is spent: a second late swipe stands, and so does one made after it.
    _record(held, _answer("d0", "like", at="2026-12-01T10:01:00Z"),
            _answer("d9", "skip", at="2026-12-01T10:09:00Z"))
    assert _id_of(store.standing(held)["101"].swipe) == "d9"
    assert {r.answer.answer_id: r.state for r in store.history(held)}["d0"] is State.WAITING


def test_a_swipe_at_the_same_time_as_an_earlier_undo_stands(held):
    """Round two: a tie is not a swipe made before the undo, so it is not taken back."""
    _record(held, _answer("v1", "vocals", value="yes"))
    reply = _record(held, _answer("u1", "undo", at="2026-12-01T10:05:00Z"),
                    _answer("d1", "dislike", at="2026-12-01T10:05:00Z"))
    assert reply[1].detail == ""
    assert _id_of(store.standing(held)["101"].swipe) == "d1"


def test_a_late_swipe_is_not_undone_when_a_later_swipe_sits_between(held):
    """The undo took back the phone's last swipe before it, so an earlier one stands."""
    _record(held, _answer("u1", "undo", at="2026-12-01T10:05:00Z"))
    _record(held, _answer("s1", "skip", at="2026-12-01T10:04:00Z"))
    reply = _record(held, _answer("d1", "dislike", at="2026-12-01T10:03:00Z"))
    assert reply[0].detail == ""
    assert _id_of(store.standing(held)["101"].swipe) == "d1"
    assert {r.answer.answer_id: r.reason for r in store.history(held)}["s1"] == (
        store.UNDONE_BEFORE_ARRIVAL)


def test_two_undos_take_back_two_swipes(held):
    _record(held, _answer("a1", "like", at="2026-12-01T10:00:00Z"),
            _answer("a2", "dislike", at="2026-12-01T10:01:00Z"),
            _answer("a3", "favorite", at="2026-12-01T10:02:00Z"),
            _answer("u1", "undo", at="2026-12-01T10:03:00Z"),
            _answer("u2", "undo", at="2026-12-01T10:04:00Z"))
    assert _id_of(store.standing(held)["101"].swipe) == "a1"


def test_a_resent_undo_still_says_what_it_did(held):
    raws = (_answer("a1", "dislike"), _answer("u1", "undo", at="2026-12-01T10:01:00Z"))
    _record(held, *raws)
    again = _record(held, *raws)
    assert again[1].detail == "retracted 'a1'"


# ── settle, the one function that moves a state ──────────────────────────────

def test_settle_moves_waiting_answers_and_never_a_settled_one(held):
    _record(held, _answer("a1", "dislike"), _answer("a2", "like", content_id="2"))
    first, second = (r.arrival for r in store.history(held))
    store.settle(held, [first], State.KEPT, "a hand made playlist holds it")
    with pytest.raises(CratekitError, match="already kept"):
        store.settle(held, [second, first], State.APPLIED)
    states = [(r.state, r.reason) for r in store.history(held)]
    assert states == [(State.KEPT, "a hand made playlist holds it"), (State.WAITING, "")], (
        "a refused settle moves nothing")


@pytest.mark.parametrize(("state", "reason"), [
    (State.WAITING, ""), (State.KEPT, ""), (State.NO_EFFECT, "  "),
])
def test_settle_refuses_waiting_and_a_kept_or_no_effect_with_no_reason(held, state, reason):
    _record(held, _answer("a1", "dislike"))
    with pytest.raises(ValueError):
        store.settle(held, [store.history(held)[0].arrival], state, reason)
    assert store.history(held)[0].state is State.WAITING


def test_settle_refuses_an_arrival_that_never_came(held):
    with pytest.raises(CratekitError, match="no answer arrived"):
        store.settle(held, [42], State.APPLIED)


def test_verdicts_by_state_list_only_that_state(held):
    _record(held, _answer("a1", "dislike"), _answer("a2", "like", content_id="2"))
    store.settle(held, [store.history(held)[0].arrival], State.APPLIED)
    assert [r.answer.answer_id for r in store.history(held, state=State.WAITING)] == ["a2"]


# ── a malformed batch is refused whole ───────────────────────────────────────

@pytest.mark.parametrize(("bad", "says"), [
    (_answer("a2", "shrug"), "is not one of"),
    (_answer("a2", "genre", value="Not Declared"), "not a genre"),
    ({k: v for k, v in _answer("a2").items() if k != "phone"}, "no phone"),
    (_answer("a2", phone="  "), "no phone"),
    (_answer("a2", content_id=""), "no content_id"),
    ({k: v for k, v in _answer("a2").items() if k != "id"}, "no id"),
    ({k: v for k, v in _answer("a2").items() if k != "location"}, "no location"),
    (_answer("a2", "vocals", value="maybe"), "not yes or no"),
    (_answer("a2", "vocals"), "no value"),
    (_answer("a2", "like", value="yes"), "carries no value"),
    (_answer("a2", at="2026-12-01T10:00:00"), "no offset"),
    (_answer("a2", at="yesterday"), "not an ISO 8601"),
    (_answer("a2", phone=True), "not text"),
    ("not an object", "not an object"),
], ids=["kind", "genre", "no-phone", "blank-phone", "no-row", "no-id", "no-location",
        "vocals-value", "vocals-missing", "swipe-value", "naive-time", "bad-time",
        "bool-phone", "not-object"])
def test_a_malformed_answer_refuses_the_whole_batch(held, bad, says):
    with pytest.raises(CratekitError, match=says) as caught:
        _record(held, _answer("a1", "like"), bad)
    assert caught.value.cause.reason == "swipe-batch-invalid"
    assert caught.value.cause.detail["answer"] == 1
    assert store.history(held) == (), "nothing half recorded"


@pytest.mark.parametrize(("text", "says"), [
    ("{", "not JSON"), ("[]", "not a JSON object"),
    (_batch(_answer("a1"), version=2), "version"), (_batch(_answer("a1"), version=True), "version"),
    (_batch(_answer("a1"), version=1.0), "version"),
    (json.dumps({"version": 1}), "no list of answers"),
])
def test_a_malformed_batch_is_refused(text, says):
    with pytest.raises(CratekitError, match=says):
        answers.parse_batch(text, _is_genre)


def test_genres_named_only_for_a_genre_other_than_verified():
    assert answers.genres_named(_batch(_answer("a1", "genre", value="Synth Genre")))
    assert not answers.genres_named(_batch(_answer("a1", "genre", value="verified")))
    assert not answers.genres_named(_batch(_answer("a1", "like")))
    assert not answers.genres_named("{")
    assert answers.genres_named(_batch(_answer("a1", " genre ", value="Synth Genre")))


# ── the store itself ─────────────────────────────────────────────────────────

def test_the_store_survives_a_torn_write(tmp_path, monkeypatch):
    path = tmp_path / "swipe" / store.STORE_FILENAME
    with store.open_store(path=path) as opened:
        _record(opened, _answer("a1", "like"))
        real = store._insert
        calls = []

        def tear(*args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise OSError("the write was torn")
            return real(*args, **kwargs)

        with monkeypatch.context() as scoped:
            scoped.setattr(store, "_insert", tear)
            with pytest.raises(OSError):
                _record(opened, _answer("a2", "skip"), _answer("a3", "dislike"))
    with store.open_store(path=path) as reopened:
        assert [r.answer.answer_id for r in store.history(reopened)] == ["a1"]
        _record(reopened, _answer("a2", "skip"), _answer("a3", "dislike"))
        assert len(store.history(reopened)) == 3


def test_another_schema_version_is_refused(tmp_path):
    path = tmp_path / "swipe" / store.STORE_FILENAME
    store.open_store(path=path).close()
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE swipe_schema SET version = 99")
    with pytest.raises(CratekitError, match="schema 99"):
        store.open_store(path=path)


def test_the_store_is_owner_only(tmp_path):
    path = tmp_path / "swipe" / store.STORE_FILENAME
    store.open_store(path=path).close()
    assert path.stat().st_mode & 0o777 == config.PRIVATE_FILE_MODE


def test_the_state_entry_starts_empty_on_a_fork_and_is_never_restored():
    entry = config.state_file("swipe_answers")
    assert entry.root is config.StateRoot.LIBRARY
    assert entry.fork is config.ForkAnswer.STARTS_EMPTY
    assert entry.snapshot is config.SnapshotRole.NEVER_RESTORED
    assert entry.fork_why.strip() and entry.why.strip()


#: U986's deal verbs read the database, through ``rb_writer.read_only_copy`` only;
#: ``tests/test_swipe_deck.py`` holds them to that. U990's ``plan.py`` is the module
#: ``swipe plan`` reads its copy through, imported where that verb runs. U991's
#: ``apply.py`` and ``apply_cli.py`` are ``swipe apply``'s, which writes the database
#: through ``sync removed``'s commit; ``tests/test_swipe_apply.py`` holds them.
#: ``vocals.py`` is its vocals answers' plan, on that copy, and their My Tags through
#: ``metadata mytags-vocals``'s commit (U999); ``tests/test_swipe_vocals.py`` holds it.
#: ``favourites.py`` is its favourites' plan, on that copy (U992). U1000's ``genres.py``
#: plans on the same copy and writes through ``tag set``'s writer on the pass's handle;
#: ``tests/test_swipe_apply_genres.py`` holds it. ``marks.py`` plans Liked and Disliked
#: on that copy and writes their memberships in the genre Favorites' shape (U1003);
#: ``tests/test_swipe_settings.py`` holds it. U1024's ``energies.py`` plans the energy bands
#: chosen on that copy and writes through ``organize mirror-edits``' writer on the pass's
#: handle; ``tests/test_swipe_apply_energy.py`` holds it. ``placed.py`` reads the deal's copy
#: for where a track is filed now (R-3329); ``tests/test_swipe_placed.py`` holds it.
READS_A_COPY = {
    "deal_cli.py", "plan.py", "apply.py", "apply_cli.py", "favourites.py", "genres.py", "vocals.py",
    "marks.py", "energies.py", "placed.py",
}


def test_the_package_imports_nothing_that_reaches_rekordbox():
    """The answers, the store and the verbs over them; the modules that read a copy
    of the database are named in ``READS_A_COPY``."""
    reached = set()
    for source in PACKAGE.glob("*.py"):
        if source.name in READS_A_COPY:
            continue
        for node in ast.walk(ast.parse(source.read_text())):
            if isinstance(node, ast.ImportFrom) and node.module:
                reached.add(node.module)
            elif isinstance(node, ast.Import):
                reached.update(alias.name for alias in node.names)
    assert not {m for m in reached if m.startswith(("cratekit.write", "pyrekordbox",
                                                    "cratekit.core.rb", "sqlcipher"))}


# ── the verbs, through the real dispatcher ───────────────────────────────────

@pytest.fixture
def library(tmp_path, monkeypatch):
    root = tmp_path / "library"
    (root / "db").mkdir(parents=True)
    (root / "Music").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    on_disk = config.from_dict(valid_data(root, profile={"name": "custom"},
                                          modules={"swipe": True}))
    config.save(on_disk)
    config.reset_cache()
    yield on_disk
    config.reset_cache()


def _drive(argv):
    from cratekit import cli
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", *argv], stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


def test_record_and_verdicts_through_the_dispatcher(library, tmp_path):
    batch = tmp_path / "batch.json"
    batch.write_text(_batch(_answer("a1", "dislike"), _answer("a2", "genre", value="verified")))
    code, out, err = _drive(["swipe", "record", str(batch)])
    assert code == int(ExitCode.OK), err or out
    data = json.loads(out)["data"]
    assert [r["outcome"] for r in data["items"]] == [store.RECORDED, store.RECORDED]
    assert data["unresolved"] == 2
    with store.open_store(library) as held:
        store.settle(held, [store.history(held)[0].arrival], State.APPLIED)
    code, out, err = _drive(["swipe", "verdicts", "--state", "waiting"])
    assert code == int(ExitCode.OK), err or out
    data = json.loads(out)["data"]
    assert [(a["id"], a["state"]) for a in data["items"]] == [("a2", "waiting")]
    assert data["unresolved"] == 1
    code, out, err = _drive(["swipe", "verdicts"])
    assert [a["id"] for a in json.loads(out)["data"]["items"]] == ["a2", "a1"], (
        "listed by state, waiting before applied")
    assert store.store_path(library).is_file()


def test_record_refuses_a_malformed_batch_and_records_nothing(library, tmp_path):
    batch = tmp_path / "batch.json"
    batch.write_text(_batch(_answer("a1", "like"), _answer("a2", "shrug")))
    code, out, _err = _drive(["swipe", "record", str(batch)])
    assert code != int(ExitCode.OK)
    assert json.loads(out)["cause"]["reason"] == "swipe-batch-invalid"
    code, out, _err = _drive(["swipe", "verdicts"])
    assert json.loads(out)["data"] == {"queue": "swipe", "items": [], "unresolved": 0}


def test_record_refuses_a_batch_file_it_cannot_read(library, tmp_path):
    code, out, _err = _drive(["swipe", "record", str(tmp_path / "absent.json")])
    assert code != int(ExitCode.OK)
    assert json.loads(out)["cause"]["reason"] == "swipe-batch-invalid"


def test_a_genre_is_judged_by_the_active_taxonomy(library, tmp_path):
    batch = tmp_path / "batch.json"
    batch.write_text(_batch(_answer("a1", "genre", value="Not A Genre Anywhere")))
    code, out, _err = _drive(["swipe", "record", str(batch)])
    cause = json.loads(out)["cause"]
    assert cause["reason"] == "swipe-batch-invalid"
    assert cause["detail"]["genre"] == "Not A Genre Anywhere"


def test_a_genre_the_active_taxonomy_declares_is_recorded(library, tmp_path):
    from cratekit.core import active_taxonomy
    from cratekit.tagging import suggest

    declared = active_taxonomy.load(library)
    genre = next(b.display for b in declared.buckets if suggest.suggestable(declared, b.display))
    batch = tmp_path / "batch.json"
    batch.write_text(_batch(_answer("a1", "genre", value=genre)))
    code, out, err = _drive(["swipe", "record", str(batch)])
    assert code == int(ExitCode.OK), err or out
    with store.open_store(library) as held:
        assert store.history(held)[0].answer.value == genre


# ── several phones (U1058) ───────────────────────────────────────────────────


def test_a_later_answer_from_another_phone_wins_and_its_reversal_is_named(held):
    _record(held, _answer("a1", "like", phone="phone-a", at="2026-12-01T10:00:00Z"),
            _answer("b1", "dislike", phone="phone-b", at="2026-12-01T10:05:00Z"))
    rows = store.history(held)
    assert answers.latest(rows)["101"].swipe.answer.answer_id == "b1"
    assert answers.reversals(rows) == {rows[1].arrival: rows[0]}


def test_an_earlier_dislike_from_another_phone_leaves_the_later_like_standing(held):
    from cratekit.swipe import plan

    _record(held, _answer("a1", "like", phone="phone-a", at="2026-12-01T10:05:00Z"),
            _answer("b1", "dislike", phone="phone-b", at="2026-12-01T10:00:00Z"))
    rows = {one.answer.answer_id: one for one in store.history(held)}
    assert answers.latest(rows.values())["101"].swipe.answer.answer_id == "a1"
    assert plan.waiting_dislikes(rows.values()) == ()
    assert answers.reversals(rows.values()) == {rows["a1"].arrival: rows["b1"]}


def test_one_phone_changing_its_own_answer_is_no_reversal(held):
    _record(held, _answer("a1", "like", phone="phone-a", at="2026-12-01T10:00:00Z"),
            _answer("a2", "skip", phone="phone-a", at="2026-12-01T10:05:00Z"))
    assert answers.reversals(store.history(held)) == {}


def test_an_undo_on_one_phone_never_retracts_another_phones_answer(held):
    _record(held, _answer("a1", "dislike", phone="phone-a", at="2026-12-01T10:00:00Z"))
    replies = _record(held, _answer("u1", "undo", phone="phone-b", at="2026-12-01T10:05:00Z"))
    assert [r.outcome for r in replies] == [store.NOT_UNDONE]
    standing = answers.latest(store.history(held))["101"].swipe
    assert (standing.answer.answer_id, standing.state) == ("a1", State.WAITING)
