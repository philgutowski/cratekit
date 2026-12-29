"""R-3114: a place given in rekordbox to a track Tidal lists with no title stands where it reads after a skipped sync. D1 applies."""

from __future__ import annotations

import json

import pytest

from cratekit.modules.outbound import pairs
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order_since import (
    SIDES,
    _paired_at_the_root,
    _served_short,
    _served_whole,
    _skipping,
)
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_place import _reads, _stops_before_a_move
from tests.test_sync_pair_unread_replaced import _held, _replaced
from tests.test_sync_pair_unread_replaced import placed as placed  # noqa: PLC0414
from tests.test_sync_pair_unread_returned import _back, _withdrawn

SKIPPED = pytest.mark.parametrize("skipped", SIDES)


def _listed(pair: Twice, order: str) -> None:
    """Tidal lists this now, a track a person added there among them."""
    pair.right()
    pair.provider.members[:] = [f"t{one}" for one in order]


def _reads_and_ends(pair: Twice, order: str) -> None:
    """Every track reads, and both sides stand in this order from the next sync on."""
    _reads(pair)
    for _ in range(2):
        pair.right()
        exited(sync())
        _settled_as(pair, *order)


@SKIPPED
@pytest.mark.parametrize("times", (1, 2))
@pytest.mark.parametrize(
    ("tidal", "ends"),
    (("12345", "14235"), ("51234", "51423"), ("12354", "14235"), ("15234", "15423"), ("125634", "142563")),
)
def test_the_place_stands_where_it_reads_straight_after(placed, skipped, times, tidal, ends):
    """The first is the card's: both sides were put to 1, 2, 3, 4, 5."""
    _listed(placed, tidal)
    for _ in range(times):
        placed.right()
        _skipping(skipped)
    _reads_and_ends(placed, ends)


@pytest.mark.parametrize("first, then", (SIDES, SIDES[::-1]))
def test_the_place_stands_over_a_skip_of_each_side(placed, first, then):
    _listed(placed, "12345")
    for side in (first, then):
        placed.right()
        _skipping(side)
    _reads_and_ends(placed, "14235")


@SKIPPED
@pytest.mark.parametrize("again", (*SIDES, "account rekordbox", "rekordbox account", "account account"))
def test_the_place_stands_where_the_syncs_that_first_read_it_skip_a_side_too(placed, skipped, again):
    """Each says again that Tidal is owed the place, until one puts it there."""
    _listed(placed, "12345")
    _skipping(skipped)
    _reads(placed)
    for side in again.split():
        placed.right()
        _skipping(side)
    _reads_and_ends(placed, "14235")


@SKIPPED
def test_a_whole_sync_between_leaves_it_as_it_was(placed, skipped):
    _listed(placed, "12345")
    _skipping(skipped)
    placed.right()
    exited(sync())
    _held(placed, "14235", "12345")
    _reads_and_ends(placed, "14235")


@SKIPPED
@pytest.mark.parametrize("moved", ("21345", "41235", "12435"), ids=("another", "it", "it-behind-another"))
def test_an_order_made_on_tidal_since_leads(placed, skipped, moved):
    _listed(placed, "12345")
    _skipping(skipped)
    _listed(placed, moved)
    _reads_and_ends(placed, moved)


@SKIPPED
@pytest.mark.parametrize("moved", ("21345", "2134"))
def test_an_order_made_on_tidal_that_the_skipped_sync_read_leads(placed, skipped, moved):
    _listed(placed, moved)
    _skipping(skipped)
    _reads_and_ends(placed, moved)


@SKIPPED
def test_an_order_put_back_on_tidal_since_leads(placed, skipped):
    """It stands as at the last whole sync again, and a person still made it last."""
    _listed(placed, "21345")
    _skipping(skipped)
    _listed(placed, "12345")
    _reads_and_ends(placed, "12345")


@SKIPPED
@pytest.mark.parametrize(
    "first, then",
    (("1243", "1234"), ("12354", "12345"), ("41235", "12345"), ("21345", "12345"), ("51234", "15234")),
    ids=("it-put-back", "it-past-a-new-one", "it-first-and-back", "another-put-back", "a-new-one"),
)
def test_an_order_made_on_tidal_between_two_skipped_syncs_leads(placed, skipped, first, then):
    """The second of them reads no move, and the first says there was one."""
    _listed(placed, first)
    _skipping(skipped)
    _listed(placed, then)
    _skipping(skipped)
    _reads_and_ends(placed, then)


def test_a_track_put_back_elsewhere_on_tidal_since_leads(placed):
    """The sync between did not list 2, so its order alone says nothing of where 2 stood before."""
    _listed(placed, "1345")
    _skipping("rekordbox")
    _listed(placed, "13452")
    _skipping("rekordbox")
    _reads_and_ends(placed, "13452")


@SKIPPED
def test_an_order_a_skipped_sync_read_off_a_short_list_leads_though_put_back(placed, skipped):
    _listed(placed, "12345")
    _skipping(skipped)
    _listed(placed, "41235")
    _served_short(placed, "withheld", "3")
    _skipping(skipped)
    placed.right()
    _served_whole(placed, "12345")
    _reads_and_ends(placed, "12345")


@SKIPPED
def test_one_that_reads_once_is_still_owed_its_place_by_the_record_after(placed, skipped):
    """It does not read again at the next whole sync, and nobody withdrew it."""
    _listed(placed, "12345")
    _skipping(skipped)
    _reads(placed)
    placed.right()
    _skipping("account")
    _reads(placed, "4")
    placed.right()
    exited(sync())
    assert (placed.pair().returned, placed.pair().owed) == ((), ("t4",))
    _listed(placed, "21345")
    exited(sync())
    _held(placed, "21435", "21345")


@SKIPPED
@pytest.mark.parametrize("last", ("12354", "42135"))
def test_an_order_made_on_tidal_once_it_does_not_read_again_leads(placed, skipped, last):
    """It read at a skipped sync, which left it in place, and was put there while it did not read once more."""
    _listed(placed, "12345")
    _skipping(skipped)
    _reads(placed)
    placed.right()
    _skipping("account")
    _reads(placed, "4")
    _listed(placed, last)
    exited(sync())
    _reads_and_ends(placed, last)


def test_a_row_a_skipped_syncs_own_write_carried_is_not_held_there(four):
    """5, put first in rekordbox and second on Tidal, took 4 behind it from the place it was given."""
    _reads(four, "3", "4")
    four.puts(*"4132")
    exited(sync())
    four.puts(*"54132", add=("5",))
    _listed(four, "15234")
    _skipping("account")
    assert "".join(four.held) == "15432"
    _reads_and_ends(four, "15234")


@SKIPPED
@pytest.mark.parametrize(
    "first, order, then, ends",
    (("3", "3124", "4", "31245"), ("1", "2341", "2", "23415"), ("4", "1423", "5", "14235")),
    ids=("listed-behind-it", "first-once-it-goes", "a-new-one"),
)
@pytest.mark.parametrize("skips", (True, False))
def test_one_that_does_not_read_yet_is_not_carried_with_it(four, skipped, first, order, then, ends, skips):
    """Tidal keeps such a track behind the one it follows, which is now taken to its own place."""
    _reads(four, first)
    four.puts(*order)
    exited(sync())
    _listed(four, "12345")
    _skipping(skipped)
    _reads(four, then)
    four.right()
    _skipping("rekordbox") if skips else exited(sync())
    assert four.provider.members == [f"t{one}" for one in ends]
    _reads_and_ends(four, ends)


@SKIPPED
def test_a_place_tidal_has_taken_since_is_no_move_of_the_next(four, skipped):
    """3 reads first and our own write puts it on Tidal, which is no person's order to follow for 4."""
    _reads(four, "3", "4")
    four.puts(*"4312")
    exited(sync())
    _listed(four, "12345")
    _skipping(skipped)
    _reads(four, "4")
    four.right()
    _skipping("rekordbox")
    assert four.provider.members[0] == "t3"
    _reads_and_ends(four, "43125")


@pytest.mark.parametrize("skipped, ends", (("rekordbox", "162345"), ("account", "123465")))
def test_a_row_added_since_that_tidal_lists_elsewhere_goes_where_the_add_leaves_it(four, skipped, ends):
    """6 was put behind 1 in rekordbox, and the skipped sync's list was served short.

    Where that sync added 6 to Tidal it could only add it last, so it goes back to its place (R-3133).
    Where it skipped Tidal a person added 6 there, and Tidal has it.
    """
    four.puts(*"16234", add=("6",))
    _served_short(four, "withheld", "3")
    _skipping(skipped)
    four.right()
    _served_whole(four, "123465")
    _reads_and_ends(four, ends)


@SKIPPED
@pytest.mark.parametrize("order", ("4123", "2143", "1243"))
def test_an_order_made_in_rekordbox_since_leads(placed, skipped, order):
    _listed(placed, "12345")
    _skipping(skipped)
    there = "".join(placed.held).replace("1423", order)
    placed.puts(*there)
    # 5, not in rekordbox yet, goes behind the track it follows on Tidal.
    _reads_and_ends(placed, there if "5" in there else there.replace("4", "45"))


@SKIPPED
def test_a_track_added_in_rekordbox_beside_it_carries_it_nowhere(placed, skipped):
    """5 goes behind the row it was put behind, and 4 keeps its side of every row the last sync held."""
    placed.puts(*"14523", add=("5",))
    _skipping(skipped)
    _reads_and_ends(placed, "14523")


@SKIPPED
@pytest.mark.parametrize("side", SIDES)
def test_one_taken_off_a_side_since_comes_off_the_other(placed, skipped, side):
    """A place is held for a track both sides still have."""
    _listed(placed, "12345")
    _skipping(skipped)
    placed.right()
    placed.takes_off(side, "4")
    _reads_and_ends(placed, "1235")


@SKIPPED
def test_one_that_does_not_read_once_more_beside_one_that_does(four, skipped):
    """4 read at a skipped sync and does not now, and Tidal's order, written for 3, still holds it."""
    _reads(four, "3", "4")
    four.puts(*"4312")
    exited(sync())
    _listed(four, "12345")
    _skipping(skipped)
    _reads(four, "3")
    four.right()
    _skipping("account")
    _reads(four, "4")
    four.right()
    assert f"1 {SAYS}" in _told(four)
    exited(sync())
    assert "".join(four.held) == "43125"
    assert four.provider.members == ["t3", "t1", "t2", "t4", "t5"]
    _reads_and_ends(four, "43125")


@SKIPPED
@pytest.mark.parametrize("reads", ("3", "4"))
@pytest.mark.parametrize("order, ends", (("4312", "43125"), ("1243", "12435"), ("3142", "31425")))
def test_two_such_tracks_of_which_one_reads_first_both_keep_their_places(four, skipped, reads, order, ends):
    _reads(four, "3", "4")
    four.puts(*order)
    exited(sync())
    _held(four, order, "1234")
    _listed(four, "12345")
    _skipping(skipped)
    _reads(four, *{"3", "4"} - {reads})
    four.right()
    exited(sync())
    assert "".join(four.held) == ends
    _reads_and_ends(four, ends)


@SKIPPED
def test_beside_one_tidal_withdrew_and_lists_last_each_keeps_its_place(four, skipped):
    """R-3099's own scenario in the same playlist: 3 came back last, which nobody asked for."""
    _withdrawn(four, "3")
    _reads(four, "2")
    four.puts(*"2134")
    exited(sync())
    _back(four, "1243", "2", "3")
    _listed(four, "12435")
    _skipping(skipped)
    _reads(four)
    four.right()
    told = _told(four)
    assert f"1 {SAYS}" in told and "the account withdrew 1 track(s)" in told
    _reads_and_ends(four, "21345")


@SKIPPED
def test_a_list_served_short_leaves_it_there(placed, skipped):
    _listed(placed, "12345")
    _skipping(skipped)
    placed.right()
    _reads(placed)
    _served_short(placed, "withheld", "2")
    exited(sync())
    assert [one for one in placed.held if one != "5"] == ["1", "4", "2", "3"]
    _served_whole(placed, "12345")
    _reads_and_ends(placed, "14235")


@SKIPPED
def test_a_row_put_in_for_it_before_the_skipped_sync_keeps_the_place(placed, skipped):
    """R-3070 reads the place owed as the new row's, here as after a whole sync."""
    _replaced(placed)
    _listed(placed, "12345")
    _skipping(skipped)
    _reads(placed)
    exited(sync())
    _held(placed, "19235", "14235")


def _told(pair: Twice) -> str:
    code, asked = drive(["sync", "pair"])
    (fact,) = [str(one) for key, one in asked["cause"]["detail"]["shown"].items() if key.startswith("pair ")]
    return fact


SAYS = "track(s) the account listed with no title or no artist read now, so the row of each keeps its place"


@SKIPPED
def test_the_gate_says_the_row_keeps_its_place(placed, skipped):
    _listed(placed, "12345")
    assert SAYS not in _told(placed)
    _skipping(skipped)
    _reads(placed)
    assert f"1 {SAYS}" in _told(placed)


@pytest.mark.parametrize("since", ("still-unread", "tidal-leads", "rekordbox-leads", "served-short"))
def test_the_gate_says_nothing_of_it_where_no_order_goes_to_tidal_for_it(placed, since):
    _listed(placed, "12345")
    _skipping("rekordbox")
    placed.right()
    if since != "still-unread":
        _reads(placed)
    if since == "tidal-leads":
        _listed(placed, "21345")
    elif since == "rekordbox-leads":
        placed.puts(*"2143")
    elif since == "served-short":
        _served_short(placed, "withheld", "2")
    assert "order follows" in (told := _told(placed)) and SAYS not in told


@SKIPPED
def test_the_gate_counts_none_the_skipped_syncs_short_list_left_out(placed, skipped):
    """That sync said 2 was owed a place too, since where it stood was a guess."""
    _listed(placed, "12345")
    _served_short(placed, "withheld", "2")
    _skipping(skipped)
    _served_whole(placed, "12345")
    assert f"1 {SAYS}" in _told(placed)
    _reads_and_ends(placed, "14235")


@SKIPPED
def test_the_gate_says_a_row_of_two_releases_once_and_never_as_withdrawn(four, skipped):
    """Tidal lists the second release first, and the two are one row."""
    four.world.codes["t24"] = isrc("4")
    _listed(four, "1234")
    four.provider.members.insert(1, "t24")
    exited(sync())
    four.world.unreadable = {"t4", "t24"}
    four.puts(*"1234")
    exited(sync())
    four.right()
    four.provider.members.append("t5")
    _skipping(skipped)
    _reads(four)
    four.right()
    told = _told(four)
    assert f"1 {SAYS}" in told and "withdrew" not in told
    exited(sync())
    assert "".join(four.held) == "12345"


@SKIPPED
def test_the_gate_counts_only_the_ones_tidals_order_is_written_for(four, skipped):
    """The skipped sync that read 3 put it on Tidal, so 4 alone is still to go there."""
    _reads(four, "3", "4")
    four.puts(*"4312")
    exited(sync())
    _listed(four, "12345")
    _skipping(skipped)
    _reads(four, "4")
    four.right()
    _skipping("rekordbox")
    _reads(four)
    four.right()
    assert f"1 {SAYS}" in _told(four)


def test_the_gate_says_nothing_of_it_where_rekordboxs_order_was_still_to_send(placed):
    """It read at the skipped sync, so rekordbox's order led that one and leads again."""
    _listed(placed, "12345")
    _reads(placed)
    _skipping("account")
    assert "order follows rekordbox" in (told := _told(placed)) and SAYS not in told


@SKIPPED
def test_the_gate_counts_only_the_ones_that_read(four, skipped):
    _reads(four, "3", "4")
    four.puts(*"4312")
    exited(sync())
    _listed(four, "12345")
    _skipping(skipped)
    _reads(four, "4")
    assert f"1 {SAYS}" in _told(four)


@SKIPPED
def test_a_record_that_does_not_say_what_is_owed_is_read_as_before(placed, skipped):
    """One from before R-3053: who gave the place is not known, so Tidal's order leads."""
    _listed(placed, "12345")
    _skipping(skipped)
    store = pairs.PairStore(placed.world.cfg)
    document = json.loads(store.path.read_text())
    assert document["pairs"][placed.account_id]["order_left"].pop("owed") == ["4"]
    store.path.write_text(json.dumps(document))
    _reads_and_ends(placed, "12345")


def test_a_pair_whose_tidal_order_is_never_written_is_as_it_was(world):
    rekordbox, account_id = _paired_at_the_root(world)
    world.unreadable = {"t3"}
    exited(sync())
    world.account.playlists[account_id].append("t4")
    _skipping("rekordbox")
    world.unreadable = set()
    exited(sync())
    assert world.held(rekordbox) == ["1", "2", "3", "4"]


@pytest.mark.parametrize(
    "stops, ends", ((False, "23154"), (True, "12354")), ids=("no-stop", "one-that-moved-nothing")
)
def test_the_place_stands_beside_a_row_put_before_another_that_does_not_read(four, stops, ends):
    """1 was put third and 5 added before 4. No place stands past a stop, though it left no order to finish."""
    _reads(four, "1", "4")
    four.puts(*"2314")
    exited(sync())
    four.puts(*"23154", add=("5",))
    _skipping("rekordbox")
    _held(four, "23154", "12345")
    if stops:
        _stops_before_a_move(four)
        four.right()
    _reads(four, "4")
    exited(sync())
    _settled_as(four, *ends)
    _reads_and_ends(four, ends)
