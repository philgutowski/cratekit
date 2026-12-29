"""R-3106: where Tidal's order leads, the only track it lists with no title keeps the place rekordbox has it in. D1 applies."""

from __future__ import annotations

import pytest

from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_order_since import _on_tidal, _paired_at_the_root, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_order_since import three as three  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_two_unread import UNPLACED
from tests.test_sync_pair_unread_place import _gate, _reads, _said, _stands, _stopped
from tests.test_sync_pair_unread_replaced import _replaced
from tests.test_sync_pair_unread_returned import _back, _withdrawn


def _ends(four: Twice, rekordbox: str, tidal: str) -> None:
    """Two syncs leave each side so, and once every track reads both are as rekordbox has them."""
    for _ in range(2):
        exited(sync())
        _stands(four, rekordbox, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *rekordbox)


@pytest.mark.parametrize("skipped", (False, True))
@pytest.mark.parametrize(
    "rekordbox, tidal, ends",
    # The first is the card's: rekordbox was put to 4, 3, 1, 2, which nobody had made, then Tidal too.
    (("1243", "4123", "4123"), ("3124", "4123", "3412"), ("1324", "1423", "1342"), ("1243", "2143", "2143")),
)
def test_it_goes_where_every_other_stands_as_rekordbox_has_it(four, rekordbox, tidal, ends, skipped):
    _reads(four, "3")
    four.puts(*rekordbox)
    if skipped:
        _skipping("rekordbox")
    else:
        exited(sync())
    _on_tidal(four, tidal)
    assert UNPLACED not in _gate(four)
    _ends(four, ends, tidal)


def test_one_with_no_such_place_is_named_and_what_it_was_given_is_what_tidal_takes(four):
    _reads(four, "3")
    four.puts("1", "3", "2", "4")
    exited(sync())
    _on_tidal(four, "2143")
    gate = _gate(four)
    assert "1 of them could not be placed" in gate and "Title t3" in gate
    said = _said(exited(sync()))
    assert "1 could not be placed" in said and "Title t3" in said
    _ends(four, "2134", "2143")


def test_one_that_follows_tidal_is_placed_by_tidal_as_it_was(four):
    _reads(four, "3")
    four.puts("1", "2", "4", "3")
    _on_tidal(four, "4312")
    assert UNPLACED not in _gate(four)
    _ends(four, "4312", "4312")


def test_where_rekordboxs_order_leads_it_stays_where_rekordbox_has_it(four):
    _reads(four, "3")
    four.puts("1", "3", "2", "4")
    exited(sync())
    four.puts("2", "3", "1", "4")
    assert UNPLACED not in _gate(four)
    exited(sync())
    assert "".join(four.held) == "2314"
    _reads(four)
    exited(sync())
    _settled_as(four, *"2314")


def test_a_place_tidal_never_took_is_not_undone_where_nothing_moved_since(four):
    _reads(four, "3")
    four.puts("3", "1", "2", "4")
    exited(sync())
    _ends(four, "3124", "1234")


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize("tidal, ends", (("41253", "41253"), ("42135", "42153")))
def test_so_too_after_a_stop_whose_order_a_person_undid_on_tidal(four, tidal, ends, rekordbox):
    """No stopped order is finished then, so Tidal's leads as it does with no stop. 3 went behind 4."""
    _reads(four, "3")
    four.puts("1", "2", "4", "3")
    exited(sync())
    _stopped(four, unread="3", rows="12543", tidal="1234", rekordbox=rekordbox)
    _on_tidal(four, tidal)
    _ends(four, ends, tidal)


@pytest.mark.parametrize("again", (False, True))
def test_a_track_put_on_both_sides_since_that_tidal_has_ahead_leaves_it_a_place(four, again):
    """5 went last in rekordbox and first on Tidal, whose order leads, and 3 was last before it."""
    _reads(four, "3")
    four.puts("1", "2", "4", "3")
    exited(sync())
    four.puts("1", "2", "4", "3", "5", add=("5",))
    four.provider.members[:] = ["t5", "t4", "t1", "t2", "t3"]
    if again:
        _skipping("rekordbox")
    # A sync that skipped rekordbox kept 5 last there, so 3 is held ahead of it, and has no such place.
    assert (UNPLACED in _gate(four)) == again
    exited(sync())
    _stands(four, "54312" if again else "54123", "54123")


def test_a_track_a_skipped_sync_brought_in_is_held_to_rekordboxs_side_of_it(four):
    """The sync that skipped Tidal put 5 first in rekordbox, and a person put 3 before it since."""
    _reads(four, "3")
    four.provider.members.insert(0, "t5")
    _skipping("account")
    four.puts("3", "5", "1", "2", "4")
    _skipping("account")
    _on_tidal(four, "54123")
    exited(sync())
    _stands(four, "35412", "54123")


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
def test_nor_is_a_track_a_stopped_sync_added_and_a_person_moved_it_ahead_of_since(four, rekordbox):
    """rekordbox held 5 ahead of 3 as it stopped, so 3 before 5 is a person's, and Tidal's order has no such place."""
    _reads(four, "3")
    four.puts("1", "2", "4", "3")
    exited(sync())
    _stopped(four, unread="3", rows="12543", tidal="1234", rekordbox=rekordbox)
    four.puts("1", "2", "4", "3", "5")
    _on_tidal(four, "45123")
    assert UNPLACED in _gate(four)
    _ends(four, "43512", "45123")


def test_so_too_where_a_sync_that_brought_nothing_in_stopped_later(three):
    """A sync that skipped Tidal put 4 first in rekordbox, and a person 3 before it. The next stopped, skipping rekordbox."""
    three.provider.members.insert(0, "t4")
    _reads(three, "3")
    _skipping("account")
    assert three.held == ["4", "1", "2", "3"]
    three.puts("3", "1", "4", "2", "5", add=("5",))
    three.stopped_by(lands=True, rekordbox="skip", add=1)
    _on_tidal(three, "51423")
    exited(sync())
    _stands(three, "35142", "51423")


def test_one_with_no_place_stays_behind_a_track_put_on_both_sides_that_tidal_has_ahead(four):
    """5 went last in rekordbox and second but one on Tidal, whose 2 and 1 changed sides about 3."""
    _reads(four, "3")
    four.puts("1", "3", "2", "4")
    exited(sync())
    four.puts("1", "3", "2", "4", "5", add=("5",))
    four.provider.members[:] = ["t2", "t1", "t5", "t4", "t3"]
    assert UNPLACED in _gate(four)
    exited(sync())
    _stands(four, "21534", "21543")


def test_so_too_for_a_pair_whose_tidal_order_is_never_written(world):
    rekordbox, account_id = _paired_at_the_root(world)
    world.unreadable = {"t1"}
    _reordered(world, rekordbox, "2", "3", "1")
    exited(sync())
    world.account.playlists[account_id][:] = ["t1", "t3", "t2"]
    exited(sync())
    assert world.held(rekordbox) == ["3", "2", "1"]


def test_there_a_place_given_in_rekordbox_after_a_skipped_sync_is_not_undone(world):
    """The first sync that skipped Tidal put 5 first in rekordbox, and a person put 3 before it since."""
    rekordbox, account_id = _paired_at_the_root(world)
    world.unreadable = {"t3"}
    tidal = world.account.playlists[account_id]
    tidal.insert(0, "t5")
    _skipping("account")
    assert world.held(rekordbox) == ["5", "1", "2", "3"]
    _reordered(world, rekordbox, "3", "5", "1", "2")
    _skipping("account")
    tidal[:] = ["t5", "t2", "t1", "t3"]
    exited(sync())
    assert world.held(rekordbox) == ["3", "5", "2", "1"]


def test_so_too_beside_another_whose_row_was_replaced_since(four):
    """R-3070. 9 was put in for 4, which does not read either. Rekordbox was put to 1, 9, 3, 2."""
    _reads(four, "3", "4")
    four.puts("4", "2", "1", "3")
    exited(sync())
    _replaced(four, "2193", stays=True)
    _on_tidal(four, "4312")
    exited(sync())
    _stands(four, "1293", "4312")


def test_one_with_no_place_goes_behind_a_track_a_skipped_sync_held_that_both_have_ahead(four):
    """1 goes behind 3, the nearest, and 5, which stands there, is ahead of 1 on both sides."""
    _withdrawn(four, "1")
    _back(four, "2341", "1")
    _skipping("account")
    four.puts("4", "5", "3", "1", "2", add=("5",))
    _back(four, "52341", "1")
    _skipping("account")
    _on_tidal(four, "42351")
    exited(sync())
    _stands(four, "42351", "42351")


def test_one_with_no_place_at_a_finish_goes_past_no_track_added_since(four):
    """3 is placed by the stopped order; 4 goes behind 1, the nearest, and stays ahead of 6 as rekordbox has it."""
    _reads(four, "3", "4")
    four.puts("2", "3", "1", "4")
    exited(sync())
    _stopped(four, unread="34", rows="52314", tidal="1234")
    four.puts("5", "2", "3", "1", "4", "6", add=("6",))
    four.provider.members[:] = [f"t{one}" for one in "162345"]
    assert UNPLACED in _gate(four)
    _ends(four, "514623", "516234")


def _short(four: Twice, tidal: str) -> None:
    """Tidal counts one track more than it lists, until its order is set again whole."""
    four.right()
    four.provider.members[:] = [f"t{one}" for one in tidal]
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))


@pytest.mark.parametrize(
    "unread, rekordbox, tidal, ends",
    # In the last 4 has no place either, and is no track that cannot be read.
    (("3", "1243", "213", "2143"), ("3", "1324", "213", "2134"), ("1", "2134", "321", "3214"), ("3", "1423", "213", "2143")),
)
def test_so_too_off_a_listing_served_short_with_the_track_it_withholds(four, unread, rekordbox, tidal, ends):
    _reads(four, unread)
    four.puts(*rekordbox)
    exited(sync())
    _short(four, tidal)
    assert "Title t4" not in _said(exited(sync())).split(UNPLACED)[-1].split(": ")[1]
    assert "".join(four.held) == ends


@pytest.mark.parametrize(
    "unread, rekordbox, short, tidal", (("3", "1324", "213", "2134"), ("1", "2134", "321", "3214"))
)
def test_what_a_short_listing_gave_is_taken_for_no_place_of_a_persons(four, unread, rekordbox, short, tidal):
    """Tidal lists 4 last again, as both sides had it, and once every track reads neither is put otherwise."""
    _reads(four, unread)
    four.puts(*rekordbox)
    exited(sync())
    _short(four, short)
    exited(sync())
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: four.provider.declared))
    four.provider.members[:] = [f"t{one}" for one in tidal]
    _ends(four, tidal, tidal)


def test_nor_where_the_row_it_does_not_show_was_added_since_the_last_sync(four):
    """5 went behind 3 in rekordbox, and Tidal has it so."""
    _reads(four, "3")
    four.puts("1", "3", "2", "4")
    exited(sync())
    four.puts("1", "3", "2", "5", "4", add=("5",))
    _short(four, "2134")
    exited(sync())
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: four.provider.declared))
    four.provider.members[:] = [f"t{one}" for one in "21354"]
    _ends(four, "21354", "21354")


def test_nor_where_neither_has_a_place(four):
    """3 stands before 5 on both sides, and what is before each in rekordbox has moved."""
    four.provider.members.append("t5")
    exited(sync())
    _reads(four, "3")
    four.puts("1", "3", "2", "5", "4")
    exited(sync())
    _short(four, "4213")
    exited(sync())
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: four.provider.declared))
    four.provider.members[:] = [f"t{one}" for one in "42135"]
    _ends(four, "42135", "42135")
