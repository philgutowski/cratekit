"""R-3320: a row put in for one itself put in for another stays where a person puts it, either of the two gone from the collection. D1 applies."""

from __future__ import annotations

import json

import pytest

from cratekit.modules.outbound import pairs
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order_since import SIDES, _on_tidal, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_replaced_moved import _again, _all_stand, _both
from tests.test_sync_pair_replaced_moved import replaced as replaced  # noqa: PLC0414
from tests.test_sync_pair_replaced_moved import unordered as unordered  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_first import _same_isrc
from tests.test_sync_pair_unread_place import _approved_after, _reads
from tests.test_sync_pair_unread_replaced import _held, _replaced

GONE = pytest.mark.parametrize("gone", ("4", "9", "49"), ids=("the-first", "the-last", "both"))
SKIPS = pytest.mark.parametrize("skipped", (None, *SIDES))


def _leaves(world, rows: str) -> None:
    for row in rows:
        world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = ?", row)


def _put_in(pair: Twice, order: str, gone: str, *, new: str = "8", old: str = "9") -> None:
    """A person puts this one in for the one put in for 4, and ``gone`` leave the collection."""
    _again(pair, order.replace("8", new), new=new, old=old)
    _leaves(pair.world, gone)


def _ends(pair: Twice, order: str) -> None:
    exited(sync())
    _all_stand(pair, order)


def _says(pair: Twice, put_in: object) -> None:
    """The pair as its record would stand with this said of the rows put in, or nothing."""
    store = pairs.PairStore(pair.world.cfg)
    document = json.loads(store.path.read_text())
    held = document["pairs"][pair.account_id]
    assert held.pop("put_in") == {"t4": "9"}
    if put_in is not None:
        held["put_in"] = put_in
    store.path.write_text(json.dumps(document))


@SKIPS
@GONE
@pytest.mark.parametrize("order", ("8123", "1823", "1283"))
def test_it_stays_where_a_person_puts_it(replaced, order, gone, skipped):
    """The first is the card's, which ended 1, 2, 3, 8 on both sides."""
    _put_in(replaced, order, gone)
    if skipped:
        _skipping(skipped)
    _ends(replaced, order)


def test_so_does_the_first_put_back_in_for_one_that_has_left(replaced):
    _put_in(replaced, "8123", "9", new="4")
    exited(sync())
    _all_stand(replaced, "8123", new="4")


@SKIPS
def test_and_each_put_in_after_it(replaced, skipped):
    """Each snapshot says anew which row was surely the track's."""
    _put_in(replaced, "8123", "9")
    _ends(replaced, "8123")
    _put_in(replaced, "1823", "8", new="7", old="8")
    if skipped:
        _skipping(skipped)
    exited(sync())
    _all_stand(replaced, "1823", new="7")


@SKIPS
@GONE
@pytest.mark.parametrize("tidal", ("4123", "2143"))
def test_tidals_order_made_since_leads_where_it_stands_where_the_other_did(replaced, tidal, gone, skipped):
    _put_in(replaced, "1238", gone)
    if skipped:
        _skipping(skipped)
    _on_tidal(replaced, tidal)
    _ends(replaced, tidal.replace("4", "8"))


@GONE
def test_tidals_order_leads_where_it_is_put_elsewhere_too(replaced, gone):
    """As for a row never replaced."""
    _put_in(replaced, "8123", gone)
    _on_tidal(replaced, "2134")
    _ends(replaced, "2138")


@GONE
def test_in_a_pair_whose_tidal_order_is_never_written_rekordbox_keeps_it(unordered, gone):
    unordered.puts_in("8", "812")
    _leaves(unordered.world, gone.replace("4", "3"))
    unordered.syncs("812", "123")
    unordered.lists("213")
    unordered.syncs("218", "213")


def test_and_there_after_a_sync_that_skipped_rekordbox(unordered):
    """That sync kept no order, and leaves what the last whole one said of the row that is gone."""
    unordered.puts_in("8", "812")
    _leaves(unordered.world, "9")
    _skipping("rekordbox")
    unordered.syncs("812", "123")


@GONE
def test_it_stays_where_the_sync_before_finished_one_that_stopped(replaced, gone):
    """That sync says which row was surely the track's as any other does."""
    replaced.puts(*"9213")
    replaced.stopped_by(lands=True, move=1)
    for _ in range(2):
        replaced.right()
        exited(sync())
    _put_in(replaced, "2183", gone)
    _ends(replaced, "2183")


@GONE
def test_a_move_on_tidal_at_the_gate_stops_the_write_of_a_plan_its_place_led(replaced, gone):
    """The check before the write reads the row that is gone as the plan did."""
    _reads(replaced, "1")
    replaced.puts(*"9213")
    _skipping("rekordbox")
    _put_in(replaced, "2813", gone)
    assert _approved_after(replaced, "4123")["cause"]["reason"] == "decision-stale"


@GONE
@pytest.mark.parametrize("side", ("rekordbox", "account"))
def test_taken_off_either_side_it_stays_off(replaced, side, gone):
    """As for a row never replaced, and as R-3195 has it."""
    _put_in(replaced, "8123", gone)
    _ends(replaced, "8123")
    replaced.takes_off(side, "8" if side == "rekordbox" else "4")
    for _ in range(2):
        exited(sync())
        _held(replaced, "123", "123")


# As it was


@pytest.fixture
def first(replaced) -> Twice:
    """Synced as 9, 1, 2, 3."""
    replaced.puts(*"9123")
    exited(sync())
    _both(replaced, "9123")
    return replaced


@SKIPS
@pytest.mark.parametrize("gone", ("9", "49"))
@pytest.mark.parametrize("order, end", (("1238", "8123"), ("12385", "85123")))
def test_a_file_merely_imported_again_goes_where_tidal_lists_it(first, order, end, gone, skipped):
    """R-3112. Rekordbox puts an imported file last, and nothing says a person put it there."""
    _again(first, "1238")
    if "5" in order:
        first.puts(*order, add=("5",))
    _leaves(first.world, gone)
    if skipped:
        _skipping(skipped)
    _ends(first, end)


@SKIPS
@pytest.mark.parametrize("gone", ("9", "49"))
def test_nor_does_a_track_added_back_behind_it_say_a_person_put_it_there(first, gone, skipped):
    """3 is a row of the last sync by its track alone, and stands behind the file as any added since."""
    first.takes_off("rekordbox", "3")
    _again(first, "128")
    _leaves(first.world, gone)
    first.puts(*"1283", add=("3",))
    if skipped:
        _skipping(skipped)
    _ends(first, "8123")


def test_put_in_last_by_hand_it_stays_there(first):
    """9 is in the collection still, so this is no import of its file again."""
    _put_in(first, "1238", "4")
    _ends(first, "1238")


@SKIPS
def test_a_row_put_in_for_the_linked_one_gone_since_goes_where_tidal_lists_it(four, skipped):
    """R-3112. Its file merely imported again reads the same."""
    assert dict(four.pair().put_in) == {}
    _replaced(four, "9123")
    if skipped:
        _skipping(skipped)
    exited(sync())
    _both(four, "1239")


@GONE
def test_one_whose_match_was_not_certain_when_made_is_as_it_was(four, gone):
    """Tidal gives its track the ISRC only since, so the catalogue alone named 9 then."""
    four.world.codes["t4"] = ""
    _replaced(four, "1239", stays=True)
    exited(sync())
    assert dict(four.pair().put_in) == {} and list(four.pair().matched["t4"]) == ["9"]
    four.world.codes["t4"] = isrc("4")
    _put_in(four, "8123", gone)
    _ends(four, "1238")


@GONE
@pytest.mark.parametrize("said", (None, ["9"], {"t4": ""}, {"t4": "8"}), ids=("before", "no-map", "no-row", "another"))
def test_a_record_that_does_not_say_it_was_certain_is_read_as_it_was(replaced, said, gone):
    _says(replaced, said)
    _put_in(replaced, "8123", gone)
    _ends(replaced, "1238")


@pytest.mark.parametrize("change", ("UUID = 'another'", "ISRC = 'NLA009999999'"))
def test_with_the_first_gone_one_that_is_another_row_now_is_as_it_was(replaced, change):
    _put_in(replaced, "8123", "4")
    replaced.world.sql(f"UPDATE djmdContent SET {change} WHERE ID = '9'")
    _ends(replaced, "1238")


@GONE
def test_the_next_one_only_the_catalogue_names_is_as_it_was(replaced, gone):
    _put_in(replaced, "8123", gone)
    _same_isrc(replaced.world, "NLA009999999", "8")
    exited(sync())
    _held(replaced, "1238", "1234")


@GONE
def test_nor_where_a_sync_that_skipped_a_side_saw_a_third_row_of_it(replaced, gone):
    """That one stood for the track in the order it left, so Tidal's order made since leads."""
    _same_isrc(replaced.world, isrc("4"), "7")
    replaced.world.account.catalog["7"] = "t4"
    replaced.puts(*"71239", add=("7",))
    _on_tidal(replaced, "2134")
    _skipping("rekordbox")
    replaced.takes_off("rekordbox", "7")
    _put_in(replaced, "8123", gone)
    _ends(replaced, "2138")


def test_an_older_database_put_back_lets_go_of_it(replaced):
    held = replaced.pair()
    assert dict(held.put_in) == {"t4": "9"}
    assert dict(held.without_rekordbox("2026-10-03T00:00:00Z").put_in) == {}
