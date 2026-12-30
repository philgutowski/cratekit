"""R-3113: a row put in for one left in the collection stays where a person moves it in rekordbox. D1 applies."""

from __future__ import annotations

import json
from collections.abc import Sequence

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs
from tests._sync_builders import exited, failed
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import LivePlaylist, isrc, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_order_since import SIDES, _on_tidal, _paired_at_the_root, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_first import Hand, _same_isrc
from tests.test_sync_pair_unread_place import _approved_after, _reads
from tests.test_sync_pair_unread_replaced import _held, _replaced, _with_a_duplicate


def _counts_one_more(pair: Twice) -> None:
    """Tidal counts a track it does not list, so the list is known to be short."""
    pair.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: len(pair.provider.members) + 1))


def _counts_as_listed(pair: Twice) -> None:
    pair.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: pair.provider.declared))


def _both(pair: Twice, order: str) -> None:
    """Rekordbox in this order and Tidal the same, and a further sync changes neither."""
    for _ in range(2):
        _held(pair, order, order.replace("9", "4"))
        exited(sync())


@pytest.fixture
def replaced(four) -> Twice:
    """Synced as 1, 2, 3, 4, then 9 put in for 4, which stays in the collection, and synced."""
    _replaced(four, "1239", stays=True)
    exited(sync())
    _held(four, "1239", "1234")
    return four


@pytest.mark.parametrize("order", ("9123", "1923", "1293", "9321", "3219"))
def test_the_row_put_in_stays_where_rekordbox_moves_it(replaced, order):
    """The first is the card's, which ended 1, 2, 3, 9 on both sides."""
    replaced.puts(*order)
    exited(sync())
    _both(replaced, order)


def test_it_stays_at_each_move_after_too(replaced):
    for order in ("9123", "2913", "1239"):
        replaced.puts(*order)
        exited(sync())
        _both(replaced, order)


def test_a_move_on_tidal_at_the_gate_stops_the_write_of_a_plan_its_move_led(replaced):
    """The check before the write (R-3111) reads the row as the plan did, or rekordbox's order went over the move of 1."""
    _reads(replaced, "1")
    replaced.puts(*"9213")
    _skipping("rekordbox")
    replaced.puts(*"2193")
    assert _approved_after(replaced, "4123")["cause"]["reason"] == "decision-stale"
    exited(sync())
    _both(replaced, "9123")


def test_nor_does_one_no_new_plan_would_follow_stop_it(replaced):
    """1 is owed the place rekordbox gave it, so a plan made after leads by rekordbox too, as with no row replaced."""
    _reads(replaced, "1")
    replaced.puts(*"3219")
    exited(sync())
    _on_tidal(replaced, "1234")
    _skipping("rekordbox")
    replaced.puts(*"3921")
    assert not _approved_after(replaced, "2134").get("cause")
    assert "".join(replaced.held) == "3921"


def _withdrawn_and_back(replaced, row: str, tidal: str, unread: str) -> None:
    """The service withdraws this one, its row kept at a sync, and lists it again last, with ``unread`` not reading."""
    replaced.world.account.withdrawn.add(f"t{row}")
    replaced.takes_off("account", row)
    exited(sync())
    assert "".join(replaced.held) == "1239"
    replaced.world.account.withdrawn.clear()
    replaced.provider.members[:] = [f"t{one}" for one in tidal]
    _reads(replaced, unread)


def test_nor_is_the_snapshots_order_read_otherwise_at_the_gate(replaced):
    """The record keeps 2 last on Tidal's side alone, so the gate read rekordbox's order as owed, and 1's move was undone."""
    _withdrawn_and_back(replaced, "2", "1342", "1")
    replaced.puts(*"9123")
    assert _approved_after(replaced, "3142")["cause"]["reason"] == "decision-stale"
    exited(sync())
    _both(replaced, "3192")


def test_nor_does_the_snapshots_order_stop_a_write_a_new_plan_would_make_again(replaced):
    _withdrawn_and_back(replaced, "3", "1243", "3")
    replaced.puts(*"1293")
    assert not _approved_after(replaced, "3124").get("cause")
    assert "".join(replaced.held) == "1293"


@pytest.mark.parametrize(
    ("before", "unread", "order", "end"), (("1234", "1", "9123", "1923"), ("4123", "2", "1923", "1293"))
)
def test_a_move_beside_a_track_that_does_not_read_is_half_undone_as_it_reads(replaced, before, unread, order, end):
    """As it stands, a residual: with no row replaced the order made in rekordbox stands."""
    _on_tidal(replaced, before)
    exited(sync())
    replaced.world.unreadable = {f"t{unread}"}
    replaced.puts(*order)
    exited(sync())
    exited(sync())
    replaced.world.unreadable = set()
    exited(sync())
    _both(replaced, end)


@pytest.mark.parametrize("skipped", SIDES)
def test_it_stays_where_a_sync_that_skipped_a_side_saw_the_move(replaced, skipped):
    replaced.puts(*"9123")
    _skipping(skipped)
    exited(sync())
    _both(replaced, "9123")


@pytest.mark.parametrize("skipped", SIDES)
def test_it_stays_where_it_is_moved_after_a_sync_that_skipped_a_side(replaced, skipped):
    """Who changed the order is told from the order that sync left, which holds the row put in."""
    replaced.puts(*"2139")
    _skipping(skipped)
    replaced.puts(*"9213")
    exited(sync())
    _both(replaced, "9213")


@pytest.mark.parametrize("skipped", SIDES)
def test_it_stays_where_only_a_sync_that_skipped_a_side_saw_it_put_in(four, skipped):
    _replaced(four, "1239", stays=True)
    _skipping(skipped)
    four.puts(*"9123")
    exited(sync())
    _both(four, "9123")


class Unordered:
    """A pair outside GIG READY, whose Tidal order is never written: 1, 2, 3, then 9 put in for 3, which stays, and synced."""

    def __init__(self, world) -> None:
        self.world = world
        self.rekordbox, account_id = _paired_at_the_root(world)
        self.tidal = world.account.playlists[account_id]
        _same_isrc(world, isrc("3"), "9")
        world.account.catalog["9"] = "t3"
        world.rekordbox_remove(self.rekordbox, "3")
        world.rekordbox_add(self.rekordbox, "9")
        exited(sync())
        self.stands("129", "123")

    def lists(self, order: Sequence[str]) -> None:
        self.tidal[:] = [f"t{one}" for one in order]

    def unreads(self, *tracks: str) -> None:
        self.world.unreadable = {f"t{one}" for one in tracks}

    def puts(self, order: str) -> None:
        _reordered(self.world, self.rekordbox, *order)

    def not_told(self) -> None:
        """The pair as a version before R-3113 left it, whose record does not say whose order it holds."""
        store = pairs.PairStore(self.world.cfg)
        document = json.loads(store.path.read_text())
        for held in document["pairs"].values():
            assert held.pop("order_told") is True
        store.path.write_text(json.dumps(document))

    def stands(self, rekordbox: str, tidal: Sequence[str]) -> None:
        assert "".join(self.world.held(self.rekordbox)) == rekordbox
        assert self.tidal == [f"t{one}" for one in tidal]

    def puts_in(self, row: str, order: str, *, old: str = "9") -> None:
        """A person puts this one in for the one put in for 3, and the playlist in this order."""
        _same_isrc(self.world, isrc("3"), row)
        self.world.account.catalog[row] = "t3"
        self.world.rekordbox_remove(self.rekordbox, old)
        self.world.rekordbox_add(self.rekordbox, row)
        self.puts(order)

    def syncs(self, rekordbox: str, tidal: Sequence[str]) -> None:
        """Two syncs leave each side so."""
        for _ in range(2):
            exited(sync())
            self.stands(rekordbox, tidal)


@pytest.fixture
def unordered(world) -> Unordered:
    return Unordered(world)


def test_in_a_pair_whose_tidal_order_is_never_written_rekordbox_keeps_it(unordered):
    unordered.puts("912")
    unordered.syncs("912", "123")
    unordered.puts("192")
    unordered.syncs("192", "123")
    unordered.lists("213")
    unordered.syncs("219", "213")


def test_tidals_order_there_is_taken_once_the_track_put_in_for_reads(unordered):
    """The sides stood apart on it by a move on Tidal, and never by one in rekordbox."""
    unordered.unreads("3")
    unordered.lists("321")
    exited(sync())
    unordered.stands("219", "321")
    unordered.unreads()
    unordered.syncs("921", "321")


def _of_two_and_one_that_does_not_read(unordered, *releases: str) -> None:
    """2, and its second release where one is said, moved behind 9 on Tidal while it does not read, 5 added beside."""
    unordered.tidal.append("t5")
    if len(releases) > 1:
        unordered.world.codes["t2d"] = isrc("2")
        unordered.tidal.append("t2d")
    exited(sync())
    unordered.unreads(*releases)
    unordered.lists(["1", "3", *releases, "5"])
    unordered.tidal.append("t6")
    exited(sync())
    assert "".join(unordered.world.held(unordered.rekordbox)) == "12956"
    unordered.unreads()


@pytest.mark.parametrize("releases", (("2",), ("2", "2d")), ids=("one-release", "two-releases"))
def test_tidals_order_there_is_taken_once_another_track_it_passed_reads(unordered, releases):
    """Which had moved past which is Tidal's to say, and nothing owed is kept of a row of two releases."""
    _of_two_and_one_that_does_not_read(unordered, *releases)
    unordered.syncs("19256", ["1", "3", *releases, "5", "6"])


def test_nor_is_it_undone_where_the_pair_is_one_whose_order_is_written_by_then(unordered):
    """The snapshot is from before, so Tidal's order is not sent back to where rekordbox left it."""
    _of_two_and_one_that_does_not_read(unordered, "2")
    unordered.world.sql(
        "UPDATE djmdPlaylist SET ParentID = ? WHERE ID = ?",
        unordered.world.folder("GIG READY"),
        unordered.rekordbox,
    )
    unordered.syncs("19256", "13256")


def test_a_place_a_sync_that_stopped_gave_it_in_rekordbox_is_no_move(unordered):
    """That sync wrote Tidal's order in rekordbox and stopped at its add, and Tidal was put back since."""
    unordered.lists("312")
    unordered.world.rekordbox_add(unordered.rekordbox, "5")
    unordered.world.account.fail_on = {"t5"}
    failed(sync())
    assert unordered.world.held(unordered.rekordbox)[0] == "9"
    unordered.world.account.fail_on = set()
    unordered.lists("123")
    unordered.syncs("1295", "1235")


def test_tidals_order_there_put_back_after_a_sync_that_skipped_it_leads(unordered):
    unordered.lists("312")
    _skipping("account")
    unordered.stands("912", "312")
    unordered.lists("123")
    unordered.syncs("129", "123")


@pytest.mark.parametrize("skipped", SIDES)
def test_moved_there_beside_a_skipped_side_it_stays(unordered, skipped):
    """That sync had nothing to write in rekordbox, so its order is a person's still."""
    unordered.puts("912")
    _skipping(skipped)
    unordered.syncs("912", "123")


def test_moved_there_after_a_sync_that_wrote_rekordbox_alone_it_goes_back_as_it_did(unordered):
    """Whether it stands there by that sync or by a person is not known."""
    unordered.lists("213")
    _skipping("account")
    unordered.stands("219", "213")
    unordered.puts("921")
    unordered.syncs("219", "213")


# Whose order the snapshot holds, where only the row put in stands apart on the two sides


def test_rekordboxs_order_is_told_again_at_each_sync_that_leaves_it(unordered):
    unordered.puts("912")
    exited(sync())
    unordered.world.rekordbox_remove(unordered.rekordbox, "2")
    unordered.syncs("91", "13")


@pytest.mark.parametrize("change", ("off", "added"))
def test_nor_does_a_sync_that_writes_rekordbox_forget_whose_order_it_is(unordered, change):
    """A track taken off Tidal or added there is written to rekordbox, whose order leads all the same."""
    unordered.puts("912")
    unordered.syncs("912", "123")
    unordered.lists("13" if change == "off" else "1253")
    ends = {"off": ("91", "13"), "added": ("9125", "1253")}
    unordered.syncs(*ends[change])
    exited(sync())
    unordered.stands(*ends[change])


def test_rekordboxs_order_is_told_by_its_own_change_where_it_was_not_before(unordered):
    unordered.not_told()
    unordered.puts("921")
    unordered.syncs("921", "123")
    unordered.world.rekordbox_remove(unordered.rekordbox, "2")
    unordered.syncs("91", "13")


def test_the_order_rekordbox_stood_in_at_the_first_sync_is_told(world):
    hand = Hand(world, "312", "123", under="Elsewhere")
    hand.syncs()
    hand.stands("312", "123")
    _same_isrc(world, isrc("3"), "9")
    world.account.catalog["9"] = "t3"
    world.rekordbox_remove(hand.rekordbox, "3")
    world.rekordbox_add(hand.rekordbox, "9")
    _reordered(world, hand.rekordbox, "9", "1", "2")
    for _ in range(3):
        hand.syncs()
        hand.stands("912", "123")


def test_an_order_rekordbox_leads_while_another_track_does_not_read_is_not_told(unordered):
    """Both sides were reordered, 2 on Tidal unseen, so Tidal's leads once it reads."""
    unordered.unreads("2")
    unordered.lists("132")
    unordered.puts("912")
    exited(sync())
    unordered.stands("912", "132")
    unordered.unreads()
    unordered.syncs("192", "132")


def test_nor_one_rekordbox_leads_over_a_doubt_left_before(unordered):
    """Tidal's order of 2 and 3 was never taken, and 1 and 2 standing apart had rekordbox lead since."""
    unordered.unreads("2", "3")
    unordered.lists("3215")
    exited(sync())
    unordered.stands("1295", "3215")
    unordered.unreads()
    unordered.world.rekordbox_add(unordered.rekordbox, "6")
    exited(sync())
    unordered.stands("12956", "32156")
    unordered.world.rekordbox_remove(unordered.rekordbox, "2")
    exited(sync())
    unordered.stands("1956", "3156")
    unordered.syncs("9156", "3156")


def test_nor_one_tidal_led_over_a_row_added_among_the_others(unordered):
    """Tidal has 5 last, where an add goes, and with 2 gone only the row put in stands apart from it."""
    unordered.world.rekordbox_add(unordered.rekordbox, "5")
    unordered.puts("1529")
    exited(sync())
    unordered.stands("1529", "1235")
    unordered.world.rekordbox_remove(unordered.rekordbox, "2")
    exited(sync())
    unordered.stands("159", "135")
    unordered.syncs("195", "135")


@pytest.mark.parametrize("hidden", ("whole", "short"))
def test_a_place_a_sync_of_a_short_list_gave_it_in_rekordbox_is_no_move(replaced, hidden):
    """That sync moves no snapshot, so Tidal put back since is not sent the order it left in rekordbox."""
    _on_tidal(replaced, "4123")
    _counts_one_more(replaced)
    exited(sync())
    _held(replaced, "9123", "4123")
    _on_tidal(replaced, "1234")
    if hidden == "short":
        exited(sync())
    _counts_as_listed(replaced)
    exited(sync())
    _both(replaced, "1239")


def test_a_record_that_does_not_say_whose_order_it_is_moves_nothing_until_the_next(replaced):
    """As one a version before this left: the first sync puts the row back as it did, and from then on it stays."""
    store = pairs.PairStore(replaced.world.cfg)
    document = json.loads(store.path.read_text())
    assert document["pairs"][replaced.account_id].pop("order_told") is True
    store.path.write_text(json.dumps(document))
    replaced.puts(*"9123")
    exited(sync())
    _both(replaced, "1239")
    replaced.puts(*"9123")
    exited(sync())
    _both(replaced, "9123")


def test_a_record_that_says_it_otherwise_is_refused(replaced):
    store = pairs.PairStore(replaced.world.cfg)
    document = json.loads(store.path.read_text())
    document["pairs"][replaced.account_id]["order_told"] = "yes"
    store.path.write_text(json.dumps(document))
    with pytest.raises(CratekitError, match="as they were made"):
        store.all()


@pytest.mark.parametrize("skipped", (None, *SIDES))
@pytest.mark.parametrize("tidal", ("4123", "2143"))
def test_tidals_order_made_since_leads_where_rekordbox_kept_its_own(replaced, tidal, skipped):
    if skipped:
        _skipping(skipped)
    _on_tidal(replaced, tidal)
    exited(sync())
    _both(replaced, tidal.replace("4", "9"))


def test_tidals_order_leads_where_both_were_reordered(replaced):
    """As for a row never replaced."""
    replaced.puts(*"9123")
    _on_tidal(replaced, "2134")
    exited(sync())
    _both(replaced, "2139")


def test_a_row_of_a_track_taken_off_tidal_goes_though_rekordbox_moved_it(replaced):
    """A move is no addition, so it comes off both, as for a row never replaced (R-3195)."""
    replaced.puts(*"9123")
    replaced.takes_off("account", "4")
    exited(sync())
    _both(replaced, "123")


def test_a_row_taken_out_of_rekordbox_brings_back_none_left_in_the_collection(replaced):
    """Its track goes off Tidal, as for a row never replaced (R-3195)."""
    replaced.puts(*"9123")
    replaced.takes_off("rekordbox", "9")
    exited(sync())
    _both(replaced, "123")


# As it was: which row or track it is cannot be told, or the linked row is there


def test_with_the_linked_row_back_beside_it_which_is_the_track_is_not_known(replaced):
    replaced.puts(*"94123", add=("4",))
    exited(sync())
    _held(replaced, "12394", "1234")
    replaced.puts(*"91234")
    exited(sync())
    _held(replaced, "91234", "4123")


def test_the_linked_row_beside_it_at_the_last_sync_is_the_track_there(four):
    """9 stood first beside 4, and is no track's in that order though 4 is gone since."""
    _same_isrc(four.world, isrc("4"), "9")
    four.world.account.catalog["9"] = "t4"
    four.puts(*"91234", add=("9",))
    exited(sync())
    assert "".join(four.held) == "91234"
    four.takes_off("rekordbox", "4")
    exited(sync())
    _held(four, "9123", "4123")


def test_nor_does_a_sync_that_skipped_a_side_since_change_it(four):
    """As it was, over an order made on Tidal since: 4 stood last in the order that sync left."""
    _with_a_duplicate(four, "71234")
    _on_tidal(four, "4213")
    _skipping("rekordbox")
    four.takes_off("rekordbox", "4")
    exited(sync())
    _held(four, "7123", "4123")


@pytest.mark.parametrize("deleted", (True, False))
def test_a_duplicate_kept_beside_a_row_taken_off_is_as_it_was(four, deleted):
    _with_a_duplicate(four, "71234")
    four.takes_off("rekordbox", "4")
    if deleted:
        four.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '4'")
    exited(sync())
    _held(four, "7123", "4123")


def test_a_row_put_in_for_one_of_two_releases_is_as_it_was(four):
    """Which of the two it is put in for is not known."""
    four.world.codes["t4d"] = isrc("4")
    four.provider.members.append("t4d")
    exited(sync())
    _replaced(four, "1239", stays=True)
    exited(sync())
    four.puts(*"9123")
    exited(sync())
    assert "".join(four.held) == "1239"
    assert four.provider.members == ["t1", "t2", "t3", "t4", "t4d"]


def test_nor_where_one_of_the_two_was_withdrawn_since(four):
    """Both releases still link the row left in the collection."""
    four.world.codes["t4d"] = isrc("4")
    four.provider.members.append("t4d")
    exited(sync())
    four.provider.members.remove("t4d")
    four.world.account.withdrawn.add("t4d")
    exited(sync())
    _replaced(four, "1239", stays=True)
    exited(sync())
    four.puts(*"9123")
    exited(sync())
    _held(four, "1239", "1234")


def test_one_of_two_rows_of_the_recording_is_as_it_was(replaced):
    """Either may be the track."""
    _same_isrc(replaced.world, isrc("4"), "7")
    replaced.world.account.catalog["7"] = "t4"
    replaced.puts(*"12397", add=("7",))
    exited(sync())
    replaced.puts(*"91237")
    exited(sync())
    _held(replaced, "12379", "1234")


def test_a_row_only_the_catalogue_names_is_as_it_was(replaced):
    """Tidal lists the track with no ISRC, and its link names the row left in the collection."""
    replaced.world.codes["t4"] = ""
    replaced.puts(*"9123")
    exited(sync())
    _held(replaced, "1239", "1234")


@pytest.mark.parametrize("stops", ("apply", "skip"))
def test_moved_after_a_sync_stopped_among_its_moves_it_goes_back_as_it_did(replaced, stops):
    """Beside a stopped write nothing is read anew: Tidal's order, 2, 1, 3, 4, led the one that stopped."""
    _on_tidal(replaced, "2134")
    replaced.puts(*"15239", add=("5",))
    replaced.stopped_by(lands=True, rekordbox=stops, move=1)
    replaced.right()
    _reordered(replaced.world, replaced.rekordbox, "9", *[one for one in replaced.held if one != "9"])
    for _ in range(2):
        replaced.right()
        exited(sync())
    _held(replaced, "21539", "21534")


# R-3196: a row put in for one that was itself put in, the first left in the collection

AGAIN = pytest.mark.parametrize("new", ("8", "4"), ids=("another", "the-first-back"))


def _again(pair: Twice, order: str, *, new: str = "8", old: str = "9") -> None:
    """A person puts this one in for the one that was put in for 4, and the playlist in this order."""
    _replaced(pair, order.replace("8", new), old=old, new=new, stays=True)


def _all_stand(pair: Twice, order: str, *, new: str = "8") -> None:
    """Both sides stand so, rekordbox by the row there now, and a further sync changes neither."""
    for _ in range(2):
        _held(pair, order.replace("8", new), order.replace("8", "4"))
        exited(sync())


@AGAIN
@pytest.mark.parametrize("order", ("8123", "1823", "1283", "8321"))
def test_a_row_put_in_for_one_itself_put_in_stays_where_a_person_puts_it(replaced, order, new):
    """The first is the card's, which ended 1, 2, 3, 8 on both sides."""
    _again(replaced, order, new=new)
    exited(sync())
    _all_stand(replaced, order, new=new)


@AGAIN
def test_put_in_where_the_other_stood_it_moves_nothing(replaced, new):
    _again(replaced, "1238", new=new)
    exited(sync())
    _all_stand(replaced, "1238", new=new)


def test_so_does_each_put_in_after_it(replaced):
    """Each snapshot says anew which row the track was, though its link names the first."""
    _again(replaced, "8123")
    exited(sync())
    _replaced(replaced, "1723", old="8", new="7", stays=True)
    exited(sync())
    _held(replaced, "1723", "1423")
    _again(replaced, "1238", old="7", new="9")
    exited(sync())
    _both(replaced, "1239")


@pytest.mark.parametrize("skipped", (None, *SIDES))
@pytest.mark.parametrize("tidal", ("4123", "2143"))
def test_tidals_order_made_since_leads_where_the_next_stands_where_the_other_stood(replaced, tidal, skipped):
    _again(replaced, "1238")
    if skipped:
        _skipping(skipped)
    _on_tidal(replaced, tidal)
    exited(sync())
    _all_stand(replaced, tidal.replace("4", "8"))


def test_tidals_order_leads_where_the_next_is_put_elsewhere_too(replaced):
    """As for a row never replaced."""
    _again(replaced, "8123")
    _on_tidal(replaced, "2134")
    exited(sync())
    _all_stand(replaced, "2138")


@AGAIN
@pytest.mark.parametrize("skipped", SIDES)
def test_it_stays_where_a_sync_that_skipped_a_side_saw_it_put_in(replaced, skipped, new):
    _again(replaced, "8123", new=new)
    _skipping(skipped)
    exited(sync())
    _all_stand(replaced, "8123", new=new)


def test_and_where_one_saw_it_in_a_pair_whose_tidal_order_is_never_written(unordered):
    unordered.puts_in("8", "812")
    _skipping("rekordbox")
    unordered.syncs("812", "123")


@pytest.mark.parametrize("skipped", SIDES)
def test_it_stays_where_it_is_put_in_after_a_sync_that_skipped_a_side(replaced, skipped):
    """That sync kept an order the row before it stood in, moved since the snapshot, so rekordbox leads either way."""
    replaced.puts(*"2139")
    _skipping(skipped)
    _again(replaced, "8213")
    exited(sync())
    _all_stand(replaced, "8213")


def test_it_stays_where_the_sync_before_finished_one_that_stopped(replaced):
    """That sync's snapshot says which row the track was as any other's does."""
    replaced.puts(*"9213")
    replaced.stopped_by(lands=True, move=1)
    for _ in range(2):
        replaced.right()
        exited(sync())
    _held(replaced, "9213", "4213")
    _again(replaced, "2183")
    exited(sync())
    _all_stand(replaced, "2183")


def test_put_in_so_in_a_pair_whose_tidal_order_is_never_written_rekordbox_keeps_it(unordered):
    unordered.puts_in("8", "812")
    unordered.syncs("812", "123")
    unordered.lists("213")
    unordered.syncs("218", "213")


@pytest.mark.parametrize("unread, order, tidal", (("2", "1823", "1324"), ("3", "8123", "3124")), ids=("in-place", "moved"))
def test_tidals_order_there_is_taken_though_it_was_put_in_beside_a_track_that_does_not_read(four, unread, order, tidal):
    """A place given to that track on Tidal shows only once it reads, so no snapshot says before that it was taken."""
    four.world.sql("UPDATE djmdPlaylist SET ParentID = 'root' WHERE ID = ?", four.rekordbox)
    _replaced(four, "1923", stays=True)
    exited(sync())
    _reads(four, unread)
    _again(four, order)
    if order == "8123":
        exited(sync())
    _on_tidal(four, tidal)
    exited(sync())
    _reads(four)
    for _ in range(2):
        exited(sync())
        _held(four, tidal.replace("4", "8"), tidal)


def test_put_in_there_beside_a_track_that_does_not_read_it_goes_back_as_it_did(unordered):
    unordered.unreads("1")
    unordered.puts_in("8", "182")
    exited(sync())
    unordered.stands("128", "123")
    unordered.unreads()
    unordered.syncs("128", "123")


def test_a_move_on_tidal_at_the_gate_stops_the_write_of_a_plan_the_next_ones_place_led(replaced):
    """The check before the write reads the row that is gone as the plan did."""
    _reads(replaced, "1")
    replaced.puts(*"9213")
    _skipping("rekordbox")
    _again(replaced, "2813")
    assert _approved_after(replaced, "4123")["cause"]["reason"] == "decision-stale"


# As it was


def _record(pair: Twice) -> tuple[pairs.PairStore, dict]:
    store = pairs.PairStore(pair.world.cfg)
    return store, json.loads(store.path.read_text())


def _says(pair: Twice, matched: object) -> None:
    """The pair as its record would stand with this said of which rows each track was, or nothing."""
    store, document = _record(pair)
    held = document["pairs"][pair.account_id]
    assert list(held.pop("matched")["t4"]) == ["9"]
    if matched is not None:
        held["matched"] = matched
    store.path.write_text(json.dumps(document))


@pytest.mark.parametrize("said", (None, {"t4": ["9"]}), ids=("a-version-before", "not-rows"))
def test_a_record_that_does_not_say_which_row_it_was_is_read_as_it_was(replaced, said):
    """And at each replacement after, the row its link names in none of them."""
    _says(replaced, said)
    _again(replaced, "8123")
    exited(sync())
    _all_stand(replaced, "1238")


def test_nor_is_one_whose_collection_row_is_another_under_its_id(replaced):
    _again(replaced, "8123")
    replaced.world.sql("UPDATE djmdContent SET UUID = 'another' WHERE ID = '9'")
    exited(sync())
    _held(replaced, "1238", "1234")


def test_nor_one_the_record_names_for_another_track_too(replaced):
    said = _record(replaced)[1]["pairs"][replaced.account_id]["matched"]
    _says(replaced, {**said, "t1": {**said["t1"], **said["t4"]}})
    _again(replaced, "8123")
    exited(sync())
    _held(replaced, "1238", "1234")


def test_nor_beside_another_the_record_names_for_it(replaced):
    said = _record(replaced)[1]["pairs"][replaced.account_id]["matched"]
    _says(replaced, {**said, "t4": {**said["t4"], **said["t1"]}, "t1": said["t2"]})
    _again(replaced, "8123")
    exited(sync())
    _held(replaced, "1238", "1234")


@pytest.mark.parametrize("skipped", (None, *SIDES))
def test_put_in_for_one_that_has_left_the_collection_it_stays_too(replaced, skipped):
    """R-3320. Its row says neither whose it was nor its ISRC, and the record says its match was certain."""
    _replaced(replaced, "8123", old="9", new="8")
    if skipped:
        _skipping(skipped)
    exited(sync())
    _all_stand(replaced, "8123")


def test_nor_is_one_the_catalogue_alone_named(four):
    """Tidal gives its track the ISRC of the one put in for it, and never had its own."""
    four.world.codes["t4"] = ""
    _replaced(four, "1239", stays=True)
    _same_isrc(four.world, "NLA009999999", "9")
    exited(sync())
    _held(four, "1239", "1234")
    four.world.codes["t4"] = isrc("4")
    _again(four, "8123")
    exited(sync())
    _held(four, "1238", "1234")


@pytest.mark.parametrize("track, row", (("", isrc("4")), (isrc("4"), "NLA009999999")), ids=("none-on-tidal", "another"))
def test_the_next_one_only_the_catalogue_names_is_as_it_was(replaced, track, row):
    replaced.world.codes["t4"] = track
    _again(replaced, "8123")
    _same_isrc(replaced.world, row, "8")
    exited(sync())
    _held(replaced, "1238", "1234")


def test_the_next_one_for_one_of_two_releases_is_as_it_was(four):
    four.world.codes["t4d"] = isrc("4")
    four.provider.members.append("t4d")
    exited(sync())
    _replaced(four, "1239", stays=True)
    exited(sync())
    _again(four, "8123")
    exited(sync())
    assert "".join(four.held) == "1238"
    assert four.provider.members == ["t1", "t2", "t3", "t4", "t4d"]


@pytest.mark.parametrize("skipped", (None, *SIDES))
def test_with_the_first_gone_from_the_collection_since_it_stays_too(replaced, skipped):
    """R-3320. Its link is the next one's by then, and the record says which row was surely the track."""
    replaced.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '4'")
    _again(replaced, "8123")
    if skipped:
        _skipping(skipped)
    exited(sync())
    _all_stand(replaced, "8123")


def test_nor_does_a_sync_that_renewed_that_link_read_it_as_the_track(unordered):
    """That sync moved no snapshot, whose word of the row is from beside the old link."""
    unordered.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '3'")
    unordered.puts_in("8", "812")
    _skipping("rekordbox")
    unordered.stands("812", "123")
    unordered.syncs("128", "123")


def test_nor_where_such_a_sync_saw_the_first_put_back(unordered):
    """Nothing says that link is from before it."""
    unordered.puts_in("3", "312")
    _skipping("rekordbox")
    unordered.stands("312", "123")
    unordered.syncs("123", "123")


@pytest.mark.parametrize("beside, then", (("71239", "8123"), ("17239", "1823")))
def test_nor_where_such_a_sync_saw_a_third_row_of_it(replaced, beside, then):
    """That one stood for the track in the order it left, so Tidal's order made since leads."""
    _same_isrc(replaced.world, isrc("4"), "7")
    replaced.world.account.catalog["7"] = "t4"
    replaced.puts(*beside, add=("7",))
    _on_tidal(replaced, "2134")
    _skipping("rekordbox")
    replaced.takes_off("rekordbox", "7")
    _again(replaced, then)
    exited(sync())
    _all_stand(replaced, "2138")


def test_put_in_for_one_a_second_release_was_linked_to_since_is_as_it_was(replaced):
    """The service withdrew that release again, and the row's link is its."""
    replaced.world.codes["t4d"] = isrc("4")
    replaced.provider.members.append("t4d")
    _skipping("rekordbox")
    replaced.provider.members.remove("t4d")
    replaced.world.account.withdrawn.add("t4d")
    _again(replaced, "8123")
    exited(sync())
    _held(replaced, "1238", "1234")


@pytest.mark.parametrize("order, end", (("41239", "12394"), ("49123", "49123")))
def test_the_first_back_beside_it_is_the_track_and_it_is_none(replaced, order, end):
    """Tidal lists the track with no ISRC, so the link alone says which it is."""
    replaced.world.codes["t4"] = ""
    replaced.puts(*order, add=("4",))
    exited(sync())
    _held(replaced, end, end.replace("9", ""))


@pytest.mark.parametrize("skipped", SIDES)
def test_beside_the_first_at_a_sync_that_skipped_a_side_it_is_no_track_there(replaced, skipped):
    replaced.puts(*"91243", add=("4",))
    _skipping(skipped)
    replaced.takes_off("rekordbox", "4")
    _again(replaced, "1283")
    exited(sync())
    _held(replaced, "1238", "1234")


@pytest.mark.parametrize("skipped", SIDES)
def test_put_in_for_one_only_a_sync_that_skipped_a_side_saw_it_is_as_it_was(four, skipped):
    """The snapshot holds the first, and nothing says whose the one that sync saw was."""
    _replaced(four, "1239", stays=True)
    _skipping(skipped)
    _again(four, "8123")
    exited(sync())
    _held(four, "1238", "1234")


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("beside, then, end", (("12398", "8123", "8123"), ("91283", "1283", "1238"), ("81239", "1238", "1238")))
def test_beside_the_next_at_a_sync_that_skipped_a_side_it_is_no_track_there(replaced, beside, then, end, skipped):
    """The one there now is the track in that order, as it was."""
    _same_isrc(replaced.world, isrc("4"), "8")
    replaced.world.account.catalog["8"] = "t4"
    replaced.puts(*beside, add=("8",))
    _skipping(skipped)
    replaced.takes_off("rekordbox", "9")
    replaced.puts(*then)
    exited(sync())
    _held(replaced, end, end.replace("8", "4"))


@pytest.mark.parametrize("order", ("8123", "1283", "1238"))
@pytest.mark.parametrize("skipped", SIDES)
def test_put_in_after_a_sync_that_skipped_a_side_and_moved_nothing(replaced, skipped, order):
    _skipping(skipped)
    _again(replaced, order)
    exited(sync())
    _all_stand(replaced, order)
