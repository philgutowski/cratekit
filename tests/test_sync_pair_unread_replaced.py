"""R-3070: a place given in rekordbox to a track Tidal lists with no title outlives its row being replaced. D1 applies."""

from __future__ import annotations

import json

import pytest

from cratekit.core.cause import CratekitError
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
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_order_since import SIDES, _on_tidal, _paired_at_the_root, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_first import _same_isrc
from tests.test_sync_pair_unread_place import _goes_ahead, _reads
from tests.test_sync_pair_unread_returned import _back, _withdrawn

#: Whether the row replaced stays in the collection.
STAYS = pytest.mark.parametrize("stays", (False, True), ids=("removed", "left-in-the-collection"))


def _replaced(pair: Twice, order: str = "1923", *, old: str = "4", new: str = "9", stays: bool = False) -> None:
    """A person puts ``new``, of the same recording, in for ``old``, and the playlist in this order."""
    pair.right()
    _same_isrc(pair.world, isrc("4"), new)
    pair.world.account.catalog[new] = "t4"
    pair.takes_off("rekordbox", old)
    if not stays:
        pair.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = ?", old)
    pair.puts(*order, add=(new,))


def _held(pair: Twice, rekordbox: str, tidal: str) -> None:
    assert "".join(pair.held) == rekordbox
    assert pair.provider.members == [f"t{one}" for one in tidal]


@pytest.fixture
def placed(four) -> Twice:
    """Synced as 1, 2, 3, 4, then 4 put second in rekordbox while it does not read, and synced."""
    _reads(four, "4")
    four.puts(*"1423")
    exited(sync())
    _held(four, "1423", "1234")
    return four


def _reads_and_stands(pair: Twice, order: str) -> None:
    """Once every track reads, Tidal ends as rekordbox stands, ``order``, and both stay so."""
    _reads(pair)
    for _ in range(2):
        exited(sync())
        _held(pair, order, order.replace("9", "4"))


@STAYS
@pytest.mark.parametrize("skips", (("rekordbox",), ("account",), ("rekordbox", "account"), ()))
def test_the_place_stands_over_syncs_that_skipped_a_side(placed, skips, stays):
    """The card's first two: each ended 1, 2, 3, 9 with Tidal at 1, 2, 3, 4."""
    _replaced(placed, stays=stays)
    for side in skips:
        _skipping(side)
        _held(placed, "1923", "1234")
    for _ in range(3):
        exited(sync())
        _held(placed, "1923", "1234")
    _reads_and_stands(placed, "1923")


@STAYS
def test_the_place_stands_where_it_reads_before_any_sync_saw_the_new_row(placed, stays):
    _replaced(placed, stays=stays)
    _reads_and_stands(placed, "1923")


@pytest.mark.parametrize("new, order", (("8", "1823"), ("4", "1423")), ids=("another", "the-first-back"))
@pytest.mark.parametrize("skips", ((), ("rekordbox",), ("account",)))
def test_a_row_replaced_again_with_the_first_left_in_the_collection_keeps_it(placed, new, order, skips):
    """The link names the first all along, and the last sync held neither it nor the row there now."""
    _replaced(placed, stays=True)
    exited(sync())
    for side in skips:
        _skipping(side)
    _replaced(placed, order, old="9", new=new, stays=True)
    for _ in range(2):
        exited(sync())
        _held(placed, order, "1234")
    _reads(placed)
    exited(sync())
    _held(placed, order, "1423")


def test_a_row_replaced_again_after_a_skipped_sync_kept_an_order_keeps_it(placed):
    """That order holds neither the link's row nor the one there now, so it ends no place."""
    _replaced(placed, stays=True)
    exited(sync())
    _on_tidal(placed, "2134")
    _skipping("rekordbox")
    _replaced(placed, "1823", old="9", new="8", stays=True)
    exited(sync())
    _held(placed, "2183", "2134")
    _reads(placed)
    exited(sync())
    _held(placed, "2183", "2143")


@pytest.mark.parametrize("skips", (("rekordbox",), ("account",), ("rekordbox", "account")))
@pytest.mark.parametrize("order, tidal", (("1239", "4123"), ("1293", "4123"), ("1239", "4132")))
def test_a_row_the_sides_agreed_on_put_in_again_elsewhere_undoes_no_place_tidal_has(four, skips, order, tidal):
    """Rekordbox puts an imported file last, and no sync had left 4 anywhere but where Tidal lists it."""
    _reads(four, "4")
    _on_tidal(four, "4123")
    exited(sync())
    _held(four, "4123", "4123")
    _replaced(four, order)
    for side in skips:
        _skipping(side)
    _on_tidal(four, tidal)
    exited(sync())
    _held(four, tidal.replace("4", "9"), tidal)
    _reads_and_stands(four, tidal.replace("4", "9"))


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("off", (True, False), ids=("another-taken-off", "another-replaced"))
def test_a_row_new_since_undoes_no_place_tidal_has_though_another_is_gone(four, skipped, off):
    """5 had no row at the last sync, so it was owed no place then."""
    _reads(four, "5")
    four.provider.members[:] = ["t5", "t1", "t2", "t3", "t4"]
    exited(sync())
    _held(four, "1234", "51234")
    if off:
        four.takes_off("rekordbox", "4")
        four.puts(*"1235", add=("5",))
    else:
        _replaced(four, "1239")
        four.puts(*"12395", add=("5",))
    _skipping(skipped)
    exited(sync())
    exited(sync())
    assert four.held[0] == "5" and four.provider.members[0] == "t5"
    _reads(four)
    exited(sync())
    assert four.held[0] == "5" and four.provider.members[0] == "t5"


def test_the_new_row_moved_after_a_sync_stays_where_it_was_moved(placed):
    _replaced(placed, stays=True)
    exited(sync())
    placed.puts(*"9123")
    exited(sync())
    _held(placed, "9123", "1234")
    _reads_and_stands(placed, "9123")


@pytest.mark.parametrize("side", SIDES)
def test_the_new_row_moved_before_a_sync_that_skipped_a_side_stays_where_it_was_moved(placed, side):
    """The order that sync kept is a later one than the last whole sync's, and the link names the first row."""
    _replaced(placed, stays=True)
    exited(sync())
    placed.puts(*"9123")
    _skipping(side)
    for _ in range(2):
        exited(sync())
        _held(placed, "9123", "1234")
    _reads_and_stands(placed, "9123")


def test_a_row_replaced_twice_keeps_it(placed):
    _replaced(placed)
    _skipping("rekordbox")
    _replaced(placed, "1823", old="9", new="8")
    _skipping("account")
    exited(sync())
    _held(placed, "1823", "1234")
    _reads(placed)
    exited(sync())
    _held(placed, "1823", "1423")


@STAYS
@pytest.mark.parametrize("skips", (("rekordbox",), ("account",), ()))
def test_tidals_own_move_of_it_since_leads(placed, skips, stays):
    _replaced(placed, stays=stays)
    for side in skips or ("",):
        _skipping(side) if side else exited(sync())
    _on_tidal(placed, "4123")
    exited(sync())
    _held(placed, "9123", "4123")
    _reads_and_stands(placed, "9123")


@pytest.mark.parametrize("skipped", SIDES)
def test_tidals_move_of_it_alone_leads_though_others_moved_there_before(placed, skipped):
    """The snapshot is from before both moves, and the sync that skipped a side from between them."""
    _on_tidal(placed, "2134")
    _replaced(placed)
    _skipping(skipped)
    _on_tidal(placed, "4213")
    exited(sync())
    _held(placed, "9213", "4213")


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("tidal", ("4123", "4132"), ids=("alone", "among-others"))
def test_a_move_on_tidal_the_skipped_sync_itself_read_leads(placed, skipped, tidal):
    """That sync kept it as moved there (R-3042), so the place it stands apart in is Tidal's."""
    _replaced(placed)
    _on_tidal(placed, tidal)
    _skipping(skipped)
    exited(sync())
    _held(placed, tidal.replace("4", "9"), tidal)


def test_others_moved_on_tidal_leave_the_place_where_it_was_given(placed):
    _replaced(placed)
    _skipping("rekordbox")
    _on_tidal(placed, "2134")
    exited(sync())
    _held(placed, "2193", "2134")


def test_a_tidal_order_made_since_leads_where_it_reads_before_any_sync(placed):
    _replaced(placed)
    _on_tidal(placed, "2143")
    _reads_and_stands(placed, "2193")


def _kept_no_order(pair: Twice) -> None:
    """The pair as a version before R-3044 left it, whose stops kept no order."""
    store = pairs.PairStore(pair.world.cfg)
    document = json.loads(store.path.read_text())
    del document["pairs"][pair.account_id]["order_left"]
    store.path.write_text(json.dumps(document))
    assert pair.pair().order_left is None


@pytest.mark.parametrize("older", (False, True), ids=("as-kept-now", "from-an-older-version"))
@pytest.mark.parametrize("lands, tidal", ((False, "1234"), (True, "12345")))
def test_an_order_put_back_on_tidal_after_a_stop_leads_as_it_did(placed, lands, tidal, older):
    """Beside a stopped write nothing here is judged anew: the order made last was made on Tidal."""
    _on_tidal(placed, "2134")
    _replaced(placed)
    placed.puts(*"19235", add=("5",))
    _reads(placed)
    placed.stopped_by(lands=lands, rekordbox="skip", add=1)
    if older:
        _kept_no_order(placed)
    _on_tidal(placed, tidal)
    after = ("12395", "12345") if lands else ("12359", "12354")
    for _ in range(2):
        exited(sync())
        _held(placed, *after)


def test_a_row_put_in_where_the_sides_agreed_owes_nothing(four):
    """4 stood last on both, so an order made on Tidal once it reads goes to rekordbox."""
    _reads(four, "4")
    exited(sync())
    _replaced(four, "9123")
    _reads(four)
    exited(sync())
    _held(four, "1239", "1234")


@pytest.mark.parametrize("skips", ((), ("rekordbox",), ("account",)))
def test_a_new_row_of_a_track_taken_off_tidal_since_puts_it_back_there(placed, skips):
    """An addition over a removal, as before: the place owed says nothing of which tracks a side held."""
    _replaced(placed)
    for side in skips:
        _skipping(side)
    _reads(placed)
    placed.takes_off("account", "4")
    exited(sync())
    _held(placed, "1923", "1423")


@pytest.mark.parametrize("skipped, ends", (("rekordbox", "2143"), ("account", "4213")))
def test_a_row_never_replaced_is_judged_by_the_last_whole_sync_as_it_was(placed, skipped, ends):
    """Not by the order the skipped sync kept, against which 4 alone moved on Tidal."""
    _on_tidal(placed, "2134")
    _skipping(skipped)
    _on_tidal(placed, "4213")
    exited(sync())
    _held(placed, ends, "4213")


# As it was: which row or track it is cannot be told


def test_two_rows_put_in_for_one_are_as_they_were(placed):
    """Either may be the one its place is owed to."""
    _replaced(placed)
    _same_isrc(placed.world, isrc("4"), "7")
    placed.world.account.catalog["7"] = "t4"
    placed.puts(*"19237", add=("7",))
    _reads(placed)
    exited(sync())
    _held(placed, "12379", "1234")


@pytest.mark.parametrize("stays, ends", ((False, "1923"), (True, "1239")))
def test_a_row_of_two_releases_replaced_is_as_it_was(four, stays, ends):
    four.world.codes["t4d"] = isrc("4")
    four.provider.members.append("t4d")
    exited(sync())
    four.world.unreadable = {"t4", "t4d"}
    four.puts(*"1423")
    exited(sync())
    _replaced(four, stays=stays)
    for _ in range(2):
        exited(sync())
    assert "".join(four.held) == ends
    assert four.provider.members == ["t1", "t2", "t3", "t4", "t4d"]


def test_a_new_row_only_the_catalogue_names_is_as_it_was(placed):
    """Tidal lists 4 with no ISRC, and the link that names it names the row left in the collection."""
    placed.world.codes["t4"] = ""
    _replaced(placed, stays=True)
    exited(sync())
    exited(sync())
    _held(placed, "1239", "1234")


def _with_a_duplicate(pair: Twice, order: str) -> None:
    """Row 7 is of 4's recording as well, and has no track of its own beside it."""
    _same_isrc(pair.world, isrc("4"), "7")
    pair.world.account.catalog["7"] = "t4"
    pair.puts(*order, add=("7",))
    exited(sync())
    assert "".join(pair.held) == order


@pytest.mark.parametrize("deleted", (True, False))
def test_a_duplicate_kept_beside_a_row_taken_off_is_as_it_was(four, deleted):
    """7 stood in the snapshot as a row of its own, and is left where it is."""
    _with_a_duplicate(four, "71234")
    _reads(four, "4")
    four.takes_off("rekordbox", "4")
    if deleted:
        four.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '4'")
    _reads(four)
    exited(sync())
    _held(four, "7123", "4123")


def test_a_duplicate_left_alone_in_the_playlist_stays_as_it_did(four):
    """4 is off the playlist and in the collection."""
    _with_a_duplicate(four, "71234")
    _reads(four, "4")
    four.takes_off("rekordbox", "4")
    for _ in range(2):
        exited(sync())
        _held(four, "7123", "4123")


def _of_two_releases(pair: Twice) -> None:
    """Row 4 linked to t4 and t4d, neither of which reads, and put second in rekordbox since."""
    pair.world.codes["t4d"] = isrc("4")
    pair.provider.members.append("t4d")
    exited(sync())
    pair.world.unreadable = {"t4", "t4d"}
    pair.puts(*"1423")
    exited(sync())


def test_a_row_of_two_releases_with_one_listed_now_is_as_it_was(four):
    """Which of the two its place was is not kept, so the row put beside it is followed as before."""
    _of_two_releases(four)
    four.provider.members.remove("t4d")
    exited(sync())
    _replaced(four, stays=True)
    exited(sync())
    exited(sync())
    _held(four, "1239", "1234")


def test_a_row_of_two_releases_that_read_before_any_sync_saw_the_new_row_is_as_it_was(four):
    _of_two_releases(four)
    _replaced(four)
    _reads(four)
    exited(sync())
    assert four.held == ["1", "2", "3", "9"]


def test_a_duplicate_that_stood_before_the_row_taken_off_is_as_it_was(four):
    """Both stood at the last sync, and the linked one's place there is the track's."""
    _with_a_duplicate(four, "71234")
    _reads(four, "4")
    four.takes_off("rekordbox", "4")
    four.provider.members[:] = ["t2", "t4", "t1", "t3"]
    exited(sync())
    _held(four, "7213", "2413")


def test_a_row_put_in_where_tidal_has_the_track_owes_nothing_after_a_skipped_side(placed):
    _replaced(placed, "1239")
    _skipping("rekordbox")
    _on_tidal(placed, "4213")
    exited(sync())
    _held(placed, "9213", "4213")


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("tidal", ("4213", "2413"))
def test_nor_where_the_row_replaced_is_still_in_the_collection(placed, skipped, tidal):
    """Its link names the old row all along, and the new one is the track in the order that sync kept too."""
    _replaced(placed, stays=True)
    exited(sync())
    placed.puts(*"1239")
    _skipping(skipped)
    _on_tidal(placed, tidal)
    exited(sync())
    _held(placed, tidal.replace("4", "9"), tidal)
    _reads_and_stands(placed, tidal.replace("4", "9"))


def test_nor_where_it_was_replaced_twice_and_put_there_after(placed):
    _replaced(placed, stays=True)
    exited(sync())
    _replaced(placed, "1238", old="9", new="8")
    _skipping("rekordbox")
    _on_tidal(placed, "4213")
    exited(sync())
    _held(placed, "8213", "4213")


def test_a_place_rekordbox_gave_another_such_track_never_replaced_stands(four):
    """4 alone moved on Tidal since the skipped sync, which says nothing of 3, its row the same all along."""
    _reads(four, "3", "4")
    four.puts(*"4312")
    exited(sync())
    _held(four, "4312", "1234")
    _replaced(four, "9312")
    _on_tidal(four, "2134")
    _skipping("rekordbox")
    _on_tidal(four, "4213")
    for _ in range(2):
        exited(sync())
    _reads(four)
    for _ in range(2):
        exited(sync())
    _held(four, "9321", "4321")


def test_a_pair_whose_tidal_order_is_never_written_is_as_it_was(world):
    """No place is owed to a Tidal order nothing writes."""
    rekordbox, account_id = _paired_at_the_root(world)
    world.unreadable = {"t3"}
    _reordered(world, rekordbox, "3", "1", "2")
    exited(sync())
    assert world.held(rekordbox) == ["3", "1", "2"]
    _same_isrc(world, isrc("3"), "9")
    world.account.catalog["9"] = "t3"
    world.rekordbox_remove(rekordbox, "3")
    world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '3'")
    world.rekordbox_add(rekordbox, "9")
    _reordered(world, rekordbox, "9", "1", "2")
    world.unreadable = set()
    exited(sync())
    assert world.held(rekordbox) == ["1", "2", "9"]
    assert world.account.playlists[account_id] == ["t1", "t2", "t3"]


@pytest.mark.parametrize("skipped", SIDES)
def test_a_row_added_on_both_sides_where_none_is_gone_goes_where_tidal_lists_it(four, skipped):
    """Nothing the last sync held was replaced, so it is judged as any row the skipped sync linked."""
    _reads(four, "5")
    four.puts(*"12354", add=("5",))
    four.provider.members[:] = ["t5", "t1", "t2", "t3", "t4"]
    _skipping(skipped)
    exited(sync())
    _held(four, "51234", "51234")


@pytest.mark.parametrize("skipped", SIDES)
def test_a_new_row_beside_a_duplicate_is_as_it_was(four, skipped):
    """Either may be the track, so the sync after the link puts it where Tidal lists it (R-3069)."""
    _with_a_duplicate(four, "12347")
    _reads(four, "4")
    four.puts(*"14237")
    exited(sync())
    _replaced(four, "19237")
    _skipping(skipped)
    exited(sync())
    _held(four, "12379", "1234")


# The record


def _record(pair: Twice) -> dict:
    ((_id, one),) = json.loads(pairs.PairStore(pair.world.cfg).path.read_text())["pairs"].items()
    return one


def test_the_snapshot_keeps_what_was_owed_until_the_next(placed):
    assert _record(placed)["owed"] == ["t4"]
    _replaced(placed)
    _skipping("rekordbox")
    assert _record(placed)["owed"] == ["t4"]
    exited(sync())
    assert _record(placed)["owed"] == ["t4"]
    _reads(placed)
    exited(sync())
    assert "owed" not in _record(placed)


@pytest.mark.parametrize("said", ("t4", [4], {"t4": "9"}))
def test_a_record_that_says_it_otherwise_is_refused(placed, said):
    store = pairs.PairStore(placed.world.cfg)
    whole = json.loads(store.path.read_text())
    next(iter(whole["pairs"].values()))["owed"] = said
    store.path.write_text(json.dumps(whole))
    with pytest.raises(CratekitError, match="owed a place"):
        store.all()


@STAYS
@pytest.mark.parametrize("skips", ((), ("rekordbox",), ("account",)))
def test_a_row_put_in_for_one_tidal_withdrew_and_listed_again_keeps_its_place(four, skips, stays):
    """R-3072 leaves the row where it is while no person placed it, and one put in for it is a person's."""
    _withdrawn(four, "4")
    _back(four, "1234", "4")
    _replaced(four, stays=stays)
    for side in skips:
        _skipping(side)
    for _ in range(3):
        exited(sync())
        _held(four, "1923", "1234")
    _reads_and_stands(four, "1923")


@STAYS
def test_a_move_at_the_gate_ends_no_place_owed_the_new_row_of_one_that_reads(placed, stays):
    """R-3111. 4 reads again and is owed the place, so a plan made after 3 moved is led by rekordbox too."""
    _replaced(placed, stays=stays)
    _reads(placed, "3")
    _goes_ahead(placed, "3124")


def test_the_new_row_moved_in_rekordbox_leads_over_a_move_at_the_gate_that_counts_for_nothing(four):
    """R-3111. 5 has no row, so which of the two moves was a person's is not told; 9 is read as 4 on both sides."""
    four.provider.members.append("t5")
    _reads(four, "1", "5")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _replaced(four, "9231", stays=True)
    _goes_ahead(four, "52134")
