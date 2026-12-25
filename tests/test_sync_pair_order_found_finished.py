"""R-3084: a stopped order a sync only found finished, sending no move, says when once its list is no older than any move sent. D1 applies."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_plan, pair_stopped, pair_write
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order_after_stop import _finished, _hours_on, _over, _tidal, _twice
from tests.test_sync_pair_order_since import (
    SIDES,
    _on_tidal,
    _served_short,
    _served_whole,
    _skipping,
    _stops_before_a_move,
)
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _landed(pair: Twice) -> None:
    """Tidal put to 2, 1, 4, 3 with rekordbox skipped, rekordbox to 4, 3, 2, 1, the sync stopped at its last move, which landed."""
    _on_tidal(pair, "2143")
    _skipping("rekordbox")
    pair.puts(*"4321")
    pair.stopped_by(lands=True, move=2)
    assert _tidal(pair) == "4321"


def _skips(pair: Twice, hours: float, *, side: str = "rekordbox", times: int = 1) -> str:
    """Syncs that skip ``side`` this many hours on, and when Tidal is then said to have come to stand in the order kept."""
    _hours_on(pair, hours)
    for _ in range(times):
        pair.right()
        _skipping(side)
    assert _over(pair)
    return pair.pair().order_left.finished_at


def _hours(said: str) -> float:
    """How many hours from now ``said`` is, to a tenth."""
    return round((datetime.fromisoformat(said) - datetime.now(UTC)) / timedelta(hours=1), 1)


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("hours", (6.1, 30))
def test_an_order_found_finished_past_the_six_hours_says_when_and_an_older_one_then_leads(four, hours, skipped):
    """The card: Tidal put back to 1, 2, 3, 4 was undone, and both sides ended 4, 3, 2, 1."""
    _landed(four)
    moves = len(four.provider.moves)
    assert _hours(_skips(four, hours, side=skipped)) == hours and len(four.provider.moves) == moves
    _hours_on(four, hours + 7)
    _on_tidal(four, "1234")
    _twice(four)
    _settled_as(four, *"1234")


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("hours", (0, 5.9))
def test_within_the_six_hours_it_says_none_and_an_older_order_is_nobodys(four, hours, skipped):
    _landed(four)
    assert _skips(four, hours, side=skipped) == ""
    _hours_on(four, hours + 7)
    _on_tidal(four, "1234")
    _twice(four)
    _settled_as(four, *"4321")


def test_an_older_order_waits_six_hours_from_the_list_that_said_when(four):
    """1, 2, 3, 4 may be a list from just before that one, so five hours on it is nobody's."""
    _landed(four)
    said = _skips(four, 7)
    _on_tidal(four, "1234")
    assert _skips(four, 12, side="account", times=2) == said
    assert four.held == list("4321")
    _hours_on(four, 13.1)
    _twice(four)
    _settled_as(four, *"1234")


def test_the_time_is_said_once_and_not_again_at_each_sync_since(four):
    """Else a pair synced daily with a side skipped would never be past it."""
    _landed(four)
    assert _skips(four, 1) == ""
    said = _skips(four, 7)
    assert _hours(said) == 7
    for hours, side in ((9, "rekordbox"), (11, "account"), (12.9, "rekordbox")):
        assert _skips(four, hours, side=side) == said
    _hours_on(four, 13.1)
    _on_tidal(four, "1234")
    _twice(four)
    _settled_as(four, *"1234")


@pytest.mark.parametrize("hours", (0, 5.9))
@pytest.mark.parametrize(
    "orders, moves, served",
    ((("4321", "3214"), (3, 2), "3214"), (("4321",), (3,), "1423")),
    ids=("another-stop-passed-it", "off-the-moves-way"),
)
def test_a_half_done_order_never_leads_over_one_an_old_list_showed_finished(four, orders, moves, served, hours):
    """Tidal stands half way, where the last stop left it, however long after."""
    for order, move in zip(orders, moves, strict=True):
        four.puts(*order)
        four.stopped_by(lands=True, move=move)
    there = _tidal(four)
    four.puts(*served)
    _on_tidal(four, served)
    assert _skips(four, hours, times=2) == "" and there != served
    _on_tidal(four, there)
    assert _skips(four, 7, side="account") == ""
    _hours_on(four, 14)
    _twice(four)
    _settled_as(four, *served)


def test_the_hours_count_from_the_last_move_a_stop_sent_never_its_first(four):
    """The last of a long order's moves went three hours after the first."""
    _on_tidal(four, "2143")
    _skipping("rekordbox")
    four.puts(*"4321")
    began = len(four.provider.moves)
    with four.monkeypatch.context() as slowly:
        slowly.setattr(
            pair_write,
            "timestamp",
            lambda: (datetime.now(UTC) + timedelta(hours=3 * (len(four.provider.moves) - began))).isoformat(),
        )
        four.stopped_by(lands=True, move=2)
    assert _tidal(four) == "4321"
    assert _skips(four, 7) == ""
    assert _hours(_skips(four, 9.1)) == 9.1


def test_the_hours_count_from_the_last_of_two_stops(four):
    """The second, three hours later, moved Tidal on to 3, 4, 2, 1, and every move of it landed too."""
    _landed(four)
    _hours_on(four, 3)
    four.puts(*"3421")
    four.stopped_by(lands=True, move=1)
    assert _tidal(four) == "3421"
    assert _skips(four, 7) == ""
    assert _hours(_skips(four, 9.1)) == 9.1


def test_a_later_stop_that_sent_no_move_puts_the_hours_off_by_nothing(four):
    _landed(four)
    _hours_on(four, 3)
    four.puts(*"3421")
    _stops_before_a_move(four)
    four.puts(*"4321")
    assert _tidal(four) == "4321" and _hours(_skips(four, 7)) == 7


def test_a_move_a_finished_sync_sent_since_puts_the_hours_off(four):
    """Tidal was moved to 1, 4, 2, 3 at five hours and still stands there, whatever an old list shows."""
    _finished(four)
    four.puts(*"1423")
    assert _hours(_skips(four, 5, times=2)) == 5 and _tidal(four) == "1423"
    four.puts(*"2134")
    _on_tidal(four, "2134")
    for hours in (5.5, 7, 10.9):
        assert _skips(four, hours, times=2) == ""
    _on_tidal(four, "1423")
    _hours_on(four, 14)
    _twice(four)
    _settled_as(four, *"2134")


def test_past_those_hours_an_order_put_on_both_sides_says_when_too(four):
    """Tidal stood in 4, 3, 2, 1 and was put to 2, 1, 3, 4, as rekordbox was, so 4, 3, 2, 1 after that is a person's."""
    _finished(four)
    four.puts(*"2134")
    _on_tidal(four, "2134")
    assert _hours(_skips(four, 7, times=2)) == 7
    _on_tidal(four, "4321")
    _hours_on(four, 14)
    _twice(four)
    _settled_as(four, *"4321")


def test_a_persons_order_taken_past_the_hours_where_no_time_stood_says_when(four):
    _landed(four)
    assert _skips(four, 1) == ""
    _on_tidal(four, "1423")
    assert _hours(_skips(four, 7, times=2)) == 7 and four.pair().order_left.account == ("t1", "t4", "t2", "t3")
    _on_tidal(four, "1234")
    _hours_on(four, 14)
    _twice(four)
    _settled_as(four, *"1234")


def test_a_list_asked_for_within_the_hours_says_none_though_written_from_after_them(four):
    """As where the gate is answered an hour after the plan."""
    _landed(four)
    _hours_on(four, 7)
    four.monkeypatch.setattr(
        pair_plan, "timestamp", lambda: (datetime.now(UTC) + timedelta(hours=5.9)).isoformat()
    )
    four.right()
    _skipping("rekordbox")
    assert _over(four) and four.pair().order_left.finished_at == ""


def test_a_list_in_an_order_from_before_the_finish_says_none(four):
    """It shows Tidal in 1, 2, 3, 4, so nothing of when it came to stand in 4, 3, 2, 1."""
    _landed(four)
    assert _skips(four, 1) == ""
    _on_tidal(four, "1234")
    assert _skips(four, 7, side="account", times=2) == ""
    assert four.pair().order_left.account == ("t4", "t3", "t2", "t1")


def test_a_list_served_short_says_none_and_the_next_whole_one_does(four):
    """Where the one it lacks stands is not known."""
    _landed(four)
    assert _skips(four, 1) == ""
    _served_short(four, "withheld", "2")
    assert _skips(four, 7) == ""
    _served_whole(four, "4321")
    assert _hours(_skips(four, 8)) == 8


@contextmanager
def _untimed(pair: Twice) -> Iterator[None]:
    """Each stop recorded here says when its first move went alone, as every one did before R-3084."""
    moving_step = pair_stopped.moving_step

    def untimed(**said):
        return {key: value for key, value in moving_step(**said).items() if key != pair_stopped.SENT_AT}

    with pair.monkeypatch.context() as older:
        older.setattr(pair_stopped, "moving_step", untimed)
        yield


def test_a_stop_from_before_the_last_move_was_timed_says_none(four):
    with _untimed(four):
        _landed(four)
    assert _skips(four, 7) == ""
    _hours_on(four, 14)
    _on_tidal(four, "1234")
    _twice(four)
    _settled_as(four, *"4321")


def test_one_stop_that_does_not_say_is_not_passed_over_for_one_that_does(four):
    """The second moved Tidal on at three hours, so a list from seven, six past the first's moves, may be from before them."""
    _landed(four)
    _hours_on(four, 3)
    four.puts(*"3421")
    with _untimed(four):
        four.stopped_by(lands=True, move=1)
    assert _tidal(four) == "3421"
    assert _skips(four, 7) == "" and four.pair().order_left.sent_at is None


def _edits(pair: Twice, change) -> None:
    store = pairs.PairStore(pair.world.cfg)
    document = json.loads(store.path.read_text())
    change(document["pairs"][pair.account_id]["order_left"])
    store.path.write_text(json.dumps(document))


def test_an_order_kept_from_before_the_last_move_was_says_none(four):
    """A sync since may have moved Tidal, and that record does not say."""
    _landed(four)
    assert _skips(four, 1) == ""
    _edits(four, lambda kept: kept.pop("sent_at"))
    assert four.pair().order_left.sent_at is None
    for hours in (7, 9):
        assert _skips(four, hours) == ""
    _edits(four, lambda kept: kept.update(sent_at="later"))
    assert _skips(four, 9) == "" and four.pair().order_left.sent_at is None
    _hours_on(four, 16)
    _on_tidal(four, "1234")
    _twice(four)
    _settled_as(four, *"4321")


def test_an_order_still_owed_past_the_hours_says_none(four):
    """The moves the stop had left were never sent, so nothing is finished yet."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=2)
    _hours_on(four, 7)
    for _ in range(2):
        four.right()
        _skipping("account")
    kept = four.pair().order_left
    assert not kept.finished and kept.finished_at == "" and _hours(kept.sent_at) == 0


def test_when_the_last_move_was_sent_is_kept_and_a_store_that_garbles_it_is_refused(four):
    _landed(four)
    _skips(four, 1)
    kept = four.pair().order_left
    assert _hours(kept.sent_at) == 0 and kept.to_json()["sent_at"] == kept.sent_at
    _edits(four, lambda kept: kept.update(sent_at=5))
    with pytest.raises(CratekitError, match="the order a write left"):
        four.pair()
