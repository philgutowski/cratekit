"""R-3038: an order a person made leads the next sync though one since the snapshot skipped a side. D1 applies."""

from __future__ import annotations

import contextlib
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import pair_cli, pair_merge, pair_model, pair_plan, pair_write
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_outbound_failed_add_read_back import lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import VERB, LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_hidden_stop import _drops, _first_brought, _nothing_landed, _put_back
from tests.test_sync_pair_order import _reordered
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


def _stops_before_a_move(pair: Twice, *, rekordbox: str = "skip") -> None:
    """The connection dropped as its order began, its add landed, rekordbox skipped unless said."""
    with pair.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        failed(gated(rekordbox=rekordbox))


@contextlib.contextmanager
def _before_r3054(pair: Twice):
    """Syncs from before R-3054, which let rekordbox's order lead over a move only an unread track had made.

    What such a sync kept is still held for whoever ran one, and the next has to judge it.
    """
    with pair.monkeypatch.context() as before:
        before.setattr(pair_plan, "_unread_reordered", lambda *_args, **_said: False)
        yield


def _the_first_wrote_a_new_order(pair: Twice) -> None:
    pair.provider.members.append("t5")
    pair.puts("2", "3", "1", add=("3",))
    pair.stopped_by(lands=True, add=1)


@pytest.mark.parametrize("last", ("51234", "14253"))
def test_a_tidal_order_after_two_stops_leads_though_the_snapshots_own_tracks_kept_theirs(pair, last):
    """The second moves only 4, which the last stop alone knows it added."""
    _the_first_wrote_a_new_order(pair)
    pair.puts("2", "4", "3", "1", "5", add=("4",))
    _stops_before_a_move(pair)
    assert pair.held == ["2", "4", "3", "1", "5"]
    _on_tidal(pair, last)
    exited(sync())
    _settled_as(pair, *last)


def test_one_stop_alone_and_a_tidal_order_since_leads(pair):
    _the_first_wrote_a_new_order(pair)
    _on_tidal(pair, "5123")
    exited(sync())
    exited(sync())
    _settled_as(pair, *"5123")


# ── R-3044: one stop alone ────────────────────────────────────────────────────

LANDS = pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))
WRITES = pytest.mark.parametrize("rekordbox", ("apply", "skip"))


@WRITES
@pytest.mark.parametrize("side, last", (("account", "132"), ("account", "321"), ("rekordbox", "132"), ("rekordbox", "123")))
def test_one_stop_alone_before_a_move_and_an_order_made_since_leads(pair, rekordbox, side, last):
    """The card's first: 2, 3, 1 was owed to Tidal, which still stands as 1, 2, 3."""
    pair.puts("2", "3", "1", add=("3",))
    _stops_before_a_move(pair, rekordbox=rekordbox)
    assert pair.provider.members == ["t1", "t2", "t3"]
    _reorders(pair, side, last)
    exited(sync())
    _settled_as(pair, *last)


@LANDS
@WRITES
@pytest.mark.parametrize("side, last", (("rekordbox", "4321"), ("rekordbox", "4123"), ("account", "4321"), ("account", "3214")))
@pytest.mark.parametrize("wrote", ("1324", "1342"), ids=("no-order-owed", "order-owed"))
def test_one_stop_alone_at_its_add_and_an_order_made_since_leads(three, lands, rekordbox, side, last, wrote):
    """The card's second: Tidal's 1, 3, 2 went into rekordbox, and the add of 4 there stopped."""
    _on_tidal(three, "132")
    three.puts(*("1243" if wrote == "1324" else "1234"), add=("4",))
    three.stopped_by(lands=lands, rekordbox=rekordbox, add=1)
    if rekordbox == "apply":
        assert three.held == list(wrote)
    if side == "account" and not lands:
        last = last.replace("4", "")
    _reorders(three, side, last)
    three.right()
    exited(sync())
    exited(sync())
    assert "".join(one for one in three.held if one in last) == last
    assert three.provider.members == [f"t{one}" for one in three.held]


@LANDS
@WRITES
@pytest.mark.parametrize("owed", ("rekordbox", "account"))
def test_one_stop_alone_and_neither_side_reordered_since_is_finished_in_its_own_order(three, lands, rekordbox, owed):
    if owed == "account":
        _on_tidal(three, "321")
    three.puts(*("1423" if owed == "rekordbox" else "1243"), add=("4",))
    three.stopped_by(lands=lands, rekordbox=rekordbox, add=1)
    three.right()
    exited(sync())
    exited(sync())
    three_held = [one for one in three.held if one != "4"]
    assert three_held == list("123" if owed == "rekordbox" else "321")
    assert three.provider.members == [f"t{one}" for one in three.held]
    if owed == "rekordbox":
        _settled_as(three, "1", "4", "2", "3")


@WRITES
@pytest.mark.parametrize("then", ("321", "231"))
def test_both_sides_reordered_since_one_stop_alone_the_account_leads(three, rekordbox, then):
    three.puts("1", "3", "2")
    _stops_before_a_move(three, rekordbox=rekordbox)
    three.puts(*then)
    _on_tidal(three, "213")
    exited(sync())
    _settled_as(three, "2", "1", "3")


def test_tidal_put_by_hand_in_the_order_a_stop_owed_is_no_change_over_a_later_one_in_rekordbox(three):
    """As it was: Tidal stands where the stopped order was taking it."""
    three.puts("1", "3", "2")
    _stops_before_a_move(three, rekordbox="apply")
    _on_tidal(three, "132")
    three.puts("3", "2", "1")
    exited(sync())
    _settled_as(three, "3", "2", "1")


def test_tidal_put_last_in_the_order_a_stop_that_skipped_rekordbox_owed_leads(three):
    """Rekordbox was never written, so both sides were reordered since and Tidal leads as it did."""
    three.puts("1", "3", "2")
    _stops_before_a_move(three, rekordbox="skip")
    three.puts("3", "2", "1")
    _on_tidal(three, "132")
    exited(sync())
    _settled_as(three, "1", "3", "2")


@WRITES
def test_tidal_put_by_hand_in_the_order_a_stop_owed_leads_where_it_puts_the_added_track_elsewhere(three, rekordbox):
    """Whether 4 landed was not known, so nothing the stop kept says where Tidal had it."""
    three.puts("3", "4", "2", "1", add=("4",))
    three.stopped_by(lands=True, rekordbox=rekordbox, add=1)
    _on_tidal(three, "3214")
    exited(sync())
    _settled_as(three, "3", "2", "1", "4")


@pytest.mark.parametrize("side", SIDES)
def test_an_order_made_since_a_stop_at_the_queue_leads(three, side):
    """Rekordbox is written, and the run stops before Tidal is asked anything."""
    _on_tidal(three, "132")

    _stops_at_the_queue(three)
    assert three.held == ["1", "3", "2"]
    _reorders(three, side, "321")
    three.right()
    exited(sync())
    _settled_as(three, "3", "2", "1")


def test_only_the_track_a_stop_added_moved_on_tidal_leads_though_no_order_was_owed(three, monkeypatch):
    """Rekordbox led the sync before, so with nothing of where 4 was left the move is undone."""
    three.puts("2", "1", "3")
    _skipping("rekordbox")
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    three.puts("2", "1", "3", "4", "5", add=("4", "5"))
    three.stopped_by(lands=False, add=2)
    assert _left(three) == ("2134", "21345", "rekordbox")
    _on_tidal(three, "4213")
    exited(sync())
    exited(sync())
    assert [one for one in three.held if one != "5"] == ["4", "2", "1", "3"]
    assert three.provider.members == [f"t{one}" for one in three.held]


@pytest.mark.parametrize("skip_first", (False, True))
@WRITES
def test_a_stopped_run_continued_and_stopped_again_still_owes_its_order(three, rekordbox, skip_first):
    """What the continue would keep is later than the run's own record of its order."""
    if skip_first:
        three.puts("2", "1", "3")
        _skipping("rekordbox")
    order = ("2", "4", "1", "3") if skip_first else ("1", "4", "2", "3")
    three.puts(*order, add=("4",))
    run_id = three.stopped_by(lands=False, rekordbox=rekordbox, add=1)
    three.right()
    three.provider.fails(lost, lands=True, add=1)
    failed(drive(["--run", run_id, *VERB]))
    three.right()
    exited(sync())
    _settled_as(three, *order)


@WRITES
def test_a_stopped_run_continued_and_stopped_again_still_owes_tidals_order(three, rekordbox):
    _on_tidal(three, "321")
    three.puts("1", "2", "3", "4", add=("4",))
    run_id = three.stopped_by(lands=False, rekordbox=rekordbox, add=1)
    three.right()
    three.provider.fails(lost, lands=True, add=1)
    failed(drive(["--run", run_id, *VERB]))
    three.right()
    exited(sync())
    _settled_as(three, "3", "4", "2", "1")


@pytest.mark.parametrize("last", (None, "1423", "3214"), ids=("neither", "rekordbox", "rekordbox-again"))
def test_a_track_added_back_on_tidal_after_two_stops_is_no_reorder_of_it(pair, last):
    """5 comes back last there, which is where Tidal puts an added track and no order a person made."""
    _first_brought(pair)
    _nothing_landed(pair)
    _put_back(pair, "5", datetime.now(UTC))
    if last is not None:
        pair.puts(*last)
    pair.right()
    for _ in range(2):
        exited(sync())
    assert "".join(one for one in pair.held if one != "5") == (last or "1432")
    assert pair.provider.members == [f"t{one}" for one in pair.held]


@pytest.mark.parametrize("since", ("stopped", "skipped"))
@pytest.mark.parametrize("last", ("5132", "1532"))
def test_a_track_added_back_on_tidal_and_moved_there_after_a_later_sync_leads(pair, since, last):
    """Its date is from before that sync, which kept where it stood then, so it leads one in rekordbox too."""
    _first_brought(pair)
    _put_back(pair, "5", datetime.now(UTC))
    pair.right()
    if since == "stopped":
        _nothing_landed(pair)
        last = last.replace("32", "23")
    else:
        _skipping("rekordbox")
    assert pair.provider.members[-1] == "t5"
    pair.puts(*("2143" if since == "stopped" else "231"))
    _on_tidal(pair, last)
    exited(sync())
    exited(sync())
    assert "".join(one for one in pair.held if one != "4") == last
    assert pair.provider.members == [f"t{one}" for one in pair.held]


@pytest.mark.parametrize("first", ("5123", "1523"))
def test_a_track_added_back_on_tidal_and_moved_last_after_a_later_stop_leads(pair, first):
    """That stop kept 5 before the rest, so 5 last since is a move and no place Tidal gave an add."""
    _first_brought(pair)
    _put_back(pair, "5", datetime.now(UTC))
    _on_tidal(pair, first)
    pair.right()
    _nothing_landed(pair)
    pair.puts(*"2143")
    _on_tidal(pair, "1235")
    exited(sync())
    exited(sync())
    assert "".join(one for one in pair.held if one != "4") == "1235"
    assert pair.provider.members == [f"t{one}" for one in pair.held]


@pytest.mark.parametrize("later", ("stopped", "skipped"))
def test_a_track_added_back_on_tidal_and_put_first_there_leads_alone(pair, later):
    """An add goes last, so one standing before an older track was moved by a person."""
    _first_brought(pair)
    pair.puts("3", "2", "5", "1")
    _stops_before_a_move(pair, rekordbox="apply" if later == "stopped" else "skip")
    pair.right()
    if later == "stopped":
        pair.puts("3", "4", "2", "5", "1", add=("4",))
        pair.stopped_by(lands=False, rekordbox="skip", add=1)
    else:
        _skipping("account")
    pair.right()
    pair.takes_off("account", "2")
    pair.provider.members.insert(0, "t2")
    pair.world.dates["t2"] = datetime.now(UTC)
    before = list(pair.provider.members)
    for _ in range(2):
        pair.right()
        exited(sync())
    assert [one for one in pair.provider.members if one in before] == before
    assert pair.provider.members == [f"t{one}" for one in pair.held]


def test_a_track_added_back_on_tidal_and_moved_there_leads_over_a_rekordbox_order(pair):
    _first_brought(pair)
    _put_back(pair, "5", datetime.now(UTC))
    pair.puts("2", "3", "1")
    _on_tidal(pair, "1523")
    exited(sync())
    _settled_as(pair, "1", "5", "2", "3")


def test_a_track_added_back_on_tidal_and_moved_before_the_stops_own_add_leads(pair):
    """The kept order never held 4, and 5 before it was moved all the same."""
    _first_brought(pair)
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    _put_back(pair, "5", datetime.now(UTC))
    pair.puts("3", "4", "2", "1")
    _on_tidal(pair, "12354")
    exited(sync())
    _settled_as(pair, *"12354")


def test_a_track_added_back_on_tidal_after_a_skipped_sync_alone_still_reads_as_a_reorder(pair):
    """As it was with no stop, which R-3044 leaves alone."""
    pair.world.dates["t2"] = datetime.now(UTC) - timedelta(hours=2)
    pair.puts("1", "2", "3", add=("3",))
    exited(sync())
    pair.puts("2", "1", "3")
    _skipping("rekordbox")
    assert pair.provider.members == ["t2", "t1", "t3"]
    pair.takes_off("account", "2")
    pair.provider.members.append("t2")
    pair.world.dates["t2"] = datetime.now(UTC)
    pair.puts("3", "2", "1")
    exited(sync())
    _settled_as(pair, "1", "3", "2")


def test_the_store_keeps_what_a_stop_left_until_a_whole_sync(three):
    _on_tidal(three, "132")
    three.puts("1", "2", "4", "3", add=("4",))
    three.stopped_by(lands=False, add=1)
    assert _left(three) == ("132", "1324", "account")
    base = three.pair()
    assert [one[1:] for one in base.account] == ["1", "2", "3"], "a stop moved the bases"
    assert [one.content_id for one in base.rekordbox] == ["1", "2", "3"]
    three.right()
    exited(sync())
    assert _left(three) is None
    _settled_as(three, "1", "3", "2", "4")


def test_a_pair_put_back_after_a_stop_at_its_first_request_asks_no_gate_for_what_it_kept(three):
    """What the stop kept says no more than the snapshot, so the pair waits as R-3035 has it."""
    three.puts("1", "2", "3", "4", add=("4",))
    three.stopped_by(lands=False, add=1)
    assert _left(three) == ("123", "1234", "account")
    three.takes_off("rekordbox", "4")
    three.right()
    done = exited(sync())
    (said,) = [one["message"] for one in done["warnings"] if one["code"] == pair_model.NOTHING]
    assert said.startswith("1 pair(s) are pending"), "a gate was asked"


def test_a_pair_whose_tidal_order_is_never_written_keeps_nothing_at_a_stop(world, monkeypatch):
    rekordbox, account_id = _paired_at_the_root(world)
    world.rekordbox_add(rekordbox, "4")
    with monkeypatch.context() as dropped:
        dropped.setattr(world.account, "add_tracks", _drops)
        failed(sync())
    assert pairs.PairStore(world.cfg).get(account_id).order_left is None


def test_a_whole_sync_with_a_track_withheld_keeps_nothing_after_it(three, monkeypatch):
    """It neither stopped nor skipped a side, so the snapshot judges as it did."""
    three.puts("1", "3", "2", "4", add=("4",))
    three.provider.members.remove("t3")
    with monkeypatch.context() as patched:
        patched.setattr(LivePlaylist, "num_tracks", property(lambda one: len(three.provider.members) + 1))
        exited(sync())
    assert three.provider.members == ["t1", "t2", "t4"] and list(three.base()) == ["t1", "t2", "t3"]
    assert _left(three) is None


# ── what is kept, and when it is not ─────────────────────────────────────────


def _left(pair: Twice) -> tuple[str, str, str] | None:
    kept = pair.pair().order_left
    return kept and ("".join(one[1:] for one in kept.account), "".join(kept.rekordbox), kept.leader)


def test_what_each_side_was_left_in_is_kept_until_a_whole_sync(three):
    three.puts("1", "3", "2")
    _skipping("account")
    assert _left(three) == ("123", "132", "rekordbox")
    three.right()
    _skipping("rekordbox")
    assert _left(three) == ("132", "132", "rekordbox")
    _on_tidal(three, "321")
    _skipping("rekordbox")
    assert _left(three) == ("321", "132", "account")
    base = three.pair()
    assert [one[1:] for one in base.account] == ["1", "2", "3"], "a skipped sync moved the bases"
    assert [one.content_id for one in base.rekordbox] == ["1", "2", "3"]
    exited(sync())
    assert _left(three) is None
    _settled_as(three, "3", "2", "1")


def test_a_whole_sync_keeps_no_order(pair):
    pair.puts("1", "3", "2", add=("3",))
    exited(sync())
    assert _left(pair) is None


def test_an_order_a_stopped_write_put_in_rekordbox_is_not_read_as_a_persons(three):
    """It wrote Tidal's order there and stopped at its add, no order owed, so its own record says none."""
    three.puts("1", "3", "2")
    _skipping("rekordbox")
    _on_tidal(three, "213")
    three.puts("1", "3", "4", "2", add=("4",))
    three.stopped_by(lands=False, add=1)
    assert three.held == ["2", "1", "3", "4"]
    _on_tidal(three, "132")
    exited(sync())
    _settled_as(three, "1", "3", "4", "2")


@pytest.mark.parametrize("lands", (True, False))
def test_a_stop_after_the_skipped_sync_is_what_a_later_tidal_order_is_judged_by(three, lands):
    """4, which that stop asked for, is all the person moved, so what the skipped sync left says nothing of it."""
    three.puts("1", "3", "2")
    _skipping("rekordbox")
    three.provider.members.append("t5")
    three.puts("2", "4", "3", "1", add=("4",))
    three.stopped_by(lands=lands, add=1)
    _on_tidal(three, "51432" if lands else "5132")
    exited(sync())
    exited(sync())
    assert [one for one in three.held if one != "4"] == ["5", "1", "3", "2"]
    assert three.provider.members == [f"t{one}" for one in three.held]


@pytest.mark.parametrize("last", ("1432", "1423"))
def test_only_the_track_the_last_stop_added_moved_on_tidal_leads(three, last):
    """Neither the skipped sync's order nor the snapshot's knows 4, and each stands as one of them had it."""
    three.puts("1", "3", "2")
    _skipping("rekordbox")
    three.puts("2", "4", "3", "1", add=("4",))
    _stops_before_a_move(three)
    _on_tidal(three, last)
    exited(sync())
    _settled_as(three, *last)


def test_rekordbox_put_back_to_where_a_stop_had_it_leads_after_a_sync_reordered_it(three):
    """That sync finished the stopped order in rekordbox, its Tidal side skipped."""
    _on_tidal(three, "132")
    three.puts("1", "4", "2", "3", add=("4",))
    _stops_before_a_move(three)
    three.right()
    _skipping("account")
    assert three.held == ["1", "4", "3", "2"]
    three.right()
    three.puts("1", "4", "2", "3")
    exited(sync())
    _settled_as(three, "1", "4", "2", "3")


@pytest.mark.parametrize("side, last", (("account", "13524"), ("rekordbox", "34251"), ("both", "13524")))
def test_a_sync_that_skipped_tidal_after_a_stop_is_what_a_later_order_is_judged_by(pair, side, last):
    """That sync ends no stop, and 1, 3, 5, 2, 4 is an order the stopped one's moves would have passed."""
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    _on_tidal(pair, "1324")
    pair.puts("3", "4", "2", "5", "1", add=("5",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    _on_tidal(pair, "25143")
    _skipping("account")
    assert pair.held == list("25143")
    if side != "account":
        pair.puts(*(last if side == "rekordbox" else "35241"))
    if side != "rekordbox":
        _on_tidal(pair, last)
    pair.right()
    exited(sync())
    _settled_as(pair, *last)


@pytest.mark.parametrize("skipped", SIDES)
def test_a_whole_sync_over_two_sides_put_back_ends_what_a_skipped_one_kept(three, skipped):
    """Both stand as the snapshot says again, so nothing but the kept order is left to record."""
    _on_tidal(three, "132")
    _skipping(skipped)
    _on_tidal(three, "123")
    three.puts("1", "2", "3")
    exited(sync())
    assert _left(three) is None
    three.puts("3", "2", "1")
    exited(sync())
    _settled_as(three, "3", "2", "1")


def _a_stop_then_a_tidal_order_a_skipped_sync_took(pair: Twice, *, skipped: str = "account") -> None:
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    pair.puts("1", "2", "4", "3")
    _stops_before_a_move(pair, rekordbox="apply")
    _on_tidal(pair, "2134")
    _skipping(skipped)
    pair.right()


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("off", SIDES)
def test_a_stopped_order_a_later_sync_moved_past_never_comes_back(pair, skipped, off):
    """2 taken off leaves the rest standing on Tidal as the stopped write began."""
    _a_stop_then_a_tidal_order_a_skipped_sync_took(pair, skipped=skipped)
    pair.takes_off(off, "2")
    if off == "rekordbox":
        _skipping("rekordbox")
        pair.right()
    exited(sync())
    _settled_as(pair, "1", "3", "4")


def test_tidal_put_back_to_where_a_stopped_order_began_leads(pair):
    _a_stop_then_a_tidal_order_a_skipped_sync_took(pair)
    _on_tidal(pair, "1234")
    _skipping("account")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2", "3", "4")


def test_the_warning_of_a_stop_a_later_sync_moved_past_says_the_side_that_leads(pair):
    _a_stop_then_a_tidal_order_a_skipped_sync_took(pair)
    pair.puts("4", "3", "2", "1")
    said = " ".join(one["message"] for one in exited(sync())["warnings"])
    assert pair.held == ["4", "3", "2", "1"]
    assert "each side's order is read against the one that sync left it in; order follows rekordbox" in said
    assert "so the account's order leads" not in said


@pytest.mark.parametrize("skipped", SIDES)
def test_a_track_unread_at_the_skipped_sync_and_moved_since_leads(three, skipped):
    three.puts("1", "3", "2")
    three.world.unreadable = {"t3"}
    _skipping(skipped)
    three.world.unreadable = set()
    assert _left(three)[0] == "123"
    _on_tidal(three, "312")
    exited(sync())
    _settled_as(three, "3", "1", "2")


@pytest.mark.parametrize("skipped", SIDES)
def test_a_track_withheld_at_the_skipped_sync_and_moved_since_leads(three, monkeypatch, skipped):
    """An add beside it is what that sync has to write, no order going to a list served short."""
    if skipped == "rekordbox":
        three.puts("1", "3", "2", "4", add=("4",))
    else:
        three.puts("1", "3", "2")
        three.provider.members.append("t4")
    three.provider.members.remove("t3")
    with monkeypatch.context() as patched:
        patched.setattr(LivePlaylist, "num_tracks", property(lambda one: len(three.provider.members) + 1))
        _skipping(skipped)
    assert _left(three)[0] == "1234"
    assert three.provider.members == ["t1", "t2", "t4"]
    three.provider.members[:] = ["t3", "t1", "t2", "t4"]
    exited(sync())
    _settled_as(three, "3", "1", "2", "4")


def _said_moved(pair: Twice, *, leading: bool = False) -> list[tuple[str, str, str]]:
    """Each order a track not read was last known in, those tracks, and which of them had been moved.

    ``leading`` is of the ones whose move may still lead (R-3108), else of all that rows are placed by.
    """
    left = pair.pair().order_left
    return [
        tuple("".join(one[1:] for one in said) for said in (unseen.account, unseen.tracks, unseen.moved))
        for unseen in (left.may_lead if leading else left.unseen)
    ]


@pytest.fixture
def four(pair) -> Twice:
    """The pair synced whole as 1, 2, 3, 4."""
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    return pair


def _served_short(pair: Twice, hidden: str, track: str = "3"):
    """Track 3 listed with no title and artist, or not listed though counted, until undone."""
    if hidden == "unread":
        pair.world.unreadable = {f"t{track}"}
    else:
        pair.provider.members.remove(f"t{track}")
        pair.monkeypatch.setattr(
            LivePlaylist, "num_tracks", property(lambda one: len(pair.provider.members) + 1)
        )


def _served_whole(pair: Twice, order: str) -> None:
    pair.world.unreadable = set()
    pair.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: pair.provider.declared))
    pair.provider.members[:] = [f"t{one}" for one in order]


@pytest.mark.parametrize("track, moved", (("3", "3124"), ("4", "4123"), ("3", "1243")))
def test_an_order_made_after_a_sync_counted_a_move_leads_once_the_track_reads(four, track, moved):
    """R-3108. The first skipped sync took the move as Tidal's order, so the rekordbox order made since is the later."""
    _served_short(four, "unread", track)
    _on(four, moved)
    _skipping("rekordbox")
    four.right()
    four.puts("2", "1", "3", "4")
    _skipping("rekordbox")
    assert _said_moved(four) == [("1234", track, track)]
    assert _said_moved(four, leading=True) == []
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, *"2134")


@pytest.mark.parametrize("hidden", ("unread", "withheld"))
def test_a_move_of_a_track_not_read_at_two_skipped_syncs_leads(four, hidden):
    _served_short(four, hidden)
    four.provider.members[:] = ["t2", "t1", "t3", "t4"] if hidden == "unread" else ["t2", "t1", "t4"]
    _skipping("account")
    # LISTED BESIDE THE REST IT IS KNOWN UNMOVED; not listed, nothing says so.
    assert _said_moved(four) == ([] if hidden == "unread" else [("1234", "3", "")])
    four.puts("4", "1", "2", "3")
    _skipping("account")
    _served_whole(four, "3214")
    exited(sync())
    _settled_as(four, "3", "2", "1", "4")


def test_a_track_unread_and_never_moved_is_no_change_of_tidals_once_it_reads(four):
    _served_short(four, "unread")
    _on_tidal(four, "2134")
    _skipping("account")
    four.puts("4", "1", "2", "3")
    _skipping("account")
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "4", "1", "2", "3")


def test_a_kept_order_says_an_unread_track_moved_before_the_next_skipped_sync(four):
    four.puts("2", "1", "3", "4")
    _skipping("rekordbox")
    assert _left(four)[0] == "2134"
    _served_short(four, "unread")
    _on_tidal(four, "3214")
    _skipping("rekordbox")
    assert _said_moved(four) == [("2134", "3", "3")]
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "3", "2", "1", "4")


def test_the_order_from_before_a_skipped_sync_served_again_is_not_brought_into_rekordbox(three):
    three.puts("1", "3", "2")
    _skipping("rekordbox")
    three.provider.old = ["t1", "t2", "t3"]
    assert pair_cli.LEFT_OUT in {one["code"] for one in exited(sync())["warnings"]}
    assert three.held == ["1", "3", "2"]
    three.right()
    exited(sync())
    _settled_as(three, "1", "3", "2")


def test_a_pair_whose_tidal_order_is_never_written_is_read_as_it_was(world, monkeypatch):
    """R-1414 and R-1415 are its own: after a Tidal reorder, Tidal still leads over a later one in rekordbox."""
    rekordbox, account_id = _paired_at_the_root(world)
    world.account.playlists[account_id][:] = ["t1", "t3", "t2"]
    exited(gated(rekordbox="skip"))
    _reordered(world, rekordbox, "3", "2", "1")
    exited(sync())
    assert world.held(rekordbox) == ["1", "3", "2"]


def _paired_at_the_root(world) -> tuple[str, str]:
    rekordbox = world.playlist("Opener", "1", "2", "3")
    exited(sync())
    account_id = world.titled("Playlists Opener")
    assert world.account.playlists[account_id] == ["t1", "t2", "t3"]
    return rekordbox, account_id


def test_a_kept_order_reads_back_and_one_that_is_not_one_refuses(three):
    three.puts("1", "3", "2")
    _skipping("rekordbox")
    kept = three.pair().order_left
    store = pairs.PairStore(three.world.cfg)
    document = json.loads(store.path.read_text())
    held = document["pairs"][three.account_id]
    assert kept is not None and held["order_left"] == kept.to_json()
    for field, wrong in (
        ("account", ["t1", ""]), ("rekordbox", "132"), ("leader", "both"), ("at", ""), ("finishing", 1), ("stops_alone", "no")
    ):
        said = {**held, "order_left": {**kept.to_json(), field: wrong}}
        store.path.write_text(json.dumps({**document, "pairs": {three.account_id: said}}))
        with pytest.raises(CratekitError) as refused:
            store.get(three.account_id)
        assert refused.value.cause.reason == "sync-pair-store-unusable"
    unseen = {"account": ["t1", "t2", "t3"], "tracks": ["t1", "t3"], "moved": ["t3"]}
    for wrong in (unseen, [unseen["tracks"]], [{**unseen, "account": ["t1"]}], [{**unseen, "tracks": ["t1"]}],
                  [{**unseen, "moved": [3]}], [{"account": ["t1"], "tracks": ["t1"]}], [{**unseen, "by_stop": "no"}]):
        said = {**held, "order_left": {**kept.to_json(), "unseen": wrong}}
        store.path.write_text(json.dumps({**document, "pairs": {three.account_id: said}}))
        with pytest.raises(CratekitError) as refused:
            store.get(three.account_id)
        assert refused.value.cause.reason == "sync-pair-store-unusable"
    said = {**held, "order_left": {**kept.to_json(), "unseen": [unseen]}}
    store.path.write_text(json.dumps({**document, "pairs": {three.account_id: said}}))
    assert three.pair().order_left.unseen == (pairs.Unseen(("t1", "t2", "t3"), ("t1", "t3"), ("t3",)),)
    assert three.pair().order_left.to_json() == said["order_left"]
    # R-3108. ONE THAT SAYS NOTHING OF WHICH MAY LEAD was kept before that was, so all of them may.
    assert three.pair().order_left.may_lead == three.pair().order_left.unseen
    for wrong in ("t3", [{**unseen, "tracks": ["t9"]}]):
        store.path.write_text(json.dumps({**document, "pairs": {
            three.account_id: {**said, "order_left": {**said["order_left"], "leading": wrong}}
        }}))
        with pytest.raises(CratekitError) as refused:
            store.get(three.account_id)
        assert refused.value.cause.reason == "sync-pair-store-unusable"
    for leading in ([], [{"account": ["t2", "t1"], "tracks": ["t1"], "moved": []}]):
        said["order_left"]["leading"] = leading
        store.path.write_text(json.dumps({**document, "pairs": {three.account_id: said}}))
        assert [one.to_json() for one in three.pair().order_left.may_lead] == leading
        assert three.pair().order_left.to_json() == said["order_left"]
    del said["order_left"]["leading"]
    # R-3096. NOR IS ONE that does not say so read as told from where a stop left it.
    unseen["by_stop"] = True
    store.path.write_text(json.dumps({**document, "pairs": {three.account_id: said}}))
    assert three.pair().order_left.unseen[0].by_stop and three.pair().order_left.to_json() == said["order_left"]
    # R-3044. ONE THAT SAYS NOTHING OF IT was kept before a stop kept any.
    assert not three.pair().order_left.stops_alone
    said["order_left"]["stops_alone"] = True
    store.path.write_text(json.dumps({**document, "pairs": {three.account_id: said}}))
    assert three.pair().order_left.stops_alone and three.pair().order_left.to_json() == said["order_left"]
    # ONE FROM BEFORE THIS WAS KEPT is judged by the snapshot, as it was.
    del held["order_left"]
    store.path.write_text(json.dumps(document))
    assert three.pair().order_left is None


@pytest.mark.parametrize("side", SIDES)
def test_a_pair_waiting_for_its_own_add_lets_go_of_a_kept_order_once_and_the_next_order_leads(pair, side):
    """R-3035's wait records nothing, so an order kept from before both sides were put back goes beside it."""
    pair.puts("2", "1", "3", add=("3",))
    _on_tidal(pair, "21")
    pair.stopped_by(lands=False, add=1)
    assert _left(pair)[:2] == ("21", "213")
    pair.takes_off("rekordbox", "3")
    pair.puts("1", "2")
    _on_tidal(pair, "12")
    pair.right()
    for again in (False, True):
        done = exited(sync())
        assert done["data"]["totals"]["pending"] == [pair.account_id]
        assert _left(pair)[:2] == ("12", "12")
        (said,) = [one["message"] for one in done["warnings"] if one["code"] == pair_model.NOTHING]
        assert said.startswith("1 pair(s) are pending" if again else "0 pair(s) synced on rekordbox"), "a gate was asked"
    _reorders(pair, side, "21")
    exited(sync())
    _settled_as(pair, "2", "1")


def _asked_a_gate(pair: Twice) -> bool:
    """Whether the next sync, each side as its snapshot says, asks a gate all the same."""
    pair.right()
    said = [one["message"] for one in exited(sync())["warnings"]]
    return not any(one.startswith(("every pair is already", "1 pair(s) are pending")) for one in said)


def _stops_at_the_queue(pair: Twice) -> None:
    def unwritable(*_args, **_kwargs):
        raise OSError("the job store could not be written")

    with pair.monkeypatch.context() as patched:
        patched.setattr(pair_write, "_queue", unwritable)
        failed(sync())


def test_a_pair_put_back_over_an_order_only_rekordbox_was_left_in_records_that_once(three):
    three.puts("1", "3", "2")
    _stops_at_the_queue(three)
    assert _left(three) == ("123", "132", "rekordbox")
    three.puts("1", "2", "3")
    assert _asked_a_gate(three) and _left(three) is None
    assert not _asked_a_gate(three)


def test_a_pair_put_back_over_a_kept_order_that_lacks_a_track_records_that_once(three):
    three.takes_off("account", "2")
    three.puts("1", "2", "3", "4", add=("4",))
    three.stopped_by(lands=False, rekordbox="skip", add=1)
    assert _left(three)[0] == "13"
    three.takes_off("rekordbox", "4")
    _served_whole(three, "123")
    assert _asked_a_gate(three) and _left(three)[0] == "123"
    assert not _asked_a_gate(three)


def _stops_adding(pair: Twice) -> None:
    """A sync stopped at its add of 5, which did not land, the row then taken off."""
    pair.puts("1", "2", "3", "5", add=("5",))
    pair.stopped_by(lands=False, add=1)
    pair.takes_off("rekordbox", "5")
    pair.right()


@pytest.mark.parametrize("stop", ("none", "before", "after"))
def test_an_order_a_skipped_sync_kept_is_recorded_though_it_says_no_more_than_the_snapshot(three, stop):
    """That sync finished, so what it left is still to record, a stop before it or after it as well."""
    if stop == "before":
        _stops_adding(three)
        assert three.pair().order_left.stops_alone
    three.puts("1", "2", "3", "4", add=("4",))
    _skipping("rekordbox")
    assert not three.pair().order_left.stops_alone
    for side in SIDES:
        three.takes_off(side, "4")
    three.right()
    _skipping("rekordbox")
    if stop == "after":
        _stops_adding(three)
    assert _left(three)[0] == "123" and not three.pair().order_left.stops_alone
    assert _asked_a_gate(three) and _left(three) is None
    assert not _asked_a_gate(three)


@LANDS
@pytest.mark.parametrize("side, last", (("rekordbox", "321"), ("account", "3214")))
def test_an_order_leads_once_a_sync_found_both_sides_put_back_after_a_stop(three, lands, side, last):
    """The stop kept 4 second on Tidal; both sides drop it, and it comes back there last."""
    three.provider.members.insert(1, "t4")
    three.puts("1", "2", "3", "5", add=("5",))
    three.stopped_by(lands=lands, add=1)
    three.takes_off("rekordbox", "4")
    three.takes_off("rekordbox", "5")
    three.provider.members[:] = ["t1", "t2", "t3"]
    three.right()
    exited(sync())
    three.provider.members.append("t4")
    _reorders(three, side, last)
    exited(sync())
    assert [one for one in three.held if one != "4"] == ["3", "2", "1"]
    assert three.provider.members == [f"t{one}" for one in three.held]


def test_a_stop_before_a_sync_served_short_is_still_what_judges(three, monkeypatch):
    _on_tidal(three, "132")
    three.puts("1", "2", "4", "3", add=("4",))
    three.stopped_by(lands=False, add=1)
    three.right()
    three.provider.members.remove("t3")
    with monkeypatch.context() as patched:
        patched.setattr(LivePlaylist, "num_tracks", property(lambda one: len(three.provider.members) + 1))
        exited(sync())
    assert _left(three)[1] == "1324"
    _served_whole(three, "1324")
    three.puts("4", "3", "2", "1")
    exited(sync())
    _settled_as(three, "4", "3", "2", "1")


def test_a_pair_served_short_asks_no_gate_for_an_order_that_says_no_more_than_the_snapshot(three, monkeypatch):
    three.puts("1", "2", "3", "4", add=("4",))
    three.stopped_by(lands=False, add=1)
    three.takes_off("rekordbox", "4")
    three.right()
    three.provider.members.remove("t3")
    monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: len(three.provider.members) + 1))
    assert not _asked_a_gate(three)


def test_an_order_owed_beside_an_add_part_landed_is_said_to_be_the_stopped_ones(three, monkeypatch):
    """What landed is kept only where no order is owed, or it would read as a sync since the stop."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    three.puts("4", "3", "2", "1", "5", add=("4", "5"))
    three.stopped_by(lands=False, add=2)
    three.right()
    said = " ".join(one["message"] for one in exited(sync())["warnings"])
    assert "or stopped, so each side's" not in said and "order follows rekordbox" in said
    exited(sync())
    _settled_as(three, "4", "3", "2", "1", "5")


def _unread_at_one_stop(four: Twice, rekordbox: str) -> None:
    """3 moved first while Tidal does not name it, 2 put before 1 in rekordbox, and that sync stopped."""
    _served_short(four, "unread")
    four.puts("2", "1", "3", "4")
    _on_tidal(four, "3124")
    with _before_r3054(four):
        _stops_before_a_move(four, rekordbox=rekordbox)
    assert _said_moved(four) == [("1234", "3", "3")]


@WRITES
@pytest.mark.parametrize("last", ("2134", "4213"), ids=("neither", "rekordbox"))
def test_a_track_moved_unread_and_put_back_after_one_stop_alone_is_no_reorder(four, rekordbox, last):
    """Among the tracks that stop read, Tidal stands as it began. The stop is one a sync from before R-3054 left."""
    _unread_at_one_stop(four, rekordbox)
    four.world.unreadable = set()
    _on_tidal(four, "1234")
    four.puts(*last)
    exited(sync())
    _settled_as(four, *last)


@WRITES
def test_a_tidal_order_after_one_stop_alone_leads_though_a_track_was_not_read_at_it(four, rekordbox):
    """The stop is one a sync from before R-3054 left."""
    _unread_at_one_stop(four, rekordbox)
    four.world.unreadable = set()
    _on_tidal(four, "1423")
    four.puts("4", "2", "1", "3")
    exited(sync())
    _settled_as(four, "1", "4", "2", "3")


@WRITES
@pytest.mark.parametrize("last", ("4213", "1243"), ids=("neither", "rekordbox"))
def test_a_track_added_back_on_tidal_after_one_stop_alone_is_no_reorder_of_it(pair, rekordbox, last):
    """The order that stop owed Tidal, or one made in rekordbox since, still leads the rest."""
    pair.world.dates["t2"] = datetime.now(UTC) - timedelta(hours=2)
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    pair.puts("4", "2", "1", "3")
    _stops_before_a_move(pair, rekordbox=rekordbox)
    _put_back(pair, "2", datetime.now(UTC))
    assert pair.provider.members == ["t1", "t3", "t4", "t2"]
    pair.puts(*last)
    exited(sync())
    exited(sync())
    assert [one for one in pair.held if one != "2"] == [one for one in last if one != "2"]
    assert pair.provider.members == [f"t{one}" for one in pair.held]


def test_a_track_added_back_on_tidal_is_no_place_one_not_read_was_moved_past(pair):
    """3 reads again where it stood; 2 went last as an add does, and nobody moved 3 past it.

    The stop is one a sync from before R-3054 left.
    """
    pair.world.dates["t2"] = datetime.now(UTC) - timedelta(hours=2)
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    _served_short(pair, "unread")
    _on_tidal(pair, "3124")
    pair.puts("2", "1", "3", "4")
    with _before_r3054(pair):
        _stops_before_a_move(pair, rekordbox="apply")
    pair.world.unreadable = set()
    _on_tidal(pair, "1234")
    _put_back(pair, "2", datetime.now(UTC))
    pair.puts("4", "1", "3")
    exited(sync())
    exited(sync())
    assert [one for one in pair.held if one != "2"] == ["4", "1", "3"]
    assert pair.provider.members == [f"t{one}" for one in pair.held]


def test_a_stop_after_a_sync_took_a_reorder_made_after_an_earlier_one_sent_moves_is_finished(three):
    """Tidal still stands where the later stop began, though not on the path of the earlier one's moves."""
    three.puts("3", "2", "1")
    three.stopped_by(lands=True, move=1)
    _on_tidal(three, "132")
    for _ in range(3):
        _skipping("account")
        three.right()
    _on_tidal(three, "312")
    for side in ("account", "account", "rekordbox"):
        _skipping(side)
        three.right()
    assert _left(three) == ("312", "321", "account"), "that reorder was not taken"
    three.puts("2", "1", "3")
    _stops_before_a_move(three)
    exited(sync())
    _settled_as(three, "2", "1", "3")


# ── a track not read at the skipped sync, and an order made since (R-3042) ───


def _moved_unread_at_a_skip(four: Twice, *, moved: str = "3124") -> None:
    """The card: 3 moved while Tidal does not name it, and 2 put before 1 in rekordbox, that side skipped."""
    _served_short(four, "unread")
    _on(four, moved)
    _skipping("rekordbox")
    four.right()
    four.puts("2", "1", "3", "4")
    _skipping("rekordbox")
    four.right()


def test_an_order_made_since_leads_while_the_track_moved_unread_still_does_not_read(four):
    _moved_unread_at_a_skip(four)
    four.puts("4", "2", "1", "3")
    exited(sync())
    assert four.held == ["4", "2", "1", "3"]
    assert [one for one in four.provider.members if one != "t3"] == ["t4", "t2", "t1"]


def test_a_track_moved_unread_and_put_back_is_an_order_made_on_tidal(four):
    """R-3108. That sync kept where 3 stood, so both sides were reordered since and Tidal leads."""
    _moved_unread_at_a_skip(four)
    four.puts("4", "2", "1", "3")
    _on_tidal(four, "2134")
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "2", "1", "3", "4")


@pytest.mark.parametrize("again", (1, 3))
def test_an_order_kept_over_later_skipped_syncs_stays_once_the_moved_track_reads(four, again):
    _moved_unread_at_a_skip(four)
    for _ in range(again):
        four.puts("2", "4", "1", "3")
        _skipping("rekordbox")
        four.right()
    four.world.unreadable = set()
    assert four.provider.members[0] == "t3"
    exited(sync())
    _settled_as(four, "2", "4", "1", "3")


@pytest.mark.parametrize("hidden", ("unread", "withheld"))
@pytest.mark.parametrize("side, last", (("rekordbox", "4213"), ("account", "4213"), ("rekordbox", "1234")))
def test_with_a_track_never_read_again_the_order_made_last_leads(four, hidden, side, last):
    four.puts("2", "1", "3", "4")
    _served_short(four, hidden)
    # THE ACCOUNT'S OWN ORDER MOVED TOO, so before this nothing was kept.
    _on(four, "1423" if hidden == "unread" else "142")
    _skipping("account")
    four.right()
    assert [one for one in four.held if one != "3"] == ["1", "4", "2"]
    if side == "rekordbox":
        four.puts(*last)
    else:
        _on(four, last if hidden == "unread" else last.replace("3", ""))
    exited(sync())
    assert [one for one in four.held if one != "3"] == [one for one in last if one != "3"]


def _on(pair: Twice, order: str) -> None:
    pair.right()
    pair.provider.members[:] = [f"t{one}" for one in order]


@pytest.mark.parametrize("hidden", ("unread", "withheld"))
@pytest.mark.parametrize("beside", ("4123", "2314"))
def test_a_track_others_were_moved_past_is_no_change_of_tidals_once_it_reads(four, hidden, beside):
    """The tracks beside it were reordered on Tidal before the skipped sync."""
    _served_short(four, hidden)
    _on(four, beside if hidden == "unread" else beside.replace("3", ""))
    _skipping("account")
    four.puts("4", "2", "1", "3")
    _served_whole(four, beside)
    exited(sync())
    _settled_as(four, "4", "2", "1", "3")


def test_of_two_tracks_not_read_only_the_one_moved_is_a_change_of_tidals(four):
    four.world.unreadable = {"t3", "t4"}
    _on(four, "3124")
    _skipping("rekordbox")
    four.right()
    four.puts("2", "1", "3", "4")
    _skipping("rekordbox")
    four.right()
    assert _said_moved(four) == [("1234", "3", "3")]
    assert _said_moved(four, leading=True) == []
    four.puts("4", "2", "1", "3")
    four.world.unreadable = {"t3"}
    exited(sync())
    assert four.held == ["4", "2", "1", "3"], "4 reads again where it stood, so rekordbox's order leads"


@pytest.mark.parametrize("read_between", (False, True))
def test_a_track_moved_unread_and_then_moved_elsewhere_leads(four, read_between):
    """2, 3, 1, 4 is 1 moved past 3 as much as 3 moved, but that sync put 2 before 1 itself.

    R-3108. A sync between that counts it takes it, so the order made after that one stays.
    """
    _moved_unread_at_a_skip(four)
    assert [one[1:] for one in four.provider.members] == ["3", "2", "1", "4"]
    four.puts("4", "2", "1", "3")
    _on(four, "2314")
    if read_between:
        _skipping("rekordbox")
        four.right()
        assert _said_moved(four) == [("1234", "3", "3")]
        assert _said_moved(four, leading=True) == []
        four.puts("4", "1", "2", "3")
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, *("4123" if read_between else "2314"))


def test_a_track_moved_unread_and_then_not_listed_undoes_no_order_where_it_shows_again(four):
    """R-3108. 3 shows where a sync had left it, before the order made in rekordbox."""
    _moved_unread_at_a_skip(four)
    _served_short(four, "withheld")
    four.world.unreadable = set()
    four.puts("4", "2", "1", "3")
    _skipping("account")
    assert _said_moved(four) == [("1234", "3", "3")] and _said_moved(four, leading=True) == [("3214", "3", "")]
    _served_whole(four, "3214")
    exited(sync())
    _settled_as(four, "4", "2", "1", "3")


def test_a_track_not_listed_and_then_listed_with_no_title_is_judged_by_where_it_last_stood(four):
    _served_short(four, "withheld")
    _on(four, "214")
    _skipping("account")
    assert _said_moved(four) == [("1234", "3", "")]
    _served_whole(four, "2134")
    _served_short(four, "unread")
    four.puts("4", "1", "2", "3")
    _skipping("account")
    assert _said_moved(four) == [], "it is known to stand where it did"
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "4", "1", "2", "3")


@pytest.mark.parametrize("shown", (False, True))
def test_a_stop_after_the_skipped_sync_does_not_hide_a_move_made_before_it(four, shown):
    """The stop, 3 still not reading, knows only where it found it."""
    _moved_unread_at_a_skip(four)
    four.puts("4", "2", "1", "3")
    _stops_before_a_move(four, rekordbox="apply")
    assert four.provider.members == ["t3", "t2", "t1", "t4"]
    four.right()
    # A TIDAL ORDER SINCE ends the stop's own, so what is judged is what that stop left.
    _on(four, "3241")
    four.puts("1", "2", "4", "3")
    four.world.unreadable = set() if shown else {"t3"}
    exited(sync())
    assert [one for one in four.held if one != "3"] == ["2", "4", "1"]


def test_a_pair_with_a_track_withheld_and_nothing_else_to_do_is_asked_nothing(four):
    _served_short(four, "withheld")
    _on(four, "412")
    _skipping("account")
    four.right()
    exited(sync())
    kept = four.pair().order_left
    done = exited(sync())
    assert four.pair().order_left == kept and _said_moved(four) == [("1234", "3", "")]
    (said,) = [one["message"] for one in done["warnings"] if one["code"] == pair_model.NOTHING]
    assert not said.startswith("0 pair(s) synced on rekordbox"), said


@pytest.mark.parametrize("one_reads_first", (False, True))
def test_two_tracks_not_read_that_changed_places_undo_no_order_made_since(four, one_reads_first):
    """R-3108. Which of them moved is not known, but the first sync took where both stood."""
    four.world.unreadable = {"t2", "t3"}
    _on(four, "1324")
    _skipping("rekordbox")
    four.right()
    four.puts("4", "1", "2", "3")
    _skipping("account")
    four.right()
    assert _said_moved(four) == [("1234", "23", "")]
    assert _said_moved(four, leading=True) == []
    if one_reads_first:
        four.world.unreadable = {"t3"}
        _skipping("account")
        four.right()
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "4", "1", "2", "3")


@pytest.mark.parametrize(
    "was, now, tracks, beside, moved, in_doubt",
    [
        ("1234", "3124", "3", "124", "3", "3"),
        ("1234", "1234", "3", "124", "", ""),
        # 4 was moved past it.
        ("1234", "4123", "3", "124", "", ""),
        # 1 was moved past 2 and it, or 2 and it past 1.
        ("1234", "2314", "3", "124", "", "3"),
        ("1234", "2134", "3", "124", "", ""),
        # The rest reordered too, and no one move explains where it stands.
        ("1234", "3214", "3", "124", "3", "3"),
        # Two not read that changed places with each other alone.
        ("1234", "1324", "23", "14", "", ""),
        ("1234", "1324", "23", "23", "23", "23"),
        # One moved past two others not read, or each of those past it.
        ("1234", "2314", "123", "123", "1", "123"),
        # New to one of the orders, or nothing beside it.
        ("124", "3124", "3", "124", "", ""),
        ("124", "3142", "3", "124", "", ""),
        ("1234", "3124", "3", "", "", ""),
    ],
)
def test_a_track_moved_is_told_from_one_others_were_moved_past(was, now, tracks, beside, moved, in_doubt):
    assert pair_merge.moved_among(was, now, tracks, beside) == set(moved)
    assert pair_merge.moved_among(was, now, tracks, beside, in_doubt=True) == set(in_doubt)


@pytest.mark.parametrize(
    "was, now, tracks, beside, surely",
    [
        ("1234", "2314", "1", "234", "1"),
        # It was moved past 2, or 2 past it.
        ("1234", "2134", "1", "234", ""),
        ("1234", "2143", "1", "234", ""),
        ("1234", "1243", "1", "234", ""),
    ],
)
def test_a_track_no_other_ones_move_explains_was_surely_moved(was, now, tracks, beside, surely):
    assert pair_merge.moved_among(was, now, tracks, beside, surely=True) == set(surely)


def test_a_track_put_back_after_a_stop_since_the_skipped_sync_is_an_order_made_on_tidal(four):
    """R-3108. That stop found 3 first, so both sides were reordered since and Tidal leads."""
    _moved_unread_at_a_skip(four)
    four.puts("4", "2", "1", "3")
    _stops_before_a_move(four, rekordbox="apply")
    four.right()
    _on(four, "2134")
    four.world.unreadable = set()
    four.puts("1", "2", "4", "3")
    exited(sync())
    _settled_as(four, "2", "1", "3", "4")


def test_a_track_moved_unread_before_a_stop_a_skipped_sync_was_finishing_leads(four):
    """The stop is one a sync from before R-3054 left."""
    _served_short(four, "unread")
    four.puts("2", "1", "3", "4")
    _on_tidal(four, "3124")
    with _before_r3054(four):
        _stops_before_a_move(four, rekordbox="apply")
    four.right()
    _skipping("account")
    kept = four.pair().order_left
    assert kept.finishing and _said_moved(four) == [("1234", "3", "3")]
    four.right()
    four.world.unreadable = set()
    four.puts("4", "2", "1", "3")
    exited(sync())
    _settled_as(four, "3", "2", "1", "4")


def test_a_track_taken_off_at_the_skipped_sync_and_added_since_is_no_move(four):
    """The list was served whole, so 3 was taken off, not left out."""
    four.takes_off("account", "3")
    _skipping("rekordbox")
    assert _said_moved(four) == []
    four.right()
    four.puts("4", "2", "1", "3")
    four.provider.members.append("t3")
    exited(sync())
    _settled_as(four, "4", "2", "1", "3")


def test_a_pair_with_a_track_withheld_that_needs_no_write_still_keeps_the_order_both_sides_took(four):
    _served_short(four, "withheld")
    _on(four, "214")
    _skipping("account")
    four.right()
    four.puts("4", "1", "2", "3")
    _on(four, "412")
    exited(sync())
    assert _left(four)[1] == "4123"
    four.puts("1", "2", "3", "4")
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]


@pytest.mark.parametrize("skipped", SIDES)
def test_a_move_past_a_track_that_stops_reading_as_the_moved_one_reads_undoes_no_order_since(four, skipped):
    """2 was put before 1 with no title; at the next sync 2 reads and 1 does not, so no sync read both.

    R-3108. The first sync took that move, and rekordbox was put to 1, 2, 4, 3 after it.
    """
    four.world.unreadable = {"t2"}
    _on(four, "2134")
    _skipping("rekordbox")
    four.right()
    four.puts("1", "2", "4", "3")
    _skipping("rekordbox")
    four.right()
    assert _said_moved(four) == [("1234", "2", "2")]
    assert _said_moved(four, leading=True) == []
    four.world.unreadable = {"t1"}
    exited(gated(**{skipped: "skip"}))
    four.right()
    assert [one[1] for one in _said_moved(four)] == ["1"] and _said_moved(four, leading=True) == []
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "1", "2", "4", "3")


def test_a_move_past_one_of_two_not_read_undoes_no_order_though_another_is_not_read_next(four):
    """R-3108. The first sync took that move, and rekordbox was put to 4, 1, 2, 3 after it."""
    four.world.unreadable = {"t2", "t4"}
    _on(four, "1243")
    _skipping("rekordbox")
    four.right()
    four.puts("4", "1", "2", "3")
    _skipping("account")
    four.right()
    four.world.unreadable = {"t2", "t3"}
    _skipping("account")
    four.right()
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "4", "1", "2", "3")


@pytest.mark.parametrize("again", (False, True))
def test_a_moved_track_our_own_order_left_where_it_first_stood_undoes_no_order(four, again):
    """1 was put last, and the first sync took that. The order sent since puts 4 first and 1 behind it,

    which nobody asked for: rekordbox's, made after the move, is the one to lead (R-3108).
    """
    four.world.unreadable = {"t1"}
    _on(four, "2341")
    _skipping("rekordbox")
    four.puts("1", "4", "2", "3")
    _skipping("rekordbox")
    four.right()
    assert four.provider.members == ["t4", "t1", "t2", "t3"] and _said_moved(four) == [("1234", "1", "1")]
    assert _said_moved(four, leading=True) == []
    if again:
        four.puts("1", "4", "3", "2")
        _skipping("rekordbox")
        four.right()
        assert four.provider.members == ["t4", "t1", "t3", "t2"]
        assert _said_moved(four) == [("1234", "1", "1")] and _said_moved(four, leading=True) == []
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, *("1432" if again else "1423"))


def test_two_tracks_withheld_are_said_again_alike(four):
    """The order the two are kept in is not one more change to ask a gate for."""
    _served_short(four, "withheld", "2")
    _on(four, "31")
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: 4))
    _skipping("account")
    four.right()
    kept = four.pair().order_left
    done = exited(sync())
    assert four.pair().order_left == kept
    (said,) = [one["message"] for one in done["warnings"] if one["code"] == pair_model.NOTHING]
    assert "no gate was asked" in said


def test_a_row_whose_other_release_reads_is_not_one_that_did_not_read(four):
    """Tidal lists 3 twice, as two releases, and that sync read where the row stands through one of them."""
    four.world.codes["t9"] = four.world.codes["t3"]
    four.provider.members.append("t9")
    exited(sync())
    four.right()
    four.world.unreadable = {"t3"}
    four.puts("2", "1", "3", "4")
    four.provider.members[:] = ["t3", "t1", "t2", "t4", "t9"]
    _skipping("rekordbox")
    four.right()
    assert _said_moved(four) == []
    four.puts("4", "2", "1", "3")
    four.world.unreadable = set()
    exited(sync())
    assert four.held == ["4", "2", "1", "3"]


@pytest.mark.parametrize(
    "unread, tidal, first, since, then_unread, last",
    [
        ("1", "2134", "1243", "", "2", "1243"),
        ("1", "2134", "1243", "3124", "2", "3124"),
        ("1", "2134", "3124", "", "2", "3124"),
        ("3", "1243", "1324", "", "4", "1324"),
    ],
)
def test_a_move_past_a_track_that_does_not_read_now_undoes_no_order_among_those_that_do(
    four, unread, tidal, first, since, then_unread, last
):
    """The moved track reads and the only one it passed does not, so nothing that reads was moved on Tidal."""
    four.world.unreadable = {f"t{unread}"}
    _on(four, tidal)
    _skipping("rekordbox")
    four.right()
    four.puts(*first)
    _skipping("account" if unread == "1" else "rekordbox")
    four.right()
    if since:
        four.puts(*since)
    four.world.unreadable = {f"t{then_unread}"}
    exited(sync())
    four.right()
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, *last)


def test_a_stop_served_short_of_a_moved_track_is_read_once_it_shows_again(four):
    """That stop's own record of Tidal never held 3, which shows where it stood before 2, 1, 3, 4 was made (R-3108)."""
    _moved_unread_at_a_skip(four)
    four.world.unreadable = set()
    _served_short(four, "withheld")
    four.puts("2", "1", "3", "4", "5", add=("5",))
    four.stopped_by(lands=True, add=1)
    four.right()
    _served_whole(four, "32145")
    exited(sync())
    exited(sync())
    _settled_as(four, "2", "1", "3", "4", "5")


# ── a stop after the skipped sync, its order still owed (R-3049) ─────────────


def _moved_unread_then_a_stop(
    four: Twice, *, moved: str = "1243", rekordbox: str = "apply", move: int = 0
) -> None:
    """4 moved on Tidal while it does not read, that sync's rekordbox side skipped, then a stop owing 1, 3, 2."""
    _served_short(four, "unread", "4")
    _on(four, moved)
    _skipping("rekordbox")
    four.right()
    four.puts("2", "1", "3", "4")
    _skipping("rekordbox")
    four.puts("1", "3", "2", "4")
    if move:
        four.stopped_by(lands=True, rekordbox=rekordbox, move=move)
    else:
        _stops_before_a_move(four, rekordbox=rekordbox)
    assert [bool(moves) for _known, _tracks, moves in _said_moved(four)] == [True] * (moved != "1234")
    assert _said_moved(four, leading=True) == [], "the first sync took the move (R-3108)"
    four.right()


@pytest.mark.parametrize("last", ("1432", "4321", "1324"))
@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
def test_a_move_made_before_the_skipped_sync_undoes_no_order_made_after_a_stop_since(four, rekordbox, last):
    """R-3108. A sync took the move before the stopped order was made, and rekordbox's is later than both."""
    _moved_unread_then_a_stop(four, rekordbox=rekordbox)
    four.puts(*last)
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, *last)


@pytest.mark.parametrize("move", (1, 2))
def test_a_move_taken_before_a_stop_leads_nothing_though_the_stop_had_sent_some_of_its_own(four, move):
    """What it sent reordered the rest, so where 4 stands now does not say whether a person moved it (R-3108)."""
    _moved_unread_then_a_stop(four, moved="4123", move=move)
    four.puts("1", "2", "3", "4")
    four.world.unreadable = set()
    exited(sync())
    exited(sync())
    _settled_as(four, "1", "2", "3", "4")


def test_a_move_taken_before_a_stop_leads_nothing_though_the_stops_own_moves_put_the_track_back(four):
    """Every one of them landed, the last with no answer, so 4 is last again and nobody put it there."""
    _moved_unread_then_a_stop(four, move=2)
    assert four.provider.members == ["t1", "t3", "t2", "t4"]
    four.puts("4", "3", "2", "1")
    four.world.unreadable = set()
    exited(sync())
    exited(sync())
    _settled_as(four, "4", "3", "2", "1")


@pytest.mark.parametrize("move", (0, 1, 2))
@pytest.mark.parametrize("last", ("1432", "4321"))
def test_a_track_unread_and_never_moved_leads_nothing_after_a_stop(four, move, last):
    _moved_unread_then_a_stop(four, moved="1234", move=move)
    four.puts(*last)
    four.world.unreadable = set()
    exited(sync())
    exited(sync())
    _settled_as(four, *last)


@pytest.mark.parametrize("skipped", SIDES)
def test_a_move_ends_no_stopped_order_a_skipped_sync_is_finishing(four, skipped):
    _moved_unread_then_a_stop(four)
    four.world.unreadable = set()
    done = exited(gated(**{skipped: "skip"}))
    assert "order follows rekordbox)" in " ".join(one["message"] for one in done["warnings"])
    four.right()
    kept = four.pair().order_left
    assert kept.finishing and kept.leader == pair_merge.REKORDBOX
    exited(sync())
    _settled_as(four, "1", "3", "2", "4")


def test_a_move_past_a_track_that_still_does_not_read_leads_nothing_after_a_stop(four):
    """3 passed 4 alone, and 4 is what does not read now."""
    _moved_unread_at_a_skip(four, moved="1243")
    assert [one[1:] for one in four.provider.members] == ["2", "1", "4", "3"]
    four.puts("1", "2", "4", "3")
    _stops_before_a_move(four, rekordbox="apply")
    four.puts("3", "2", "1", "4")
    four.world.unreadable = {"t4"}
    exited(sync())
    assert [one for one in four.held if one != "4"] == ["3", "2", "1"]


def test_a_moved_track_put_back_after_a_stop_that_sent_moves_undoes_no_order_since(four):
    """Tidal stands where none of those moves leaves it, 4 last again as it was before a person moved it."""
    _moved_unread_then_a_stop(four, moved="4123", move=1)
    _on(four, "2134")
    four.puts("3", "2", "1", "4")
    four.world.unreadable = set()
    exited(sync())
    exited(sync())
    _settled_as(four, "3", "2", "1", "4")


def test_a_pair_whose_tidal_order_is_no_longer_written_is_finished_as_it_was(four):
    """The setting that kept every pair's order turned off since the stop."""
    _moved_unread_then_a_stop(four)
    four.puts("4", "3", "2", "1")
    four.world.unreadable = set()
    four.monkeypatch.setattr(pair_plan, "_keeps_order", lambda *_args: False)
    exited(sync())
    assert four.held == ["4", "3", "2", "1"]


# ── a stopped write's own moves are nobody's (R-3049) ────────────────────────


def _left_pending(pair: Twice) -> None:
    """Its moves landed and Tidal still served the order from before them, so the sync leaves the pair pending."""
    served = tuple(pair.provider.members)
    with pair.monkeypatch.context() as lagging:
        lagging.setattr(tidal_account.TidalAccount, "settled_order", lambda *_args, **_said: served)
        exited(sync())
    pair.right()


def _told(four: Twice, *steps: str) -> str:
    """One history, a step a word: what does not read, an order on a side, or a sync and how it ends. The run last stopped."""
    stopped = ""
    for step in steps:
        what, _, how = step.partition(" ")
        four.right()
        if what == "unread":
            four.world.unreadable = {f"t{one}" for one in how}
        elif what in SIDES:
            _reorders(four, what, how)
        elif what == "skips":
            _skipping(how)
        elif what == "pending":
            _left_pending(four)
        elif what in ("move", "lost"):  # The move it stopped at landed, or never did.
            move, _, rekordbox = how.partition(" ")
            stopped = four.stopped_by(lands=what == "move", move=int(move), rekordbox=rekordbox or "apply")
        elif what == "continued":
            exited(four.again("continued", stopped))
        elif what == "before":
            _stops_before_a_move(four, rekordbox=how)
        elif what == "older":
            with _before_r3054(four):
                stopped = _told(four, how)
        else:
            exited(sync())
    four.right()
    return stopped


@pytest.mark.parametrize(
    "steps, last",
    [
        (("unread 4", "rekordbox 2134", "skips account", "rekordbox 3124", "pending", "rekordbox 3214", "pending", "rekordbox 1324"), "1324"),
        (("unread 4", "rekordbox 2134", "skips account", "rekordbox 3124", "move 2", "rekordbox 3214", "before skip", "rekordbox 1324"), "1324"),
        (("unread 2", "rekordbox 2314", "skips account", "rekordbox 3421", "move 2", "rekordbox 4321", "before apply"), "4321"),
        (("unread 2", "rekordbox 2314", "skips account", "rekordbox 3421", "move 2", "rekordbox 4321", "skips account", "rekordbox 3241"), "3241"),
        # A second stop kept the order the first one's moves left, and a third sync skips a side.
        (("unread 4", "rekordbox 2134", "skips account", "rekordbox 3124", "move 2", "rekordbox 2314", "before skip", "rekordbox 2134", "skips account", "rekordbox 2314"), "2314"),
        (("unread 4", "rekordbox 2134", "skips account", "rekordbox 3124", "move 2", "rekordbox 2314", "before skip", "rekordbox 2134", "before skip", "rekordbox 2314"), "2314"),
        # Another track not read by the second skipped sync, which kept its order after the stop.
        (("unread 1", "rekordbox 4123", "move 2", "rekordbox 1234", "skips account", "unread 4", "skips rekordbox", "rekordbox 3214"), "3214"),
        # Neither of two not read was moved, and a skipped sync after a finished one says so.
        (("unread 12", "rekordbox 3124", "skips rekordbox", "rekordbox 4123", "move 2 skip", "rekordbox 1423", "syncs")
         + ("rekordbox 1432", "skips rekordbox", "rekordbox 1324"), "1324"),
    ],
)
def test_what_two_writes_moved_themselves_is_no_move_of_a_track_not_read(four, steps, last):
    """Nobody touched Tidal: the first one's own moves are what the second found."""
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        # Put back where the stop's next move, never sent, would have left it too.
        (("unread 1", "account 2134", "skips rekordbox", "rekordbox 3142", "skips account", "rekordbox 2413", "move 1", "account 1423", "rekordbox 4213"), "4213"),
        # The same order, where that move was sent, is the write's own.
        (("unread 1", "account 2134", "skips rekordbox", "rekordbox 3142", "skips account", "rekordbox 2413", "move 2", "rekordbox 4213"), "4213"),
        # Put last, where the skipped sync's own order had it before the stop's moves landed.
        (("unread 4", "account 1423", "skips rekordbox", "rekordbox 2341", "skips rekordbox", "rekordbox 2143", "move 2", "account 1234", "rekordbox 4312"), "4312"),
        # Put back, or past, with the track it stood beside moved too.
        (("unread 3", "account 1243", "skips rekordbox", "rekordbox 4123", "skips rekordbox", "rekordbox 1243", "move 2", "account 4123", "rekordbox 1234"), "1234"),
        # Moved again, not back: the order finished is not where it was put, so it does not lead.
        (("unread 1", "account 2341", "skips rekordbox", "rekordbox 4123", "skips account", "rekordbox 2413", "move 2", "account 4312", "rekordbox 1243"), "1243"),
        # Of two not read, never known which was moved: one is judged where the stop found it.
        (("unread 34", "account 1243", "skips rekordbox", "rekordbox 2134", "skips account", "move 1", "skips account", "rekordbox 2314", "pending", "account 2413"), "2314"),
        # Put back over a move known to have landed.
        (("unread 2", "account 1324", "skips rekordbox", "rekordbox 3124", "skips account", "rekordbox 3214", "move 2", "account 3124", "rekordbox 3412"), "3412"),
        # Put back, and carried past the same track again by a second stop's own move.
        (("unread 1", "account 2134", "skips rekordbox", "rekordbox 3124", "skips rekordbox", "rekordbox 2314", "move 2", "account 1234", "rekordbox 2341", "skips rekordbox", "rekordbox 3241", "move 1"), "3241"),
        # Put back where the stop's move left it too, after its run was continued.
        (("unread 1", "account 2341", "skips rekordbox", "rekordbox 2314", "skips rekordbox", "rekordbox 2143", "move 1 skip", "continued")
         + ("account 1234", "rekordbox 2134", "skips rekordbox", "rekordbox 1234"), "1234"),
        # Put back, then moved to where only the orders the stop's moves made say it had been.
        (("unread 1", "rekordbox 1324", "skips rekordbox", "rekordbox 1432", "move 1", "account 1234", "syncs")
         + ("account 2341", "skips rekordbox", "rekordbox 3142", "skips account", "rekordbox 4312"), "4312"),
    ],
)
def test_a_track_put_back_after_the_stop_is_told_from_one_its_moves_put_there(four, steps, last):
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        # Neither of two not read that traded places is known to be the one moved.
        (("unread 12", "account 2134", "skips rekordbox", "rekordbox 4123", "skips rekordbox", "rekordbox 1234", "move 2", "rekordbox 1432"), "1432"),
        # Another track was moved since the stop, which took this one nowhere.
        (("unread 2", "account 1324", "skips rekordbox", "rekordbox 1243", "skips account", "rekordbox 1432", "move 1", "account 4312", "rekordbox 4321"), "4321"),
        # Two orders in a row left it back where it began, by the moves of the first alone.
        (("unread 4", "account 1423", "skips rekordbox", "rekordbox 2314", "skips rekordbox", "rekordbox 1432", "pending", "rekordbox 2143", "move 1", "rekordbox 1243"), "1243"),
        # Known from what the first said, not from where the last of several put it back.
        (
            ("unread 4", "account 4123", "skips rekordbox", "rekordbox 1243", "skips rekordbox", "rekordbox 2143", "before skip")
            + ("rekordbox 2431", "before skip", "rekordbox 4231", "move 1 skip", "rekordbox 2341", "syncs")
            + ("rekordbox 2314", "move 1 skip", "rekordbox 2134", "syncs", "rekordbox 2143", "move 2", "rekordbox 1423"),
            "1423",
        ),
        # Another track was moved since, to where the same change could be this one's.
        (("unread 4", "account 4123", "skips rekordbox", "rekordbox 2134", "skips account", "rekordbox 3124", "move 1", "account 3421", "rekordbox 1324"), "1324"),
        # Another track was moved since, past it: it is read against where it was known, not where those moves left it.
        (("unread 4", "account 4123", "skips rekordbox", "rekordbox 2134", "skips account", "rekordbox 3124", "move 1", "account 3421", "syncs", "rekordbox 2314", "skips account", "rekordbox 1324"), "1324"),
    ],
)
def test_a_move_a_sync_took_leads_over_no_order_made_after_a_stop(four, steps, last):
    """R-3108. It is still there, and older than the order made in rekordbox last."""
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        # Kept again as moved by the sync that finds it put back, which keeps its order twice.
        (("unread 4", "account 4123", "skips rekordbox", "rekordbox 2134", "skips account", "rekordbox 3214", "move 1", "account 2134", "syncs", "rekordbox 2314", "skips rekordbox", "rekordbox 1324"), "1324"),
        # Moved only since the first stop, and kept by the second, which had moved nothing.
        (("unread 4", "rekordbox 2134", "skips account", "rekordbox 3214", "move 1", "account 4213", "syncs", "before apply", "account 2134", "rekordbox 1324"), "1324"),
        (("unread 1", "rekordbox 3214", "skips account", "rekordbox 4231", "move 1", "account 4213", "syncs", "rekordbox 4132", "before apply", "account 4123", "syncs", "rekordbox 3241"), "3241"),
    ],
)
def test_a_track_put_back_leads_for_no_order_a_later_sync_kept(four, steps, last):
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        (("unread 4", "account 4123", "rekordbox 3214", "older move 1", "account 2134", "syncs", "skips account"), "3214"),
        (("unread 3", "account 1324", "rekordbox 2143", "older move 1", "skips rekordbox", "rekordbox 3142"), "3142"),
        # The write's own moves alone put 2 where it stands, so the last order leads (R-3060).
        (("unread 2", "rekordbox 3421", "move 2", "rekordbox 1324", "skips account", "rekordbox 4321"), "4321"),
    ],
)
def test_a_stop_with_no_skipped_sync_before_it_is_read_as_it_was(four, steps, last):
    """An ``older`` stop is one a sync from before R-3054 left."""
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        # The card's second: the stopped run continued first. Its first is a row of the test above.
        (("unread 1", "rekordbox 3421", "move 2", "continued", "rekordbox 1324", "skips account"), "4321"),
        # Stopped at its first, that stop's own rekordbox side skipped.
        (("unread 2", "rekordbox 3421", "move 1 skip", "rekordbox 1324", "skips account"), "4321"),
        # Two not read, neither of them moved.
        (("unread 34", "rekordbox 2143", "move 2", "syncs", "rekordbox 1432", "skips rekordbox"), "1324"),
        # A person moved another one on Tidal since, and never this one.
        (("unread 2", "rekordbox 3421", "move 2", "account 3142", "syncs", "rekordbox 2134", "skips account"), "1432"),
        (("unread 1", "rekordbox 4312", "move 2", "account 3412", "syncs", "rekordbox 2314", "skips account"), "2134"),
        (("unread 4", "rekordbox 4321", "move 3", "account 3412", "syncs", "rekordbox 2314", "skips account"), "4213"),
        (("unread 3", "rekordbox 1423", "move 2", "account 2143", "syncs", "rekordbox 2134", "skips rekordbox"), "1342"),
    ],
)
def test_what_a_stop_alone_moved_itself_is_no_move_of_a_track_not_read(four, steps, last):
    """R-3074: no sync had skipped a side before the stop, and nobody moved the track on Tidal."""
    _told(four, *steps, f"rekordbox {last}", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        # Moved before the stop, the run then continued or not.
        (("unread 2", "account 2134", "rekordbox 4132", "older move 1", "continued", "rekordbox 1423", "skips account", "rekordbox 3124"), "2413"),
        (("unread 3", "account 1324", "rekordbox 4312", "older move 1 skip", "skips rekordbox", "rekordbox 3214"), "4132"),
        # Moved after it, to where only the order its last move may not have left would have it.
        (("unread 4", "rekordbox 3412", "move 2", "account 4312", "syncs", "rekordbox 3412", "skips account", "rekordbox 2143"), "4312"),
        # Moved after it, past another one not read.
        (("unread 12", "rekordbox 4123", "move 1", "account 4213", "syncs", "rekordbox 4321", "skips account", "rekordbox 2431"), "4213"),
        # Moved after it among others, with no order it can have left alone to say so.
        (("unread 24", "rekordbox 3214", "move 2", "account 1324", "skips account", "rekordbox 1342", "skips account", "rekordbox 1432"), "1324"),
        # Moved between two stops, and another moved after the second.
        (("unread 2", "rekordbox 4231", "move 1", "account 3214", "rekordbox 4132", "syncs", "unread", "move 2")
         + ("unread 2", "account 1432", "syncs", "rekordbox 1243", "skips account", "rekordbox 3142"), "1432"),
    ],
)
def test_a_move_made_before_or_after_a_stop_alone_leads_as_it_did(four, steps, last):
    """An ``older`` stop is one a sync from before R-3054 left, which now leads by such a move."""
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


def test_a_move_from_where_a_stops_last_move_never_landed_is_said_until_the_finish_undoes_it(four):
    """An order with that move landed would not show it. The finish puts 1 first again, so it leads over nothing (R-3137)."""
    _told(four, "unread 1", "rekordbox 2413", "lost 2", "account 4213", "syncs", "skips account")
    assert _said_moved(four) == [("1234", "1", "1")]
    _told(four, "rekordbox 2431", "skips rekordbox")
    assert four.provider.members == ["t1", "t2", "t4", "t3"] and _said_moved(four) == []
    _told(four, "rekordbox 4231", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *"4231")


def test_a_move_is_kept_where_a_stop_took_the_rest_past_it(four):
    """It stands as the skipped sync left it, though the fewest moves could now say others moved.

    Kept for where its row is placed alone, since a sync took the move before the order made last (R-3108).
    """
    _told(four, "unread 4", "account 1243", "skips rekordbox", "rekordbox 1342", "skips rekordbox", "rekordbox 3142", "move 1")
    assert _said_moved(four) == [("1234", "4", "4")]
    assert _said_moved(four, leading=True) == []
    _told(four, "unread", "syncs", "syncs")
    _settled_as(four, "3", "1", "4", "2")


def test_a_moved_track_put_back_is_not_kept_as_moved_where_it_alone_stands_as_a_stop_would_have_it(four):
    """Only the whole list standing so says the stop's own moves put it there."""
    _told(four, "unread 3", "account 1324", "skips rekordbox", "rekordbox 2314", "skips account", "rekordbox 2134", "move 1")
    _told(four, "account 2314", "rekordbox 4213", "pending", "account 1234", "skips rekordbox")
    assert _said_moved(four) == [("1234", "3", "3")]
    _stops_before_a_move(four, rekordbox="apply")
    assert _said_moved(four) == []


def test_a_stops_own_moves_judge_no_track_once_a_later_sync_kept_the_order(four):
    """Two do not read and 4 was moved: 2, which nobody moved, stays known where it was last known to stand."""
    _told(four, "unread 24", "account 1243", "skips rekordbox", "rekordbox 1324", "skips rekordbox", "rekordbox 3124", "move 1")
    _told(four, "skips rekordbox", "rekordbox 2314", "skips account")
    assert _said_moved(four) == [("1234", "4", "4"), ("3412", "2", "")]


def test_a_move_a_sync_took_leads_nothing_though_the_stopped_run_was_continued_since(four):
    """The continue left the pair pending and kept its order later than the stop, and later than the move (R-3108)."""
    _served_short(four, "unread", "4")
    _on(four, "4123")
    _skipping("rekordbox")
    four.right()
    four.puts("2", "1", "3", "4")
    _skipping("rekordbox")
    four.puts("1", "3", "2", "4")
    run_id = four.stopped_by(lands=True, move=1)
    four.right()
    exited(four.again("continued", run_id))
    four.puts("3", "2", "1", "4")
    four.world.unreadable = set()
    exited(sync())
    exited(sync())
    _settled_as(four, "3", "2", "1", "4")


# ── a stop with no skipped sync before it (R-3073) ───────────────────────────


#: How a sync ends: stopped before a move, or at one that landed with no answer, rekordbox written or not.
#: ``older`` before it is a stop a sync from before R-3054 left: where such a track was moved on Tidal and
#: rekordbox reordered beside it, Tidal's order leads since, and nothing is left to stop.
STOPPED = ("before apply", "before skip", "move 1", "move 2", "move 1 skip", "move 2 skip")


@pytest.mark.parametrize("last", ("1432", "4321"))
@pytest.mark.parametrize("stop", STOPPED)
def test_a_move_of_a_track_not_read_leads_after_a_stop_alone(four, stop, last):
    """The card. The stopped order is finished with 4 behind the 2 it was put after."""
    _told(four, "unread 4", "account 1243", "rekordbox 1324", f"older {stop}")
    assert four.pair().order_left.stops_alone and _said_moved(four) == [("1234", "4", "4")]
    _told(four, f"rekordbox {last}", "unread", "syncs", "syncs")
    _settled_as(four, "1", "3", "2", "4")


@pytest.mark.parametrize("moved", ((), ("account 1243", "account 1234")), ids=("never", "put back"))
@pytest.mark.parametrize("stop", STOPPED)
def test_a_track_not_moved_or_put_back_leads_nothing_after_a_stop_alone(four, stop, moved):
    stopping = f"older {stop}" if moved else stop
    _told(four, "unread 4", *moved[:1], "rekordbox 1324", stopping, *moved[1:], "rekordbox 1432")
    _told(four, "unread", "syncs", "syncs")
    _settled_as(four, "1", "4", "3", "2")


@pytest.mark.parametrize(
    "steps, last",
    [
        # The card: the first one's own move put 3 before 4 again, and the second sent none.
        (("unread 4", "account 1243", "rekordbox 1324", "older move 1", "syncs", "rekordbox 2134", "before apply", "rekordbox 1432"), "2413"),
        # The second sent one too, so it found 4 where nothing says it had been moved.
        (("unread 4", "account 1243", "rekordbox 1324", "older move 1", "syncs", "rekordbox 2134", "older move 1", "rekordbox 1432"), "2413"),
        # Neither sent a move, or both sent every one.
        (("unread 3", "account 1243", "rekordbox 2431", "older before apply", "rekordbox 4213", "older before apply", "rekordbox 2134"), "4321"),
        (("unread 3", "account 3124", "rekordbox 3421", "older pending", "rekordbox 3241", "older pending", "rekordbox 4321"), "3241"),
        # The first skipped rekordbox, so the sync since is still finishing it.
        (("unread 4", "account 1243", "rekordbox 1324", "older move 1 skip", "syncs", "rekordbox 2134", "before apply", "rekordbox 1432"), "2413"),
        # Moved between the two.
        (("unread 4", "rekordbox 1324", "before apply", "account 1423", "rekordbox 2134", "before apply", "rekordbox 1432"), "2143"),
        # From the order before the first one's own last move, 3 reads as moved again.
        (("unread 3", "account 1243", "rekordbox 1423", "older move 1", "syncs", "rekordbox 4321", "move 1", "syncs", "rekordbox 4213"), "4321"),
        # Moved before the first and again between the two, neither having sent a move.
        (("unread 4", "account 1243", "rekordbox 1324", "older before apply", "account 1423", "rekordbox 2134", "before apply", "rekordbox 1432"), "2143"),
        # After three.
        (
            ("unread 4", "account 1243", "rekordbox 1324", "older move 1", "syncs", "rekordbox 2134", "older move 1", "syncs")
            + ("rekordbox 3214", "before apply", "rekordbox 1432"),
            "3241",
        ),
        # A sync that skipped a side since keeps what the second stop kept.
        (("unread 4", "account 1243", "rekordbox 1324", "older move 1", "syncs", "rekordbox 2134", "before apply", "skips account", "rekordbox 1432"), "2413"),
    ],
)
def test_a_move_of_a_track_not_read_leads_after_stops_alone(four, steps, last):
    """R-3102. The order the last stop owed is finished, the track behind the one it was put after."""
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        # Nobody touched Tidal: the first one's own moves are what the second found.
        (("unread 4", "rekordbox 1324", "move 1", "syncs", "rekordbox 2134", "before apply", "rekordbox 1432"), "1432"),
        (("unread 4", "rekordbox 3124", "move 2 skip", "rekordbox 2431", "pending", "rekordbox 4231"), "4231"),
        # Put back between the two, or after both.
        (("unread 4", "account 1243", "rekordbox 1324", "older before apply", "account 1234", "rekordbox 2134", "before apply", "rekordbox 1432"), "1432"),
        (("unread 4", "account 1243", "rekordbox 1324", "older before apply", "rekordbox 2134", "older before apply", "account 1234", "rekordbox 1432"), "1432"),
        # A person moved another one between the two, which reads as this one's move only had the first's never landed.
        (("unread 4", "rekordbox 3124", "older move 1", "syncs", "account 4213", "rekordbox 1243", "syncs", "older move 1", "syncs", "rekordbox 3124"), "3124"),
        # Moved between the two, then put by hand where the first one's move had left it.
        (("unread 4", "rekordbox 1324", "move 1", "syncs", "account 1423", "rekordbox 2134", "syncs", "before apply", "account 4123", "rekordbox 1432"), "1432"),
        # Of two not read, only the one nobody moved reads.
        (("unread 14", "account 2341", "rekordbox 4321", "older move 2", "syncs", "rekordbox 3214", "move 1", "unread 1", "rekordbox 2431", "syncs", "syncs"), "2431"),
    ],
)
def test_after_two_stops_alone_a_track_nobody_moved_leads_nothing(four, steps, last):
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps",
    [
        (first, "syncs", "account 3142", "rekordbox 2134", "syncs", second)
        for first in ("move 1", "move 1 skip", "move 2")
        for second in ("move 1", "move 1 skip")
    ]
    # One that sent none came between.
    + [("move 1", "syncs", "rekordbox 2134", "before apply", "account 1423", "rekordbox 3214", "syncs", "move 1")],
)
def test_a_move_made_after_one_of_several_stops_sent_moves_leads_nothing(four, steps):
    """The order the later one owes has 4 where that order had it, never where the person put it."""
    _told(four, "unread 4", "rekordbox 1324", *steps, "rekordbox 1432", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, "1", "4", "3", "2")


@pytest.mark.parametrize("again", ("3412", "3142"))
def test_a_track_moved_before_a_stop_that_sent_moves_and_again_after_it_leads_nothing(four, again):
    """Or it would lead back where the person first put it."""
    _told(four, "unread 4", "account 1243", "rekordbox 1324", "older move 1", "syncs", f"account {again}")
    _told(four, "rekordbox 2134", "syncs", "move 1", "rekordbox 1432", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, "1", "4", "3", "2")


@pytest.mark.parametrize(
    "first, last",
    [
        # Moved before that stop's moves, it leads. Moved after them, the last order in rekordbox does.
        (("unread 4", "account 1243", "rekordbox 3124", "older move 1", "rekordbox 1324"), "3124"),
        (("unread 2", "rekordbox 4321", "move 1", "account 3214", "syncs", "rekordbox 4213"), "3412"),
    ],
)
def test_a_stop_at_the_job_queue_after_one_that_sent_moves_changes_neither(four, first, last):
    """R-3102. It wrote nothing, so no stopped write says it, and the pair ends as with the one stop alone."""
    _told(four, *first)
    _stops_at_the_queue(four)
    _told(four, "rekordbox 1423" if last == "3124" else "rekordbox 3412", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize("side", SIDES)
def test_a_move_a_stop_alone_took_others_past_is_let_go_of_by_a_sync_that_skips_a_side(four, side):
    """As it was: that sync keeps its order twice, and the first, as it began, is a stop's."""
    _told(four, "unread 4", "account 1243", "rekordbox 1324", "older move 1", "syncs", f"skips {side}")
    assert _said_moved(four) == []
    _told(four, "rekordbox 1432", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, "1", "4", "3", "2")


@pytest.mark.parametrize("first", ("move 1", "move 1 skip"))
@pytest.mark.parametrize("second", ("before apply", "move 1"))
@pytest.mark.parametrize("last", ("1243", "3124"), ids=("as the first found it", "as the second did"))
def test_rekordbox_put_as_either_of_two_stops_found_tidal_is_undone_on_neither(four, first, second, last):
    _told(four, "unread 4", "account 1243", "rekordbox 1324", f"older {first}", "syncs")
    assert four.provider.members == ["t3", "t1", "t2", "t4"]
    _told(four, "rekordbox 2134", f"older {second}", f"rekordbox {last}", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


def test_rekordbox_put_as_the_first_of_two_stops_left_tidal_is_undone_on_neither(four):
    """2 moved on Tidal since, so the second did not find it so."""
    _told(four, "unread 3", "account 3124", "rekordbox 3241", "older move 1", "syncs")
    assert four.provider.members == ["t4", "t3", "t1", "t2"]
    _told(four, "account 4231", "rekordbox 2413", "syncs", "move 1", "syncs", "rekordbox 4312", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, "4", "3", "1", "2")


def test_an_order_made_on_both_sides_stays_though_a_sync_skipped_a_side_while_finishing_a_stop(four):
    """Rekordbox stands as Tidal, asked of what a skipped side keeps too (R-3148)."""
    _told(four, "unread 4", "account 1243", "rekordbox 1324", "older before apply", "skips account", "rekordbox 1243")
    _told(four, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, "1", "2", "4", "3")


@pytest.mark.parametrize("last", ("51243", "12435", "12453"))
def test_an_order_made_on_both_sides_stays_though_the_first_of_two_stops_added_a_track(four, last):
    """5 lands last on Tidal, by that sync's own add, and the second found it there."""
    _told(four, "unread 4", "account 1243")
    four.puts("1", "3", "2", "4", "5", add=("5",))
    _told(four, "older before apply", "rekordbox 21345", "older before apply")
    assert four.provider.members == ["t1", "t2", "t4", "t3", "t5"]
    _told(four, f"rekordbox {last}", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize("stop", (*STOPPED, "pending"))
@pytest.mark.parametrize("moved", ("1243", "4123"))
def test_an_order_made_on_tidal_and_then_in_rekordbox_too_is_undone_on_neither(four, stop, moved):
    """Nothing is in dispute, so the order the stop was making leads nothing."""
    _told(four, "unread 4", f"account {moved}", "rekordbox 1324", f"older {stop}", f"rekordbox {moved}")
    _told(four, "unread", "syncs", "syncs")
    _settled_as(four, *moved)


@pytest.mark.parametrize("stop", (*STOPPED, "pending"))
@pytest.mark.parametrize("asked, last", (("51324", "51243"), ("15324", "12453"), ("13245", "51243")))
def test_an_order_made_on_both_sides_stays_though_the_stopped_sync_added_a_track(four, stop, asked, last):
    """5 lands last on Tidal, by that sync's own add, so where it stands there is no order of a person's."""
    _told(four, "unread 4", "account 1243")
    four.puts(*asked, add=("5",))
    _told(four, f"older {stop}", f"rekordbox {last}", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize("stop", ("before apply", "move 1", "pending"))
def test_a_move_leads_though_the_stopped_sync_added_a_track(four, stop):
    _told(four, "unread 4", "account 1243")
    four.puts("5", "1", "3", "2", "4", add=("5",))
    _told(four, f"older {stop}", "rekordbox 51432", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, "5", "1", "3", "2", "4")


@pytest.mark.parametrize("stop", ("move 1", "move 1 skip"))
def test_rekordbox_put_as_the_moves_of_a_stop_left_tidal_is_undone_on_neither(four, stop):
    _told(four, "unread 4", "account 1243", "rekordbox 1324", f"older {stop}")
    assert four.provider.members == ["t3", "t1", "t2", "t4"]
    _told(four, "rekordbox 3124", "unread", "syncs", "syncs")
    _settled_as(four, "3", "1", "2", "4")


@pytest.mark.parametrize("stop", ("move 1", "move 1 skip"))
def test_rekordbox_put_as_a_stop_left_tidal_stays_though_that_sync_added_a_track(four, stop):
    """All but 5, which that sync's own add put last on Tidal and the person moved in rekordbox alone."""
    _told(four, "unread 4", "account 1243")
    four.puts("1", "3", "2", "4", "5", add=("5",))
    _told(four, f"older {stop}")
    assert four.provider.members == ["t3", "t1", "t2", "t4", "t5"]
    _told(four, "rekordbox 53124", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, "5", "3", "1", "2", "4")


@pytest.mark.parametrize("stop", (*STOPPED, "pending"))
@pytest.mark.parametrize("off, last", (("4", "321"), ("3", "142")), ids=("the track moved", "the one it passed"))
def test_a_move_of_or_past_a_track_taken_out_of_rekordbox_leads_nothing(four, stop, off, last):
    _told(four, "unread 4", "account 1243", "rekordbox 1324", f"older {stop}")
    four.takes_off("rekordbox", off)
    _told(four, f"rekordbox {last}", "unread", "syncs", "syncs")
    _settled_as(four, *last)


def test_a_move_leads_though_a_stopped_run_with_none_before_it_was_continued(four):
    """The stop is one a sync from before R-3054 left, continued since."""
    _told(four, "unread 4", "account 4123", "rekordbox 1324")
    with _before_r3054(four):
        stopped = four.stopped_by(lands=True, move=1, rekordbox="apply")
    four.right()
    exited(four.again("continued", stopped))
    _told(four, "rekordbox 3214", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, "4", "1", "3", "2")


def test_a_stop_from_before_its_order_was_kept_is_finished_as_it_was(four):
    """A store an older version left holds the stopped run and no order beside it."""
    _told(four, "unread 4", "account 1243", "rekordbox 1324", "older move 1")
    pairs.PairStore(four.world.cfg).leave_order(four.pair().account_id, None, ())
    _told(four, "rekordbox 1432", "unread", "syncs", "syncs")
    _settled_as(four, "1", "4", "3", "2")


# ── the same two questions after a skipped sync and a stop (R-3104) ──────────


#: 4 moved on Tidal while it does not read, Tidal skipped by the sync since, and 1, 3, 2, 4 owed next.
SKIPPED_THEN = ("unread 4", "account 1243", "skips rekordbox", "rekordbox 2134", "skips account", "rekordbox 1324")


#: The same, but the skipped sync was one from before R-3054, which rekordbox's order led, so none took the move (R-3108).
KEPT_THEN = ("unread 4", "account 1243", "rekordbox 2134", "older skips account", "rekordbox 1324")


def _tidal(pair: Twice) -> str:
    return "".join(one[1:] for one in pair.provider.members)


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("stop", (*STOPPED, "pending"))
def test_an_order_made_on_both_sides_after_a_skipped_sync_and_a_stop_is_undone_on_neither(four, stop, skipped):
    """The card, and with rekordbox skipped, that sync having put its order on Tidal round the move."""
    _told(four, "unread 4", "account 1243", "skips rekordbox", "rekordbox 2134", f"skips {skipped}")
    stood = _tidal(four)
    assert stood == ("1243" if skipped == "account" else "2413")
    _told(four, "rekordbox 1324", stop, f"rekordbox {stood}", "unread", "syncs", "syncs")
    _settled_as(four, *stood)


@pytest.mark.parametrize("stop", ("move 1", "move 1 skip"))
def test_rekordbox_put_as_a_stop_after_a_skipped_sync_left_tidal_is_undone_on_neither(four, stop):
    _told(four, *SKIPPED_THEN, stop)
    assert _tidal(four) == "3124"
    _told(four, "rekordbox 3124", "unread", "syncs", "syncs")
    _settled_as(four, "3", "1", "2", "4")


@pytest.mark.parametrize("stop", (*STOPPED, "pending"))
@pytest.mark.parametrize("off, last", (("4", "321"), ("3", "142")), ids=("the track moved", "the one it passed"))
def test_a_move_of_or_past_a_track_taken_out_since_leads_nothing_after_a_skipped_sync(four, stop, off, last):
    _told(four, *SKIPPED_THEN, stop)
    four.takes_off("rekordbox", off)
    _told(four, f"rekordbox {last}", "unread", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize("stop", ("before apply", "before skip", "move 1", "pending"))
@pytest.mark.parametrize("off, last", (("", "51243"), ("", "12453"), ("4", "5321")), ids=("first", "among", "4 out"))
def test_both_hold_after_a_skipped_sync_though_the_stopped_one_added_a_track(four, stop, off, last):
    """5 lands last on Tidal, by that sync's own add, so where it stands there is no order of a person's."""
    _told(four, *SKIPPED_THEN[:-1])
    four.puts("1", "5", "3", "2", "4", add=("5",))
    _told(four, stop)
    if off:
        four.takes_off("rekordbox", off)
    _told(four, f"rekordbox {last}", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize("stop", ("before apply", "move 1", "pending"))
@pytest.mark.parametrize("since, last", (((), "1324"), (("rekordbox 4321",), "4321")), ids=("left alone", "another order"))
def test_a_move_leads_after_a_skipped_sync_where_rekordbox_does_not_stand_as_tidal(four, stop, since, last):
    """Over no order made in rekordbox since the sync that took it (R-3108)."""
    _told(four, *SKIPPED_THEN, stop, *since, "unread", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize("last, ends", (("4321", "43721"), ("1234", "12374")), ids=("another order", "as Tidal"))
def test_a_track_rekordbox_never_held_is_none_taken_out_of_it(four, last, ends):
    """7 is on Tidal alone, rekordbox skipped each time, and 4 was moved past it and nothing else."""
    four.provider.members.append("t7")
    _told(four, "rekordbox 2134", "skips rekordbox", "unread 4", "account 21374", "skips rekordbox")
    _told(four, "rekordbox 1234", "skips rekordbox", "rekordbox 1324", "before skip", f"rekordbox {last}")
    assert _tidal(four) == "12374" and "7" not in four.held
    _told(four, "unread", "syncs", "syncs")
    _settled_as(four, *ends)


@pytest.mark.parametrize("stop", ("before apply", "move 1", "pending"))
@pytest.mark.parametrize(
    "off, last, ends",
    (("", "4321", "1324"), ("", "1243", "1243"), ("4", "321", "321"), ("3", "142", "142")),
    ids=("another order", "as Tidal", "4 out", "3 out"),
)
def test_a_move_no_sync_took_leads_after_a_skipped_sync_and_a_stop_by_both_questions(four, stop, off, last, ends):
    """R-3108. But not where both sides stood in one order since, nor past a track taken out.

    "another order" ends as before R-3104 and this: with every track read it ends 4321, the order made last.
    """
    _told(four, *KEPT_THEN, stop)
    assert _said_moved(four, leading=True) == [("1234", "4", "4")]
    if off:
        four.takes_off("rekordbox", off)
    _told(four, f"rekordbox {last}", "unread", "syncs", "syncs")
    _settled_as(four, *ends)


def test_a_move_no_sync_took_past_a_track_rekordbox_never_held_leads(four):
    """7 is on Tidal alone, and is none taken out of rekordbox."""
    four.provider.members.append("t7")
    _told(four, "rekordbox 2134", "skips rekordbox", "unread 4", "account 21374", "rekordbox 1234", "older skips rekordbox")
    assert "7" not in four.held and _said_moved(four, leading=True) == [("21347", "4", "4")]
    _told(four, "rekordbox 1324", "before skip", "rekordbox 4321", "unread", "syncs", "syncs")
    _settled_as(four, "1", "3", "7", "4", "2")


@pytest.mark.parametrize("off, last", (("", "1243"), ("4", "321"), ("3", "142")), ids=("as Tidal", "4 out", "3 out"))
def test_both_questions_are_asked_though_the_stopped_run_was_continued_since(four, off, last):
    """The continue moves nothing again, and is read as the stop it carried on."""
    _told(four, *SKIPPED_THEN, "move 1", "continued")
    if off:
        four.takes_off("rekordbox", off)
    _told(four, f"rekordbox {last}", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


def test_an_order_made_on_both_sides_after_a_skipped_sync_and_two_stops_is_undone_on_neither(four):
    _told(four, *SKIPPED_THEN, "before apply", "rekordbox 2314", "before skip", "rekordbox 1243")
    _told(four, "unread", "syncs", "syncs")
    _settled_as(four, "1", "2", "4", "3")


def test_an_order_made_on_both_sides_since_a_stop_that_sent_moves_is_undone_on_neither(four):
    """Tidal put in another order after the stop, and rekordbox in that one too: both ended 1, 4, 3, 2 before."""
    _told(four, "unread 2", "account 1324", "skips rekordbox", "rekordbox 1243", "skips account", "rekordbox 1432", "move 1")
    _told(four, "account 4312", "rekordbox 4312", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, "4", "3", "1", "2")


# ── the same two questions where a sync skips a side after the stop (R-3148) ─


def _around(skips: str, last: str) -> list[tuple[str, ...]]:
    """Rekordbox put to ``last``, and a sync that skips a side before it or after."""
    return [(f"rekordbox {last}", skips), (skips, f"rekordbox {last}")]


@pytest.mark.parametrize("stop", (*STOPPED, "pending"))
def test_an_order_made_on_both_sides_is_undone_on_neither_though_a_sync_skips_tidal_after_the_stop(four, stop):
    """The card. A sync Tidal's order led took the move first, so it has none left to lead by (R-3108)."""
    _told(four, *SKIPPED_THEN, stop, "rekordbox 1243", "skips account", "unread", "syncs", "syncs")
    _settled_as(four, "1", "2", "4", "3")


@pytest.mark.parametrize("stop", ("before apply", "before skip"))
@pytest.mark.parametrize("since", _around("skips account", "1243"), ids=("skipped last", "skipped first"))
def test_an_order_made_on_both_sides_stays_where_no_sync_took_the_move_before_the_stop(four, stop, since):
    """The card's, the move still kept as one that may lead."""
    _told(four, *KEPT_THEN, stop, *since)
    assert _said_moved(four, leading=True) == [("1234", "4", "4")]
    _told(four, "unread", "syncs", "syncs")
    _settled_as(four, "1", "2", "4", "3")


def test_an_order_made_on_both_sides_stays_after_two_stops_no_sync_from_before(four):
    """Every sync here counts such a move, and none that finished took it."""
    _told(four, "unread 4", "rekordbox 2134", "before skip", "account 1243", "rekordbox 3214", "skips account")
    _told(four, "rekordbox 1324", "before apply", "rekordbox 1243", "skips account", "unread", "syncs", "syncs")
    _settled_as(four, "1", "2", "4", "3")


@pytest.mark.parametrize("stop", ("before apply", "before skip"))
@pytest.mark.parametrize("since", _around("skips account", "1243"), ids=("skipped last", "skipped first"))
def test_an_order_made_on_both_sides_stays_with_no_skipped_sync_but_the_one_after_the_stop(four, stop, since):
    _told(four, "unread 4", "account 1243", "rekordbox 1324", f"older {stop}", *since, "unread", "syncs", "syncs")
    _settled_as(four, "1", "2", "4", "3")


@pytest.mark.parametrize("stop", ("before apply", "before skip"))
def test_rekordbox_put_as_the_stop_found_tidal_stays_though_a_sync_skips_rekordbox_after_it(four, stop):
    _told(four, *KEPT_THEN, stop, "rekordbox 1243", "skips rekordbox", "unread", "syncs", "syncs")
    assert "".join(four.held) == _tidal(four) == "1243"


@pytest.mark.parametrize("stop", ("before apply", "before skip"))
@pytest.mark.parametrize("off, last", (("4", "321"), ("3", "142")), ids=("the track moved", "the one it passed"))
@pytest.mark.parametrize("skipped_first", (True, False))
def test_a_move_of_or_past_a_track_taken_out_leads_nothing_though_a_sync_skips_tidal(four, stop, off, last, skipped_first):
    _told(four, *KEPT_THEN, stop, *("skips account",) * skipped_first)
    four.takes_off("rekordbox", off)
    _told(four, f"rekordbox {last}", *("skips account",) * (not skipped_first), "unread", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize("stop", ("before apply", "before skip"))
@pytest.mark.parametrize(
    "since",
    (("skips account",), *_around("skips account", "4321")),
    ids=("left alone", "another order", "another order since"),
)
def test_a_move_still_leads_after_a_later_skipped_sync_where_rekordbox_does_not_stand_as_tidal(four, stop, since):
    """"another order" ends as before: with every track read it ends 4321, the order made last."""
    _told(four, *KEPT_THEN, stop, *since, "unread", "syncs", "syncs")
    _settled_as(four, "1", "3", "2", "4")


def test_an_order_made_on_both_sides_stays_after_a_later_skipped_sync_though_the_run_was_continued(four):
    _told(four, "unread 2", "account 1342", "rekordbox 1243", "older move 2 skip", "continued", "skips account")
    assert _tidal(four) == "4213"
    _told(four, "rekordbox 4213", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, "4", "2", "1", "3")


@pytest.mark.parametrize("stop", ("before apply", "before skip"))
@pytest.mark.parametrize("since", _around("account 4123", "1234"), ids=("Tidal last", "rekordbox last"))
def test_a_move_made_on_tidal_since_the_stop_is_no_order_it_found(four, stop, since):
    """Rekordbox stands as the stop found Tidal, and 4 was moved there after it: each ends as it did."""
    _told(four, "unread 4", "rekordbox 2134", "skips account", "rekordbox 1324", stop, *since, "skips account")
    _told(four, "unread", "syncs", "syncs")
    assert four.held == ["4", "1", "2", "3"]


@pytest.mark.parametrize("stop", ("before apply", "before skip"))
@pytest.mark.parametrize("off, last", (("", "51243"), ("", "12453"), ("4", "5321")), ids=("first", "among", "4 out"))
def test_both_hold_after_a_later_skipped_sync_though_the_stopped_one_added_a_track(four, stop, off, last):
    """What the stop is known to have found holds 5, its own add, last on Tidal where nobody put it."""
    _told(four, *KEPT_THEN[:-1])
    four.puts("1", "5", "3", "2", "4", add=("5",))
    _told(four, stop, "skips account")
    if off:
        four.takes_off("rekordbox", off)
    _told(four, f"rekordbox {last}", "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize("last, ends", (("4321", "13742"), ("1234", "12374")), ids=("another order", "as Tidal"))
def test_a_track_rekordbox_never_held_is_none_taken_out_though_a_sync_skips_a_side_after_the_stop(four, last, ends):
    """7 is on Tidal alone, and 4 was moved past it and nothing else."""
    four.provider.members.append("t7")
    _told(four, "rekordbox 2134", "skips rekordbox", "unread 4", "account 21374", "rekordbox 1234", "older skips rekordbox")
    _told(four, "rekordbox 1324", "before skip", "skips rekordbox")
    assert "7" not in four.held
    _told(four, f"rekordbox {last}", "unread", "syncs", "syncs")
    _settled_as(four, *ends)


def test_a_track_taken_out_that_only_the_stops_own_moves_passed_leaves_the_move_to_lead(four):
    """3 was moved before 2 on Tidal. The stopped order took it past 4 and behind 2 again, and 4 is what is gone."""
    _told(four, "unread 3", "account 1324", "rekordbox 4321", "older pending", "rekordbox 2431", "skips account")
    four.takes_off("rekordbox", "4")
    _told(four, "rekordbox 312", "unread", "syncs", "syncs")
    _settled_as(four, "2", "1", "3")


def test_rekordbox_put_as_the_last_of_two_stops_found_tidal_stays(four):
    _told(four, *KEPT_THEN, "before apply", "account 4123", "rekordbox 2314", "before skip", "skips account")
    _told(four, "rekordbox 4123", "unread", "syncs", "syncs")
    _settled_as(four, "4", "1", "2", "3")


@pytest.mark.parametrize("stop", ("before apply", "before skip"))
def test_a_move_the_last_of_two_stops_found_is_none_made_since(four, stop):
    """Read off the first stop, whose moves were sent, the move before the second would say the order was made last."""
    _told(four, "unread 4", "account 4123", "rekordbox 2134", "older skips account", "rekordbox 2413", "move 1")
    _told(four, "rekordbox 2431", "account 4213", stop, "skips account")
    four.takes_off("rekordbox", "4")
    _told(four, "rekordbox 321", "unread", "syncs", "syncs")
    _settled_as(four, "3", "2", "1")


def test_rekordbox_stands_as_tidal_though_one_of_two_not_read_still_does_not_and_stands_elsewhere(four):
    """2 does not read yet, so where its row stands is no order the two sides differ in."""
    _told(four, "unread 24", *KEPT_THEN[1:4], "rekordbox 3124", "before apply", "skips account")
    _told(four, "rekordbox 1432", "unread 2", "syncs")
    assert [one for one in four.held if one != "2"] == ["1", "4", "3"]
    assert [one for one in _tidal(four) if one != "2"] == ["1", "4", "3"]


def test_a_track_added_on_tidal_since_the_stop_and_moved_there_leads_after_a_later_skipped_sync(four):
    """5 came after the stop, so what the stop found says nothing of where it was put. As it ended before."""
    _told(four, "unread 4", "rekordbox 2134", "skips account", "rekordbox 1324", "before apply")
    four.right()
    four.provider.members.append("t5")
    _told(four, "unread 45", "skips account", "account 51234", "skips account")
    _told(four, "rekordbox 4321", "unread", "syncs", "syncs")
    _settled_as(four, "1", "3", "4", "5", "2")


def test_a_track_moved_again_on_tidal_since_the_stop_is_judged_by_where_it_was_put_then(four):
    """4 was moved past 3, which is gone, and since the stop past 2 and 1 too. As it ended before."""
    _told(four, "unread 43", "account 1243", "rekordbox 2134", "older skips account", "rekordbox 3421", "pending")
    _told(four, "account 2431", "skips account", "account 4231", "skips account")
    four.takes_off("rekordbox", "3")
    _told(four, "rekordbox 124", "unread", "syncs", "syncs")
    _settled_as(four, "4", "2", "1")


def _with_five(four, before: tuple[str, ...], held: str, *after: str) -> None:
    """``before``, then 5 added in rekordbox where ``held`` has it, for the stop ``after`` begins with to add on Tidal."""
    _told(four, *before)
    four.puts(*held, add=("5",))
    _told(four, *after)


@pytest.mark.parametrize(
    "u, moved, first, held, after, ends",
    [
        ("3", "1243", "3142", "31452", ("move 1 skip", "rekordbox 24351", "skips account", "skips rekordbox", "account 24531"), "24531"),
        ("3", "1243", "2134", "25134", ("before apply", "skips account", "rekordbox 12435", "skips account", "account 12453"), "12453"),
        ("3", "1243", "2134", "25134", ("before apply", "rekordbox 12435", "account 12453", "skips account"), "12453"),
        ("4", "1243", "2134", "54213", ("pending", "skips account", "account 45213"), "45213"),
        ("3", "3124", "4132", "41352", ("before apply", "skips rekordbox", "account 41532"), "41532"),
    ],
    ids=("agreed after two", "agreed before it", "skipped once it moved", "never agreed", "rekordbox skipped"),
)
def test_a_track_moved_last_on_tidal_past_one_the_stop_added_stays_where_it_was_put(four, u, moved, first, held, after, ends):
    """Review 1. The two sides differ in where it stands to 5 alone, which the stop is not known to have found."""
    before = (f"unread {u}", f"account {moved}", f"rekordbox {first}", "older skips account")
    _with_five(four, before, held, *after, "unread", "syncs", "syncs")
    _settled_as(four, *ends)


def test_a_track_moved_last_on_tidal_past_one_a_person_added_there_since_the_stop_still_leads(four):
    """Review 1. As it ended before, and as it does with no order of rekordbox's."""
    _told(four, "unread 3", *KEPT_THEN[1:4], "rekordbox 2143", "before apply")
    four.right()
    four.provider.members.append("t5")
    _told(four, "skips account", "rekordbox 12435", "skips account", "account 12453", "unread", "syncs", "syncs")
    _settled_as(four, "2", "1", "4", "5", "3")


@pytest.mark.parametrize("last", ("421", "412"))
@pytest.mark.parametrize("since", ((), ("skips account",)), ids=("read at once", "skipped since"))
def test_a_track_moved_last_on_tidal_past_those_rekordbox_holds_leads_though_one_it_first_passed_is_gone(four, last, since):
    """Review 2. 4 was put first, and since the stop behind 1 and 2 again, where only 3 is not back as it was known."""
    _told(four, "unread 4", "account 4123", *KEPT_THEN[2:], "before apply", "skips account")
    four.takes_off("rekordbox", "3")
    _told(four, f"rekordbox {last}", "account 1243", *since, "unread", "syncs", "syncs")
    _settled_as(four, "1", "2", "4")


def test_a_move_past_a_track_rekordbox_does_not_hold_yet_made_last_on_tidal_stays(four):
    """Review 6. 4 was moved past 6, which Tidal alone holds, after rekordbox was put as the stop found Tidal."""
    _told(four, "unread 2", "account 2134", "rekordbox 3214", "older skips account", "rekordbox 3241", "move 2")
    _told(four, "rekordbox 1432", "syncs", "skips rekordbox")
    four.provider.members.append("t6")
    _told(four, "skips rekordbox", "rekordbox 2134", "account 21436", "unread", "syncs", "syncs")
    _settled_as(four, "2", "1", "4", "3", "6")


def test_a_move_the_stop_does_not_show_past_any_track_leads_as_before(four):
    """No record tells what 4 passed there. With every track read it ends 4312, the order made last."""
    _told(four, "unread 4", "account 1423", "rekordbox 4123", "older skips account", "rekordbox 2341", "move 2")
    _told(four, "rekordbox 4123", "pending", "skips account", "rekordbox 4312", "unread", "syncs", "syncs")
    _settled_as(four, "1", "4", "2", "3")


def _asked_past_the_stop(kept, *, now, reading, rekordbox, gone=(), leading=None):
    """The rule asked alone, of a stop that found 1, 2, 4, 3: no history driven here tells these from without them."""
    stop = SimpleNamespace(start=tuple("1243"), ways=(tuple("1243"),))
    left = pairs.OrderLeft((), (), "rekordbox", "2026-10-01T00:00:00+00:00", unseen=kept, leading=leading)
    held = SimpleNamespace(order_ways=((tuple("1243"), tuple(reading)),) if "5" in reading else ())
    return pair_plan._leads_past_stop(
        held, left, stop, reading, now, rekordbox, gone=frozenset(gone), own=(), alias=lambda one: one.replace("9", "2")
    )


def test_a_track_not_read_yet_that_came_after_the_stop_says_nothing_of_the_one_that_reads():
    """Review 4. 5 was added on Tidal since and does not read, and rekordbox stands as the stop found Tidal."""
    kept = (pairs.Unseen(tuple("1234"), ("4",), ("4",)), pairs.Unseen(tuple("12435"), ("5",)))
    asked = {"reading": "13245", "rekordbox": "1243"}
    assert not _asked_past_the_stop(kept, now="1324", **asked)
    assert _asked_past_the_stop(kept, now="13245", **asked)


def test_another_release_moved_since_the_stop_is_told_by_the_track():
    """Review 7. 9 is another release of 2, and 4 was moved past it alone."""
    kept = (pairs.Unseen(tuple("1234"), ("4",), ("4",)),)
    assert _asked_past_the_stop(kept, now="1423", reading="1493", rekordbox="1243")
    assert not _asked_past_the_stop(kept, now="1243", reading="1943", rekordbox="1423", gone="3")


def test_a_move_a_sync_has_let_lead_is_not_asked_of_again():
    """R-3108. Of 4 and 2, both kept as unread, only 4 may still lead, and what it passed is gone from rekordbox."""
    four, two = pairs.Unseen(tuple("1324"), ("4",), ("4",)), pairs.Unseen(tuple("1432"), ("2",), ("2",))
    asked = {"now": "124", "reading": "1243", "rekordbox": "214", "gone": "3"}
    assert not _asked_past_the_stop((four, two), leading=(four,), **asked)
    assert _asked_past_the_stop((four, two), **asked)


@pytest.mark.parametrize("since", ((), ("account 1243",)), ids=("not moved since", "moved since"))
def test_one_of_two_not_read_reads_where_a_track_is_gone_from_rekordbox_and_a_sync_skipped_a_side(four, since):
    """Review 3. 2 is on no list the question may be asked of while it does not read."""
    _told(four, "unread 24", "account 2143", "rekordbox 1324", "older skips account", "rekordbox 3124", "before apply", "skips account")
    four.takes_off("rekordbox", "3")
    _told(four, "rekordbox 421", *since, "unread 2", "syncs", "syncs")
    assert ("".join(four.held), _tidal(four)) == (("142", "124") if since else ("421", "241"))


@pytest.mark.parametrize(
    "stopped, last",
    ((("rekordbox 1432", "move 1"), "3241"), (("rekordbox 4312", "lost 1", "account 2314"), "2314")),
    ids=("as its moves left it", "moved again since"),
)
def test_rekordbox_put_as_tidal_stands_after_two_later_skipped_syncs_is_undone_on_neither(four, stopped, last):
    """Tidal no longer stands as the stop found it, so only that the two sides agree says it."""
    _told(four, "unread 1", "account 2341", "rekordbox 3124", "older skips account", *stopped, "skips account", "skips account")
    assert _tidal(four) == last
    _told(four, f"rekordbox {last}", "unread", "syncs", "syncs")
    _settled_as(four, *last)


def test_neither_question_is_asked_once_a_later_sync_kept_an_order_of_its_own(four):
    """The first sync since put the stopped order on Tidal, and the second was finishing nothing. As it ended before."""
    _told(four, "unread 2", "account 1342", "rekordbox 4123", "older skips account", "rekordbox 2314", "before skip")
    _told(four, "skips rekordbox", "skips rekordbox", "rekordbox 1342", "unread", "syncs", "syncs")
    _settled_as(four, "3", "1", "4", "2")
