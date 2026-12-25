"""R-3041, R-3061: once a sync that skipped a side finished a stopped order's moves, a person's order since leads. D1 applies."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import (
    pair_cli,
    pair_model,
    pair_plan,
    pair_read,
    pair_stopped,
    pair_write,
    unavailable,
)
from tests import test_sync_pair, test_sync_pair_discover
from tests._sync_builders import exited, failed
from tests.test_outbound_failed_add_read_back import lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _kept_orders, _settled_as
from tests.test_sync_pair_order_since import (
    SIDES,
    _on_tidal,
    _reorders,
    _served_short,
    _served_whole,
    _skipping,
)
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _tidal(pair: Twice) -> str:
    return "".join(one[1:] for one in pair.provider.members)


def _ways(pair: Twice) -> list[str]:
    """Each way Tidal's order is known to have gone since the snapshot, its two ends."""
    return [" ".join("".join(one[1:] for one in order) for order in way) for way in pair.pair().order_ways]


def _over(pair: Twice) -> bool:
    """Whether a sync since is known to have finished the stopped order."""
    kept = pair.pair().order_left
    return kept is not None and kept.finished


def _finished(pair: Twice, *, move: int = 1, rekordbox: str = "apply", order: str = "4321") -> None:
    """Rekordbox put to ``order``, the sync stopped at a move that landed, then one that skipped rekordbox."""
    pair.puts(*order)
    pair.stopped_by(lands=True, move=move, rekordbox=rekordbox)
    _again(pair, order)


def _again(pair: Twice, order: str) -> None:
    """A sync that skipped rekordbox, once two readings agree where the moves left Tidal."""
    for _ in range(2):
        pair.right()
        _skipping("rekordbox")
    pair.right()
    assert _over(pair) and _tidal(pair) == order == _ways(pair)[-1].split()[1]


def _twice(pair: Twice) -> None:
    """The first holds the pair until a second reading agrees."""
    for _ in range(2):
        pair.right()
        exited(sync())


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize("move", (1, 3))
@pytest.mark.parametrize("last", ("1423", "3124", "2143"))
def test_a_tidal_order_made_once_a_later_sync_finished_the_stopped_one_leads(four, last, move, rekordbox):
    _finished(four, move=move, rekordbox=rekordbox)
    _on_tidal(four, last)
    _twice(four)
    _settled_as(four, *last)


def test_a_rekordbox_order_made_since_leads_and_beside_one_on_tidal_the_account_does(four):
    _finished(four)
    four.puts(*"2413")
    exited(sync())
    _settled_as(four, *"2413")
    _finished(four)
    four.puts(*"2413")
    _on_tidal(four, "1423")
    _twice(four)
    _settled_as(four, *"1423")


def test_with_neither_side_changed_since_the_next_sync_records_the_order(four):
    _finished(four)
    moves = len(four.provider.moves)
    exited(sync())
    assert len(four.provider.moves) == moves and four.pair().order_left is None
    _settled_as(four, *"4321")


def test_an_order_a_sync_that_skipped_tidal_found_landed_is_over_too(four):
    """Every move had landed, so that sync asked nothing of Tidal, which stood in the order owed."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=3, rekordbox="skip")
    four.right()
    _skipping("account")
    assert _over(four) and _tidal(four) == "4321"
    _on_tidal(four, "1423")
    _twice(four)
    _settled_as(four, *"1423")


# ── an old order served again ────────────────────────────────────────────────


@pytest.mark.parametrize("old", ("1234", "2134", "3214"))
@pytest.mark.parametrize("whole", (True, False))
def test_an_order_from_before_the_moves_served_again_is_never_brought_into_rekordbox(four, old, whole):
    """From the list's start alone, or at every offset, however many readings agree on it."""
    _finished(four)
    really = list(four.provider.members)
    served = [f"t{one}" for one in old]
    if whole:
        four.provider.members[:] = served
    for _ in range(3):
        four.right()
        four.provider.old = None if whole else served
        exited(gated(account="skip"))
        assert four.held == list("4321")
    four.right()
    four.provider.members[:] = really
    exited(sync())
    exited(sync())
    _settled_as(four, *"4321")


def test_the_order_those_moves_began_from_served_again_has_nothing_written_from_it(four):
    _finished(four)
    moves = len(four.provider.moves)
    _on_tidal(four, "1234")
    for _ in range(3):
        assert pair_cli.LEFT_OUT in {one["code"] for one in exited(sync())["warnings"]}
        assert len(four.provider.moves) == moves and four.held == list("4321")


def _finished_by_another_order(pair: Twice) -> None:
    """Stopped on the way to 4, 3, 2, 1, and finished as 1, 3, 4, 2, which rekordbox was put to since."""
    pair.puts(*"4321")
    pair.stopped_by(lands=True, move=1)
    pair.puts(*"1342")
    _again(pair, "1342")


def test_an_order_the_finishing_syncs_own_moves_passed_served_again_is_never_brought_into_rekordbox(four):
    """2, 1, 3, 4 to 1, 3, 4, 2 passes 4, 2, 1, 3 and 3, 4, 2, 1, neither on the stopped one's way."""
    _finished_by_another_order(four)
    assert _ways(four)[-1] == "2134 1342"
    passed = pair_stopped.passed(tuple("2134"), tuple("1342"))
    between = [order for order in passed[1:-1] if not pair_stopped.reached("1234", "4321", order)]
    assert between
    for order in between:
        _on_tidal(four, "".join(order))
        for _ in range(3):
            exited(gated(account="skip"))
            assert four.held == list("1342")


def test_an_order_from_before_the_stop_itself_served_again_is_never_brought_into_rekordbox(four):
    """The snapshot's own, which a skipped sync had moved Tidal past before the stop began."""
    _on_tidal(four, "2143")
    _skipping("rekordbox")
    _finished(four, order="2314")
    _on_tidal(four, "1234")
    for _ in range(3):
        exited(gated(account="skip"))
        assert four.held == list("2314")


def test_a_reading_kept_before_the_finishing_sync_does_not_agree_with_one_after_it(four):
    """Served once before the moves showed, and again since: 1, 4, 2, 3 is on no way those moves took."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=3)
    really, four.provider.members[:] = list(four.provider.members), [f"t{one}" for one in "1423"]
    four.right()
    exited(sync())
    four.provider.members[:] = really
    _skipping("rekordbox")
    assert _over(four) and four.pair().seen == tuple(f"t{one}" for one in "1423")
    _on_tidal(four, "1423")
    for _ in range(3):
        exited(gated(account="skip"))
        assert four.held == list("4321")


def test_an_old_order_read_since_leaves_what_the_finishing_sync_left_as_it_was(four):
    _finished(four)
    _on_tidal(four, "2134")
    for _ in range(3):
        exited(gated(account="skip"))
    assert _over(four) and "".join(one[1:] for one in four.pair().order_left.account) == "4321"
    _on_tidal(four, "1423")
    _twice(four)
    _settled_as(four, *"1423")


# ── what stands after it ─────────────────────────────────────────────────────


@pytest.mark.parametrize("last", (None, *SIDES))
def test_an_order_a_skipped_sync_took_after_the_finishing_one_stands_until_another_is_made(four, last):
    _finished(four)
    _on_tidal(four, "1423")
    _again(four, "1423")
    assert _ways(four)[-1] == "1423 1423" and "2134 4321" in _ways(four) and four.held == list("4321")
    if last is not None:
        _reorders(four, last, "3142")
    _twice(four)
    _settled_as(four, *("1423" if last is None else "3142"))


@pytest.mark.parametrize("whole", (True, False))
def test_the_finishing_syncs_own_order_served_again_after_another_was_taken_brings_nothing_back(four, whole):
    """1, 4, 2, 3 was taken since by a sync that skipped rekordbox, so that is owed there and not 4, 3, 2, 1."""
    _finished(four)
    _on_tidal(four, "1423")
    _again(four, "1423")
    really, served = list(four.provider.members), [f"t{one}" for one in "4321"]
    moves = len(four.provider.moves)
    if whole:
        four.provider.members[:] = served
    for _ in range(3):
        four.right()
        four.provider.old = None if whole else served
        done = exited(gated(account="skip") if whole else sync())
        assert len(four.provider.moves) == moves
        assert four.held == list("1423") if whole else pair_cli.LEFT_OUT in {one["code"] for one in done["warnings"]}
    four.right()
    four.provider.members[:] = really
    exited(sync())
    _settled_as(four, *"1423")


def test_an_order_between_a_persons_two_is_no_way_a_write_moved_tidal(four):
    """A person moved it from 4, 3, 2, 1 to 1, 4, 2, 3 at once, so Tidal never stood between them."""
    _finished(four)
    _on_tidal(four, "1423")
    _again(four, "1423")
    between = [
        order for order in pair_stopped.passed(tuple("4321"), tuple("1423"))[1:-1]
        if not pair_stopped.reached("1234", "4321", order)
    ]
    assert between
    _on_tidal(four, "".join(between[-1]))
    _twice(four)
    _settled_as(four, *between[-1])


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
def test_a_stop_before_a_move_once_that_order_is_over_is_finished(four, rekordbox):
    """What it owes is read beside the first stop, which stands until a whole sync."""
    _finished(four, rekordbox=rekordbox)
    _on_tidal(four, "1423")
    _again(four, "1423")
    four.puts(*"54231", add=("5",))
    four.stopped_by(lands=True, add=1, rekordbox=rekordbox)
    assert {step[pair_stopped.TARGET][0]: step.get(pair_stopped.FINISHES) for step in _kept_orders()}["t5"]
    _twice(four)
    _settled_as(four, *"54231")


def _five_moved_alone(pair: Twice) -> None:
    """Without 5, which the finishing sync added, the list is one the stopped moves passed."""
    pair.puts(*"4321")
    pair.stopped_by(lands=True, move=1)
    pair.puts(*"43521", add=("5",))
    _again(pair, "43521")
    _on_tidal(pair, "54321")


def test_a_track_the_finishing_sync_added_and_moved_alone_on_tidal_since_leads(four):
    _five_moved_alone(four)
    _twice(four)
    _settled_as(four, *"54321")


def test_such_an_order_waits_for_a_reading_five_minutes_later_to_agree(four, monkeypatch):
    """The stopped moves end as it stands but for 5, so nothing before this rule asks for a second reading."""
    _five_moved_alone(four)
    monkeypatch.setattr(pair_plan, "AGREE_AFTER", timedelta(minutes=5))
    moves = len(four.provider.moves)
    for _ in range(3):
        (said,) = [one for one in exited(sync())["warnings"] if one["code"] == pair_cli.LEFT_OUT]
        assert "order changed since a sync read it settled" in said["message"]
        assert "minutes later agrees, when the account's order is read as yours" in said["message"]
        assert four.held == list("43521") and len(four.provider.moves) == moves
    monkeypatch.setattr(pair_model, "_now", lambda: datetime.now(UTC) + timedelta(minutes=6))
    exited(sync())
    assert four.held == list("54321") and _tidal(four) == "54321"


def test_moves_sent_once_that_order_is_over_are_held_to_the_order_the_plan_read(four, monkeypatch):
    """R-1411's guard still: the provider may serve the adapter a list from before the stopped moves."""
    _finished(four)
    four.puts(*"2413")
    asked: list[dict] = []
    whole = tidal_account.TidalAccount.order_tracks

    def ordering(one, *args, **said):
        asked.append(said)
        return whole(one, *args, **said)

    monkeypatch.setattr(tidal_account.TidalAccount, "order_tracks", ordering)
    exited(sync())
    (said,) = asked
    assert said["agreed"] == said["expect"] == tuple(f"t{one}" for one in "4321")


def test_what_leads_and_why_is_said(four):
    _finished(four)
    _on_tidal(four, "1423")
    exited(sync())
    said = " ".join(one["message"] for one in exited(sync())["warnings"])
    assert "each side's order is read against the one that sync left it in; order follows the account" in said


def test_with_rekordbox_alone_reordered_since_what_leads_is_said_too(four):
    _finished(four)
    four.puts(*"2413")
    said = " ".join(one["message"] for one in exited(sync())["warnings"])
    assert "each side's order is read against the one that sync left it in; order follows rekordbox" in said


# ── as it was ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("last", ("2134", "3214"))
def test_a_tidal_order_the_stopped_moves_passed_is_not_read_as_a_persons_at_once(four, last):
    """Within six hours of the finishing sync, when it may be an old list (R-3061)."""
    _finished(four)
    _on_tidal(four, last)
    _twice(four)
    _settled_as(four, *"4321")


def test_a_stop_among_its_moves_nothing_finished_is_as_it_was(four):
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    _on_tidal(four, "1423")
    _twice(four)
    _settled_as(four, *"4321")


def test_a_stop_after_a_skipped_sync_that_nothing_finished_says_that_its_own_order_leads(four):
    """The card's second shape: Tidal's 2, 1, 4, 3 was taken before the stop, and 4, 1, 2, 3 made since."""
    _on_tidal(four, "2143")
    _skipping("rekordbox")
    four.puts(*"2314")
    four.stopped_by(lands=True, move=1)
    _on_tidal(four, "4123")
    exited(sync())
    said = " ".join(one["message"] for one in exited(sync())["warnings"])
    assert "the account stands where none of its moves leaves it, so it is not read as a reorder; order follows rekordbox" in said
    _settled_as(four, *"2314")


def test_a_sync_that_skipped_tidal_with_moves_still_owed_there_finishes_nothing(four):
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    for _ in range(2):
        four.right()
        _skipping("account")
    assert four.pair().order_left is not None and not _over(four)
    _on_tidal(four, "1423")
    _twice(four)
    _settled_as(four, *"4321")


def test_a_list_served_short_in_an_order_that_did_not_change_finishes_nothing(four):
    """4 alone moved, and it is the one not listed."""
    four.puts(*"4123")
    four.stopped_by(lands=True, move=1)
    four.right()
    _served_short(four, "withheld", "4")
    for _ in range(2):
        _skipping("rekordbox")
    assert four.pair().order_left is not None and not _over(four)


def test_a_list_served_short_finishes_nothing(four):
    four.puts(*"4321")
    four.stopped_by(lands=True, move=3)
    four.right()
    _served_short(four, "withheld")
    _skipping("rekordbox")
    _skipping("rekordbox")
    assert not _over(four)
    short = {one for way in four.pair().order_ways for one in way if len(one) < 4}
    assert not short, "a list served short is no order Tidal stood in"


@pytest.mark.parametrize("skipped", SIDES)
def test_a_track_an_old_list_does_not_name_is_not_read_as_moved_there(four, skipped):
    """The finished moves carried 3 past 2, so where the old list has it is no move of a person's."""
    _finished(four)
    really = list(four.provider.members)
    _served_short(four, "unread", "3")
    four.provider.members[:] = ["t2", "t1", "t3", "t4"]
    for _ in range(2):
        four.right()
        _skipping(skipped)
        assert _over(four) and four.pair().order_left.unseen == ()
    four.world.unreadable = set()
    four.provider.members[:] = really
    four.puts(*"1342")
    four.right()
    exited(sync())
    _settled_as(four, *"1342")


def test_a_track_not_listed_at_a_skipped_sync_is_not_read_as_moved_where_an_old_list_has_it(four):
    _finished(four, order="3412")
    _served_short(four, "withheld", "3")
    _skipping("rekordbox")
    assert _over(four) and [one.tracks for one in four.pair().order_left.unseen] == [("t3",)]
    _served_whole(four, "4123")
    four.puts(*"1342")
    for _ in range(2):
        four.right()
        exited(gated(account="skip"))
        assert four.held == list("1342")
    _served_whole(four, "3412")
    four.right()
    exited(sync())
    _settled_as(four, *"1342")


def _a_second_stop_finished(pair: Twice, *, first: str = "apply", second: str = "apply") -> None:
    _finished(pair, rekordbox=first)
    pair.puts(*"1423")
    pair.stopped_by(lands=True, move=1, rekordbox=second)
    _again(pair, "1423")


@pytest.mark.parametrize("second", ("apply", "skip"))
@pytest.mark.parametrize("first", ("apply", "skip"))
@pytest.mark.parametrize("old", ("2134", "3214"))
def test_an_order_the_first_of_two_finished_stops_passed_is_never_read_as_a_persons(four, old, first, second):
    """Neither is on the second one's way, and the write that began the second forgets nothing."""
    _a_second_stop_finished(four, first=first, second=second)
    moves = len(four.provider.moves)
    _on_tidal(four, old)
    for _ in range(2):
        four.right()
        exited(gated(account="skip"))
        assert four.held == list("1423") and len(four.provider.moves) == moves
    _twice(four)
    _settled_as(four, *"1423")


def test_an_order_a_stop_nothing_finished_passed_is_never_read_as_a_persons_once_the_next_is(four):
    """Only that stop's own record says Tidal stood in 2, 1, 3, 4, on its way to 3, 2, 1, 4."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=2)
    four.puts(*"1423")
    four.right()
    exited(sync())
    four.stopped_by(lands=True, move=1)
    _again(four, "1423")
    assert not any("2134" in way for way in _ways(four))
    _on_tidal(four, "2134")
    _twice(four)
    _settled_as(four, *"1423")


def test_a_tidal_order_made_once_a_second_stop_was_finished_leads(four):
    _a_second_stop_finished(four)
    _on_tidal(four, "2413")
    _twice(four)
    _settled_as(four, *"2413")


def test_an_order_from_the_first_of_two_skipped_syncs_before_the_stop_is_never_read_as_a_persons(four):
    """2, 1, 4, 3 was taken, then 3, 1, 4, 2, which the stop began from and rekordbox never held."""
    for order in ("2143", "3142"):
        _on_tidal(four, order)
        _skipping("rekordbox")
    _finished(four, order="2314")
    _on_tidal(four, "2143")
    _twice(four)
    _settled_as(four, *"2314")


def test_an_order_taken_before_two_others_once_the_stop_was_finished_is_never_read_as_a_persons(four):
    """The same two orders taken again put none of the ways between them out of what is known."""
    _finished(four)
    for order in ("1423", "4321"):
        four.puts(*order)
        for _ in range(2):
            four.right()
            exited(gated(rekordbox="skip"))
        assert _tidal(four) == order
    passed = pair_stopped.passed(tuple("4321"), tuple("1423"))[1:-1]
    between = ["".join(one) for one in passed if not pair_stopped.reached("1234", "4321", one)]
    assert between
    _on_tidal(four, between[0])
    _twice(four)
    _settled_as(four, *"4321")


def test_an_order_read_before_the_finish_is_known_though_another_was_read_since(four):
    """1, 4, 2, 3 was served before the moves showed; 2, 4, 1, 3 read since takes its place as the reading kept."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=3)
    really, four.provider.members[:] = list(four.provider.members), [f"t{one}" for one in "1423"]
    four.right()
    exited(sync())
    four.provider.members[:] = really
    _skipping("rekordbox")
    assert "1423 1423" in _ways(four)
    _on_tidal(four, "2413")
    exited(sync())
    assert four.pair().seen == tuple(f"t{one}" for one in "2413")
    _on_tidal(four, "1423")
    _twice(four)
    _settled_as(four, *"4321")


def _reads_once(pair: Twice, order: str) -> None:
    """One sync reads Tidal in ``order``, and leaves the pair out until another agrees."""
    pair.right()
    _on_tidal(pair, order)
    assert pair_cli.LEFT_OUT in {one["code"] for one in exited(sync())["warnings"]}


@pytest.mark.parametrize("account", ("apply", "skip"))
def test_each_order_read_before_the_finish_is_known_not_the_last_alone(four, account):
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    _reads_once(four, "1423")
    _on_tidal(four, "3142")
    _again(four, "4321")
    _on_tidal(four, "1423")
    for _ in range(3):
        four.right()
        exited(gated(account=account))
        assert four.held == list("4321")


@pytest.mark.parametrize("side", SIDES)
def test_an_order_read_once_and_reordered_again_is_never_read_as_the_persons_last(four, side):
    """1, 4, 2, 3 was a person's until 3, 1, 4, 2, which a sync that skipped a side took."""
    _finished(four)
    _reads_once(four, "1423")
    _on_tidal(four, "3142")
    for _ in range(3):
        four.right()
        exited(gated(**{side: "skip"}))
    there, held = _tidal(four), list(four.held)
    assert there == "3142"
    _on_tidal(four, "1423")
    for _ in range(3):
        four.right()
        exited(gated(account="skip"))
        assert four.held in (held, list("3142"))
    _on_tidal(four, there)
    _twice(four)
    _settled_as(four, *"3142")


def test_an_order_read_once_before_a_write_sent_tidal_another_is_old(four):
    _finished(four)
    _reads_once(four, "1423")
    _on_tidal(four, "4321")
    four.puts(*"2413")
    for _ in range(2):
        four.right()
        exited(gated(rekordbox="skip"))
    assert _tidal(four) == "2413"
    _on_tidal(four, "1423")
    for _ in range(3):
        exited(gated(account="skip"))
        assert four.held == list("2413")


@pytest.mark.parametrize("between", ("2134", "4321", "2413"))
def test_a_persons_order_read_again_after_an_old_one_was_served_between_leads(four, between):
    """Known to be old, the one the finishing sync left, or one never read before."""
    _finished(four)
    _reads_once(four, "1423")
    _on_tidal(four, between)
    four.right()
    exited(gated(account="skip"))
    _on_tidal(four, "1423")
    _twice(four)
    _settled_as(four, *"1423")


def test_an_order_a_stop_before_the_snapshot_passed_is_a_persons_again(four):
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    _twice(four)
    _settled_as(four, *"4321")
    _finished(four, order="1423")
    _on_tidal(four, "2134")
    _twice(four)
    _settled_as(four, *"2134")


def test_a_store_from_before_the_ways_were_kept_still_knows_the_order_it_says_was_left(four):
    _on_tidal(four, "2143")
    _skipping("rekordbox")
    store = pairs.PairStore(four.world.cfg)
    document = json.loads(store.path.read_text())
    del document["pairs"][four.account_id]["order_ways"]
    store.path.write_text(json.dumps(document))
    _on_tidal(four, "3142")
    _skipping("rekordbox")
    _finished(four, order="2314")
    _on_tidal(four, "2143")
    _twice(four)
    _settled_as(four, *"2314")


def test_a_stop_before_any_move_leads_as_it_did_once_a_skipped_sync_finished_it(four):
    """It sent nothing an old list could be from before, so an order put back on Tidal leads at once (R-3038)."""
    _on_tidal(four, "2143")
    _skipping("rekordbox")
    four.puts(*"54321", add=("5",))
    four.stopped_by(lands=True, add=1)
    assert four.provider.moves == []
    four.right()
    _skipping("rekordbox")
    assert _over(four) and _tidal(four) == "54321"
    _on_tidal(four, "21435")
    exited(sync())
    _settled_as(four, *"21435")


def test_the_latest_ways_alone_are_kept_and_a_snapshot_ends_them(four):
    store = pairs.PairStore(four.world.cfg)
    ways = [((str(one),), (str(one),)) for one in range(pairs.WAYS_KEPT + 1)]
    store.leave_order(four.account_id, None, [*ways, ways[1]])
    assert four.pair().order_ways == (*ways[2:], ways[1])
    for one in range(pairs.WAYS_KEPT + 2):
        store.see(four.account_id, (str(one),), at="2026-12-24T00:00:00+00:00")
    assert four.pair().read_past == tuple((str(one),) for one in range(1, pairs.WAYS_KEPT + 1))
    exited(sync())
    four.puts(*"4321")
    exited(sync())
    assert four.pair().order_ways == four.pair().read_past == ()


def test_the_ways_kept_read_back_and_a_store_that_says_nothing_of_a_finish_is_judged_as_it_was(four):
    _finished(four)
    store = pairs.PairStore(four.world.cfg)
    document = json.loads(store.path.read_text())
    held = document["pairs"][four.account_id]
    ways = [[list(one) for one in way] for way in four.pair().order_ways]
    assert held["order_left"]["finished"] is True and held["order_ways"] == ways != []
    wrong = [{"order_ways": one} for one in ("4321", ["t4"], [["t4"]], [[["t4"]]], [[["t4"], ["t3", ""]]], [[["t4"], "t3"]], None, {})]
    wrong += [{"read_past": one} for one in ("4321", ["t4"], [["t4", ""]], None, {})]
    wrong += [{"order_left": {**held["order_left"], **one}} for one in ({"finished": "yes"}, {"finished_at": 7})]
    for said in wrong:
        store.path.write_text(json.dumps({**document, "pairs": {four.account_id: {**held, **said}}}))
        with pytest.raises(CratekitError) as refused:
            store.get(four.account_id)
        assert refused.value.cause.reason == "sync-pair-store-unusable"
    del held["order_left"]["finished"], held["order_ways"]
    store.path.write_text(json.dumps(document))
    assert not _over(four) and four.pair().order_ways == ()
    _on_tidal(four, "1423")
    _twice(four)
    _settled_as(four, *"4321")


# ── R-3061: once a list that old is no longer served ─────────────────────────


def _hours_on(pair: Twice, hours: float) -> None:
    """Every later command runs this long after now, and stamps what it keeps so."""
    def now() -> datetime:
        return datetime.now(UTC) + timedelta(hours=hours)

    for module in (pair_plan, pair_read, pair_write, pairs):
        pair.monkeypatch.setattr(module, "timestamp", lambda: now().isoformat())
    pair.monkeypatch.setattr(pair_model, "_now", now)
    pair.monkeypatch.setattr(unavailable, "now", now)


def _left_out(pair: Twice) -> str:
    """One sync leaves the pair out, nothing written to either side, and says why."""
    moves, held, there = len(pair.provider.moves), list(pair.held), _tidal(pair)
    pair.right()
    (said,) = [one["message"] for one in exited(sync())["warnings"] if one["code"] == pair_cli.LEFT_OUT]
    assert (len(pair.provider.moves), pair.held, _tidal(pair)) == (moves, held, there)
    return said


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize("last", ("2134", "3214"))
def test_six_hours_on_a_tidal_order_the_stopped_moves_passed_leads(four, last, rekordbox):
    """The card: 2, 1, 3, 4 was made on Tidal, and the next sync left both sides 4, 3, 2, 1."""
    _finished(four, rekordbox=rekordbox)
    _hours_on(four, 7)
    _on_tidal(four, last)
    _left_out(four)
    four.right()
    said = " ".join(one["message"] for one in exited(sync())["warnings"])
    assert "each side's order is read against the one that sync left it in; order follows the account" in said
    _settled_as(four, *last)


@pytest.mark.parametrize("hours", (1, 5.9))
def test_within_six_hours_it_is_nobodys_however_long_readings_agree(four, hours):
    _finished(four)
    moves = len(four.provider.moves)
    _hours_on(four, hours)
    _on_tidal(four, "2134")
    for _ in range(3):
        four.right()
        exited(gated(account="skip"))
        assert four.held == list("4321") and _tidal(four) == "2134" and len(four.provider.moves) == moves
    four.right()
    exited(sync())
    _settled_as(four, *"4321")


def test_two_readings_past_the_six_hours_agree_and_one_from_within_them_does_not(four):
    """The one kept at five hours may be the old list itself."""
    _finished(four)
    _hours_on(four, 5)
    _on_tidal(four, "3214")
    _left_out(four)
    _hours_on(four, 7)
    assert "order changed since a sync read it settled" in _left_out(four)
    exited(sync())
    _settled_as(four, *"3214")


def test_past_the_six_hours_the_second_reading_is_five_minutes_later_too(four):
    _finished(four)
    four.monkeypatch.setattr(pair_plan, "AGREE_AFTER", timedelta(minutes=5))
    _hours_on(four, 7)
    _on_tidal(four, "2134")
    for _ in range(3):
        _left_out(four)
    _hours_on(four, 7.1)
    four.right()
    exited(sync())
    assert four.held == list("2134") and _tidal(four) == "2134"


def test_an_old_order_served_once_past_the_six_hours_brings_nothing_into_rekordbox(four):
    _finished(four)
    _hours_on(four, 7)
    _on_tidal(four, "2134")
    _left_out(four)
    _on_tidal(four, "4321")
    exited(sync())
    _settled_as(four, *"4321")


@pytest.mark.parametrize("skipped", SIDES)
def test_a_sync_that_skipped_a_side_and_wrote_nothing_to_tidal_puts_the_six_hours_off_by_nothing(four, skipped):
    _finished(four)
    finished_at = four.pair().order_left.finished_at
    for hours in (2, 4):
        _hours_on(four, hours)
        four.right()
        _skipping(skipped)
        assert four.pair().order_left.finished_at == finished_at < four.pair().order_left.at
    _hours_on(four, 7)
    _on_tidal(four, "2134")
    _twice(four)
    _settled_as(four, *"2134")


@pytest.mark.parametrize("old", ("4321", "2134"))
def test_the_six_hours_are_counted_from_a_later_sync_that_sent_tidal_another_order(four, old):
    _finished(four)
    _hours_on(four, 5)
    four.puts(*"1423")
    for _ in range(2):
        four.right()
        _skipping("rekordbox")
    assert _tidal(four) == "1423"
    _hours_on(four, 7)
    _on_tidal(four, old)
    for _ in range(3):
        four.right()
        exited(gated(account="skip"))
        assert four.held == list("1423")
    _hours_on(four, 11.5)
    _twice(four)
    _settled_as(four, *old)


def test_a_sync_that_sent_the_same_order_again_starts_the_six_hours_again(four):
    """At five hours a sync moved Tidal from 2, 1, 3, 4 back, so a list from then is two hours old at seven."""
    _finished(four)
    _hours_on(four, 5)
    _on_tidal(four, "2134")
    for _ in range(2):
        four.right()
        _skipping("rekordbox")
    assert _tidal(four) == "4321"
    _hours_on(four, 7)
    _on_tidal(four, "2134")
    for _ in range(3):
        four.right()
        exited(gated(account="skip"))
        assert four.held == list("4321")


def test_six_hours_past_a_second_finished_stop_an_order_the_first_one_passed_leads(four):
    _a_second_stop_finished(four)
    _hours_on(four, 7)
    _on_tidal(four, "2134")
    _twice(four)
    _settled_as(four, *"2134")


def test_the_snapshots_own_order_leads_past_the_six_hours_where_no_hold_on_the_moves_stands(four):
    """A skipped sync had moved Tidal past 1, 2, 3, 4 before the stop, so it is off those moves' way."""
    _on_tidal(four, "2143")
    _skipping("rekordbox")
    _finished(four, order="2314")
    _hours_on(four, 7)
    _on_tidal(four, "1234")
    _twice(four)
    _settled_as(four, *"1234")


@pytest.mark.parametrize(
    "move, last, out", ((1, "1234", "moved off their way"), (3, "2134", "moved off it")), ids=("snapshots", "passed")
)
def test_an_order_short_of_the_moves_the_stop_sent_is_still_held_and_the_way_out_is_said(four, move, last, out):
    """The hold on moves that may not have landed comes first. 1, 2, 3, 4 is the snapshot's. Filed (r3061)."""
    _finished(four, move=move)
    _hours_on(four, 7)
    _on_tidal(four, last)
    for _ in range(3):
        said = _left_out(four)
    assert f"the playlist is {out} in the provider's player" in said and "or the pair is released" in said


def test_six_hours_on_a_stop_nothing_finished_is_as_it_was(four):
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    _hours_on(four, 7)
    _on_tidal(four, "2134")
    _twice(four)
    _settled_as(four, *"4321")


def test_a_store_that_does_not_say_when_it_was_finished_is_judged_as_it_was(four):
    _finished(four)
    store = pairs.PairStore(four.world.cfg)
    document = json.loads(store.path.read_text())
    held = document["pairs"][four.account_id]
    said = held["order_left"].pop("finished_at")
    assert four.pair().order_left.finished_at == said
    store.path.write_text(json.dumps(document))
    _hours_on(four, 7)
    _on_tidal(four, "2134")
    _twice(four)
    _settled_as(four, *"4321")


def test_an_order_only_found_finished_says_no_time(four):
    """The snapshot's 1, 2, 3, 4 was served after a second stop, and rekordbox put to it: nothing was asked."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    four.puts(*"1423")
    four.right()
    exited(sync())
    four.stopped_by(lands=True, move=1)
    half = _tidal(four)
    four.puts(*"1234")
    _on_tidal(four, "1234")
    for _ in range(2):
        four.right()
        _skipping("rekordbox")
    assert _over(four) and four.pair().order_left.finished_at == ""
    _hours_on(four, 7)
    _on_tidal(four, half)
    _twice(four)
    _settled_as(four, *"1234")


@pytest.mark.parametrize("skipped", SIDES)
def test_an_order_every_move_had_landed_in_says_no_time_where_nothing_was_sent(four, skipped):
    """No list proves its own age, so an earlier order is judged as it was. What that costs is filed (r3061)."""
    _on_tidal(four, "2143")
    _skipping("rekordbox")
    four.puts(*"4321")
    four.stopped_by(lands=True, move=2)
    assert _tidal(four) == "4321"
    four.right()
    _skipping(skipped)
    assert _over(four) and four.pair().order_left.finished_at == ""
    _hours_on(four, 7)
    _on_tidal(four, "1234")
    _twice(four)
    _settled_as(four, *"4321")


@pytest.mark.parametrize("skipped", SIDES)
def test_an_order_from_before_the_snapshot_served_again_starts_no_hours(four, skipped):
    """4, 3, 2, 1 was synced and put back, which the snapshot since says nothing of, before the stop on the way to it."""
    for order in ("4321", "1234"):
        four.puts(*order)
        for _ in range(2):
            four.right()
            exited(sync())
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    for _ in range(2):  # R-3085. One reading of it finishes nothing.
        assert not _over(four)
        _served(four, "4321", whole=True, by=lambda: _skipping(skipped))
    assert _over(four) and _tidal(four) == "2134"
    _hours_on(four, 7)
    _twice(four)
    _settled_as(four, *"4321")


@pytest.mark.parametrize(
    "orders, moves, served",
    ((("4321", "3214"), (3, 2), "3214"), (("4321",), (3,), "1423")),
    ids=("another-stop-passed-it", "off-the-moves-way"),
)
def test_where_the_last_stops_moves_left_tidal_never_leads_over_an_order_an_old_list_showed(four, orders, moves, served):
    """Rekordbox stands in the order served, so that sync asks nothing and reads the stop as finished."""
    for order, move in zip(orders, moves, strict=True):
        four.puts(*order)
        four.stopped_by(lands=True, move=move)
    there = _tidal(four)
    four.puts(*served)
    _on_tidal(four, served)
    for _ in range(2):
        four.right()
        _skipping("rekordbox")
    assert _over(four) and there != served and four.pair().order_left.finished_at == ""
    _hours_on(four, 7)
    _on_tidal(four, there)
    _twice(four)
    _settled_as(four, *served)


@pytest.mark.parametrize("move, old", ((1, "2134"), (2, "3214")))
@pytest.mark.parametrize("times", (1, 2))
def test_an_old_list_in_the_order_rekordbox_was_put_to_ends_the_hours(four, move, old, times):
    """Tidal stood in 4, 3, 2, 1 throughout, so six hours on that is no order a person made there."""
    _finished(four, move=move)
    four.puts(*old)
    _on_tidal(four, old)
    for _ in range(times):
        four.right()
        _skipping("rekordbox")
    assert _over(four) and four.pair().order_left.finished_at == ""
    _on_tidal(four, "4321")
    _hours_on(four, 7)
    _twice(four)
    _settled_as(four, *old)


def _adds_over_an_old_list(pair: Twice, old: str) -> None:
    """Rekordbox put to ``old`` with 5 new, and a sync that skipped rekordbox served ``old`` until its add landed."""
    there = list(pair.provider.members)
    pair.puts(*old, "5", add=("5",))
    _on_tidal(pair, old)
    for _ in range(3):  # Bounded, so an add that never lands fails here rather than hanging the suite.
        if "t5" in pair.provider.members:
            break
        pair.right()
        _skipping("rekordbox")
    assert "t5" in pair.provider.members
    pair.provider.members[:] = there


def test_a_sync_that_only_added_a_track_over_an_old_list_ends_the_hours(four):
    _finished(four)
    _adds_over_an_old_list(four, "2134")
    assert _over(four) and four.pair().order_left.finished_at == ""
    _hours_on(four, 7)
    _twice(four)
    assert four.held == list("21345")


@pytest.mark.parametrize("second", ("apply", "skip"))
def test_a_finishing_sync_that_only_added_a_track_starts_no_hours(four, second):
    """Else the second stop's half done order would lead."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    four.puts(*"1423")
    _left_out(four)
    four.stopped_by(lands=True, move=1, rekordbox=second)
    half = _tidal(four)
    _adds_over_an_old_list(four, "1234")
    assert _over(four) and _tidal(four) == half != "1234" and four.pair().order_left.finished_at == ""
    four.takes_off("rekordbox", "5")
    _hours_on(four, 7)
    _twice(four)
    _settled_as(four, *"1234")


def test_six_hours_on_a_list_served_short_is_judged_as_it_was(four):
    """Taken without 2, it left both sides 1, 3, 2, 4, an order nobody made. What it still costs is filed (r3061)."""
    _finished(four)
    _hours_on(four, 7)
    _on_tidal(four, "2134")
    _served_short(four, "withheld", "2")
    for _ in range(3):
        four.right()
        _skipping("rekordbox")
    _served_whole(four, "2134")
    _twice(four)
    _settled_as(four, *"4321")


def test_six_hours_past_an_order_a_skipped_sync_took_an_older_one_leads(four):
    """Counted from the sync that took 1, 4, 2, 3, since a list from before it was moved there is as old."""
    _finished(four)
    _hours_on(four, 5)
    _on_tidal(four, "1423")
    _again(four, "1423")
    _hours_on(four, 7)
    _on_tidal(four, "2134")
    for _ in range(3):
        four.right()
        exited(gated(account="skip"))
        assert four.held in (list("4321"), list("1423"))
    assert four.held == list("1423")
    _hours_on(four, 11.5)
    _twice(four)
    _settled_as(four, *"2134")


# ── R-3085: an old list in the order the stop was moving Tidal to ────────────


def _synced_as(pair: Twice, *orders: str) -> None:
    for order in orders:
        pair.puts(*order)
        for _ in range(2):
            pair.right()
            exited(sync())
        assert _tidal(pair) == order == "".join(pair.held)


def _stopped_on_the_way_back(pair: Twice, *, move: int = 1, lands: bool = True, rekordbox: str = "apply") -> str:
    """Synced as 4, 3, 2, 1, then as 1, 2, 3, 4, and a sync stopped among its moves back to the first, its run."""
    _synced_as(pair, "4321", "1234")
    pair.puts(*"4321")
    return pair.stopped_by(lands=lands, move=move, rekordbox=rekordbox)


def _served(pair: Twice, order: str, *, whole: bool, by=lambda: exited(sync())) -> dict:
    """One command served ``order``, from the list's start alone or at every offset, Tidal as it stands after."""
    pair.right()
    really, old = list(pair.provider.members), [f"t{one}" for one in order]
    if whole:
        pair.provider.members[:] = old
    else:
        pair.provider.old = old
    said = by()
    assert pair.provider.members == (old if whole else really)
    pair.provider.members[:] = really
    pair.right()
    return said


def _codes(said: dict) -> set[str]:
    return {one["code"] for one in said["warnings"]}


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize("whole", (True, False), ids=("at-every-offset", "from-its-start"))
@pytest.mark.parametrize("move, half", ((1, "2134"), (2, "3214")))
def test_an_old_list_in_the_order_the_stop_was_moving_tidal_to_is_not_recorded(four, move, half, whole, rekordbox):
    """The card: it was recorded as synced, and the next sync brought 2, 1, 3, 4 into rekordbox."""
    _stopped_on_the_way_back(four, move=move, rekordbox=rekordbox)
    assert _tidal(four) == half
    base, moves = four.base(), len(four.provider.moves)
    held = list(four.held)
    assert pair_cli.LEFT_OUT in _codes(_served(four, "4321", whole=whole))
    assert four.base() == base and four.held == held and len(four.provider.moves) == moves
    _twice(four)
    _settled_as(four, *"4321")


def test_one_old_from_its_start_alone_is_told_however_many_syncs_read_it(four):
    """Two readings agree on it, and the read from further on does not."""
    _stopped_on_the_way_back(four)
    base = four.base()
    for _ in range(3):
        said = _served(four, "4321", whole=False)
        (left,) = [one["message"] for one in said["warnings"] if one["code"] == pair_cli.LEFT_OUT]
        assert "a read from further on does not agree with them" in left and four.base() == base
    _twice(four)
    _settled_as(four, *"4321")


@pytest.mark.parametrize("whole", (True, False), ids=("at-every-offset", "from-its-start"))
def test_a_continue_of_the_stopped_run_does_not_record_it_either(four, whole):
    run_id = _stopped_on_the_way_back(four)
    base = four.base()
    said = _served(four, "4321", whole=whole, by=lambda: four.again("continued", run_id))
    assert pair_cli.PENDING in _codes(exited(said)) and four.base() == base and _tidal(four) == "2134"
    _twice(four)
    _settled_as(four, *"4321")


@pytest.mark.parametrize("way", ("afresh", "continued"))
def test_an_order_that_landed_in_full_there_is_finished_once_a_second_reading_agrees(four, way):
    """Only the answer to its last move was lost, which nothing but a reading says."""
    run_id = _stopped_on_the_way_back(four, move=3)
    assert _tidal(four) == "4321"
    four.right()
    exited(four.again(way, run_id))
    assert four.pair().seen == tuple(f"t{one}" for one in "4321") and list(four.base()) != ["t4", "t3", "t2", "t1"]
    four.right()
    exited(sync())
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]
    _settled_as(four, *"4321")


def test_that_second_reading_is_five_minutes_later(four):
    _stopped_on_the_way_back(four, move=3)
    four.monkeypatch.setattr(pair_plan, "AGREE_AFTER", timedelta(minutes=5))
    base = four.base()
    for _ in range(3):
        _left_out(four)
        assert four.base() == base
    _hours_on(four, 0.1)
    four.right()
    exited(sync())
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]


@pytest.mark.parametrize("move", (1, 3))
def test_an_order_tidal_is_not_known_to_have_stood_in_is_finished_at_once_as_before(four, move):
    """None can be served before every move landed, so the first list in it says so."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=move)
    _on_tidal(four, "4321")
    exited(sync())
    assert list(four.base()) == ["t4", "t3", "t2", "t1"] and four.pair().seen is None


def test_an_order_whose_every_move_was_accepted_is_finished_at_once(four, monkeypatch):
    """Not a stop: the run ended pending, since the list it read back lagged. Tidal stands there whatever the list's age."""
    _synced_as(four, "4321", "1234")
    four.puts(*"4321")
    real = pair_write._settle
    monkeypatch.setattr(pair_cli, "_settle", lambda cfg, done: _served(four, "1234", whole=False, by=lambda: real(cfg, done)))
    assert pair_cli.PENDING in _codes(exited(sync()))
    monkeypatch.setattr(pair_cli, "_settle", real)
    assert _tidal(four) == "4321" and list(four.base()) == ["t1", "t2", "t3", "t4"]
    four.right()
    exited(sync())
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]
    _settled_as(four, *"4321")


@pytest.mark.parametrize("hours, waits", ((5.9, True), (6.1, False)))
def test_it_waits_for_six_hours_from_the_last_move_sent(four, hours, waits):
    """Past them it is taken for the landing, as before."""
    _stopped_on_the_way_back(four, move=3)
    _hours_on(four, hours)
    four.right()
    said = exited(sync())
    assert (pair_cli.LEFT_OUT in _codes(said)) is waits
    assert (list(four.base()) == ["t4", "t3", "t2", "t1"]) is not waits


def test_an_order_let_go_of_over_six_hours_before_the_stop_is_not_waited_for(four):
    """No list is served that late."""
    _synced_as(four, "4321", "1234")
    _hours_on(four, 7)
    four.puts(*"4321")
    four.stopped_by(lands=True, move=3)
    four.right()
    exited(sync())
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]


def test_once_a_sync_since_finished_those_moves_their_end_is_not_waited_for(four):
    """That sync sent the rest and read Tidal there."""
    _stopped_on_the_way_back(four)
    _again(four, "4321")
    assert pair_cli.LEFT_OUT not in _codes(exited(sync())) and list(four.base()) == ["t4", "t3", "t2", "t1"]
    _settled_as(four, *"4321")


def test_the_snapshots_own_order_is_one_tidal_stood_in_before_the_stop(four):
    """A sync that skipped rekordbox had moved Tidal off it since."""
    four.puts(*"4321")
    _skipping("rekordbox")
    assert _tidal(four) == "4321"
    four.puts(*"1234")
    four.stopped_by(lands=True, move=1)
    half = _tidal(four)
    assert half not in ("1234", "4321")
    base = four.pair().synced
    assert pair_cli.LEFT_OUT in _codes(_served(four, "1234", whole=True))
    assert four.pair().synced == base
    _twice(four)
    _settled_as(four, *"1234")


def test_an_order_a_skipped_sync_had_moved_tidal_past_is_one_too(four):
    for order in ("4321", "2143"):
        four.puts(*order)
        for _ in range(2):
            four.right()
            exited(gated(rekordbox="skip"))
        assert _tidal(four) == order
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    assert _tidal(four) != "4321"
    synced = four.pair().synced
    assert pair_cli.LEFT_OUT in _codes(_served(four, "4321", whole=True))
    assert four.pair().synced == synced
    _twice(four)
    _settled_as(four, *"4321")


def test_a_list_holding_a_track_tidal_did_not_hold_then_is_no_old_one(four):
    """5 is new with that order, so a list showing it is from after the add."""
    _synced_as(four, "4321", "1234")
    four.puts(*"54321", add=("5",))
    four.stopped_by(lands=True, move=4)
    assert _tidal(four) == "54321"
    four.right()
    exited(sync())
    assert list(four.base()) == ["t5", "t4", "t3", "t2", "t1"]


def test_with_a_track_the_stop_took_off_a_list_from_before_it_is_not_recorded(four):
    """That list holds 1 still, and the rest of it in the order the moves leave."""
    _synced_as(four, "4321", "1234")
    four.takes_off("rekordbox", "1")
    four.puts(*"432")
    four.stopped_by(lands=True, move=1)
    half = _tidal(four)
    assert sorted(half) == list("234") and half != "432"
    base = four.base()
    assert pair_cli.LEFT_OUT in _codes(_served(four, "4321", whole=True))
    assert four.base() == base and four.held == list("432")
    _twice(four)
    _settled_as(four, *"432")


def test_an_order_only_an_earlier_stops_moves_passed_is_one_tidal_stood_in(four):
    """3, 2, 1, 4 was on its way to 4, 3, 2, 1, two of whose moves are known to have landed."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=3)
    assert not any("3214" in way for way in _ways(four))
    four.puts(*"3214")
    four.right()
    four.stopped_by(lands=True, move=1)
    half = _tidal(four)
    assert half not in ("3214", "4321")
    synced = four.pair().synced
    assert pair_cli.LEFT_OUT in _codes(_served(four, "3214", whole=True))
    assert four.pair().synced == synced
    _twice(four)
    _settled_as(four, *"3214")


def test_a_stopped_move_not_known_to_have_landed_is_no_order_tidal_is_known_to_have_stood_in(four):
    """That stop's last move is the one with no answer, so its end is finished at once as before."""
    four.puts(*"4321")
    four.stopped_by(lands=False, move=3)
    stop = SimpleNamespace(start=tuple(four.base()), target=("t4", "t3", "t2", "t1"), landed=2, sent=3)
    gone = [way for _until, way in pair_plan._ways_gone(four.pair(), SimpleNamespace(stops=(stop,)))]
    assert pair_stopped.stood_before(gone, ["t3", "t2", "t1", "t4"]), "its second move was answered"
    assert not pair_stopped.stood_before(gone, stop.target)
    _on_tidal(four, "4321")
    assert pair_cli.LEFT_OUT not in _codes(exited(sync()))
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]


def test_an_order_a_whole_sync_read_tidal_in_and_moved_it_from_is_one_too(four):
    """2, 1, 3, 4 was the half done order that sync finished, which no snapshot ever held."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    _twice(four)
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]
    four.puts(*"2134")
    four.stopped_by(lands=True, move=1)
    assert _tidal(four) != "2134"
    synced = four.pair().synced
    assert pair_cli.LEFT_OUT in _codes(_served(four, "2134", whole=True))
    assert four.pair().synced == synced
    _twice(four)
    _settled_as(four, *"2134")


def _waits_for_the_old(pair: Twice, order: str) -> None:
    """Rekordbox put to ``order``, the stop among the moves there, and an old list in it recorded by nothing."""
    half, base, held = _tidal(pair), pair.base(), list(pair.held)
    assert half != order and "".join(held) == order
    assert pair_cli.LEFT_OUT in _codes(_served(pair, order, whole=True))
    assert pair.base() == base and pair.held == held and _tidal(pair) == half
    _twice(pair)
    _settled_as(pair, *order)


def test_an_order_tidal_held_with_a_track_added_there_since_the_snapshot_is_one_too(four):
    """That sync read Tidal as 1, 2, 3, 4, 5, which no snapshot said, and moved it from there."""
    four.provider.members.append("t5")
    four.puts(*"4321")
    exited(sync())
    assert _tidal(four) == "45321" == "".join(four.held)
    four.puts(*"12345")
    four.stopped_by(lands=True, move=1)
    _waits_for_the_old(four, "12345")


def test_an_order_a_whole_syncs_moves_passed_is_one_too(four):
    """2, 1, 3, 4 is where the first of the moves to 4, 3, 2, 1 left Tidal."""
    _synced_as(four, "4321")
    assert "2134" not in {"".join(one[1:] for one in order) for _until, way in four.pair().ways_before for order in way}
    four.puts(*"2134")
    four.stopped_by(lands=True, move=1)
    _waits_for_the_old(four, "2134")


@pytest.mark.parametrize("whole", (True, False), ids=("a-sync-since", "the-stop-alone"))
def test_a_snapshots_order_a_track_was_taken_off_of_since_is_one_too(four, whole):
    """No way Tidal went since begins there, 2 being off it by then, and 2 is put back with the order."""
    four.takes_off("account", "2")
    four.puts(*"4321")
    if whole:
        exited(sync())
    else:
        four.stopped_by(lands=True, move=1)
    assert "".join(four.held) == "431"
    four.puts(*"1234", add=("2",))
    if not whole:
        exited(sync())  # Held until a second reading agrees where the first stop left it.
        four.right()
    four.stopped_by(lands=True, move=1)
    _waits_for_the_old(four, "1234")


def test_a_list_holding_a_track_put_on_tidal_since_the_stop_is_no_old_one(four):
    _stopped_on_the_way_back(four, move=3)
    four.provider.members.append("t5")
    assert pair_cli.LEFT_OUT not in _codes(exited(sync()))
    _settled_as(four, *"43215")


def test_a_list_lacking_one_of_the_orders_tracks_is_no_old_one(four):
    """Tidal held all four before the stop, so a list without one of them was read since."""
    _stopped_on_the_way_back(four, move=3)
    four.provider.members.remove("t2")
    assert pair_cli.LEFT_OUT not in _codes(exited(sync()))
    _settled_as(four, *"431")


def test_an_order_tidal_only_ever_held_in_parts_is_no_old_one(four):
    """It stood as 4, 3, 2, 1 without 5 and as 5, 4, 3, 1 without 2, never as all five."""
    _synced_as(four, "4321")
    four.takes_off("rekordbox", "2")
    four.puts(*"5431", add=("5",))
    _twice(four)
    assert _tidal(four) == "5431"
    four.puts(*"12345", add=("2",))
    _twice(four)
    assert _tidal(four) == "12345" == "".join(four.held)
    four.puts(*"54321")
    four.stopped_by(lands=True, move=4)
    assert _tidal(four) == "54321"
    assert pair_cli.LEFT_OUT not in _codes(exited(sync()))
    _settled_as(four, *"54321")


@pytest.mark.parametrize("refused_before", (False, True))
def test_a_track_tidal_refused_beside_the_order_is_no_part_of_it(four, refused_before):
    """The moves end in 4, 3, 2, 1, 5 never having been there."""
    _synced_as(four, "4321", "1234")
    four.provider.wont = {"t5"}
    if refused_before:
        four.puts(*"12345", add=("5",))
        _twice(four)
        four.puts(*"54321")
    else:
        four.puts(*"54321", add=("5",))
    four.stopped_by(lands=True, move=1)
    assert _tidal(four) == "2134"
    base, held = four.base(), list(four.held)
    assert pair_cli.LEFT_OUT in _codes(_served(four, "4321", whole=True))
    assert four.base() == base and four.held == held
    _twice(four)
    assert _tidal(four) == "4321" and [one for one in four.held if one != "5"] == list("4321")


def test_an_order_an_earlier_stops_moves_left_is_known_past_the_sync_that_finished_it(four):
    """2, 1, 3, 4 and 3, 2, 1, 4 were on that stop's way, and only its own record said so."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=2)
    _twice(four)
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]
    four.puts(*"2134")
    four.stopped_by(lands=True, move=1)
    _waits_for_the_old(four, "2134")


@pytest.fixture
def many(monkeypatch) -> list[str]:
    """Rows enough that one stop's moves outnumber the ways a pair keeps."""
    rows = [str(one) for one in range(1, pairs.WAYS_KEPT + 6)]
    for module in (test_sync_pair, test_sync_pair_discover):
        monkeypatch.setattr(module, "ROWS", tuple(rows))
    return rows


def test_a_stop_of_more_moves_than_ways_are_kept_forgets_no_older_order(many, four):
    def whole(order):
        four.puts(*order)
        _twice(four)
        assert four.held == order == [one[1:] for one in four.provider.members]

    older = many[1::2] + many[::2]
    four.puts(*many, add=tuple(many[4:]))
    _twice(four)
    whole(older)
    whole(many)
    four.puts(*reversed(many))
    four.stopped_by(lands=True, move=pairs.WAYS_KEPT + 2)
    _twice(four)
    assert four.held == many[::-1] == [one[1:] for one in four.base()]
    four.puts(*older)
    four.stopped_by(lands=True, move=1)
    base, really = four.base(), list(four.provider.members)
    four.right()
    four.provider.members[:] = [f"t{one}" for one in older]
    assert pair_cli.LEFT_OUT in _codes(exited(sync()))
    assert four.base() == base and four.held == older
    four.provider.members[:] = really
    _twice(four)
    assert four.held == older == [one[1:] for one in four.provider.members]


def test_an_order_a_person_put_tidal_in_and_took_it_from_during_a_wait_is_known_past_the_snapshot(four):
    """A sync held the pair and read it there, and no write went from it."""
    four.puts(*"2134")
    four.stopped_by(lands=True, move=1)
    _on_tidal(four, "4321")
    _left_out(four)
    _on_tidal(four, "2134")
    for _ in range(3):
        four.right()
        exited(sync())
    assert list(four.base()) == ["t2", "t1", "t3", "t4"]
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    _waits_for_the_old(four, "4321")


@pytest.mark.parametrize("skipped", (None, "account"))
def test_an_old_list_that_differs_from_the_owed_order_in_its_first_track_is_still_left_out(four, skipped):
    """R-2964. It was taken for the playlist, 4 going out of rekordbox and off Tidal."""
    _synced_as(four, "4321")
    four.takes_off("rekordbox", "4")
    four.puts(*"5321", add=("5",))
    _twice(four)
    _synced_as(four, "1235")
    four.takes_off("rekordbox", "5")
    four.puts(*"4321", add=("4",))
    four.stopped_by(lands=True, move=1)
    base = four.base()
    by = (lambda: _skipping(skipped) or {"warnings": []}) if skipped else (lambda: exited(sync()))
    said = _served(four, "5321", whole=True, by=by)
    assert skipped or pair_cli.LEFT_OUT in _codes(said)
    assert four.base() == base and four.held == list("4321")
    _twice(four)
    _settled_as(four, *"4321")


@pytest.mark.parametrize("late", (0, 20))
def test_an_order_made_on_tidal_once_the_owed_one_was_read_there_leads(four, late):
    """All of the moves had landed, and the first sync since waits for a second reading of them."""
    _stopped_on_the_way_back(four, move=3)
    _left_out(four)
    _hours_on(four, late)
    _on_tidal(four, "1423")
    for _ in range(3):
        four.right()
        exited(sync())
    _settled_as(four, *"1423")


def test_a_half_done_order_read_after_an_old_list_in_the_owed_one_never_leads(four):
    _stopped_on_the_way_back(four, move=2)
    _served(four, "4321", whole=True)
    for _ in range(4):
        four.right()
        exited(sync())
        assert "".join(four.held) == "4321" and list(four.base()) != ["t3", "t2", "t1", "t4"]
    _settled_as(four, *"4321")


def test_a_continue_of_a_run_a_sync_since_finished_records_it_at_once(four):
    run_id = _stopped_on_the_way_back(four)
    _again(four, "4321")
    assert pair_cli.PENDING not in _codes(exited(four.again("continued", run_id)))
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]


def test_an_order_two_snapshots_back_is_one_too(four):
    _synced_as(four, "4321", "1423", "1234")
    four.puts(*"4321")
    four.stopped_by(lands=True, move=1)
    synced = four.pair().synced
    assert pair_cli.LEFT_OUT in _codes(_served(four, "4321", whole=True)) and four.pair().synced == synced


def test_the_hours_are_counted_from_the_last_move_not_the_first(four, monkeypatch):
    """Moves an hour apart, as a provider that slows them down can leave them."""
    _synced_as(four, "4321", "1234")
    real = pair_stopped.moving_step

    def began_two_hours_ago(**said):
        return real(**{**said, "at": (datetime.now(UTC) - timedelta(hours=2)).isoformat()})

    monkeypatch.setattr(pair_stopped, "moving_step", began_two_hours_ago)
    four.puts(*"4321")
    four.stopped_by(lands=True, move=3)
    _hours_on(four, 5)
    four.right()
    assert pair_cli.LEFT_OUT in _codes(exited(sync())), "seven hours after the first and five after the last"


def test_a_continue_of_a_run_whose_every_move_was_accepted_records_it_at_once(four, monkeypatch):
    """It stopped at the read after them."""
    _synced_as(four, "4321", "1234")
    four.puts(*"4321")
    real = pair_cli._settle

    def unread(cfg, done):
        raise lost()

    monkeypatch.setattr(pair_cli, "_settle", unread)
    run_id = failed(sync())["run_id"]
    monkeypatch.setattr(pair_cli, "_settle", real)
    assert _tidal(four) == "4321" and list(four.base()) == ["t1", "t2", "t3", "t4"]
    four.right()
    exited(four.again("continued", run_id))
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]


def test_a_continue_past_the_six_hours_records_it_as_before(four):
    run_id = _stopped_on_the_way_back(four, move=3)
    _hours_on(four, 7)
    four.right()
    exited(four.again("continued", run_id))
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]


def test_a_stop_an_older_version_recorded_is_judged_as_it_was(four, monkeypatch):
    real = pair_stopped.moving_step
    monkeypatch.setattr(pair_stopped, "moving_step", lambda **said: real(**{**said, "last_at": "", "stood": ()}))
    _stopped_on_the_way_back(four, move=3)
    four.right()
    exited(sync())
    assert list(four.base()) == ["t4", "t3", "t2", "t1"]


def test_what_a_snapshot_lets_go_of_is_kept_six_hours_and_reads_back(four):
    _synced_as(four, "4321")
    kept = four.pair().ways_before
    assert ("t1", "t2", "t3", "t4") in {way[0] for _until, way in kept}
    exited(sync())
    store = pairs.PairStore(four.world.cfg)
    document = json.loads(store.path.read_text())
    held = document["pairs"][four.account_id]
    assert [[one["until"], one["way"]] for one in held["ways_before"]] == [
        [until, [list(one) for one in way]] for until, way in four.pair().ways_before
    ]
    for said in ("4321", [["t4"]], [{"until": "", "way": [["t4"], ["t4"]]}], [{"until": "x", "way": [["t4"]]}], None):
        store.path.write_text(json.dumps({**document, "pairs": {four.account_id: {**held, "ways_before": said}}}))
        with pytest.raises(CratekitError) as refused:
            store.get(four.account_id)
        assert refused.value.cause.reason == "sync-pair-store-unusable"
    store.path.write_text(json.dumps(document))
    _hours_on(four, 7)
    four.puts(*"4312")
    exited(sync())
    exited(sync())
    assert {way[0] for _until, way in four.pair().ways_before} == {tuple(f"t{one}" for one in "4321")}
