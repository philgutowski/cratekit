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
from tests.test_sync_pair_discover import sync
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
from tests.test_sync_pair_unread_place import _reads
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


@pytest.mark.parametrize("last, ends", (("rekordbox", "12345"), ("account", "14235")))
def test_a_place_a_skipped_syncs_own_write_carried_the_row_off_is_held_only_once_back(placed, last, ends):
    """Tidal's 2 went behind 4 and came back. Only a sync that wrote rekordbox since has 4 where it was given its place."""
    _listed(placed, "13425")
    _skipping("account")
    assert "".join(placed.held) == "14325"
    _listed(placed, "12345")
    _skipping(last)
    placed.right()
    _skipping("rekordbox")
    assert ("".join(placed.held) == "14235") is (last == "account")
    _reads_and_ends(placed, ends)


@SKIPPED
def test_a_row_added_since_that_tidal_lists_elsewhere_goes_where_tidal_has_it(four, skipped):
    """The skipped sync, its list served short, says every row is owed, and no person placed this one before."""
    four.puts(*"16234", add=("6",))
    _served_short(four, "withheld", "3")
    _skipping(skipped)
    four.right()
    _served_whole(four, "123465")
    _reads_and_ends(four, "123465")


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
