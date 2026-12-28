"""R-3051: a pair's first sync that Tidal's order leads keeps the place of a track it lists with no title. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_read
from tests._sync_builders import exited
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import LivePlaylist, isrc, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order_since import _on_tidal, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_place import (
    _approved,
    _owed_where_rekordbox_was_put_back,
    _reads,
    _stands,
)


class Hand:
    """A rekordbox playlist and a Tidal one made apart, paired by hand and never synced."""

    def __init__(self, world, rekordbox: str, tidal: str, *, under: str = "GIG READY") -> None:
        self.world = world
        self.tidal = world.account.create_playlist("Theirs")
        self.lists(tidal)
        self.rekordbox = world.playlist("Mine", *rekordbox, under=world.folder(under))
        self.args = ["sync", "pair", self.tidal, "--rekordbox", self.rekordbox]

    def lists(self, order: str) -> None:
        self.world.account.playlists[self.tidal] = [f"t{one}" for one in order]

    def unread(self, *tracks: str) -> None:
        self.world.unreadable = {f"t{one}" for one in tracks}

    def syncs(self, **answers: str) -> dict:
        return exited(gated(self.args, **answers))

    def stands(self, rekordbox: str, tidal: str) -> None:
        assert "".join(self.world.held(self.rekordbox)) == rekordbox
        assert self.world.account.playlists[self.tidal] == [f"t{one}" for one in tidal]


@pytest.mark.parametrize(
    ("unread", "tidal"), (("4", "4213"), ("3", "4213"), ("1", "4321"), ("42", "4213"), ("1234", "4213"))
)
def test_a_first_sync_puts_the_row_of_one_that_does_not_read_where_tidal_lists_it(world, unread, tidal):
    """The first is the card's: both sides ended 2, 1, 3, 4 once it read."""
    hand = Hand(world, "1234", tidal)
    hand.unread(*unread)
    said = str(hand.syncs())
    assert "where the account lists it" in said
    hand.stands(tidal, tidal)
    hand.syncs()
    hand.stands(tidal, tidal)
    hand.unread()
    hand.syncs()
    hand.stands(tidal, tidal)


def test_a_row_rekordbox_alone_holds_and_one_tidal_alone_holds_go_beside_it(world):
    """6 has no match on Tidal, and 5 is no row of the playlist."""
    world.account.catalog.pop("6")
    hand = Hand(world, "12364", "45213")
    hand.unread("4")
    hand.syncs()
    hand.stands("452136", "45213")


def test_a_first_sync_that_skips_a_side_places_it_at_the_next(world):
    """The link that sync recorded names the row, and it is a first sync still."""
    hand = Hand(world, "1234", "4213")
    hand.unread("4")
    hand.syncs(rekordbox="skip")
    hand.stands("1234", "4213")
    hand.syncs()
    hand.stands("4213", "4213")


def test_a_first_sync_that_skips_a_side_says_nothing_of_what_is_owed(world):
    """No snapshot says how the sides stood, so none of it is known (R-3053)."""
    hand = Hand(world, "1234", "4213")
    hand.unread("4")
    hand.syncs(rekordbox="skip")
    assert pairs.PairStore(world.cfg).get(hand.tidal).order_left.owed is None


def _same_isrc(world, code: str, *rows: str) -> None:
    for row in rows:
        world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = ?", code, row)


@pytest.mark.parametrize("again", (False, True))
@pytest.mark.parametrize("rekordbox, tidal, ends", (("1234", "421", "2134"), ("12345", "5421", "52134")))
def test_a_first_sync_places_no_row_of_two_with_its_isrc(world, again, rekordbox, tidal, ends):
    """Either row may be it, a link from the sync that skipped rekordbox or none.

    It keeps rekordbox's place behind 1 and 2, and 5, last there, stays first as Tidal has it (R-3106).
    """
    world.account.catalog.pop("3")
    _same_isrc(world, isrc("4"), "3", "4")
    hand = Hand(world, rekordbox, tidal)
    hand.unread("4")
    if again:
        hand.syncs(rekordbox="skip")
    hand.syncs()
    assert "".join(world.held(hand.rekordbox)) == ends


@pytest.mark.parametrize("again", (False, True))
def test_a_first_sync_places_no_row_of_two_releases_with_its_isrc(world, again):
    world.codes["t9r"] = isrc("4")
    hand = Hand(world, "1234", "4213")
    world.account.playlists[hand.tidal].append("t9r")
    hand.unread("4", "9r")
    if again:
        hand.syncs(rekordbox="skip")
    hand.syncs()
    assert world.held(hand.rekordbox) == ["2", "1", "3", "4"]


def test_a_first_sync_places_none_the_catalogue_alone_matched(world):
    """Tidal lists it with no ISRC, so only its answer to the row's names it."""
    world.codes["t4"] = ""
    hand = Hand(world, "1234", "4213")
    hand.unread("4")
    hand.syncs()
    hand.stands("2134", "4213")


def test_a_first_sync_places_one_listed_with_no_isrc_where_a_past_sync_linked_it(world):
    world.codes["t4"] = ""
    hand = Hand(world, "1234", "4213")
    hand.unread("4")
    hand.syncs(rekordbox="skip")
    hand.syncs()
    hand.stands("4213", "4213")


def test_one_moved_on_tidal_after_a_first_plan_placed_it_is_a_list_that_moved(world):
    hand = Hand(world, "1234", "4213")
    hand.unread("4")
    code, asked = drive(hand.args)
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    hand.lists("2134")
    stale = _approved(asked)
    assert stale["cause"]["reason"] == "decision-stale", stale
    hand.stands("1234", "2134")


def test_a_first_sync_off_a_short_listing_places_nothing(world, monkeypatch):
    hand = Hand(world, "1234", "4213")
    hand.unread("4")
    with monkeypatch.context() as short:
        short.setattr(LivePlaylist, "num_tracks", property(lambda one: 5))
        hand.syncs()
        hand.stands("2134", "4213")
    hand.syncs()
    hand.stands("4213", "4213")


def test_a_first_sync_of_a_pair_whose_tidal_order_is_never_written_places_nothing(world):
    hand = Hand(world, "1234", "4213", under="Elsewhere")
    hand.unread("4")
    hand.syncs()
    hand.stands("1234", "4213")


def test_a_first_sync_moves_no_row_for_one_with_no_row(world):
    hand = Hand(world, "123", "4213")
    hand.unread("4")
    hand.syncs()
    hand.stands("213", "4213")


# A release the service swapped in


def _swapped(pair, old: str, new: str, *, code: str = "", at: int | None = None) -> None:
    """The service lists ``new``, which does not read, for ``old``, in its place or at ``at``."""
    pair.right()
    pair.world.codes[f"t{new}"] = code or pair.world.codes[f"t{old}"]
    pair.world.unreadable.add(f"t{new}")
    members = pair.provider.members
    place = members.index(f"t{old}")
    members.remove(f"t{old}")
    members.insert(place if at is None else at, f"t{new}")


@pytest.mark.parametrize("tidal, ends", (("3214", "4321"), ("2413", "2413")), ids=("left-there", "moved-there"))
def test_a_release_swapped_in_is_held_in_a_place_owed_with_rekordbox_back_in_the_last_whole_syncs_order(
    four, tidal, ends
):
    """R-3115. The swap is nobody's move, and one moved there since goes where it was moved."""
    _owed_where_rekordbox_was_put_back(four)
    four.puts("4", "1", "3", "2")
    _on_tidal(four, tidal)
    _swapped(four, "4", "4r")
    exited(sync())
    assert "".join(four.held) == ends
    assert four.provider.members == [f"t{one}".replace("t4", "t4r") for one in tidal]


@pytest.mark.parametrize("skipped", ((), ("rekordbox",), ("account",), ("rekordbox", "rekordbox")))
def test_a_row_relinked_to_a_release_that_does_not_read_goes_where_tidal_lists_it(four, skipped):
    _on_tidal(four, "1432")
    _swapped(four, "1", "1r", at=3)
    for side in skipped:
        _skipping(side)
    exited(sync())
    assert four.held == ["4", "3", "2", "1"]
    assert four.provider.members == ["t4", "t3", "t2", "t1r"] == list(four.base())
    _reads(four)
    exited(sync())
    assert four.held == ["4", "3", "2", "1"] and four.provider.members == ["t4", "t3", "t2", "t1r"]


def test_a_swap_undoes_no_place_rekordbox_gave_it(four):
    _reads(four, "3")
    four.puts("1", "2", "4", "3")
    exited(sync())
    _stands(four, "1243", "1234")
    _swapped(four, "3", "3r")
    exited(sync())
    assert four.held == ["1", "2", "4", "3"] and "t3r" in four.base()
    _reads(four)
    exited(sync())
    assert four.held == ["1", "2", "4", "3"] and four.provider.members == ["t1", "t2", "t4", "t3r"]


def test_a_swap_that_moved_is_no_reason_to_undo_a_place_rekordbox_gave_another(four):
    _reads(four, "3")
    four.puts("3", "1", "2", "4")
    exited(sync())
    _stands(four, "3124", "1234")
    _swapped(four, "1", "1r", at=3)
    exited(sync())
    assert four.held.index("3") < four.held.index("2")


def test_a_swap_is_placed_beside_a_row_taken_off(four):
    """Its row is one the last sync linked, so no other's going makes it a stand in."""
    _swapped(four, "1", "1r", at=3)
    four.takes_off("rekordbox", "4")
    exited(sync())
    assert four.held == ["2", "3", "1"]


@pytest.mark.parametrize("skipped", ((), ("rekordbox",), ("account",)))
def test_a_swap_whose_isrc_another_row_carries_places_nothing(four, skipped):
    """The link a sync that skipped a side recorded makes it no surer."""
    _same_isrc(four.world, isrc("1"), "3")
    _swapped(four, "1", "1r", at=3)
    for side in skipped:
        _skipping(side)
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]


def test_a_swap_of_a_row_of_two_releases_places_nothing(four):
    four.world.codes["t24"] = four.world.codes["t4"]
    four.provider.members.append("t24")
    exited(sync())
    four.provider.members.remove("t24")
    _swapped(four, "4", "4r", at=0)
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]


def test_a_swap_whose_isrc_only_another_rows_file_carries_places_nothing(four, monkeypatch):
    """Row 3's code is in no field of rekordbox's, so its file is asked."""
    _same_isrc(four.world, "", "3")
    real = pair_read.file_identity
    path = four.world.sql("SELECT FolderPath FROM djmdContent WHERE ID = '3'")[0][0]
    monkeypatch.setattr(
        pair_read, "file_identity", lambda cfg, at: (isrc("1"), "") if at == path else real(cfg, at)
    )
    _swapped(four, "1", "1r", at=3)
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]


@pytest.mark.parametrize(
    "at, ends", ((1, ["1", "3", "2", "4"]), (3, ["1", "2", "3", "4"])), ids=("elsewhere", "last")
)
def test_a_release_back_for_one_the_service_withdrew(four, at, ends):
    """The record keeps 3 last once it is withdrawn, so listed last again nothing has moved."""
    four.world.account.withdrawn.add("t3")
    four.provider.members.remove("t3")
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]
    four.world.codes["t3r"] = isrc("3")
    _reads(four, "3r")
    four.provider.members.insert(at, "t3r")
    exited(sync())
    assert four.held == ends


# A row a later sync matched


def _replaced(pair, old: str, new: str, *order: str) -> None:
    """A person removes ``old`` from the collection, imports its file again and puts it in this order."""
    pair.right()
    _same_isrc(pair.world, isrc(old), new)
    pair.world.account.catalog[new] = f"t{old}"
    pair.takes_off("rekordbox", old)
    pair.world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = ?", old)
    pair.puts(*order, add=(new,))


@pytest.mark.parametrize("release", ("4", "4r"))
@pytest.mark.parametrize("earlier", ("", "0a", "4a"))
def test_a_place_rekordbox_gave_a_row_is_owed_for_the_row_put_in_for_it(four, release, earlier):
    """The last sync knew it as row 4, and here as another release too, before it or since."""
    _reads(four, "4")
    if earlier:
        _swapped(four, "4", earlier)
        exited(sync())
        four.puts("1", "4", "2", "3")
        exited(sync())
        _replaced(four, "4", "9", "1", "9", "2", "3")
        exited(sync())
        assert four.held == ["1", "9", "2", "3"]
        return
    four.puts("1", "4", "2", "3")
    exited(sync())
    _stands(four, "1423", "1234")
    _replaced(four, "4", "9", "1", "9", "2", "3")
    if release != "4":
        _swapped(four, "4", release)
    exited(sync())
    assert four.held == ["1", "9", "2", "3"]


def test_the_place_owed_for_a_row_put_in_for_another_goes_to_tidal_once_it_reads(four):
    _reads(four, "4")
    four.puts("1", "4", "2", "3")
    exited(sync())
    _replaced(four, "4", "9", "1", "9", "2", "3")
    exited(sync())
    _reads(four)
    exited(sync())
    assert four.held == ["1", "9", "2", "3"] and four.provider.members == ["t1", "t4", "t2", "t3"]


def test_a_row_kept_where_another_of_its_isrc_was_deleted_stays_where_it_is(world):
    """Row 3 had no track of its own while row 4 was there."""
    _same_isrc(world, isrc("4"), "3")
    world.account.catalog.pop("3")
    hand = Hand(world, "4123", "412")
    hand.syncs()
    hand.unread("4")
    world.rekordbox_remove(hand.rekordbox, "4")
    world.sql("UPDATE djmdContent SET rb_local_deleted = 1 WHERE ID = '4'")
    before = world.held(hand.rekordbox)
    hand.syncs()
    assert world.held(hand.rekordbox) == before and before.index("3") > 0


def test_a_row_only_the_catalogue_matched_since_stays_behind_its_neighbour(four):
    _reads(four, "5")
    four.world.codes["t5"] = ""
    four.puts("1", "2", "3", "5", "4", add=("5",))
    four.provider.members[:] = ["t5", "t4", "t3", "t2", "t1"]
    exited(sync())
    _stands(four, "43521", "54321")
