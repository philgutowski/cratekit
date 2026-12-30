"""R-3395, R-3406: a row a person puts in after its track was taken off Tidal, for the first time or again, stays past
a sync that could not say so, its Tidal list short of the count or Tidal not saying whether it still offers the track.
D1 applies."""

from __future__ import annotations

import pytest

from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_another_row_put_in import _nine_for_three
from tests.test_sync_pair_another_row_put_in import released_twice as released_twice  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order_since import SIDES, _skipping
from tests.test_sync_pair_put_back_after_skip import (
    _another_of_its_recording,
    _ends,
    _off_tidal,
    _out_of_rekordbox,
)
from tests.test_sync_pair_put_back_after_skip import four as four  # noqa: PLC0414
from tests.test_sync_pair_replaced_moved import _counts_as_listed, _counts_one_more
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

#: The sync between, by why it cannot say who took a track off, and the side it skipped.
BLIND = pytest.mark.parametrize(
    "why, skipped",
    (("short", None), *(("short", side) for side in SIDES), *(("untold", side) for side in SIDES)),
    ids=("short", "short-no-rekordbox", "short-no-tidal", "untold-no-rekordbox", "untold-no-tidal"),
)
#: Both sides keep the track, 9 its row.
KEPT_BESIDE = {"tidal": ("1", "2", "4", "3", "5")}


def _blind(pair: Twice, why: str, skipped: str | None) -> None:
    """That sync, 5 added for it to write, and Tidal answering in full again after."""
    pair.add("5")
    if why == "short":
        _counts_one_more(pair)
    else:
        pair.world.account.offer_unknown.add("t3")
    if skipped:
        _skipping(skipped)
    else:
        exited(sync())
    _counts_as_listed(pair)
    pair.world.account.offer_unknown.discard("t3")
    pair.right()


@BLIND
@pytest.mark.parametrize("again", (False, True), ids=("once", "and-again-since"))
def test_one_put_in_after_its_track_went_stays(four, why, skipped, again):
    """The card, and the row taken out and put in again after that sync."""
    _off_tidal(four)
    _nine_for_three(four)
    _blind(four, why, skipped)
    assert "t3" not in four.provider.members and "9" in {one.content_id for one in four.pair().stood}
    if again:
        _out_of_rekordbox(four, None, "9")
        four.puts("1", "2", "4", "9", "5", add=("9",))
    _ends(four, "1", "2", "4", "9", "5", **KEPT_BESIDE)


@BLIND
def test_so_does_one_added_beside_the_first(four, why, skipped):
    """And 3, which the last whole sync held, taken out by the person since."""
    _off_tidal(four)
    _another_of_its_recording(four)
    _blind(four, why, skipped)
    _out_of_rekordbox(four, None)
    _ends(four, "1", "2", "4", "9", "5", **KEPT_BESIDE)


@BLIND
def test_so_does_one_put_in_for_a_track_tidal_withdrew_then_and_offers_again(four, why, skipped):
    """No person took it off."""
    four.world.account.withdrawn.add("t3")
    _off_tidal(four)
    _nine_for_three(four)
    _blind(four, why, skipped)
    four.world.account.withdrawn.discard("t3")
    _ends(four, "1", "2", "4", "9", "5", **KEPT_BESIDE)


@BLIND
def test_one_such_a_sync_saw_before_its_track_went_goes(four, why, skipped):
    """That sync's list has the track."""
    _nine_for_three(four)
    _blind(four, why, skipped)
    assert "t3" in four.provider.members
    _off_tidal(four)
    _ends(four, "1", "2", "4", "5")


@BLIND
@pytest.mark.parametrize("first", SIDES)
def test_so_does_one_another_sync_saw_before_it_went(four, why, skipped, first):
    """The record names it, and one that cannot say who took the track off lets go of nothing."""
    _nine_for_three(four)
    _skipping(first)
    _off_tidal(four)
    _blind(four, why, skipped)
    _ends(four, "1", "2", "4", "5")


@BLIND
@pytest.mark.parametrize("since", ("nothing", "listed", "synced"))
def test_one_put_in_just_before_its_track_went_brings_it_back_once(four, why, skipped, since):
    """With no sync between that could say, it reads as put in after (R-3354). So it does where that sync's list
    only left the track out, or Tidal lists it again after, unless a sync has it in its list before it goes."""
    _nine_for_three(four)
    _off_tidal(four)
    _blind(four, why, skipped)
    if since != "nothing":
        four.provider.members.insert(2, "t3")
        if since == "synced":
            four.add("6")
            _skipping("rekordbox")
            four.right()
        _off_tidal(four)
    exited(sync())
    four.right()
    kept = since != "synced"
    assert ("9" in four.held, "t3" in four.provider.members) == (kept, kept)
    if kept:
        _off_tidal(four)
        _ends(four, "1", "2", "4", "5")


@BLIND
def test_the_row_its_link_names_is_named_all_the_same(four, why, skipped):
    """9 synced for 3, and 3 put in beside it: out again, Tidal's own withdrawal is no person's removal (R-3095)."""
    _nine_for_three(four)
    exited(sync())
    four.right()
    four.world.account.withdrawn.add("t3")
    _off_tidal(four)
    four.add("3")
    _blind(four, why, skipped)
    assert set(four.pair().matched["t3"]) == {"3", "9"}
    four.world.account.withdrawn.discard("t3")
    _out_of_rekordbox(four, None, "3")
    exited(sync())
    assert "9" in four.held and "t3" in four.provider.members


@pytest.mark.parametrize("skipped", SIDES)
def test_one_beside_a_track_tidal_said_it_withdrew_is_named_as_it_was(four, skipped):
    """That sync's list was whole and Tidal answered."""
    four.world.account.withdrawn.add("t3")
    _off_tidal(four)
    _nine_for_three(four)
    four.add("5")
    _skipping(skipped)
    assert set(four.pair().matched["t3"]) == {"3", "9"}


def _seen_of_nine(pair: Twice) -> list[str]:
    """Its memberships a sync since the last whole one is kept to have seen."""
    return [one.row_id for one in pair.pair().stood if one.content_id == "9"]


def _nine_again(pair: Twice) -> None:
    """Taken out and put in again, last, a new membership."""
    _out_of_rekordbox(pair, None, "9")
    pair.puts("1", "2", "4", "9", add=("9",))


def _nine_seen_then_again(pair: Twice, first: str = "rekordbox") -> None:
    """The card: 9 put in for 3 and seen beside t3 by a sync that skipped a side, then again once t3 was off Tidal."""
    _nine_for_three(pair)
    _skipping(first)
    pair.right()
    _off_tidal(pair)
    _nine_again(pair)


@BLIND
@pytest.mark.parametrize("first", SIDES)
def test_one_seen_beside_its_track_and_put_in_again_after_it_went_stays(four, why, skipped, first):
    """R-3406: that sync keeps the membership the first saw and not the new one, whose moment it cannot say."""
    _nine_seen_then_again(four, first)
    before = _seen_of_nine(four)
    _blind(four, why, skipped)
    assert "9" in four.pair().matched["t3"] and _seen_of_nine(four) == before and len(before) == 1
    _ends(four, "1", "2", "4", "9", "5", **KEPT_BESIDE)


@BLIND
@pytest.mark.parametrize("then", ("again", *SIDES))
def test_so_it_does_past_another_sync_since(four, why, skipped, then):
    """Put in once more, or read by a sync that knows a person took the track off."""
    _nine_seen_then_again(four)
    _blind(four, why, skipped)
    if then == "again":
        _out_of_rekordbox(four, None, "9")
        four.puts("1", "2", "4", "9", "5", add=("9",))
    else:
        _skipping(then)
    _ends(four, "1", "2", "4", "9", "5", **KEPT_BESIDE)


@BLIND
def test_so_does_one_put_in_again_for_a_track_tidal_withdrew_then_and_offers_again(four, why, skipped):
    """No person took it off."""
    four.world.account.withdrawn.add("t3")
    _nine_seen_then_again(four)
    _blind(four, why, skipped)
    four.world.account.withdrawn.discard("t3")
    _ends(four, "1", "2", "4", "9", "5", **KEPT_BESIDE)


@BLIND
def test_a_second_copy_beside_one_never_taken_out_goes_with_it(four, why, skipped):
    """As it did: the first was seen beside its track."""
    _nine_for_three(four)
    _skipping("rekordbox")
    four.right()
    _off_tidal(four)
    four.add("9")
    _blind(four, why, skipped)
    _ends(four, "1", "2", "4", "5")


@BLIND
def test_so_does_one_beside_a_file_the_last_whole_sync_held(four, why, skipped):
    """That sync had it beside the first, which the person takes out too."""
    _another_of_its_recording(four)
    exited(sync())
    exited(sync())
    _off_tidal(four)
    _out_of_rekordbox(four, None)
    four.add("9")
    _blind(four, why, skipped)
    _ends(four, "1", "2", "4", "5")


@BLIND
def test_one_put_in_again_and_seen_beside_its_track_goes_with_it(four, why, skipped):
    """That sync's list has the track, so it can say."""
    _nine_for_three(four)
    _skipping("rekordbox")
    four.right()
    _nine_again(four)
    _blind(four, why, skipped)
    assert len(_seen_of_nine(four)) == 2
    _off_tidal(four)
    _ends(four, "1", "2", "4", "5")


@BLIND
@pytest.mark.parametrize("since", ("nothing", "listed", "synced"))
def test_one_put_in_again_just_before_its_track_went_brings_it_back_once(four, why, skipped, since):
    """Tidal gives no moment of a removal, so nothing tells it from the card, unless a sync has the track in its list since."""
    _nine_for_three(four)
    _skipping("rekordbox")
    four.right()
    _nine_again(four)
    _off_tidal(four)
    _blind(four, why, skipped)
    if since != "nothing":
        four.provider.members.insert(2, "t3")
        if since == "synced":
            four.add("6")
            _skipping("rekordbox")
            four.right()
        _off_tidal(four)
    exited(sync())
    four.right()
    kept = since != "synced"
    assert ("9" in four.held, "t3" in four.provider.members) == (kept, kept)
    if kept:
        _off_tidal(four)
        _ends(four, "1", "2", "4", "5")


@BLIND
def test_one_put_in_again_that_another_release_names_too_ends_as_it_did(released_twice, why, skipped):
    """Nothing says which of the two it was put in again for, so its membership is kept as ever."""
    released_twice.add("9")
    _skipping("rekordbox")
    released_twice.right()
    released_twice.takes_off("account", "3")
    released_twice.takes_off("account", "6")
    _out_of_rekordbox(released_twice, None, "9")
    released_twice.add("9")
    released_twice.world.account.offer_unknown.add("t6")
    _blind(released_twice, why, skipped)
    assert len(_seen_of_nine(released_twice)) == 2
