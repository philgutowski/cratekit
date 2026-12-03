"""U1068: Sift's New downloads, every unanswered track added in the last 30 days.

The window is pure in :mod:`cratekit.swipe.deck`; the deal and the source sheet's
count are driven on the disposable library ``test_swipe_deck`` builds, by the verb
and by the service's routes.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import date, timedelta

import pytest

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import deal_cli, deck
from tests.test_swipe_deck import _drive, _set_added, library  # noqa: F401 - the disposable library
from tests.test_swipe_service import API, _answer, _batch, _clip, _get, _pair, _post, served  # noqa: F401

TODAY = date(2026, 12, 3)


def _ago(days: int, today: date | None = None) -> str:
    return ((today or date.today()) - timedelta(days=days)).isoformat()


# ── the window, with no database ─────────────────────────────────────────────

@pytest.mark.parametrize(("days", "new"), [(0, True), (1, True), (29, True), (30, True),
                                            (31, False), (400, False)])
def test_the_window_holds_thirty_days_back_and_not_thirty_one(days, new):
    since = deck.window_start(TODAY, 30)
    assert since == "2026-11-03"
    assert deck.is_new(_ago(days, TODAY), since) is new


@pytest.mark.parametrize("added", [None, ""])
def test_a_row_with_no_day_added_is_never_new(added):
    assert deck.is_new(added, "2000-01-01") is False


def test_the_window_follows_the_setting():
    assert deck.window_start(TODAY, 1) == "2026-12-02"
    assert deck.window_start(TODAY, 7) == "2026-11-26"


def test_the_setting_defaults_to_thirty_days_and_refuses_zero():
    assert config.SwipeConfig().new_days == 30
    assert config._validate_swipe({"swipe": {"new_days": 3650}}) == []
    for bad in (0, -1, "30", True, 3651):
        problems = config._validate_swipe({"swipe": {"new_days": bad}})
        assert problems and "swipe.new_days" in problems[0]


# ── the deal verb ────────────────────────────────────────────────────────────

def _deal(*more):
    code, out, err = _drive(["swipe", "deal", "phone-a", *more])
    assert code == int(ExitCode.OK), err or out
    return [(item["content_id"], item["added"]) for item in json.loads(out)["data"]["items"]]


def test_a_new_deal_holds_the_window_and_nothing_older(library):  # noqa: F811 - the fixture imported above
    _set_added("1", _ago(30))
    _set_added("2", _ago(31))
    assert _deal("--source", "new") == [("1", _ago(30))]


def test_a_new_deal_is_newest_first_by_default_and_an_order_sent_overrides_it(library):  # noqa: F811 - the fixture imported above
    _set_added("1", _ago(29))
    _set_added("2", _ago(1))
    # Seeds whose shuffle of the two rows keeps row order, so only newest first gives 2, 1.
    for seed in ("0", "5", "7"):
        code, out, err = _drive(["swipe", "deal", f"phone-{seed}", "--source", "new", "--seed", seed])
        assert code == int(ExitCode.OK), err or out
        assert [i["content_id"] for i in json.loads(out)["data"]["items"]] == ["2", "1"]
    code, out, err = _drive(["swipe", "deal", "phone-o", "--source", "new", "--order", "oldest"])
    assert [i["content_id"] for i in json.loads(out)["data"]["items"]] == ["1", "2"]


def test_a_row_with_no_day_is_never_dealt_as_new(library):  # noqa: F811 - the fixture imported above
    _set_added("1", "")
    _set_added("2", _ago(2))
    assert _deal("--source", "new") == [("2", _ago(2))]


def test_an_empty_window_deals_nothing(library):  # noqa: F811 - the fixture imported above
    _set_added("1", _ago(31))
    _set_added("2", _ago(90))
    assert _deal("--source", "new") == []


def test_a_new_deal_names_no_playlist(library):  # noqa: F811 - the fixture imported above
    code, _out, _err = _drive(["swipe", "deal", "phone-a", "--source", "new", "--playlist", "21"])
    assert code != int(ExitCode.OK)
    code, _out, _err = _drive(["swipe", "deal", "phone-a", "--source", "old"])
    assert code != int(ExitCode.OK)


def test_the_whole_library_and_a_playlist_deal_are_unchanged(library):  # noqa: F811 - the fixture imported above
    _set_added("1", _ago(400))
    _set_added("2", _ago(1))
    assert sorted(_deal("--seed", "4")) == [("1", _ago(400)), ("2", _ago(1))]
    code, out, err = _drive(["swipe", "deal", "phone-p", "--playlist", "21"])
    assert [i["content_id"] for i in json.loads(out)["data"]["items"]] == ["2"]


def test_the_window_is_the_setting_read_by_the_mac(library):  # noqa: F811 - the fixture imported above
    _set_added("1", _ago(5))
    _set_added("2", _ago(2))
    narrow = dataclasses.replace(library, swipe=dataclasses.replace(library.swipe, new_days=3))
    config.save(narrow)
    config.reset_cache()
    assert _deal("--source", "new") == [("2", _ago(2))]


# ── the routes ───────────────────────────────────────────────────────────────

def _ids(reply):
    """The dealt rows in the order dealt."""
    assert reply.status == 200, reply.body
    return [t["content_id"] for t in reply.json()["tracks"]]


def test_the_playlists_reply_counts_new_rows_with_no_answer(served):  # noqa: F811 - the fixture imported above
    _clip(served, "2")
    _set_added("1", _ago(3))
    _set_added("2", _ago(10))
    phone, token = _pair(served)
    reply = _get(served, f"{API}/playlists", token).json()
    assert reply["version"] == 1 and reply["items"]
    assert reply["new"] == {"days": 30, "since": _ago(30), "count": 2}
    assert _post(served, f"{API}/answers", _batch(_answer(phone, "a1", content_id="1")),
                 token).status == 200
    assert _get(served, f"{API}/playlists", token).json()["new"]["count"] == 1


def test_the_count_leaves_out_a_new_row_with_no_clip_as_the_deal_does(served):  # noqa: F811 - the fixture imported above
    _set_added("1", _ago(40))
    _set_added("2", _ago(3))
    _phone, token = _pair(served)
    assert _get(served, f"{API}/playlists", token).json()["new"]["count"] == 0
    assert _get(served, f"{API}/deal?source=new", token).json()["tracks"] == []
    _clip(served, "2")
    assert _get(served, f"{API}/playlists", token).json()["new"]["count"] == 1


def test_a_genre_answer_alone_leaves_a_row_unanswered(served):  # noqa: F811 - the fixture imported above
    _set_added("1", _ago(3))
    _set_added("2", _ago(40))
    phone, token = _pair(served)
    _post(served, f"{API}/answers", _batch(
        _answer(phone, "g1", kind="genre", content_id="1", value="Deep House")), token)
    assert _get(served, f"{API}/playlists", token).json()["new"]["count"] == 1


def test_the_deal_route_deals_new_downloads_newest_first(served):  # noqa: F811 - the fixture imported above
    _clip(served, "2")
    _set_added("1", _ago(20))
    _set_added("2", _ago(2))
    _phone, token = _pair(served)
    reply = _get(served, f"{API}/deal?source=new", token)
    assert reply.status == 200, reply.body
    assert _ids(reply) == ["2", "1"]
    _phone, other = _pair(served)
    assert _ids(_get(served, f"{API}/deal?source=new&order=oldest", other)) == ["1", "2"]


def test_an_answered_row_leaves_new_downloads(served):  # noqa: F811 - the fixture imported above
    _clip(served, "2")
    _set_added("1", _ago(20))
    _set_added("2", _ago(2))
    phone, token = _pair(served)
    _post(served, f"{API}/answers", _batch(_answer(phone, "a1", content_id="2")), token)
    assert _ids(_get(served, f"{API}/deal?source=new", token)) == ["1"]


def test_an_empty_window_deals_an_empty_deck(served):  # noqa: F811 - the fixture imported above
    _set_added("1", _ago(31))
    _set_added("2", _ago(31))
    _phone, token = _pair(served)
    reply = _get(served, f"{API}/deal?source=new", token)
    assert reply.status == 200 and reply.json()["tracks"] == []
    assert _get(served, f"{API}/playlists", token).json()["new"]["count"] == 0


@pytest.mark.parametrize("query", ["source=old", "source=", "source=New", "source=new&playlist=21"])
def test_an_unknown_source_is_refused_with_words(served, query):  # noqa: F811 - the fixture imported above
    _phone, token = _pair(served)
    reply = _get(served, f"{API}/deal?{query}", token)
    assert reply.status == 400
    assert "source" in reply.json()["error"]["message"]


def test_a_deal_naming_no_source_still_shuffles_the_whole_library(served):  # noqa: F811 - the fixture imported above
    _clip(served, "2")
    _set_added("1", _ago(400))
    _set_added("2", _ago(1))
    _phone, token = _pair(served)
    assert sorted(_ids(_get(served, f"{API}/deal", token))) == ["1", "2"]


def test_new_downloads_counts_from_the_macs_date(library):  # noqa: F811 - the fixture imported above
    _set_added("1", "2026-11-03")
    _set_added("2", "2026-11-02")
    cfg = config.load()
    assert deal_cli.new_downloads(cfg, TODAY) == {"days": 30, "since": "2026-11-03", "count": 1}


def test_deal_items_refuses_a_source_beside_a_playlist_or_an_unknown_one(library):  # noqa: F811 - the fixture imported above
    cfg = config.load()
    for source, playlist in (("new", "21"), ("old", None)):
        with pytest.raises(ValueError, match="source"):
            deal_cli.deal_items(cfg, "phone-a", count=1, playlist=playlist, seed=1, source=source)
