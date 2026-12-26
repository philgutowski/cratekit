"""R-3041, R-3061, R-3086, R-3123: once a sync that skipped a side finished a stopped order's moves, a person's order since leads. D1 applies."""

from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest

from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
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
from tests._sync_builders import exited, pair_decide
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import VERB
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _kept_orders, _settled_as
from tests.test_sync_pair_order_since import (
    SIDES,
    _before_r3054,
    _on_tidal,
    _reorders,
    _served_short,
    _served_whole,
    _skipping,
)
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import MovingClient, MovingPlaylist, Twice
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
    four.right()
    four.provider.old = ["t4", "t3", "t2", "t1"]
    _skipping(skipped)
    four.right()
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


# ── a track not read at the sync that finished the moves which carried it (R-3060) ──


def _said_unseen(pair: Twice) -> list[tuple[str, str, str]]:
    """Each order a track not read was last known in, those tracks, and which of them had been moved."""
    return [
        tuple("".join(one[1:] for one in said) for said in (unseen.account, unseen.tracks, unseen.moved))
        for unseen in pair.pair().order_left.unseen
    ]


def _carried_unread(
    pair: Twice, *unread: str, move: int = 1, order: str = "2413", listed: str = "", rekordbox: str = "apply"
) -> None:
    """The card: a stop among its moves, then ``unread`` served with no title while a sync that skipped rekordbox finished it.

    ``listed`` is the order a person puts Tidal in between, where one does.
    """
    pair.puts(*order)
    pair.stopped_by(lands=True, move=move, rekordbox=rekordbox)
    pair.world.unreadable = {f"t{one}" for one in unread}
    if listed:
        _on_tidal(pair, listed)
    _finishes_unread(pair, *unread)


def _finishes_unread(pair: Twice, *unread: str) -> None:
    """The syncs that finish the stopped order, rekordbox skipped, while ``unread`` do not read, which then do."""
    pair.world.unreadable = {f"t{one}" for one in unread}
    for _ in range(4):
        pair.right()
        _skipping("rekordbox")
        if _over(pair):
            break
    assert _over(pair)
    pair.world.unreadable = set()
    pair.right()


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize("move", (1, 2))
def test_a_track_the_finished_moves_carried_unread_does_not_undo_a_rekordbox_order_made_since(four, move, rekordbox):
    _carried_unread(four, "4", move=move, rekordbox=rekordbox)
    assert _tidal(four) == "2413" and _said_unseen(four) == []
    four.puts(*"2143")
    exited(sync())
    _settled_as(four, *"2143")


def test_a_track_a_person_moved_off_the_way_those_moves_went_still_leads(four):
    """The stop left Tidal 4, 1, 2, 3, and nothing of it leaves 4 between 1 and 2."""
    _carried_unread(four, "4", listed="1423")
    assert _said_unseen(four) == [("1234", "4", "4")]
    stood = _tidal(four)
    four.puts(*"2143")
    exited(sync())
    _settled_as(four, *stood)


def test_a_tidal_order_made_since_leads_beside_a_track_those_moves_carried_unread(four):
    _carried_unread(four, "4")
    _on_tidal(four, "3142")
    _twice(four)
    _settled_as(four, *"3142")


@pytest.mark.parametrize("old", ("1234", "4123"))
def test_nothing_is_written_from_an_older_list_once_a_track_was_carried_unread(four, old):
    _carried_unread(four, "4")
    four.puts(*"2143")
    really = list(four.provider.members)
    for _ in range(3):
        four.right()
        four.provider.old = [f"t{one}" for one in old]
        exited(gated(account="skip"))
        assert four.held == list("2143") and four.provider.members == really
    four.right()
    exited(sync())
    _settled_as(four, *"2143")


def test_a_move_a_person_made_past_the_moves_that_were_sent_still_leads(four):
    """3, 2, 1, 4 is on the way to the order asked, but the one move sent leaves Tidal 2, 1, 3, 4."""
    _carried_unread(four, "3", order="4321", listed="3214")
    assert _said_unseen(four) == [("1234", "3", "3")]
    stood = _tidal(four)
    four.puts(*"2143")
    exited(sync())
    _settled_as(four, *stood)


def test_a_move_a_person_made_before_the_stop_still_leads_though_its_moves_explain_the_rest(four):
    """4 was put first while Tidal did not name it, so the stopped moves began from there.

    A stop a sync from before R-3054 left: since then that move leads, and no order is left to stop.
    """
    four.world.unreadable = {"t4"}
    _on_tidal(four, "4123")
    with _before_r3054(four):
        _carried_unread(four, "4", order="2134", listed="")
    assert _said_unseen(four) == [("1234", "4", "4")]
    stood = _tidal(four)
    four.puts(*"3214")
    exited(sync())
    _settled_as(four, *stood)


@pytest.mark.parametrize("move", (1, 2, 3))
def test_two_tracks_carried_unread_past_each_other_do_not_undo_an_order_made_since(four, move):
    _carried_unread(four, "3", "4", move=move, order="4321")
    assert _said_unseen(four) == []
    four.puts(*"2143")
    exited(sync())
    _settled_as(four, *"2143")


def test_one_of_two_not_read_moved_off_the_way_has_both_judged_as_with_no_stop(four):
    """The stop left Tidal 3, 2, 1, 4 and a person put 4 between 3 and 2; 3 the moves carried."""
    _carried_unread(four, "3", "4", move=2, order="4321", listed="3421")
    assert _said_unseen(four) == [("1234", "34", "34")]


@pytest.mark.parametrize("since", ("", "2143"))
@pytest.mark.parametrize(
    "order, move, listed, unread", (
        # Put past each other, each on the way alone.
        ("4312", 2, "4132", "13"),
        ("4321", 3, "4231", "23"),
        ("1243", 3, "2143", "24"),
        # One moved off it, which reads as unmoved against the older order.
        ("4321", 2, "3241", "24"),
        ("4321", 3, "2431", "24"),
        ("4132", 3, "1432", "13"),
    ),
)
def test_a_move_of_one_of_two_not_read_still_leads(four, order, move, listed, unread, since):
    """Beside the tracks that read one of the two, or each, stands on the way those moves went, and both do not."""
    four.puts(*order)
    four.stopped_by(lands=True, move=min(move, len(pair_stopped.front_moves("1234", order))))
    four.world.unreadable = {f"t{one}" for one in unread}
    _on_tidal(four, listed)
    _finishes_unread(four, *unread)
    if since and since != listed:
        four.puts(*since)
    _twice(four)
    _settled_as(four, *listed)


def test_a_track_two_stops_carried_unread_does_not_undo_an_order_made_since(four):
    """The first put 4 first and the second 2 before it, with 4 not read since."""
    four.puts(*"4123")
    four.stopped_by(lands=True, move=1)
    four.right()
    four.puts(*"2413")
    four.stopped_by(lands=True, move=1)
    _finishes_unread(four, "4")
    assert _said_unseen(four) == []
    four.puts(*"2143")
    exited(sync())
    _settled_as(four, *"2143")


@pytest.mark.parametrize("first, second, move", (("4123", "2314", 3), ("3124", "3412", 1)))
def test_the_last_of_two_stops_alone_says_where_a_track_it_carried_was_since_an_order_was_kept(four, first, second, move):
    """The second kept the order it began from, so 4 is judged from there, though the first had carried it or not."""
    four.puts(*first)
    four.stopped_by(lands=True, move=1)
    four.right()
    four.puts(*second)
    four.stopped_by(lands=True, move=move)
    _finishes_unread(four, "4")
    assert _said_unseen(four) == []
    four.puts(*"2143")
    exited(sync())
    _settled_as(four, *"2143")


def test_a_move_made_between_two_stops_is_kept_though_the_second_ones_moves_explain_the_rest(four):
    """The first left Tidal 3, 2, 1, 4 and a person put 4 before 1, where the second began."""
    four.puts(*"3214")
    four.stopped_by(lands=True, move=2)
    four.world.unreadable = {"t4"}
    _on_tidal(four, "3241")
    four.puts(*"2413")
    exited(sync())
    four.right()
    four.stopped_by(lands=True, move=1)
    _finishes_unread(four, "4")
    assert _said_unseen(four) == [("3241", "4", "4")]
    stood = _tidal(four)
    four.puts(*"4321")
    exited(sync())
    _settled_as(four, *stood)


@pytest.mark.parametrize("unread", ("4", "45"))
def test_a_track_added_on_tidal_since_the_stop_hides_nothing_the_moves_carried(four, unread):
    four.puts(*"2413")
    four.stopped_by(lands=True, move=1)
    four.right()
    four.provider.members.append("t5")
    _finishes_unread(four, *unread)
    assert _said_unseen(four) == []
    four.puts(*"2143")
    exited(sync())
    assert [one for one in four.held if one != "5"] == list("2143")


@pytest.mark.parametrize("move", (1, 3))
def test_a_stop_from_before_the_order_last_kept_does_not_hide_what_the_next_ones_moves_carried(four, move):
    """The first left Tidal 4, 3, 2, 1 and that order was kept, so the second alone carried 4 since."""
    _finished(four, move=move)
    four.puts(*"3421")
    four.stopped_by(lands=True, move=1)
    _finishes_unread(four, "4")
    assert _said_unseen(four) == []
    four.puts(*"2143")
    exited(sync())
    _settled_as(four, *"2143")


@pytest.mark.parametrize(
    "ways, now, tracks, began",
    [
        ([("1234", "2413", 2, True)], "4123", "4", "1234"),
        ([("1234", "2413", 0, True)], "4123", "4", ""),
        ([("1234", "2413", 2, True)], "1423", "4", ""),
        # The ones beside it alone, and one of them new since.
        ([("1234", "2413", 1, True)], "4152", "4", "1234"),
        # The one judged was not there as they began.
        ([("1234", "2413", 1, True)], "41253", "5", ""),
        ([], "1234", "4", ""),
        # Through two, and not at all where the first does not account for where the next began.
        ([("1234", "4321", 1, True), ("2134", "3214", 1, True)], "3214", "3", "1234"),
        ([("1234", "4321", 1, True), ("2314", "4231", 1, True)], "421", "4", "1234"),
        ([("1234", "4321", 1, True), ("2314", "4231", 1, True)], "4231", "3", ""),
        # From where those later than the order last kept began, and none is where one before it does not.
        ([("1234", "4321", 1, False), ("2134", "3214", 1, True)], "3214", "3", "2134"),
        ([("1234", "4321", 1, False), ("2314", "4231", 1, True)], "4231", "3", ""),
        ([("1234", "2413", 1, False)], "4123", "4", ""),
    ],
)
def test_where_the_moves_that_put_a_track_where_it_stands_began(ways, now, tracks, began):
    said = pair_stopped.began_before(ways, [one for one in now], set(tracks))
    assert "".join(said) == began


# ── a track added over an old list (R-3086) ─────────────────────────────────


def _five_lands_over(pair: Twice, old: str) -> None:
    """A sync that skipped rekordbox adds 5 over ``old`` and sends no move: Tidal has it last in the order it holds."""
    moves, order = len(pair.provider.moves), _tidal(pair)
    _adds_over_an_old_list(pair, old)
    pair.provider.members.append("t5")
    assert len(pair.provider.moves) == moves and _tidal(pair) == f"{order}5" != f"{old}5" == "".join(pair.held)


def _stays(pair: Twice, order: str) -> None:
    """The next two syncs never put another order in rekordbox, and leave both sides in this one."""
    for _ in range(2):
        pair.right()
        exited(sync())
        assert "".join(pair.held) == order
    _settled_as(pair, *order)


def _half_done(pair: Twice, rekordbox: str = "apply") -> None:
    """A second sync, taking rekordbox to 1, 4, 2, 3, stopped at its first move: Tidal is half way there."""
    pair.puts(*"4321")
    pair.stopped_by(lands=True, move=1)
    pair.puts(*"1423")
    _left_out(pair)
    pair.stopped_by(lands=True, move=1, rekordbox=rekordbox)
    assert _tidal(pair) == "4213"


@pytest.mark.parametrize("hours", (0, 7))
@pytest.mark.parametrize("old", ("2134", "3214"))
def test_tidals_own_order_under_a_track_added_over_an_old_list_is_nobodys(four, old, hours):
    """The card: left both sides 4, 3, 2, 1, 5, which Tidal had stood in all along."""
    _finished(four)
    _five_lands_over(four, old)
    _hours_on(four, hours)
    _stays(four, f"{old}5")


@pytest.mark.parametrize("hours", (0, 7))
@pytest.mark.parametrize("old", ("1234", "3214"))
@pytest.mark.parametrize("second", ("apply", "skip"))
def test_a_second_stops_half_done_order_under_such_a_track_never_goes_into_rekordbox(four, second, old, hours):
    _half_done(four, second)
    _five_lands_over(four, old)
    _hours_on(four, hours)
    _stays(four, f"{old}5")


@pytest.mark.parametrize("old", ("1234", "3214"))
def test_a_half_done_order_a_sync_that_skipped_tidal_kept_never_goes_into_rekordbox_so(four, old):
    """The add's own sync keeps the old list's order before Tidal is asked, so it says the one kept before then too."""
    _half_done(four)
    _twice_skipping_tidal(four)
    assert "".join(one[1:] for one in four.pair().order_left.account) == "4213" and not _over(four)
    _five_lands_over(four, old)
    assert _may_stand(four) == ["42135"]
    _stays(four, f"{old}5")


@pytest.mark.parametrize("last", ("43512", "54321", "43521"))
def test_a_track_added_over_an_old_list_and_moved_on_tidal_since_leads(four, last):
    _finished(four)
    _five_lands_over(four, "2134")
    _on_tidal(four, last)
    _twice(four)
    _settled_as(four, *last)


def test_such_a_track_moved_on_tidal_under_a_half_done_order_leads(four):
    _half_done(four)
    _five_lands_over(four, "1234")
    _on_tidal(four, "54213")
    _twice(four)
    _settled_as(four, *"54213")


def test_another_order_made_on_tidal_once_a_track_was_added_over_an_old_list_leads(four):
    """2, 1, 5, 4, 3 is none Tidal can have held as the track was added."""
    _finished(four)
    _five_lands_over(four, "2134")
    _on_tidal(four, "21543")
    _twice(four)
    _settled_as(four, *"21543")


@pytest.mark.parametrize("since, there", (("35214", "43215"), ("21354", "43215"), ("35214", "21345")))
def test_an_order_made_in_rekordbox_once_a_track_was_added_over_an_old_list_leads(four, since, there):
    """Whether Tidal stands as it did all along, or that list was the right one."""
    _finished(four)
    _five_lands_over(four, "2134")
    _on_tidal(four, there)
    four.puts(*since)
    _stays(four, since)


@pytest.mark.parametrize("move, last", ((1, "32145"), (3, "21435")))
def test_an_order_made_on_tidal_once_a_track_was_added_over_a_right_list_leads(four, move, last):
    """One Tidal stood in before too, a list with 5 being from after it was added. The add's sync finished the
    moves itself, or one before it did."""
    four.puts(*"4321")
    four.stopped_by(lands=True, move=move)
    if move == 1:
        _again(four, "4321")
    four.puts(*"43215", add=("5",))
    _skipping("rekordbox")
    assert _over(four) and _tidal(four) == "43215"
    _on_tidal(four, last)
    _twice(four)
    _settled_as(four, *last)


def _may_stand(pair: Twice) -> list[str]:
    return ["".join(one[1:] for one in order) for order in pair.pair().order_left.may_stand]


@pytest.mark.parametrize("half", (False, True))
def test_the_orders_tidal_may_stand_in_once_a_track_was_added_over_an_old_list_are_kept(four, half):
    """After a stop, each its moves can have left: none landed for certain, one may have."""
    _half_done(four) if half else _finished(four)
    _five_lands_over(four, "3214")
    left = four.pair().order_left
    assert _may_stand(four) == (["21345", "42135"] if half else ["43215"]) and left.added == ("t5",)
    assert "".join(one[1:] for one in left.account) == "32145" and pairs.PairStore(four.world.cfg).get(
        "pl-1"
    ).order_left == left


@pytest.mark.parametrize("hours", (0, 7))
@pytest.mark.parametrize("between", ("skipped", "whole"))
@pytest.mark.parametrize("before", ("2134", "3214", "1423"))
def test_once_a_list_shows_where_the_track_was_added_the_order_before_is_a_persons(four, before, between, hours):
    """The list it was added over was the right one, and the next sync read it there."""
    _finished(four)
    _on_tidal(four, before)
    four.puts(*before, "5", add=("5",))
    for _ in range(3):
        if "t5" not in four.provider.members:
            four.right()
            _skipping("rekordbox")
    assert _tidal(four) == f"{before}5" and _may_stand(four) == ([] if before == "1423" else ["43215"])
    four.right()
    _skipping("rekordbox") if between == "skipped" else exited(sync())
    _hours_on(four, hours)
    _on_tidal(four, "43215")
    _twice(four)
    _settled_as(four, *"43215")


@pytest.mark.parametrize("between", ("skipped", "whole"))
@pytest.mark.parametrize("old", (False, True))
@pytest.mark.parametrize("third", ("35214", "51432"))
def test_once_a_list_shows_another_order_a_person_made_the_order_before_is_theirs_too(four, third, old, between):
    """Put to a third order after the add, read there once, then back to the one before it."""
    _finished(four)
    if old:
        _five_lands_over(four, "2134")
    else:
        _on_tidal(four, "2134")
        four.puts(*"21345", add=("5",))
        _adds_five(four)
    assert _tidal(four) == ("43215" if old else "21345") and _may_stand(four) == ["43215"]
    _on_tidal(four, third)
    exited(sync()) if between == "whole" else _skipping("rekordbox")
    assert _tidal(four) == third and "".join(four.held) == "21345"
    _on_tidal(four, "43215")
    _twice(four)
    _settled_as(four, *"43215")


@pytest.mark.parametrize("skipped", ("rekordbox", "account", None))
@pytest.mark.parametrize("times", (1, 2))
@pytest.mark.parametrize("half", (False, True))
def test_a_list_short_of_the_track_that_tells_two_orders_apart_does_not_tell(four, half, times, skipped):
    """Without 4, both are 3, 2, 1, 5 over one stop. Without 4 or 3, a second stop's are told apart by neither."""
    _half_done(four) if half else _finished(four)
    really = f"{_tidal(four)}5"
    _five_lands_over(four, "3214")
    _served_short(four, "withheld", "4")
    for _ in range(times):
        four.right()
        exited(sync()) if skipped is None else _skipping(skipped)
        assert "".join(four.held) == "32145"
    _served_whole(four, really)
    _stays(four, "32145")


def test_so_it_is_after_a_stop_whose_moves_had_all_landed(four):
    four.puts(*"4321")
    four.stopped_by(lands=True, move=3)
    _on_tidal(four, "2143")
    four.puts(*"21435", add=("5",))
    for _ in range(3):
        if "t5" not in four.provider.members:
            four.right()
            _skipping("rekordbox")
    assert _tidal(four) == "21435" and "43215" in _may_stand(four)
    four.right()
    _skipping("rekordbox")
    _on_tidal(four, "43215")
    _twice(four)
    _settled_as(four, *"43215")


def test_a_second_track_added_over_a_list_that_shows_the_first_leaves_no_doubt(four):
    _finished(four)
    _on_tidal(four, "2134")
    for order, new in (("21345", "5"), ("213456", "6")):
        four.puts(*order, add=(new,))
        for _ in range(3):
            if f"t{new}" not in four.provider.members:
                four.right()
                _skipping("rekordbox")
        assert _tidal(four) == order and _may_stand(four) == (["43215"] if new == "5" else [])
    assert four.pair().order_left.added == ()
    _on_tidal(four, "432156")
    _twice(four)
    _settled_as(four, *"432156")


@pytest.mark.parametrize("skipped", (False, True))
@pytest.mark.parametrize("half", (False, True))
def test_a_second_track_added_over_an_old_list_is_under_tidals_own_order_too(four, half, skipped):
    """A sync that skipped Tidal between the two, reading it right, says nothing of which order it was left in."""
    _half_done(four) if half else _finished(four)
    really = f"{_tidal(four)}56"
    _five_lands_over(four, "3214")
    if skipped:
        four.right()
        _skipping("account")
    four.puts(*"321456", add=("6",))
    four.right()
    four.provider.members[:] = ["t3", "t2", "t1", "t4"]
    for _ in range(3):
        if "t6" not in four.provider.members:
            four.right()
            _skipping("rekordbox")
    assert "t6" in four.provider.members and really in _may_stand(four)
    four.provider.members[:] = [f"t{one}" for one in really]
    _stays(four, "321456")


@pytest.mark.parametrize("there, rekordbox, last", (("2431", "43215", "43215"), ("2134", "52134", "43215")))
def test_an_order_before_leads_where_the_adds_own_sync_took_a_persons_or_sent_one(four, there, rekordbox, last):
    """Two readings agreed on 2, 4, 3, 1, or the moves beside the add say where Tidal stands."""
    _finished(four)
    _on_tidal(four, there)
    four.puts(*rekordbox, add=("5",))
    for _ in range(3):
        if "t5" not in four.provider.members:
            four.right()
            _skipping("rekordbox")
    # R-3123. The moves over an old list would have left 5, 4, 3, 2, 1, which 4, 3, 2, 1, 5 is not.
    assert "t5" in four.provider.members and _may_stand(four) == ([] if there == "2431" else ["54321"])
    _on_tidal(four, last)
    _twice(four)
    _settled_as(four, *last)


@pytest.mark.parametrize("between", ("skipped", "whole", "added"))
def test_a_list_in_the_order_the_stopped_moves_ended_in_tells_too(four, between):
    """No sync holds the pair over such a list, so none kept it."""
    _finished(four)
    _on_tidal(four, "1423")
    _twice_skipping_tidal(four)
    assert _tidal(four) == "1423" == "".join(one[1:] for one in four.pair().order_left.account)
    _on_tidal(four, "4321")
    four.puts(*"43215", add=("5",))
    _adds_five(four)
    assert _tidal(four) == "43215" and _may_stand(four) == ["14235"]
    if between == "added":
        four.puts(*"432156", add=("6",))
    four.right()
    exited(sync()) if between == "whole" else _skipping("rekordbox")
    last = "142356" if between == "added" else "14235"
    _on_tidal(four, last)
    _twice(four)
    _settled_as(four, *last)


def _twice_skipping(pair: Twice) -> None:
    for _ in range(2):
        pair.right()
        _skipping("rekordbox")


def _adds_five(pair: Twice) -> None:
    for _ in range(3):
        if "t5" not in pair.provider.members:
            pair.right()
            _skipping("rekordbox")
    assert "t5" in pair.provider.members


def test_a_sync_that_skipped_tidal_with_a_track_to_add_leaves_its_order_in_no_doubt(four):
    """Nothing was added, so nothing says that 5 landed anywhere."""
    _half_done(four)
    four.puts(*"14235", add=("5",))
    _twice_skipping_tidal(four)
    left = four.pair().order_left
    assert _tidal(four) == "4213" == "".join(one[1:] for one in left.account)
    assert _may_stand(four) == [] and left.added == ()


def _twice_skipping_tidal(pair: Twice) -> None:
    for _ in range(2):
        pair.right()
        _skipping("account")


def test_a_sync_that_only_took_a_track_off_over_an_old_list_leaves_its_order_in_no_doubt(four):
    """Tidal's own order without it is one it is known to have stood in."""
    _finished(four)
    four.puts(*"2134")
    four.takes_off("rekordbox", "3")
    _on_tidal(four, "2134")
    _twice_skipping(four)
    assert _tidal(four) == "214" and _may_stand(four) == [] and four.pair().order_left.added == ()
    four.provider.members[:] = ["t4", "t2", "t1"]
    _stays(four, "214")


def test_an_order_tidal_may_stand_in_that_is_no_list_of_tracks_is_refused(four):
    _finished(four)
    _five_lands_over(four, "2134")
    store = pairs.PairStore(four.world.cfg)
    written = json.loads(store.path.read_text(encoding="utf-8"))
    for said, bad in (("may_stand", ["t1"]), ("may_stand", "t1"), ("added", "t5")):
        broken = json.loads(json.dumps(written))
        (kept,) = [one["order_left"] for one in broken["pairs"].values()]
        kept[said] = bad
        store.path.write_text(json.dumps(broken), encoding="utf-8")
        with pytest.raises(CratekitError):
            store.get("pl-1")


def _counted(monkeypatch) -> list[str]:
    """Each request made of Tidal from now on, by name."""
    asked: list[str] = []

    def counted(cls, name: str) -> None:
        plain = getattr(cls, name)

        def send(one, *args, **said):
            asked.append(name)
            return plain(one, *args, **said)

        monkeypatch.setattr(cls, name, send)

    counted(MovingClient, "playlist")
    for name in ("tracks", "add", "move_by_indices", "remove_by_indices"):
        counted(MovingPlaylist, name)
    return asked


@pytest.mark.parametrize("read", ("4321", "2134"))
def test_adding_over_an_old_list_asks_tidal_for_what_adding_over_a_right_one_does(four, monkeypatch, read):
    asked = _counted(monkeypatch)
    _finished(four)
    four.puts(*read, "5", add=("5",))
    _on_tidal(four, read)
    asked.clear()
    _skipping("rekordbox")
    assert "t5" in four.provider.members and sorted(asked) == ["add", "playlist", "playlist", "tracks"]


@pytest.mark.parametrize("read", ("4321", "2134"))
def test_so_does_adding_and_moving_there(four, monkeypatch, read):
    asked = _counted(monkeypatch)
    _finished(four)
    four.puts("5", *read, add=("5",))
    _on_tidal(four, read)
    asked.clear()
    _skipping("rekordbox")
    assert four.provider.members[0] == "t5"
    # As many as before R-3123.
    assert Counter(asked) == {"add": 1, "move_by_indices": 1, "playlist": 4, "tracks": 5}


# ── a track added over an old list and moved there (R-3123) ─────────────────


def _five_goes_over(pair: Twice, old: str, order: str, *, add: str = "5") -> str:
    """A sync that skipped rekordbox, served ``old``, adds a track and moves it to where rekordbox has it; Tidal since.

    Each move is sent by its place in the list read, so it moves whatever Tidal really has there.
    """
    really, sent = [*pair.provider.members, *(f"t{one}" for one in add)], len(pair.provider.moves)
    pair.puts(*order, add=tuple(add))
    _on_tidal(pair, old)
    for _ in range(3):  # Bounded, as _adds_over_an_old_list is.
        if f"t{add[-1]}" not in pair.provider.members:
            pair.right()
            _skipping("rekordbox")
    assert _tidal(pair) == order and len(pair.provider.moves) > sent
    for (at,), to, _tag in pair.provider.moves[sent:]:
        really.insert(to, really.pop(at))
    pair.provider.members[:] = really
    return _tidal(pair)


@pytest.mark.parametrize("hours", (0, 7))
@pytest.mark.parametrize(
    "old, order, there",
    (("2134", "52134", "54321"), ("3214", "35214", "45321"), ("2134", "21534", "43521"), ("2134", "21354", "43251")),
)
def test_the_order_moves_planned_from_an_old_list_made_is_nobodys(four, old, order, there, hours):
    """The card, its first: left both sides 5, 4, 3, 2, 1, which no one made. The rest send moves that name another track."""
    _finished(four)
    assert _five_goes_over(four, old, order) == there and there in _may_stand(four)
    _hours_on(four, hours)
    _stays(four, order)


@pytest.mark.parametrize("hours", (0, 7))
@pytest.mark.parametrize("second", ("apply", "skip"))
@pytest.mark.parametrize(
    "old, order, there", (("1234", "51234", "54213"), ("3214", "53214", "54213"), ("3214", "35214", "45213"))
)
def test_so_is_the_one_they_made_of_a_second_stops_half_done_order(four, second, old, order, there, hours):
    _half_done(four, second)
    assert _five_goes_over(four, old, order) == there and there in _may_stand(four)
    _hours_on(four, hours)
    _stays(four, order)


def test_so_is_the_one_they_made_beside_a_removal(four):
    """3 taken off in the same sync."""
    _finished(four)
    four.takes_off("rekordbox", "3")
    four.puts(*"5214", add=("5",))
    _on_tidal(four, "2134")
    _skipping("rekordbox")
    assert _tidal(four) == "5214" and _may_stand(four) == ["5421"]
    _on_tidal(four, "5421")
    _stays(four, "5214")


def _more_over_a_list_without_five(pair: Twice, old: str, order: str) -> str:
    """5 is on Tidal, and a sync served ``old``, which lacks it, adds the rest of ``order``; Tidal since."""
    more, sent = sorted(set(order) - {*old, "5"}), len(pair.provider.moves)
    really = [*pair.provider.members, *(f"t{one}" for one in more)]
    pair.puts(*order, add=tuple(more))
    pair.provider.members[:] = [f"t{one}" for one in old]
    for _ in range(3):
        if f"t{more[-1]}" not in pair.provider.members:
            pair.right()
            _skipping("rekordbox")
    assert _tidal(pair) == order
    for (at,), to, _tag in pair.provider.moves[sent:]:
        really.insert(to, really.pop(at))
    pair.provider.members[:] = really
    return _tidal(pair)


@pytest.mark.parametrize("order, there", (("6521347", "1654327"), ("2134567", "5432167"), ("5261347", "1564327")))
def test_two_more_added_over_the_same_old_list_leave_the_first_where_the_moves_put_it(four, order, there):
    """That list lacks 5, so it is asked for again and stays where it is. Taken as last, that order led."""
    _finished(four)
    assert _five_goes_over(four, "2134", "52134") == "54321"
    assert _more_over_a_list_without_five(four, "2134", order) == there and there in _may_stand(four)
    _stays(four, order)


@pytest.mark.parametrize(
    "first, order, there",
    (("43521", "435621", "431652"), ("54321", "543216", "154326"), ("54321", "432156", "543216")),
)
def test_so_it_is_where_the_first_was_added_over_a_right_list(four, first, order, there):
    """No order was in doubt then, and the one kept has 5 where that sync moved it."""
    _finished(four)
    assert _five_goes_over(four, "4321", first) == first and _may_stand(four) == []
    assert _more_over_a_list_without_five(four, "4321", order) == there and there in _may_stand(four)
    _stays(four, order)


@pytest.mark.parametrize(
    "order, there", (("21345", "43215"), ("32145", "43215"), ("52134", "54321"), ("25134", "45321"))
)
@pytest.mark.parametrize("was", ("54321", "43521"))
def test_a_track_taken_off_tidal_and_added_again_over_an_old_list_is_last_there(four, was, order, there):
    """The order kept has it where a person had put it, and a list without it may be an old one or a right one."""
    _finished(four)
    four.right()
    four.provider.members[:] = [f"t{one}" for one in was]
    _twice_skipping(four)
    four.takes_off("account", "5")
    really, sent = ["t4", "t3", "t2", "t1", "t5"], len(four.provider.moves)
    four.puts(*order, add=("5",))
    four.provider.members[:] = [f"t{one}" for one in order if one != "5"]
    _adds_five(four)
    assert _tidal(four) == order
    for (at,), to, _tag in four.provider.moves[sent:]:
        really.insert(to, really.pop(at))
    four.provider.members[:] = really
    assert _tidal(four) == there and there in _may_stand(four)
    _stays(four, order)


@pytest.mark.parametrize("skipped, order", (("rekordbox", "52134"), ("account", "25134")))
def test_a_list_read_past_the_hours_ends_the_doubt_though_the_track_is_off(four, skipped, order):
    """5 taken off both sides again, no list with it would ever come."""
    _finished(four)
    _on_tidal(four, "2134")
    four.puts(*order, add=("5",))
    _adds_five(four)
    assert _may_stand(four)
    four.takes_off("rekordbox", "5")
    four.takes_off("account", "5")
    _hours_on(four, 7)
    four.right()
    _skipping(skipped)
    assert _may_stand(four) == []
    _hours_on(four, 31)
    _on_tidal(four, "4321")
    _twice(four)
    _settled_as(four, *"4321")


def _answered_later(pair: Twice, hours: float) -> None:
    """A sync planned now, rekordbox applied and Tidal skipped, its gates answered at ``hours``."""
    answers = {pair_cli.REKORDBOX_GATE: "apply", pair_cli.ACCOUNT_GATE: "skip"}
    code, said = drive([*VERB])
    _hours_on(pair, hours)
    while code == ExitCode.DECISION_REQUIRED:
        gate = said["cause"]["detail"]["gate"]
        exited(pair_decide([said["run_id"], gate, answers[gate], "--actor", "a-person"]))
        code, said = drive(["--run", said["run_id"], *VERB])
    assert code == ExitCode.OK


@pytest.mark.parametrize("order, there", (("52134", "54321"), ("25134", "45321")))
def test_a_list_read_within_the_hours_and_applied_past_them_ends_no_doubt(four, order, there):
    """The gates were answered six hours after an old list was planned from."""
    _finished(four)
    assert _five_goes_over(four, "2134", order) == there
    _hours_on(four, 1)
    four.right()
    four.provider.members[:] = ["t2", "t1", "t3", "t4"]
    _answered_later(four, 7)
    four.provider.members[:] = [f"t{one}" for one in there]
    _twice(four)
    _stays(four, order)


def test_a_track_asked_for_again_that_a_reading_before_the_moves_holds_ends_no_doubt(four):
    """5 last over an old list, Tidal read right with 5 there, then 5 alone asked again and moved over the old list."""
    _half_done(four)
    _five_lands_over(four, "1234")
    four.right()
    _skipping("account")
    really, sent = ["t4", "t2", "t1", "t3", "t5"], len(four.provider.moves)
    four.puts(*"51234")
    four.provider.members[:] = ["t1", "t2", "t3", "t4"]
    _adds_five(four)
    for (at,), to, _tag in four.provider.moves[sent:]:
        really.insert(to, really.pop(at))
    four.provider.members[:] = really
    assert _tidal(four) == "54213" in _may_stand(four) and four.pair().order_left.added == ()
    _twice(four)
    _stays(four, "51234")


@pytest.mark.parametrize("first, order, there", (("15234", "512346", "345216"), ("12345", "612345", "542136")))
def test_a_reading_from_before_the_moves_does_not_end_the_doubt_they_leave(four, first, order, there):
    """5 went over an old list, a sync that skipped Tidal read it right, then 6 over the old list again."""
    _half_done(four)
    if first == "12345":
        _five_lands_over(four, "1234")
    else:
        _five_goes_over(four, "1234", first)
    four.right()
    _skipping("account")
    assert _more_over_a_list_without_five(four, "1234", order) == there and there in _may_stand(four)
    _twice(four)  # Two readings agree on where Tidal stands first.
    _stays(four, order)


def _five_goes_there(pair: Twice) -> None:
    """The same sync over the right list: Tidal and rekordbox were both put to 2, 1, 3, 4, and 5 goes first."""
    _finished(pair)
    _on_tidal(pair, "2134")
    pair.puts(*"52134", add=("5",))
    _adds_five(pair)
    assert _tidal(pair) == "52134" and _may_stand(pair) == ["54321"]


@pytest.mark.parametrize("hours", (0, 7))
@pytest.mark.parametrize("last", ("43215", "43521", "24513", "35214"))
def test_an_order_made_on_tidal_once_a_track_was_added_and_moved_over_a_right_list_leads(four, last, hours):
    _five_goes_there(four)
    _hours_on(four, hours)
    _on_tidal(four, last)
    _twice(four)
    _settled_as(four, *last)


@pytest.mark.parametrize("hours", (0, 7))
@pytest.mark.parametrize("between", ("skipped", "whole"))
def test_once_a_list_shows_where_the_moves_left_tidal_the_order_in_doubt_is_a_persons(four, between, hours):
    _five_goes_there(four)
    four.right()
    _skipping("rekordbox") if between == "skipped" else exited(sync())
    _hours_on(four, hours)
    _on_tidal(four, "54321")
    _twice(four)
    _settled_as(four, *"54321")


@pytest.mark.parametrize("since", ("15234", "23415"))
def test_an_order_made_in_rekordbox_over_the_one_the_moves_made_leads(four, since):
    _finished(four)
    _five_goes_over(four, "2134", "52134")
    four.puts(*since)
    _stays(four, since)


def test_a_track_moved_on_tidal_over_the_order_the_moves_made_leads(four):
    _finished(four)
    assert _five_goes_over(four, "2134", "52134") == "54321"
    _on_tidal(four, "45321")
    _twice(four)
    _settled_as(four, *"45321")


def test_moves_sent_with_no_track_added_leave_no_order_in_doubt(four):
    """No list would end it."""
    _finished(four)
    _on_tidal(four, "2134")
    four.puts(*"1342")
    _twice_skipping(four)
    assert _tidal(four) == "1342" and _may_stand(four) == [] == list(four.pair().order_left.added)


def test_moves_sent_over_an_order_in_doubt_end_the_doubt(four):
    """Tidal is known to have left it, so put back there past the hours it is a person's."""
    _finished(four)
    assert _five_goes_over(four, "2134", "52134") == "54321"
    four.right()
    _skipping("rekordbox")
    assert _tidal(four) == "52134" and _may_stand(four) == []
    _hours_on(four, 7)
    _on_tidal(four, "54321")
    _twice(four)
    _settled_as(four, *"54321")
