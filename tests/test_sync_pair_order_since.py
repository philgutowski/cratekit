"""R-3038: an order a person made leads the next sync though one since the snapshot skipped a side. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.modules.outbound import tidal_account
from tests._sync_builders import exited, failed
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_hidden_stop import _drops
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _on_tidal(pair: Twice, order: str) -> None:
    pair.right()
    assert sorted(pair.provider.members) == sorted(f"t{one}" for one in order)
    pair.provider.members[:] = [f"t{one}" for one in order]


@pytest.fixture
def three(pair) -> Twice:
    """The pair synced whole as 1, 2, 3."""
    pair.puts("1", "2", "3", add=("3",))
    exited(sync())
    assert list(pair.base()) == ["t1", "t2", "t3"]
    return pair


def _reorders(pair: Twice, side: str, order: str) -> None:
    pair.puts(*order) if side == "rekordbox" else _on_tidal(pair, order)


def _skipping(side: str) -> None:
    exited(gated(**{side: "skip"}))


SIDES = ("rekordbox", "account")


@pytest.mark.parametrize("last", ("321", "213", "123"))
@pytest.mark.parametrize("then", SIDES)
@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("first", SIDES)
def test_the_order_made_last_leads_whichever_side_the_sync_between_skipped(three, first, skipped, then, last):
    _reorders(three, first, "132")
    _skipping(skipped)
    before = "".join(three.held if then == "rekordbox" else [one[1:] for one in three.provider.members])
    # THE SIDE THE SYNC NEVER GAVE THE FIRST ORDER still stands as 1, 2, 3, which is no change of it.
    assert (before == "123") is (then == skipped != first)
    _reorders(three, then, last)
    three.right()
    exited(sync())
    _settled_as(three, *(last if last != before else "132"))


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("first", SIDES)
@pytest.mark.parametrize("times", (1, 3))
def test_an_order_owed_to_the_skipped_side_is_still_owed(three, first, skipped, times):
    _reorders(three, first, "132")
    for _ in range(times):
        three.right()
        _skipping(skipped)
    three.right()
    exited(sync())
    _settled_as(three, "1", "3", "2")


@pytest.mark.parametrize("skipped", SIDES)
def test_both_sides_reordered_since_a_skip_the_account_leads(three, skipped):
    three.puts("1", "3", "2")
    _skipping(skipped)
    three.puts("3", "2", "1")
    _on_tidal(three, "213")
    exited(sync())
    _settled_as(three, "2", "1", "3")


@pytest.mark.parametrize("side", SIDES)
def test_with_no_skip_the_order_made_last_leads(three, side):
    _reorders(three, "rekordbox", "132")
    exited(sync())
    _reorders(three, side, "321")
    three.right()
    exited(sync())
    _settled_as(three, "3", "2", "1")


def _stops_before_a_move(pair: Twice) -> None:
    """Rekordbox skipped, and the connection dropped as its order began, its add landed."""
    with pair.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        failed(gated(rekordbox="skip"))


def _the_first_wrote_a_new_order(pair: Twice) -> None:
    pair.provider.members.append("t5")
    pair.puts("2", "3", "1", add=("3",))
    pair.stopped_by(lands=True, add=1)


def test_a_tidal_order_after_two_stops_leads_though_the_snapshots_own_tracks_kept_theirs(pair):
    _the_first_wrote_a_new_order(pair)
    pair.puts("2", "4", "3", "1", "5", add=("4",))
    _stops_before_a_move(pair)
    assert pair.held == ["2", "4", "3", "1", "5"]
    _on_tidal(pair, "51234")
    exited(sync())
    _settled_as(pair, *"51234")


def test_one_stop_alone_and_a_tidal_order_since_leads(pair):
    _the_first_wrote_a_new_order(pair)
    _on_tidal(pair, "5123")
    exited(sync())
    exited(sync())
    _settled_as(pair, *"5123")
