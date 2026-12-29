"""U993: ``crate swipe serve``, the routes a paired phone calls, and pairing.

Most of these drive ``service.App.handle`` with no socket; one round trip goes
over the loopback address on a port the system picks, and nothing listens
anywhere else.
"""

from __future__ import annotations

import ast
import http.client
import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, clips, phones, serve_cli, service, store
from tests.test_swipe_deck import _drive, library  # noqa: F401 - the disposable library

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
API = service.PREFIX


class _Clock:
    def __init__(self) -> None:
        self.now = NOW
        self.mono = 1000.0


@pytest.fixture
def served(library, tmp_path):  # noqa: F811 - the fixture imported above
    """An app over the disposable library: row 1 has a clip and a cover, row 2 a
    clip alone after ``_clip``, and the app's files are one page."""
    folder = clips.cache_dir(library.library.root, library.library.volume_id)
    folder.mkdir(parents=True)
    (folder / "1.m4a").write_bytes(b"clip of one")
    (folder / "1.jpg").write_bytes(b"cover of one")
    clips.write_index(folder, {"1": {"clip": "1.m4a", "cover": "1.jpg"}})
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<p>swipe</p>", encoding="utf-8")
    (web / "app.js").write_text("export {};", encoding="utf-8")
    clock = _Clock()
    app = service.App(config.load(), web_root=web, now=lambda: clock.now,
                      clock=lambda: clock.mono)
    app.test_clock = clock
    return app


def _clip(app, row, *, cover=False):
    (app.folder / f"{row}.m4a").write_bytes(f"clip of {row}".encode())
    entries = clips.read_index(app.folder)
    entries[row] = {"clip": f"{row}.m4a", "cover": None}
    if cover:
        (app.folder / f"{row}.jpg").write_bytes(b"cover")
        entries[row]["cover"] = f"{row}.jpg"
    clips.write_index(app.folder, entries)


def _code(app):
    with store.open_store(app.cfg) as held:
        code, _expires = phones.new_code(held, app.test_clock.now)
    return code


def _post(app, path, payload, token=None):
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return app.handle("POST", path, _auth(token), body)


def _get(app, path, token=None):
    return app.handle("GET", path, _auth(token))


def _auth(token):
    return {"Authorization": f"Bearer {token}"} if token else {}


def _pair(app, name="phone"):
    reply = _post(app, f"{API}/pair", {"code": _code(app), "name": name})
    assert reply.status == 200, reply.body
    data = reply.json()
    assert data["version"] == 1
    return data["phone"], data["token"]


def _answer(phone, answer_id, kind="like", content_id="1", **more):
    return {"phone": phone, "id": answer_id, "content_id": content_id, "artist": "a",
            "title": "t", "location": "/x.mp3", "kind": kind,
            "phone_time": "2026-12-01T12:00:00Z", **more}


def _batch(*made):
    return {"version": 1, "answers": list(made)}


# ── pairing ──────────────────────────────────────────────────────────────────

def test_a_code_pairs_once_and_never_twice(served):
    code = _code(served)
    first = _post(served, f"{API}/pair", {"code": f"{code[:4]} {code[4:]}", "name": "mine"})
    assert first.status == 200
    again = _post(served, f"{API}/pair", {"code": code, "name": "thief"})
    assert again.status == 403 and again.json()["error"]["code"] == service.PAIR_REFUSED
    with store.open_store(served.cfg) as held:
        listed = phones.listed(held)
    assert [p.name for p in listed] == ["mine"]


def test_the_token_is_kept_only_as_its_hash(served):
    _phone, token = _pair(served)
    raw = store.store_path(served.cfg).read_bytes()
    assert token.encode() not in raw


def test_an_expired_code_refuses(served):
    code = _code(served)
    served.test_clock.now = NOW + timedelta(seconds=phones.CODE_SECONDS)
    reply = _post(served, f"{API}/pair", {"code": code})
    assert reply.status == 403
    served.test_clock.now = NOW + timedelta(seconds=phones.CODE_SECONDS - 1)
    assert _post(served, f"{API}/pair", {"code": code}).status == 200


def test_a_newer_code_ends_the_older_one(served):
    older = _code(served)
    newer = _code(served)
    assert _post(served, f"{API}/pair", {"code": older}).status == 403
    assert _post(served, f"{API}/pair", {"code": newer}).status == 200


def test_wrong_tries_spend_a_live_code(served):
    code = _code(served)
    wrong = f"{(int(code) + 1) % 10 ** 8:08d}"
    for _ in range(phones.CODE_TRIES):
        assert _post(served, f"{API}/pair", {"code": wrong}).status == 403
    assert _post(served, f"{API}/pair", {"code": code}).status == 403


def test_one_try_short_of_the_limit_leaves_the_code_live(served):
    code = _code(served)
    wrong = f"{(int(code) + 1) % 10 ** 8:08d}"
    for _ in range(phones.CODE_TRIES - 1):
        _post(served, f"{API}/pair", {"code": wrong})
    assert _post(served, f"{API}/pair", {"code": code}).status == 200


def test_too_many_wrong_codes_answer_429_until_the_window_passes(served):
    for index in range(service.PAIR_FAILURES):
        assert _post(served, f"{API}/pair", {"code": f"{index:08d}x"}).status == 403
    code = _code(served)
    limited = _post(served, f"{API}/pair", {"code": code})
    assert limited.status == 429 and limited.json()["error"]["code"] == service.PAIR_LIMITED
    served.test_clock.mono += service.PAIR_WINDOW_SECONDS + 1
    assert _post(served, f"{API}/pair", {"code": code}).status == 200


@pytest.mark.parametrize("body", [b"not json", b"[]", json.dumps({"name": "x"}).encode()])
def test_a_malformed_pairing_request_pairs_nothing(served, body):
    reply = served.handle("POST", f"{API}/pair", {}, body)
    assert reply.status in (400, 403)
    with store.open_store(served.cfg) as held:
        assert phones.listed(held) == ()


def test_a_nested_or_broken_request_answers_in_the_contracts_shape(served):
    deep = _post(served, f"{API}/pair", b"[" * 200_000)
    assert deep.status == 400 and deep.json()["error"]["code"] == service.REQUEST_INVALID
    _phone, token = _pair(served)
    deeper = _post(served, f"{API}/answers", b"[" * 200_000, token)
    assert deeper.status == 400 and deeper.json()["error"]["code"] == "swipe-batch-invalid"
    broken = served.handle("GET", "http://[x/api/v1/genres", {})
    assert broken.status == 400 and broken.json()["error"]["code"] == service.REQUEST_INVALID


def test_a_repeat_of_an_old_codes_digits_still_makes_a_code(served, monkeypatch):
    monkeypatch.setattr(phones.secrets, "randbelow", lambda _top: 12345678)
    assert _code(served) == _code(served) == "12345678"
    assert _post(served, f"{API}/pair", {"code": "12345678"}).status == 200
    # A repeat of a code already spent, too.
    assert _code(served) == "12345678"
    assert _post(served, f"{API}/pair", {"code": "12345678"}).status == 200


def test_a_phones_label_is_kept_printable_and_short():
    assert phones.name_of("my\x00phone\n") == "myphone"
    assert phones.name_of("x" * 100) == "x" * phones.NAME_LIMIT
    assert phones.name_of(42) == ""


# ── the token ────────────────────────────────────────────────────────────────

GUARDED = [
    ("GET", f"{API}/playlists"), ("GET", f"{API}/deal"), ("GET", f"{API}/clip/1"),
    ("GET", f"{API}/cover/1"), ("GET", f"{API}/genres"), ("POST", f"{API}/answers"),
    ("GET", f"{API}/history"), ("GET", f"{API}/status"), ("GET", f"{API}/no-such-route"),
    ("GET", API),
]


@pytest.mark.parametrize("method,path", GUARDED)
def test_no_token_a_wrong_token_and_a_revoked_token_get_one_answer(served, method, path):
    phone, token = _pair(served)
    _other, kept = _pair(served)
    with store.open_store(served.cfg) as held:
        phones.revoke(held, phone, NOW)
    body = json.dumps(_batch(_answer(phone, "a"))).encode()
    shown = [
        served.handle(method, path, headers, body)
        for headers in ({}, _auth("wrong" + token), _auth(token), {"Authorization": token},
                        {"Authorization": f"Basic {token}"}, _auth(" "))
    ]
    assert {reply.status for reply in shown} == {401}
    assert len({reply.body for reply in shown}) == 1
    assert shown[0].json()["error"]["code"] == service.TOKEN_REFUSED
    assert served.handle(method, path, _auth(kept), body).status != 401


def test_a_revoked_phone_cannot_record_answers(served):
    phone, token = _pair(served)
    with store.open_store(served.cfg) as held:
        phones.revoke(held, phone, NOW)
    assert _post(served, f"{API}/answers", _batch(_answer(phone, "a")), token).status == 401
    with store.open_store(served.cfg) as held:
        assert store.history(held) == ()


def test_a_revoke_keeps_that_phones_waiting_answers_and_no_others(served):
    """R-2270: a revoked phone's waiting answers are kept with the revoke's reason,
    its answer applied before the revoke stays applied, another phone's stay waiting."""
    lost, lost_token = _pair(served, "lost")
    other, other_token = _pair(served, "other")
    sent = _batch(_answer(lost, "a", "dislike"), _answer(lost, "b", "like", content_id="2"),
                  _answer(lost, "c", "dislike", content_id="3"))
    assert _post(served, f"{API}/answers", sent, lost_token).status == 200
    assert _post(served, f"{API}/answers", _batch(_answer(other, "a", "dislike")),
                 other_token).status == 200
    with store.open_store(served.cfg) as held:
        first = {one.answer.answer_id: one.arrival for one in store.history(held)
                 if one.answer.phone == lost}
        store.settle(held, (first["a"],), store.State.APPLIED)
        phones.revoke(held, lost, NOW)
        shown = {(one.answer.phone, one.answer.answer_id): (one.state, one.reason)
                 for one in store.history(held)}
        assert shown[(lost, "a")] == (store.State.APPLIED, "")
        assert shown[(lost, "b")] == (store.State.KEPT, phones.REVOKED)
        assert shown[(lost, "c")] == (store.State.KEPT, phones.REVOKED)
        assert shown[(other, "a")] == (store.State.WAITING, "")
        # A second revoke changes nothing.
        phones.revoke(held, lost, NOW + timedelta(minutes=1))
        assert {(one.answer.phone, one.answer.answer_id): (one.state, one.reason)
                for one in store.history(held)} == shown


def test_an_answer_recorded_after_its_phones_revoke_is_kept(served):
    """R-2270: a batch naming a revoked phone that reaches ``swipe record`` later is kept."""
    lost, _token = _pair(served, "lost")
    other, _kept = _pair(served, "other")
    with store.open_store(served.cfg) as held:
        phones.revoke(held, lost, NOW)
        sent = json.dumps(_batch(_answer(lost, "a", "dislike"), _answer(other, "a", "dislike")))
        replies = store.record(held, answers.parse_batch(sent, lambda _genre: False),
                               now="2026-12-01T12:01:00Z")
        assert [reply.detail for reply in replies] == [store.REVOKED, ""]
        shown = {one.answer.phone: (one.state, one.reason) for one in store.history(held)}
    assert shown == {lost: (store.State.KEPT, store.REVOKED), other: (store.State.WAITING, "")}


def test_the_header_name_is_read_in_any_case(served):
    _phone, token = _pair(served)
    reply = served.handle("GET", f"{API}/genres", {"authorization": f"bearer {token}"})
    assert reply.status == 200


# ── the routes ───────────────────────────────────────────────────────────────

def test_a_deal_carries_only_tracks_with_clips(served):
    _phone, token = _pair(served)
    reply = _get(served, f"{API}/deal?count=10", token)
    assert reply.status == 200, reply.body
    data = reply.json()
    assert [t["content_id"] for t in data["tracks"]] == ["1"]
    track = data["tracks"][0]
    assert track["clip"] == f"{API}/clip/1" and track["cover"] == f"{API}/cover/1"
    assert {"artist", "title", "genre", "location", "vocals", "hand_vocals",
            "favorite"} <= set(track)
    clip = _get(served, track["clip"], token)
    assert clip.status == 200 and clip.body == b"clip of one"
    assert clip.content_type == "audio/mp4"
    cover = _get(served, track["cover"], token)
    assert cover.body == b"cover of one" and cover.content_type == "image/jpeg"


def test_a_track_whose_clip_file_is_gone_is_not_dealt(served):
    _clip(served, "2")
    (served.folder / "2.m4a").unlink()
    _phone, token = _pair(served)
    tracks = _get(served, f"{API}/deal", token).json()["tracks"]
    assert [t["content_id"] for t in tracks] == ["1"]


def test_a_clip_with_no_cover_is_dealt_with_a_null_cover(served):
    _clip(served, "2")
    _phone, token = _pair(served)
    tracks = _get(served, f"{API}/deal?playlist=21", token).json()["tracks"]
    assert [(t["content_id"], t["cover"]) for t in tracks] == [("2", None)]
    assert _get(served, f"{API}/cover/2", token).status == 404


def test_two_phones_get_their_own_decks_and_histories(served):
    _clip(served, "2")
    first, first_token = _pair(served, "one")
    second, second_token = _pair(served, "two")
    dealt = _get(served, f"{API}/deal?count=50", first_token).json()
    assert sorted(t["content_id"] for t in dealt["tracks"]) == ["1", "2"]
    assert _get(served, f"{API}/deal", first_token).json()["tracks"] == []
    other = _get(served, f"{API}/deal", second_token).json()["tracks"]
    assert sorted(t["content_id"] for t in other) == ["1", "2"]
    _post(served, f"{API}/answers", _batch(_answer(first, "a", "skip")), first_token)
    _post(served, f"{API}/answers", _batch(_answer(second, "b", "like", "2")), second_token)
    mine = _get(served, f"{API}/history", first_token).json()["answers"]
    theirs = _get(served, f"{API}/history", second_token).json()["answers"]
    assert [(a["id"], a["kind"]) for a in mine] == [("a", "skip")]
    assert [(a["id"], a["content_id"]) for a in theirs] == [("b", "2")]


def test_a_batch_sent_twice_is_recorded_once_and_read_back_the_same(served):
    phone, token = _pair(served)
    batch = _batch(_answer(phone, "a", "dislike"), _answer(phone, "b", "vocals", value="yes"))
    first = _post(served, f"{API}/answers", batch, token)
    second = _post(served, f"{API}/answers", batch, token)
    assert first.status == second.status == 200
    assert first.json()["results"] == [
        {"phone": phone, "id": "a", "outcome": "recorded", "detail": ""},
        {"phone": phone, "id": "b", "outcome": "recorded", "detail": ""},
    ]
    # The read back names the same answers, each now said to be held already.
    assert second.json()["results"] == [
        {"phone": phone, "id": "a", "outcome": "already recorded", "detail": ""},
        {"phone": phone, "id": "b", "outcome": "already recorded", "detail": ""},
    ]
    assert _post(served, f"{API}/answers", batch, token).json() == second.json()
    with store.open_store(served.cfg) as held:
        assert len(store.history(held)) == 2


def test_a_malformed_batch_is_refused_whole(served):
    phone, token = _pair(served)
    broken = _answer(phone, "b", "frown")
    reply = _post(served, f"{API}/answers", _batch(_answer(phone, "a"), broken), token)
    assert reply.status == 400
    assert reply.json()["error"]["code"] == "swipe-batch-invalid"
    for body in (b"\xff\xfe", b"{", b"[]"):
        assert _post(served, f"{API}/answers", body, token).status == 400
    with store.open_store(served.cfg) as held:
        assert store.history(held) == ()


def test_a_batch_with_a_number_too_long_to_read_is_refused_whole(served):
    """U1225: the longest number Python reads is taken as any other, and one digit more
    is the batch's own refusal, never the service's internal error."""
    import sys

    phone, token = _pair(served)
    longest = sys.get_int_max_str_digits()

    def sent(digits: int) -> bytes:
        batch = json.dumps(_batch(_answer(phone, f"a{digits}"), _answer(phone, f"b{digits}", content_id=7)))
        return batch.replace('"content_id": 7', '"content_id": ' + "7" * digits).encode()

    refused = _post(served, f"{API}/answers", sent(longest + 1), token)
    said = refused.json()["error"]
    assert (refused.status, said["code"]) == (400, "swipe-batch-invalid")
    assert "a number too long to read" in said["message"]
    with store.open_store(served.cfg) as held:
        assert store.history(held) == ()
    assert _post(served, f"{API}/answers", sent(longest), token).status == 200
    with store.open_store(served.cfg) as held:
        assert len(store.history(held)) == 2


def test_a_batch_naming_another_phone_is_refused_whole(served):
    phone, token = _pair(served)
    other, _other_token = _pair(served)
    batch = _batch(_answer(phone, "a"), _answer(other, "b"))
    reply = _post(served, f"{API}/answers", batch, token)
    assert reply.status == 400 and reply.json()["error"]["code"] == "swipe-batch-invalid"
    with store.open_store(served.cfg) as held:
        assert store.history(held) == ()


def test_a_phone_paired_again_records_only_under_its_new_id(served):
    old, old_token = _pair(served)
    with store.open_store(served.cfg) as held:
        phones.revoke(held, old, NOW)
    assert _post(served, f"{API}/answers", _batch(_answer(old, "a")), old_token).status == 401
    new, token = _pair(served)
    assert _post(served, f"{API}/answers", _batch(_answer(old, "a")), token).status == 400
    alone = _post(served, f"{API}/answers", _batch(_answer(new, "b", "skip")), token)
    assert alone.status == 200
    assert [a["id"] for a in _get(served, f"{API}/history", token).json()["answers"]] == ["b"]


def test_the_history_is_newest_first_and_bounded(served):
    phone, token = _pair(served)
    made = [_answer(phone, f"a{n}", "skip", phone_time=f"2026-12-01T12:00:0{n}Z")
            for n in range(3)]
    _post(served, f"{API}/answers", _batch(*made), token)
    shown = _get(served, f"{API}/history?limit=2", token).json()["answers"]
    assert [a["id"] for a in shown] == ["a2", "a1"]
    assert set(shown[0]) == {"id", "content_id", "artist", "title", "kind", "value",
                             "phone_time", "state", "reason"}
    for bad in ("0", "201", "x", "", "%C2%B2", "%EF%BC%96", "9" * 5000):
        assert _get(served, f"{API}/history?limit={bad}", token).status == 400


def _ids(reply):
    assert reply.status == 200, reply.body
    return sorted(t["content_id"] for t in reply.json()["tracks"])


def test_a_switch_deals_the_rows_let_go_again_at_once(served):
    """U1027: under the whole library, then a playlist, then back, each deal naming
    what the phone let go at the switch before it."""
    _clip(served, "2")
    _phone, token = _pair(served)
    assert _ids(_get(served, f"{API}/deal?count=50", token)) == ["1", "2"]
    assert _ids(_get(served, f"{API}/deal?count=50&playlist=21", token)) == []
    assert _ids(_get(served, f"{API}/deal?count=50&playlist=21&released=1,2", token)) == ["2"]
    assert _ids(_get(served, f"{API}/deal?count=50&released=2", token)) == ["1", "2"]
    assert _ids(_get(served, f"{API}/deal?count=50&released=", token)) == []


def test_a_release_names_only_this_phones_deals(served):
    _clip(served, "2")
    _first, first_token = _pair(served, "one")
    _second, second_token = _pair(served, "two")
    assert _ids(_get(served, f"{API}/deal?count=50", first_token)) == ["1", "2"]
    assert _ids(_get(served, f"{API}/deal?count=50", second_token)) == ["1", "2"]
    assert _ids(_get(served, f"{API}/deal?count=50&released=1,7", second_token)) == ["1"]
    assert _ids(_get(served, f"{API}/deal?count=50", first_token)) == []


def test_a_revoked_phones_release_is_refused(served):
    phone, token = _pair(served)
    assert _ids(_get(served, f"{API}/deal", token)) == ["1"]
    with store.open_store(served.cfg) as held:
        phones.revoke(held, phone, NOW)
        before = store.dealt(held)
    assert _get(served, f"{API}/deal?released=1", token).status == 401
    with store.open_store(served.cfg) as held:
        assert store.dealt(held) == before


@pytest.mark.parametrize("released", ["1,,2", "../1", "1%2C%2F", ",".join(["1"] * 1001)])
def test_a_malformed_release_is_refused_and_lets_nothing_go(served, released):
    _phone, token = _pair(served)
    assert _ids(_get(served, f"{API}/deal", token)) == ["1"]
    assert _get(served, f"{API}/deal?released={released}", token).status == 400
    assert _ids(_get(served, f"{API}/deal", token)) == []


@pytest.mark.parametrize("query", ["count=0", "count=51", "count=two", "playlist=",
                                   "count=%C2%B2", "count=" + "9" * 5000])
def test_a_deal_outside_its_bounds_is_refused(served, query):
    _phone, token = _pair(served)
    assert _get(served, f"{API}/deal?{query}", token).status == 400


def test_an_unknown_playlist_answers_404_with_its_reason(served):
    _phone, token = _pair(served)
    reply = _get(served, f"{API}/deal?playlist=99", token)
    assert reply.status == 404
    assert reply.json()["error"]["code"] == "swipe-playlist-unknown"


def test_the_playlists_and_the_genres_are_versioned_json(served):
    _phone, token = _pair(served)
    tree = _get(served, f"{API}/playlists", token).json()
    assert tree["version"] == 1 and any(item["id"] == "20" for item in tree["items"])
    genres = _get(served, f"{API}/genres", token).json()
    assert genres["version"] == 1 and genres["genres"]
    assert genres["taxonomy"] == served.cfg.taxonomy.template


def test_the_genres_route_offers_every_genre_folder_and_keeps_the_old_shape(served):
    """U1065: every genre folder a word files into, non electronic ones included;
    ``genres`` stays the words alone, so an older phone offers the same folders."""
    from cratekit.core import active_taxonomy
    from cratekit.swipe import genres as genre_folders
    from cratekit.swipe.cli import _is_genre

    _phone, token = _pair(served)
    reply = _get(served, f"{API}/genres", token).json()
    offered = genre_folders.folders(active_taxonomy.load(served.cfg))
    assert reply["folders"] == [one.to_json() for one in offered]
    assert reply["genres"] == [one["genre"] for one in reply["folders"]]
    assert all(isinstance(word, str) for word in reply["genres"])
    rock = {"genre": "Rock", "folder": "Rock", "parent": "NonElectronic"}
    pop = {"genre": "NonElectronic / Pop", "folder": "Pop", "parent": "NonElectronic"}
    assert rock in reply["folders"] and pop in reply["folders"]
    assert reply["genres"][0] == "Deep House" and "NonElectronic" not in reply["genres"]
    batch = json.dumps({"answers": [{"kind": "genre", "value": "x"}]})
    accepts = _is_genre(served.cfg, batch)
    assert all(accepts(word) for word in reply["genres"]), "a genre the phone offers is never refused"


def test_a_genre_the_taxonomy_turns_down_reaches_the_phone_with_its_reason(served):
    """U1214: the phone is told why, not only that the word is not a genre."""
    from cratekit.core import active_taxonomy

    phone, token = _pair(served)
    sent = _batch(_answer(phone, "a", "genre", value="Electronica"))
    refused = _post(served, f"{API}/answers", sent, token)
    said = refused.json()["error"]
    assert (refused.status, said["code"]) == (400, "swipe-batch-invalid")
    reason = active_taxonomy.load(served.cfg).folder_problem("Electronica")
    assert "too coarse" in reason and reason in said["message"]


def test_the_playlists_route_names_each_playlists_live_members(served):
    """U1045: the phone filters the tracks it holds by playlist, so the route gives
    each plain playlist its live rows; a folder names none."""
    _phone, token = _pair(served)
    items = _get(served, f"{API}/playlists", token).json()["items"]
    crates = next(item for item in items if item["id"] == "20")
    assert "members" not in crates
    assert crates["children"][0]["members"] == ["2"]


def test_a_route_with_the_wrong_method_is_refused(served):
    _phone, token = _pair(served)
    assert served.handle("POST", f"{API}/deal", _auth(token), b"{}").status == 405
    assert _get(served, f"{API}/answers", token).status == 405
    assert _get(served, f"{API}/pair").status == 405
    assert served.handle("POST", "/index.html", {}, b"").status == 405


# ── paths ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("address", [
    "../1.m4a", "..%2F1.m4a", "%2E%2E%2Findex.json", "..", "1/../1", "%2Fetc%2Fpasswd",
])
def test_a_clip_address_with_a_parent_hop_is_refused(served, address):
    _phone, token = _pair(served)
    assert _get(served, f"{API}/clip/{address}", token).status == 404
    assert _get(served, f"{API}/cover/{address}", token).status == 404


@pytest.mark.parametrize("named", ["../outside.m4a", "/tmp/outside.m4a", "sub/inner.m4a",
                                   "linked.m4a", "", "."])
def test_an_index_naming_a_file_outside_the_cache_is_refused(served, tmp_path, named):
    outside = served.folder.parent / "outside.m4a"
    outside.write_bytes(b"secret")
    (served.folder / "sub").mkdir()
    (served.folder / "sub" / "inner.m4a").write_bytes(b"inner")
    (served.folder / "linked.m4a").symlink_to(outside)
    clips.write_index(served.folder, {"1": {"clip": named, "cover": None}})
    _phone, token = _pair(served)
    assert _get(served, f"{API}/clip/1", token).status == 404
    assert _get(served, f"{API}/deal", token).json()["tracks"] == []


@pytest.mark.parametrize("path", [
    "/../index.html", "/%2e%2e/index.html", "/..%2Findex.html", "/web/index.html",
    "/.hidden.js", "/index.py", "/app.js/", "/%00.js",
])
def test_a_web_path_outside_the_apps_folder_is_refused(served, path):
    (served.web_root / ".hidden.js").write_text("x", encoding="utf-8")
    (served.web_root / "index.py").write_text("x", encoding="utf-8")
    assert _get(served, path).status == 404


def test_the_apps_files_are_served_without_a_token(served):
    page = _get(served, "/")
    assert page.status == 200 and page.body == b"<p>swipe</p>"
    assert page.content_type.startswith("text/html")
    script = _get(served, "/app.js")
    assert script.status == 200 and script.content_type.startswith("text/javascript")
    assert _get(served, "/missing.js").status == 404


def test_the_apps_files_carry_the_contracts_framing_policy(served):
    assert _get(served, "/").headers == {"Content-Security-Policy": "frame-ancestors 'none'"}


def test_the_apps_files_are_read_from_inside_the_package():
    assert service.WEB_ROOT == Path(service.__file__).resolve().parent / "web"
    assert (service.WEB_ROOT / "index.html").is_file()
    assert (service.WEB_ROOT / "contract.json").is_file()


def test_every_route_of_the_contract_is_served_with_its_shape(served):
    """U995's contract, read from the package: each route answers, and the
    replies carry the keys it names."""
    contract = json.loads((service.WEB_ROOT / "contract.json").read_text(encoding="utf-8"))
    assert contract["version"] == service.VERSION and contract["prefix"] == API
    phone, token = _pair(served)
    shapes = {}
    for name, route in contract["routes"].items():
        path = route["path"].replace("{content_id}", "1")
        if name == "pair":
            reply = _post(served, path, {"code": _code(served), "name": "x"})
        elif name == "answers":
            reply = _post(served, path, _batch(_answer(phone, "z")), token)
        elif name == "approve":
            # U1010: nothing waits here and this service has no dispatcher, so it is
            # refused; the applied reply's shape is driven in test_swipe_approve.
            assert route["method"] == "POST"
            assert _post(served, path, {"digest": "x"}, token).status in (409, 503)
            continue
        elif name == "land":
            # U1187: this service has no dispatcher, so it is refused; the landed reply's
            # shape is driven in test_swipe_landing.
            assert route["method"] == "POST"
            assert _post(served, path, {"run_id": "r", "digest": "x"}, token).status in (403, 409, 503)
            continue
        else:
            assert route["method"] == "GET"
            reply = _get(served, path, token)
        assert reply.status == 200, (name, reply.body)
        if isinstance(route["reply"], dict):
            shapes[name] = (set(route["reply"]), set(reply.json()))
    for name, (named, given) in shapes.items():
        assert named == given, name
    contract_result = set(contract["routes"]["answers"]["reply"]["results"][0])
    given = _post(served, f"{API}/answers", _batch(_answer(phone, "z")), token).json()
    assert set(given["results"][0]) == contract_result
    guarded = {route["path"] for route in contract["routes"].values() if route["token"]}
    for path in guarded:
        assert _get(served, path.replace("{content_id}", "1")).status == 401
        assert _post(served, path.replace("{content_id}", "1"), {"digest": "x"}).status == 401


# ── the socket ───────────────────────────────────────────────────────────────

def test_the_service_binds_loopback_and_nothing_else(served):
    server = service.make_server(served, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address[:2]
        assert host == "127.0.0.1" == service.LOOPBACK
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("GET", f"{API}/genres")
        reply = conn.getresponse()
        assert reply.status == 401
        assert reply.getheader("Cache-Control") == "no-store"
        assert json.loads(reply.read())["error"]["code"] == service.TOKEN_REFUSED
        conn.close()
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("POST", f"{API}/answers", body=b"x" * 10,
                     headers={"Content-Length": str(service.MAX_BODY + 1)})
        assert conn.getresponse().status == 413
        conn.close()
    finally:
        server.shutdown()
        server.server_close()


def test_a_restart_after_a_served_request_binds_the_same_port(served):
    server = service.make_server(served, 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("GET", "/")
        conn.getresponse().read()
        conn.close()
    finally:
        server.shutdown()
        server.server_close()
    again = service.make_server(served, port)
    again.server_close()


def test_serve_takes_no_option_to_listen_anywhere_else():
    import argparse

    parser = argparse.ArgumentParser()
    serve_cli.build_serve(parser, None)
    flags = {flag for action in parser._actions for flag in action.option_strings}
    assert flags == {"-h", "--help", "--port"}
    with pytest.raises(SystemExit):
        parser.parse_args(["--host", "0.0.0.0"])
    tree = ast.parse(Path(service.__file__).read_text(encoding="utf-8"))
    hosts = {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant)
             and isinstance(node.value, str) and node.value.count(".") == 3
             and node.value.replace(".", "").isdigit()}
    assert hosts == {"127.0.0.1"}


def test_the_service_touches_no_rekordbox_and_no_outside_service():
    forbidden = {"subprocess", "socket", "urllib.request", "requests", "httpx",
                 "http.client", "cratekit.core.rb_writer", "cratekit.core.session",
                 "cratekit.core.rb_process"}
    for module in (service, phones, serve_cli):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        named = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                named |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                named.add(node.module or "")
                named |= {f"{node.module}.{alias.name}" for alias in node.names}
        assert not named & forbidden, (module.__name__, named & forbidden)
        assert "rb_writer" not in Path(module.__file__).read_text(encoding="utf-8")


# ── the verbs ────────────────────────────────────────────────────────────────

def test_pair_shows_a_code_a_phone_can_spend(library):  # noqa: F811
    code, out, err = _drive(["swipe", "pair", "--cap", "remove"])
    assert code == int(ExitCode.OK), err or out
    summary = json.loads(out)["data"]["summary"]
    assert len(summary["code"]) == phones.CODE_DIGITS and summary["code"].isdigit()
    app = service.App(config.load())
    reply = _post(app, f"{API}/pair", {"code": summary["code"], "name": "x"})
    assert reply.status == 200


def test_phones_lists_and_revokes(library):  # noqa: F811
    app = service.App(config.load())
    with store.open_store(app.cfg) as held:
        code, _expires = phones.new_code(held, datetime.now(timezone.utc))
    phone = _post(app, f"{API}/pair", {"code": code, "name": "mine"}).json()["phone"]
    code, out, err = _drive(["swipe", "phones", "--revoke", phone])
    assert code == int(ExitCode.OK), err or out
    [item] = json.loads(out)["data"]["items"]
    assert item["phone"] == phone and item["label"] == "mine" and item["revoked_at"]
    assert "token" not in json.dumps(item)
    import io

    from cratekit import cli
    shown = io.StringIO()
    cli.run(["swipe", "phones"], stdout=shown, stderr=io.StringIO())
    assert phone in shown.getvalue() and "revoked_at=2" in shown.getvalue()
    code, out, _err = _drive(["swipe", "phones", "--revoke", "phone-none"])
    assert json.loads(out)["cause"]["reason"] == "swipe-phone-unknown"


def test_serve_runs_until_stopped_and_says_where(library, monkeypatch):  # noqa: F811
    seen = {}

    def stopped(server):
        seen["address"] = server.server_address[:2]

    monkeypatch.setattr(serve_cli, "run_until_stopped", stopped)
    code, out, err = _drive(["swipe", "serve", "--port", "0"])
    assert code == int(ExitCode.OK), err or out
    summary = json.loads(out)["data"]["summary"]
    assert summary["address"] == "127.0.0.1" and seen["address"][0] == "127.0.0.1"


# ── U1009: the Mac's status ──────────────────────────────────────────────────


def _tables(cfg):
    with store.open_store(cfg) as held:
        names = [r[0] for r in held.conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        return {name: held.conn.execute(f"SELECT * FROM {name}").fetchall() for name in names}  # noqa: S608


def test_the_status_reads_this_phones_count_and_the_last_runs_reason(served, monkeypatch):
    from cratekit.swipe import auto_apply, status

    # U1080: the live blockers, read by status.blockers for the served library.
    held_by = [{"code": "rekordbox_open", "known": True}]
    asked = []
    monkeypatch.setattr(status, "blockers", lambda cfg, **_: asked.append(cfg) or held_by)
    mine, token = _pair(served, "mine")
    theirs, other = _pair(served, "theirs")
    assert _post(served, f"{API}/answers", _batch(_answer(mine, "a", "dislike")), token).status == 200
    assert _post(served, f"{API}/answers", _batch(
        _answer(theirs, "b", "dislike", content_id="2"), _answer(theirs, "c", "favorite", content_id="3"),
    ), other).status == 200
    reply = _get(served, f"{API}/status", token)
    assert reply.status == 200
    assert reply.json() == {"version": 1, "reason": "needs_person", "last_apply": None, "waiting": 1,
                            "applying": False, "starts_in": None, "blockers": held_by, "over_limit": None}
    assert asked and asked[0] is served.cfg
    assert _get(served, f"{API}/status", other).json()["waiting"] == 2
    served.runner = auto_apply.Runner(served.cfg, lambda _cfg: None)
    with store.open_store(served.cfg) as held:
        store.record_run(held, store.UnattendedRun(outcome=auto_apply.WAITED, reason=auto_apply.REKORDBOX))
    assert _get(served, f"{API}/status", token).json()["reason"] == "rekordbox_open"


def test_the_status_says_a_run_under_way_until_it_ends(served):
    from cratekit.swipe import auto_apply

    entered, release = threading.Event(), threading.Event()
    # Its wait for the answers to stop is long over (U1229), so the run is under way.
    now = iter(range(0, 100_000, 1000))
    served.runner = auto_apply.Runner(
        served.cfg, lambda _cfg: (entered.set(), release.wait(10)), clock=lambda: next(now))
    phone, token = _pair(served)
    assert _get(served, f"{API}/status", token).json()["applying"] is False
    assert _post(served, f"{API}/answers", _batch(_answer(phone, "a", "dislike")), token).status == 200
    assert entered.wait(10)
    assert _get(served, f"{API}/status", token).json()["applying"] is True
    release.set()
    served.runner.join(10)
    assert _get(served, f"{API}/status", token).json()["applying"] is False


def test_the_status_changes_nothing(served):
    phone, token = _pair(served)
    assert _post(served, f"{API}/answers", _batch(_answer(phone, "a", "dislike")), token).status == 200
    before = _tables(served.cfg)
    for _ in range(3):
        assert _get(served, f"{API}/status", token).status == 200
    assert _tables(served.cfg) == before


def test_a_revoked_phone_is_refused_its_status(served):
    phone, token = _pair(served)
    assert _get(served, f"{API}/status", token).status == 200
    with store.open_store(served.cfg) as held:
        phones.revoke(held, phone, NOW)
    assert _get(served, f"{API}/status", token).status == 401
    assert served.handle("POST", f"{API}/status", _auth(token)).status == 401


# ── U1011: when each phone last synced ───────────────────────────────────────


def _answer_at(held, phone: str, at: str) -> None:
    held.conn.execute(
        "INSERT INTO answers (phone, answer_id, content_id, artist, title, location, kind, "
        "value, phone_time, recorded_at, state) VALUES (?, ?, '1', 'a', 't', 'l', 'like', '', ?, ?, "
        "'waiting')", (phone, f"answer-{at}", at, at))


def _dealt_at(held, phone: str, content_id: str, at: str) -> None:
    held.conn.execute(
        "INSERT INTO dealt (phone, content_id, dealt_at, after_arrival) VALUES (?, ?, ?, 0)",
        (phone, content_id, at))


def test_phones_says_when_each_phone_last_synced(library):  # noqa: F811
    cfg = config.load()
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with store.open_store(cfg) as held:
        ids = []
        for name in ("answered", "dealt", "silent"):
            code, _expires = phones.new_code(held, now)
            ids.append(phones.exchange(held, code, name, now)[0])
        answered, dealt, silent = ids
        # The latest answer is the one recorded last, and a deal after it is later still.
        _answer_at(held, answered, "2026-01-02T00:00:00.000000Z")
        _answer_at(held, answered, "2026-01-03T00:00:00.000000Z")
        _dealt_at(held, answered, "9", "2026-01-01T12:00:00.000000Z")
        _dealt_at(held, dealt, "1", "2026-01-04T00:00:00.000000Z")
        _dealt_at(held, dealt, "2", "2026-01-05T00:00:00.000000Z")
        _answer_at(held, dealt, "2026-01-04T12:00:00.000000Z")
        held.conn.commit()
    code, out, err = _drive(["swipe", "phones"])
    assert code == int(ExitCode.OK), err or out
    synced = {item["label"]: item["last_synced"] for item in json.loads(out)["data"]["items"]}
    assert synced == {"answered": "2026-01-03T00:00:00.000000Z",
                      "dealt": "2026-01-05T00:00:00.000000Z", "silent": None}


def test_the_later_of_two_spellings_is_read_as_a_time():
    assert phones._later("2026-01-02T00:00:00+00:00", "2026-01-01T23:00:00.000000Z") == \
        "2026-01-02T00:00:00+00:00"
    assert phones._later(None, "") is None
    assert phones._later("t", "2026-01-01T00:00:00Z") == "2026-01-01T00:00:00Z"
    assert phones._later("t", None) == "t"


# ── U1046: the deal by the day added ─────────────────────────────────────────

def test_the_deal_route_takes_the_order_and_refuses_an_unknown_one(served):
    from tests.test_swipe_deck import _set_added

    _clip(served, "2")
    _set_added("1", "2025-06-01")
    _set_added("2", "2026-02-03")
    _phone, token = _pair(served)
    for bad in ("random", "Newest", ""):
        assert _get(served, f"{API}/deal?order={bad}", token).status == 400
    reply = _get(served, f"{API}/deal?order=newest", token)
    assert reply.status == 200, reply.body
    assert [(t["content_id"], t["added"]) for t in reply.json()["tracks"]] == [
        ("2", "2026-02-03"), ("1", "2025-06-01")]
    _phone, other = _pair(served)
    assert _ids(_get(served, f"{API}/deal?order=oldest", other)) == ["1", "2"]


# ── U1058: each phone's share ────────────────────────────────────────────────


def test_the_shares_say_this_phone_and_all_phones_and_a_revoked_phone_holds_nothing(served):
    mine, token = _pair(served, "mine")
    theirs, other = _pair(served, "theirs")
    _clip(served, "2")
    with store.open_store(served.cfg) as held:
        for phone, row in ((mine, "1"), (theirs, "2"), (theirs, "1")):
            held.conn.execute(
                "INSERT INTO dealt (phone, content_id, dealt_at, after_arrival) VALUES (?, ?, ?, 0)",
                (phone, row, "2026-12-01T11:00:00.000000Z"))
        held.conn.commit()
    assert _post(served, f"{API}/answers", _batch(
        _answer(mine, "a", "dislike", content_id="3"), _answer(mine, "b", "favorite", content_id="4"),
    ), token).status == 200
    assert _post(served, f"{API}/answers", _batch(_answer(theirs, "c", "dislike", content_id="5")),
                 other).status == 200
    with store.open_store(served.cfg) as held:
        arrival = next(r.arrival for r in store.history(held) if r.answer.answer_id == "c")
        store.settle(held, [arrival], answers.State.APPLIED)
    reply = _get(served, f"{API}/shares", token)
    assert reply.status == 200
    assert reply.json() == {
        "version": 1,
        "phone": {"waiting": 2, "applied": 0, "held": 1},
        # Row 1 is held by both phones and counted once.
        "phones": {"waiting": 2, "applied": 1, "held": 2},
    }
    assert _get(served, f"{API}/shares", other).json()["phone"] == {"waiting": 0, "applied": 1, "held": 2}
    with store.open_store(served.cfg) as held:
        phones.revoke(held, theirs, NOW)
    assert _get(served, f"{API}/shares", token).json()["phones"] == {"waiting": 2, "applied": 1, "held": 1}
    # The status reply is as it was: the shares are a route of their own.
    assert set(_get(served, f"{API}/status", token).json()) == {
        "version", "reason", "last_apply", "waiting", "applying", "starts_in",
        "blockers", "over_limit"}


def test_phones_lists_the_tracks_each_phone_holds(library):  # noqa: F811
    app = service.App(config.load())
    with store.open_store(app.cfg) as held:
        code, _expires = phones.new_code(held, datetime.now(timezone.utc))
    phone = _post(app, f"{API}/pair", {"code": code, "name": "mine"}).json()["phone"]
    with store.open_store(app.cfg) as held:
        held.conn.execute(
            "INSERT INTO dealt (phone, content_id, dealt_at, after_arrival) VALUES (?, '1', ?, 0)",
            (phone, phones.stamp(datetime.now(timezone.utc))))
        held.conn.commit()
    code, out, err = _drive(["swipe", "phones"])
    assert code == int(ExitCode.OK), err or out
    [item] = json.loads(out)["data"]["items"]
    assert item["label"] == "mine" and item["held"] == 1
