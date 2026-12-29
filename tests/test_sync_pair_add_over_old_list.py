"""R-3126: with no stopped sync, the order Tidal held all along under a track added over an old list is nobody's. D1 applies."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_plan
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order_after_stop import (
    _five_lands_over,
    _hours_on,
    _left_out,
    _stays,
    _tidal,
)
from tests.test_sync_pair_order_since import _on_tidal, _served_short, _served_whole, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import MovingClient, MovingPlaylist, Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _sent(pair: Twice, order: str = "4321", *, whole: bool = False) -> None:
    """Rekordbox put to ``order`` and sent to Tidal, by a sync that skipped rekordbox unless ``whole``."""
    pair.puts(*order)
    exited(sync()) if whole else _skipping("rekordbox")
    assert _tidal(pair) == order


def _adds(pair: Twice, new: str, order: str) -> None:
    """Rekordbox put to ``order``, which holds ``new``, and syncs that skipped rekordbox until it is on Tidal."""
    pair.puts(*order, add=(new,))
    _lands(pair, new)


def _lands(pair: Twice, new: str) -> None:
    for _ in range(3):
        if f"t{new}" not in pair.provider.members:
            pair.right()
            _skipping("rekordbox")
    assert f"t{new}" in pair.provider.members


def _before(pair: Twice) -> list[str]:
    """Each order Tidal may still stand in from before an add, as the pair keeps them."""
    left = pair.pair().order_left
    assert bool(left.added) == bool(left.before)
    return ["".join(track[1:] for track in one.account) for one in left.before]


def _served(pair: Twice, old: str, sync_once) -> None:
    """One sync served ``old``, Tidal then as it truly stands with what that sync added last."""
    pair.right()
    really = list(pair.provider.members)
    served = [f"t{one}" for one in old]
    pair.provider.members[:] = served
    moves = len(pair.provider.moves)
    sync_once()
    assert len(pair.provider.moves) == moves, "moves were sent from an old list"
    added = [one for one in pair.provider.members if one not in served and one not in really]
    pair.provider.members[:] = [*really, *added]


def _six_lands_over(pair: Twice, old: str, order: str) -> None:
    """6 added by a sync that skipped rekordbox over ``old``, which counts 5 and does not list it. Tidal then reads ``order``.

    A list that does not count 5 either has the pair wait (R-3093).
    """
    _served_short(pair, "withheld", "5")
    _served(pair, old, lambda: _skipping("rekordbox"))
    _served_whole(pair, order)



@pytest.mark.parametrize("whole", (False, True))
@pytest.mark.parametrize("old", ("1234", "2134", "3214"))
def test_tidals_own_order_under_a_track_added_over_an_old_list_is_nobodys(four, old, whole):
    """The card: the next sync left both sides 4, 3, 2, 1, 5, which Tidal had stood in all along."""
    _sent(four, whole=whole)
    _five_lands_over(four, old)
    assert _before(four) == ["43215"]
    _stays(four, f"{old}5")


def test_a_rekordbox_order_the_adds_own_sync_did_not_follow_stands_too(four):
    """That sync took the old list for a person's, over 3, 1, 2, 4, 5 made in rekordbox."""
    _sent(four)
    four.puts(*"31245", add=("5",))
    four.provider.members[:] = ["t2", "t1", "t3", "t4"]
    _skipping("rekordbox")
    assert _tidal(four) == "21345"
    four.provider.members[:] = ["t4", "t3", "t2", "t1", "t5"]
    _stays(four, "31245")


def test_an_order_made_on_tidal_that_rekordbox_was_still_owed_is_brought_in(four):
    """Read there before the add by a sync that skipped rekordbox: nothing since says rekordbox leads."""
    _on_tidal(four, "4321")
    _skipping("rekordbox")
    _five_lands_over(four, "1234")
    exited(sync())
    _settled_as(four, *"43215")


@pytest.mark.parametrize("hours", (0, 7))
def test_once_a_sync_that_skipped_tidal_read_it_so_that_order_stays_nobodys(four, hours):
    _sent(four)
    _five_lands_over(four, "2134")
    for _ in range(2):
        four.right()
        _skipping("account")
    assert _before(four) == [] and four.held == list("21345")
    _hours_on(four, hours)
    _stays(four, "21345")


def test_a_stop_among_the_moves_that_put_tidal_right_still_says_a_sync_skipped_a_side(four):
    """Judged from the snapshot, no order having been kept before the add."""
    _sent(four, whole=True)
    _five_lands_over(four, "2134")
    _left_out(four)
    four.stopped_by(lands=True, move=1, rekordbox="skip")
    assert four.pair().side_skipped and _before(four) == []
    for _ in range(3):
        four.right()
        exited(sync())
        assert four.held == list("21345")
    _settled_as(four, *"21345")


def test_a_sync_that_skipped_a_side_is_remembered_past_a_record_only_a_stop_had_kept(four):
    """A stop kept Tidal's order, then a sync that skipped rekordbox added 5 over an older list."""
    _on_tidal(four, "2134")
    four.puts(*"12345", add=("5",))
    four.stopped_by(lands=False, add=1, rekordbox="skip")
    assert not four.pair().side_skipped
    _served(four, "1234", lambda: _skipping("rekordbox"))
    assert _tidal(four) == "21345" and _before(four) == ["21345"]
    four.puts(*"32145")
    _left_out(four)
    four.stopped_by(lands=True, move=1, rekordbox="skip")
    assert four.pair().side_skipped


def test_an_order_made_in_rekordbox_since_the_add_leads(four):
    _sent(four)
    _five_lands_over(four, "2134")
    four.puts(*"35214")
    _stays(four, "35214")


@pytest.mark.parametrize("last", ("35214", "43512", "21543"))
def test_another_order_made_on_tidal_since_the_add_leads_at_the_next_sync(four, last):
    _sent(four)
    _five_lands_over(four, "2134")
    _on_tidal(four, last)
    exited(sync())
    _settled_as(four, *last)


@pytest.mark.parametrize("skipped", ("rekordbox", "account", None))
@pytest.mark.parametrize("third", ("21345", "35214"))
def test_once_a_list_shows_the_new_track_in_another_order_the_one_before_is_a_persons(four, third, skipped):
    """Tidal read where the add left it, the list having been the right one, or put to a third order."""
    _sent(four)
    _on_tidal(four, "2134")
    _adds(four, "5", "21345")
    assert _tidal(four) == "21345" and _before(four) == ["43215"]
    _on_tidal(four, third)
    exited(sync()) if skipped is None else _skipping(skipped)
    assert _tidal(four) == third
    _on_tidal(four, "43215")
    exited(sync())
    _settled_as(four, *"43215")


def test_moves_wait_for_a_second_list_five_minutes_later_to_agree(four, monkeypatch):
    """Nothing is written from the first, and what is left out is said."""
    _sent(four)
    _five_lands_over(four, "2134")
    monkeypatch.setattr(pair_plan, "AGREE_AFTER", timedelta(minutes=5))
    for hours in (0, 0.05):
        _hours_on(four, hours)
        said = _left_out(four)
        assert "reads in the order it stood in before a sync last added to it" in said and "5 minutes" in said
    _hours_on(four, 0.1)
    four.right()
    exited(sync())
    _settled_as(four, *"21345")


def test_a_list_first_read_within_the_six_hours_is_agreed_with_past_them(four):
    _sent(four)
    _five_lands_over(four, "2134")
    _left_out(four)
    _hours_on(four, 7)
    _stays(four, "21345")


@pytest.mark.parametrize("skipped", ("rekordbox", None))
@pytest.mark.parametrize("last", ("35214", "23451"))
def test_an_order_made_on_tidal_since_the_add_is_not_moved_from_one_old_list(four, last, skipped):
    """Tidal's own order under the add served once more, after a person put it to another."""
    _sent(four)
    _five_lands_over(four, "2134")
    _on_tidal(four, last)
    _served(four, "43215", lambda: exited(sync()) if skipped is None else _skipping(skipped))
    assert _tidal(four) == last
    four.right()
    exited(sync())
    _settled_as(four, *last)


def test_a_reading_from_before_a_later_add_does_not_date_the_order_since(four):
    """Read in Tidal's own order once, then 6 added over a list short of 5. Seven hours on, one short of 6 shows it."""
    _sent(four)
    _five_lands_over(four, "2134")
    _left_out(four)
    four.puts(*"213456", add=("6",))
    _six_lands_over(four, "2134", "432156")
    assert _before(four) == ["432156"]
    _hours_on(four, 7)
    _served_short(four, "withheld", "6")
    four.right()
    exited(sync())
    _served_whole(four, "432156")
    _stays(four, "432156")


def test_a_reading_in_another_of_the_orders_before_does_not_agree(four):
    """5 and 6 added over two old lists, so Tidal may stand in either order before."""
    _sent(four)
    _five_lands_over(four, "1234")
    four.puts(*"213456", add=("6",))
    _six_lands_over(four, "2134", "432156")
    assert _before(four) == ["123456", "432156"]
    for old in ("123456", "432156"):
        _served(four, old, lambda: _left_out(four))
    _stays(four, "213456")


@pytest.mark.parametrize("order", ("43216", "43261"))
def test_with_the_first_of_two_tracks_taken_off_tidal_the_order_there_is_a_persons(four, order):
    """And off rekordbox, or the pair waits (R-3093)."""
    _sent(four)
    _five_lands_over(four, "1234")
    four.puts(*"213456", add=("6",))
    _six_lands_over(four, "2134", "432156")
    four.takes_off("rekordbox", "5")
    four.right()
    four.provider.members[:] = [f"t{one}" for one in order]
    exited(sync())
    _settled_as(four, *order)


def test_past_six_hours_after_the_add_the_order_before_is_a_persons(four):
    _sent(four)
    _five_lands_over(four, "2134")
    _hours_on(four, 7)
    four.right()
    exited(sync())
    _settled_as(four, *"43215")


def test_the_six_hours_are_counted_from_the_add(four):
    """Two hours after it, and seven after Tidal was last put in order."""
    _sent(four)
    _hours_on(four, 5)
    _five_lands_over(four, "2134")
    _hours_on(four, 7)
    _stays(four, "21345")


@pytest.mark.parametrize("whole", (False, True))
def test_a_list_served_six_hours_after_the_order_was_kept_is_no_old_one(four, whole):
    """So the add over it leaves nothing in doubt, and that order put back at once is a person's."""
    _sent(four, whole=whole)
    _hours_on(four, 7)
    _on_tidal(four, "2134")
    _adds(four, "5", "21345")
    assert _before(four) == []
    _on_tidal(four, "43215")
    exited(sync())
    _settled_as(four, *"43215")


@pytest.mark.parametrize("skipped", ("rekordbox", "account", None))
@pytest.mark.parametrize("times", (1, 2))
def test_a_list_short_of_the_track_that_tells_the_two_orders_apart_does_not_tell(four, times, skipped):
    """Without 4 both are 3, 2, 1, 5."""
    _sent(four)
    _five_lands_over(four, "3214")
    _served_short(four, "withheld", "4")
    for _ in range(times):
        four.right()
        exited(sync()) if skipped is None else _skipping(skipped)
        assert "".join(four.held) == "32145" and _before(four) == ["43215"]
    _served_whole(four, "43215")
    _stays(four, "32145")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("whole", (False, True))
def test_a_track_not_listed_where_tidal_reads_in_its_own_order_is_kept_where_it_stood_there(four, whole, skipped):
    """3 put where the add's own record has it would make Tidal's order one more nobody knows."""
    _sent(four, whole=whole)
    _five_lands_over(four, "2134")
    _served_short(four, "withheld", "3")
    four.right()
    _skipping(skipped)
    assert "".join(track[1:] for track in four.pair().order_left.account) == "43215" and _before(four) == []
    _served_whole(four, "43215")
    _stays(four, "21345")


@pytest.mark.parametrize("skipped", ("account", None))
def test_once_a_sync_gave_rekordbox_the_old_lists_order_tidals_own_leads_as_it_did(four, skipped):
    """Over a list short of 4, which tells nothing. Rekordbox then holds no order a person made."""
    _sent(four)
    four.puts(*"23145", add=("5",))
    four.provider.members[:] = ["t3", "t2", "t1", "t4"]
    _skipping("rekordbox")
    assert _tidal(four) == "32145" and _before(four) == ["43215"]
    _served_short(four, "withheld", "4")
    four.right()
    exited(sync()) if skipped is None else _skipping(skipped)
    assert "".join(four.held) == "32145" and _before(four) == []
    _served_whole(four, "43215")
    exited(sync())
    _settled_as(four, *"43215")


def test_a_second_track_added_once_a_list_shows_tidals_own_order_leaves_nothing_in_doubt(four):
    """With that order still owed to rekordbox, no move is sent beside the add."""
    _on_tidal(four, "4321")
    _skipping("rekordbox")
    _five_lands_over(four, "1234")
    _adds(four, "6", "123456")
    assert _tidal(four) == "432156" and _before(four) == []
    exited(sync())
    _settled_as(four, *"432156")


@pytest.mark.parametrize("whole", (False, True))
@pytest.mark.parametrize("skipped", ("rekordbox", None))
def test_an_old_list_without_the_new_track_is_no_sign_of_where_tidal_stands(four, whole, skipped):
    """The add was made over the right list. The order before it, served again without 5, had moves sent from it."""
    _sent(four, whole=whole)
    _on_tidal(four, "2134")
    _adds(four, "5", "21345")
    _served(four, "4321", lambda: exited(sync()) if skipped is None else _skipping(skipped))
    assert _tidal(four) == "21345"
    _stays(four, "21345")


def test_nor_is_one_from_between_two_adds(four):
    _sent(four)
    _five_lands_over(four, "1234")
    _on_tidal(four, "21435")
    four.puts(*"123456", add=("6",))
    _six_lands_over(four, "1234", "214356")
    assert "432156" in _before(four)
    for _ in range(2):
        _served(four, "43215", lambda: _left_out(four))
    for _ in range(2):
        four.right()
        exited(sync())
    _settled_as(four, *"214356")


def test_an_order_made_in_rekordbox_beside_such_a_list_stands_once_tidal_is_read_right(four):
    _sent(four)
    _on_tidal(four, "2134")
    _adds(four, "5", "21345")
    four.puts(*"432156", add=("6",))
    _served(four, "4321", lambda: _left_out(four))
    _stays(four, "432156")


def test_with_the_new_track_taken_off_both_sides_an_order_put_back_on_tidal_is_a_persons(four):
    _sent(four)
    _on_tidal(four, "2134")
    _adds(four, "5", "21345")
    four.takes_off("rekordbox", "5")
    for order in ("3142", "4321"):
        four.right()
        four.provider.members[:] = [f"t{one}" for one in order]
        _skipping("rekordbox")
    exited(sync())
    _settled_as(four, *"4321")


@pytest.mark.parametrize("hidden", ("unread", "withheld"))
def test_the_new_track_itself_not_read_or_not_listed_changes_nothing(four, hidden):
    _sent(four)
    _five_lands_over(four, "2134")
    _served_short(four, hidden, "5")
    four.right()
    exited(sync())
    assert four.held == list("21345")
    _served_whole(four, "".join(four.provider.members).replace("t", "").replace("5", "") + "5")
    _stays(four, "21345")


def test_a_sync_that_skipped_tidal_with_a_track_to_add_says_nothing_of_where_it_would_land(four):
    _sent(four)
    four.puts(*"21345", add=("5",))
    four.provider.members[:] = ["t2", "t1", "t3", "t4"]
    _skipping("account")
    assert _tidal(four) == "2134" and _before(four) == []


@pytest.mark.parametrize("served", ("2134", "43215"))
def test_a_second_track_added_over_an_old_list_is_under_tidals_own_order_too(four, served):
    """Over a list from before the first add again, or one that shows where that one landed."""
    _sent(four)
    _five_lands_over(four, "2134")
    four.puts(*"213456", add=("6",))
    if served == "2134":
        _six_lands_over(four, served, "432156")
        assert "432156" in _before(four)
    else:
        _lands(four, "6")
    _stays(four, "213456")


def test_moves_sent_beside_the_add_leave_nothing_in_doubt(four):
    """Read back, they say where Tidal stands."""
    _sent(four)
    _on_tidal(four, "2134")
    _adds(four, "5", "52134")
    assert _tidal(four) == "52134" and _before(four) == []
    _on_tidal(four, "43215")
    exited(sync())
    _settled_as(four, *"43215")


def test_what_was_kept_before_the_add_reads_back_and_one_that_is_no_order_is_refused(four):
    _sent(four)
    _five_lands_over(four, "2134")
    store = pairs.PairStore(four.world.cfg)
    (was,) = store.get("pl-1").order_left.before
    assert was.leader == pairs.REKORDBOX_SIDE and "".join(store.get("pl-1").order_left.added) == "t5"
    written = json.loads(store.path.read_text(encoding="utf-8"))
    (said,) = [one["order_left"] for one in written["pairs"].values()]
    (kept,) = said["before"]
    for bad in ("t1", [["t1"]], [{**kept, "leader": "tidal"}], [{**kept, "before": [kept]}]):
        said["before"] = bad
        store.path.write_text(json.dumps(written), encoding="utf-8")
        with pytest.raises(CratekitError):
            store.get("pl-1")
    said.update(before=[kept], leader="")
    store.path.write_text(json.dumps(written), encoding="utf-8")
    with pytest.raises(CratekitError):
        store.get("pl-1")


def test_the_snapshot_kept_before_an_add_says_no_move_was_sent_since(four):
    _sent(four, whole=True)
    _five_lands_over(four, "2134")
    assert [(one.leader, one.sent_at) for one in four.pair().order_left.before] == [("", "")]


def test_a_store_from_before_this_was_kept_is_judged_as_it_was(four):
    _sent(four)
    _five_lands_over(four, "2134")
    store = pairs.PairStore(four.world.cfg)
    held = store.get("pl-1")
    store.leave_order("pl-1", replace(held.order_left, before=(), added=()), held.order_ways)
    four.right()
    exited(sync())
    _settled_as(four, *"43215")


def test_adding_over_an_old_list_asks_tidal_for_nothing_more(four, monkeypatch):
    asked: list[str] = []

    def counted(cls, name: str) -> None:
        plain = getattr(cls, name)

        def send(one, *args, **said):
            asked.append(name)
            return plain(one, *args, **said)

        monkeypatch.setattr(cls, name, send)

    counted(MovingClient, "playlist")
    for name in ("tracks", "add", "move_by_indices", "remove_by_indices"):
        counted(MovingPlaylist, name)
    _sent(four)
    four.puts(*"21345", add=("5",))
    _on_tidal(four, "2134")
    asked.clear()
    _skipping("rekordbox")
    assert "t5" in four.provider.members and sorted(asked) == ["add", "playlist", "playlist", "tracks"]
