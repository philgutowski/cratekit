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
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_two_unread import UNPLACED
from tests.test_sync_pair_unread_place import _gate, _reads, _said, _stands, _stopped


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


def test_so_too_for_a_pair_whose_tidal_order_is_never_written(world):
    rekordbox, account_id = _paired_at_the_root(world)
    world.unreadable = {"t1"}
    _reordered(world, rekordbox, "2", "3", "1")
    exited(sync())
    world.account.playlists[account_id][:] = ["t1", "t3", "t2"]
    exited(sync())
    assert world.held(rekordbox) == ["3", "2", "1"]


def test_so_too_off_a_listing_served_short(four):
    """4 is withheld, and 3 stays behind both of the others."""
    _reads(four, "3")
    four.puts("1", "2", "4", "3")
    exited(sync())
    four.provider.members[:] = ["t2", "t1", "t3"]
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
    exited(sync())
    assert "".join(four.held) == "2413"
