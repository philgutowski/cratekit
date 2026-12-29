"""R-3109: after a sync that counted a move of a track Tidal lists with no title, an order made there since leads.

The card's three scripts are in ``TAKEN`` of ``test_sync_pair_unread_place``. These are what is left of it. D1 applies.
"""

from __future__ import annotations

import pytest

from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order_since import _told
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


@pytest.mark.parametrize("every", (False, True), ids=("one-unread", "every-track-read"))
@pytest.mark.parametrize("first", ((), ("rekordbox 2431", "skips rekordbox")), ids=("alone", "after-another-skipped"))
def test_a_put_back_a_skipped_sync_had_counted_leads(four, first, every):
    """The skipped sync took the move of 3, so putting it back is an order made on Tidal, the last with rekordbox's."""
    _told(four, *(() if every else ("unread 3",)), *first, "account 1243", "skips rekordbox")
    _told(four, "unread", "account 1234", "rekordbox 2143", "syncs", "syncs")
    _settled_as(four, *"1234")


@pytest.mark.parametrize(
    "steps",
    (
        # Moved and put back between two syncs, so none saw it anywhere but where it stood.
        ("unread 3", "account 1243", "account 1234", "skips rekordbox", "unread"),
        ("unread 3", "rekordbox 2431", "skips account", "account 1243", "account 1234", "unread"),
        # A sync from before R-3054 let rekordbox's order lead over the move, and wrote Tidal nothing.
        ("unread 3", "rekordbox 2431", "account 1243", "older skips account", "unread", "account 1234"),
    ),
    ids=("before-the-skipped-sync", "after-it", "a-sync-from-before"),
)
def test_a_put_back_no_sync_had_counted_leads_nothing(four, steps):
    """Tidal stands as it did at the last whole sync, so the order made in rekordbox leads."""
    _told(four, *steps, "rekordbox 2143", "syncs", "syncs")
    _settled_as(four, *"2143")


def test_known_wrong_a_trade_of_two_unread_is_owed_back_after_a_second_skipped_sync_ends_1423_not_2143(four):
    """R-3182. That sync says 2 is still owed rekordbox's place, and the whole one after it holds it there."""
    _told(four, "unread 12", "rekordbox 1423", "skips rekordbox", "account 2143", "skips rekordbox")
    assert four.pair().order_left.owed == ("2",)
    _told(four, "syncs", "unread", "syncs", "syncs")
    _settled_as(four, *"1423")
