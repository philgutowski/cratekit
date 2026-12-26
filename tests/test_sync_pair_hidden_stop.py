"""R-3025: a stopped sync that skipped rekordbox never hides what an earlier one brought into it. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.modules.outbound import tidal_account
from cratekit.sync import held_plan, pair_read, pair_stopped, pair_write
from cratekit.sync.pair_model import STEP_DATES
from tests._sync_builders import exited, failed
from tests.test_outbound_failed_add_read_back import lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import VERB, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_settle import _listed_unread
from tests.test_sync_pair_stopped_order import _line
from tests.test_sync_pair_two_stops import (
    NOON,
    MovingPlaylist,
    Twice,
    _first_sent_moves,
    _first_wrote_rekordbox,
    _read,
    _Record,
)
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

SIDES = pytest.mark.parametrize("side", ("rekordbox", "account"))


def _at_its_last_move(pair: Twice) -> None:
    """Its add landed, and the last of its two moves reached Tidal with no answer."""
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", move=2)


def _drops(*_args, **_order):
    raise lost()


def _before_a_move(pair: Twice, *also: str) -> None:
    """Its add landed, and the connection dropped as its order began, no move sent."""
    sent = len(pair.provider.moves)
    pair.puts("1", "4", "3", "2", *also, "5", add=("4",))
    with pair.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        failed(gated(rekordbox="skip"))
    assert len(pair.provider.moves) == sent and "t4" in pair.provider.members


def _after_its_removal(pair: Twice) -> None:
    """2 taken off landed, then the add after it raised."""
    pair.takes_off("rekordbox", "2")
    pair.puts("1", "4", "3", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    assert "t2" not in pair.provider.members


def _after_its_first_add(pair: Twice) -> None:
    """4 landed, then the request for 6 raised."""
    pair.monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    pair.puts("1", "4", "6", "3", "2", "5", add=("4", "6"))
    pair.stopped_by(lands=True, rekordbox="skip", add=2)


@SIDES
@pytest.mark.parametrize(
    "second, wanted",
    (
        (_at_its_last_move, "1432"), (_before_a_move, "1432"),
        (_after_its_removal, "143"), (_after_its_first_add, "14632"),
    ),
    ids=("last-move", "before-a-move", "removal", "first-add"),
)
def test_a_track_the_first_stop_brought_in_taken_off_since_stays_off(pair, side, second, wanted):
    _first_wrote_rekordbox(pair)
    second(pair)
    pair.takes_off(side, "5")
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, *wanted)


@pytest.mark.parametrize("first", (_first_wrote_rekordbox, _first_sent_moves), ids=("wrote", "moved"))
@pytest.mark.parametrize("stop", ({"move": 1}, {"add": 1}), ids=("a-move", "the-add"))
def test_a_track_the_second_stop_took_off_and_a_person_put_back_is_kept(pair, first, stop):
    """Whichever of the two is read for its moves, the second alone knows it took 5 off."""
    if first is _first_sent_moves:
        pair.provider.members.append("t5")
    first(pair)
    pair.takes_off("rekordbox", "5")
    pair.puts("1", "4", "3", "2", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", **stop)
    assert "t5" not in pair.provider.members
    pair.provider.members.append("t5")
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, "1", "4", "3", "2", "5")


def test_a_track_taken_off_tidal_before_the_second_stop_comes_off_rekordbox(pair):
    """That stop skipped rekordbox, so the removal is still owed there."""
    _first_wrote_rekordbox(pair)
    pair.takes_off("account", "5")
    _before_a_move(pair)
    assert "5" in pair.held
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "4", "3", "2")


@SIDES
def test_a_track_the_second_stop_added_taken_off_since_stays_off(pair, side):
    _first_wrote_rekordbox(pair)
    _before_a_move(pair)
    pair.takes_off(side, "4")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "3", "2", "5")


@pytest.mark.parametrize("when", ("before", "after"))
def test_a_track_off_both_sides_and_put_back_on_tidal_since_the_second_stop_is_kept(pair, when):
    """The second stop held it on neither side, or its date there is later than that stop."""
    _first_wrote_rekordbox(pair)
    if when == "before":
        pair.takes_off("rekordbox", "5")
        pair.takes_off("account", "5")
        pair.puts("1", "4", "3", "2", add=("4",))
        pair.stopped_by(lands=True, rekordbox="skip", move=2)
    else:
        _at_its_last_move(pair)
        pair.takes_off("rekordbox", "5")
        pair.takes_off("account", "5")
        pair.world.dates["t5"] = datetime.now(UTC)
    pair.provider.members.append("t5")
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, "1", "4", "3", "2", "5")


def test_a_track_put_back_on_tidal_between_the_stops_and_taken_off_in_rekordbox_since_stays_off(pair):
    """The second stop held it on both sides, so its later date is no change since; Tidal's order leads."""
    pair.world.dates.update({one: datetime.now(UTC) - timedelta(days=9) for one in ("t1", "t2")})
    pair.puts("1", "2", "6", add=("6",))
    exited(sync())
    assert pair.pair().account_added["t2"]
    pair.provider.members.append("t5")
    pair.puts("1", "3", "2", "6", add=("3",))
    pair.stopped_by(lands=True, add=1)
    pair.takes_off("account", "2")
    pair.provider.members.append("t2")
    pair.world.dates["t2"] = datetime.now(UTC)
    pair.puts("1", "4", "3", "2", "6", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", move=1)
    pair.takes_off("rekordbox", "2")
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, "1", "4", "6", "5", "3")


@pytest.mark.parametrize("order", ("24315", "13425"))
def test_an_order_made_in_rekordbox_after_a_sync_past_both_stops_leads(pair, order):
    """That sync skipped rekordbox, so no record says the order it sent, and the second stop's is not it."""
    _first_wrote_rekordbox(pair)
    _before_a_move(pair)
    pair.right()
    pair.puts("1", "3", "4", "2", "5")
    exited(gated(rekordbox="skip"))
    assert pair.provider.members == ["t1", "t3", "t4", "t2", "t5"]
    pair.puts(*order)
    exited(sync())
    _settled_as(pair, *order)


def test_an_order_made_in_rekordbox_after_a_sync_past_the_first_stops_own_order_leads(pair):
    """The later sync took both sides back from the first stop's order, so that order is no longer what a change is from."""
    pair.provider.members.append("t5")
    pair.puts("2", "3", "1", add=("3",))
    pair.stopped_by(lands=True, add=1)
    _before_a_move(pair)
    pair.right()
    pair.puts("1", "3", "4", "2", "5")
    exited(gated(rekordbox="skip"))
    assert pair.provider.members == ["t1", "t3", "t4", "t2", "t5"]
    pair.puts("2", "4", "3", "1", "5")
    exited(sync())
    _settled_as(pair, "2", "4", "3", "1", "5")


def test_a_track_moved_in_rekordbox_after_a_sync_past_a_pending_stop_and_a_later_one_leads(pair):
    """The first is read for its moves, so its own order is the one a change is measured against."""
    pair.provider.members.append("t5")
    _first_sent_moves(pair)
    _before_a_move(pair)
    pair.right()
    pair.puts("1", "3", "4", "2", "5")
    exited(sync())
    pair.puts("2", "4", "3", "1", "5")
    exited(sync())
    _settled_as(pair, "2", "4", "3", "1", "5")


def test_an_order_settled_on_tidal_between_the_stops_leads_the_first_ones(pair):
    """It is the order the pair last held, so read against the snapshot it would be no change of the person's."""
    pair.puts("2", "3", "1", "6", add=("3", "6"))
    pair.stopped_by(lands=True, move=1)
    pair.right()
    for order, readings in ((("1", "6", "3", "2"), 3), (("1", "6", "2", "3"), 2)):
        pair.provider.members[:] = [f"t{one}" for one in order]
        for _ in range(readings):
            gated(rekordbox="skip", account="skip")
    pair.puts("2", "4", "3", "1", "6", add=("4",))
    pair.stopped_by(lands=False, rekordbox="skip", add=1)
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "6", "2", "4", "3")


def test_the_gate_names_the_earlier_stop_whose_rekordbox_write_is_read(pair):
    _first_wrote_rekordbox(pair)
    first = _read_back_run()
    _before_a_move(pair)
    pair.takes_off("rekordbox", "5")
    pair.right()
    assert f"what run {first} left in rekordbox, stopped too, is read" in _line(VERB, pair.account_id)


def _first_brought(pair: Twice, dated: timedelta | None = timedelta(hours=-2)) -> None:
    """The first stop brought 5 into rekordbox, Tidal dating a person's add of it ``dated`` from now."""
    if dated is not None:
        pair.world.dates["t5"] = datetime.now(UTC) + dated
    _first_wrote_rekordbox(pair)


def _nothing_landed(pair: Twice) -> None:
    """A second stop with rekordbox skipped, its only add known not to have landed."""
    pair.puts("1", "4", "3", "2", *(["5"] if "5" in pair.held else []), add=("4",))
    pair.stopped_by(lands=False, rekordbox="skip", add=1)


def _put_back(pair: Twice, row: str, dated: datetime | None) -> None:
    """A track off both sides, put back on Tidal by a person."""
    pair.takes_off("rekordbox", row)
    pair.takes_off("account", row)
    pair.provider.members.append(f"t{row}")
    pair.world.dates.pop(f"t{row}", None)
    if dated is not None:
        pair.world.dates[f"t{row}"] = dated


@pytest.mark.parametrize("dated", (timedelta(hours=-2), None), ids=("dated-then", "undated-then"))
@pytest.mark.parametrize("second", ("none", "before", "after"))
def test_a_track_one_stop_brought_in_off_both_sides_and_put_back_on_tidal_is_kept(pair, dated, second):
    """The card: that stop alone is read for what each side held, whatever a second that landed nothing did."""
    _first_brought(pair, dated)
    if second == "before":
        _nothing_landed(pair)
    _put_back(pair, "5", datetime.now(UTC))
    if second == "after":
        _nothing_landed(pair)
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, *(("1", "3", "2", "5") if second == "none" else ("1", "4", "3", "2", "5")))


@pytest.mark.parametrize("ahead", (-7200, 0, 60), ids=("long-before", "just-before", "clock-ahead"))
@pytest.mark.parametrize("second", ("none", "nothing-landed", "part-landed"))
def test_a_track_a_stop_brought_in_taken_off_in_rekordbox_alone_stays_off(pair, ahead, second):
    """Nobody touched 5 on Tidal since, so its date there is the one the stop read, however late it reads."""
    _first_brought(pair, timedelta(seconds=ahead))
    if second != "none":
        (_nothing_landed if second == "nothing-landed" else _before_a_move)(pair)
    pair.takes_off("rekordbox", "5")
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, *("132" if second == "none" else "1432"))


def test_a_track_tidal_lists_as_two_releases_taken_off_in_rekordbox_alone_stays_off(pair):
    """The later release's date is one the stop read too, so it is no change of the other's."""
    pair.world.codes["t9"] = pair.world.codes["t2"]
    pair.world.dates.update({"t2": datetime.now(UTC) - timedelta(hours=2), "t9": datetime.now(UTC)})
    pair.provider.members.append("t9")
    exited(sync())
    assert pair.held == ["1", "2"] and pair.pair().account_added["t9"]
    pair.world.dates["t9"] = datetime.now(UTC) + timedelta(seconds=60)
    _first_wrote_rekordbox(pair)
    pair.takes_off("rekordbox", "2")
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, "1", "3", "5")


def test_a_stop_keeps_the_date_of_each_track_it_read_on_tidal_and_none_for_its_own_add(pair):
    pair.world.dates.update({"t1": datetime.now(UTC), "t3": datetime.now(UTC)})
    _first_wrote_rekordbox(pair)
    assert "t3" in pair.provider.members
    assert _kept_dates() == {"t1": pair.world.dates["t1"].isoformat(), "t2": "", "t5": ""}


def test_a_date_from_before_the_stop_that_its_older_list_did_not_show_is_no_change_since(pair):
    """The stop was planned from a list Tidal served with 5's earlier date, a person having put it back before that."""
    _first_brought(pair)
    pair.world.dates["t5"] += timedelta(hours=1)
    pair.takes_off("rekordbox", "5")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "3", "2")


@pytest.mark.parametrize("back", (False, True), ids=("in-rekordbox-alone", "put-back"))
def test_a_second_stops_own_add_dated_as_it_landed_is_told_from_one_put_back(pair, back):
    """The date of its own add is no later than that stop's order, and a person's is."""
    _first_wrote_rekordbox(pair)
    pair.world.dates["t4"] = datetime.now(UTC)
    _before_a_move(pair)
    if back:
        _put_back(pair, "4", datetime.now(UTC))
    else:
        # Its row gone outright, so rekordbox says no moment for the removal.
        pair.world.sql("DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = '4'", pair.rekordbox)
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, *("14325" if back else "1325"))


def _kept_dates() -> dict:
    """What the one stopped write kept of Tidal's dates."""
    (record,), _problems = held_plan.carried()
    ((_key, steps),) = record.done.items()
    return steps[STEP_DATES]


@pytest.mark.parametrize("ahead", (0, 60), ids=("clocks-level", "clock-ahead"))
@pytest.mark.parametrize("outright", (False, True), ids=("flagged", "row-gone"))
@pytest.mark.parametrize("lands", (None, True, False), ids=("answered", "landed-and-raised", "raised"))
def test_a_track_a_later_sync_put_on_tidal_itself_taken_off_in_rekordbox_since_stays_off(
    pair, ahead, outright, lands
):
    """Off both sides and back in rekordbox since the stop, so the add is that sync's own and its date no person's."""
    _first_brought(pair)
    assert set(_kept_dates()) == {"t1", "t2", "t5"}
    pair.takes_off("rekordbox", "5")
    pair.takes_off("account", "5")
    pair.right()
    pair.add("5")
    if lands is None:
        exited(gated(rekordbox="skip"))
    else:
        pair.stopped_by(lands=lands, rekordbox="skip", add=1)
    assert ("t5" in pair.provider.members) is (lands is not False)
    assert all("t5" not in steps.get(STEP_DATES, {}) for one in held_plan.carried()[0] for steps in one.done.values())
    pair.world.dates["t5"] = datetime.now(UTC) + timedelta(seconds=ahead)
    if outright:
        pair.world.sql("DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = '5'", pair.rekordbox)
    else:
        pair.takes_off("rekordbox", "5")
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, "1", "3", "2")


def test_a_track_put_back_on_tidal_and_then_taken_off_in_rekordbox_stays_off(pair):
    """Both are changes since the stop, and the later one stands."""
    _first_brought(pair)
    pair.world.dates["t5"] = datetime.now(UTC)
    pair.takes_off("rekordbox", "5")
    pair.world.sql(
        "UPDATE djmdSongPlaylist SET updated_at = ? WHERE PlaylistID = ? AND ContentID = '5'",
        (datetime.now(UTC) + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S.%f +00:00"), pair.rekordbox,
    )
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "3", "2")


@pytest.mark.parametrize("how", ("undated", "an-older-list", "an-earlier-version"))
def test_a_track_put_back_that_no_date_shows_is_taken_off_as_it_was(pair, how):
    """With no later date from Tidal, or none kept to hold it to, it reads as taken off in rekordbox alone."""
    _first_brought(pair)
    if how == "an-earlier-version":
        (record,), _problems = held_plan.carried()
        ((key, steps),) = record.done.items()
        held_plan.carry(held_plan.Steps(record.run_id, record.digest, {key: {**steps, STEP_DATES: None}}), key)
    was = pair.world.dates["t5"]
    _put_back(pair, "5", {"undated": None, "an-older-list": was}.get(how, datetime.now(UTC)))
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "3", "2")


def test_one_stop_alone_dates_nothing_it_added_as_put_back(pair):
    """Tidal's clock can run ahead of this one's, so its date for the stop's own add can be later."""
    pair.puts("1", "3", "2", add=("3",))
    with pair.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        failed(gated())
    pair.world.dates["t3"] = datetime.now(UTC) + timedelta(seconds=5)
    pair.takes_off("rekordbox", "3")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2")


@pytest.mark.parametrize("ahead", (0, 60))
def test_a_track_the_snapshot_dated_ahead_of_this_clock_taken_off_since_stays_off(pair, ahead):
    """Nobody touched 1 on Tidal, so the date the snapshot recorded is no change, however late it reads."""
    pair.world.dates["t1"] = datetime.now(UTC) + timedelta(seconds=ahead)
    pair.puts("1", "2", "6", add=("6",))
    exited(sync())
    assert pair.pair().account_added["t1"]
    pair.provider.members.append("t5")
    pair.puts("1", "3", "2", "6", add=("3",))
    pair.stopped_by(lands=True, add=1)
    _before_a_move(pair, "6")
    pair.takes_off("rekordbox", "1")
    pair.right()
    exited(sync())
    _settled_as(pair, "4", "3", "2", "6", "5")


def test_a_row_only_the_first_stop_linked_taken_off_is_read_as_its_track(pair):
    """Tidal named 5 no more as the second stopped, so it asked nothing of it and linked nothing to it."""
    _first_wrote_rekordbox(pair)
    pair.takes_off("rekordbox", "5")
    with pair.monkeypatch.context() as unnamed:
        _listed_unread(unnamed, "t5")
        pair.puts("1", "4", "3", "2", add=("4",))
        pair.stopped_by(lands=True, rekordbox="skip", move=1)
    assert "t5" in pair.provider.members
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, "1", "4", "3", "2")


@SIDES
def test_the_first_of_three_stops_is_not_hidden_by_the_two_after_it(pair, side):
    """5 the first brought in, and 4 the second added, each taken off after a later stop."""
    _first_wrote_rekordbox(pair)
    _before_a_move(pair)
    pair.takes_off(side, "4")
    pair.puts("6", "1", "3", "2", "5", *(["4"] if side == "account" else []), add=("6",))
    pair.right()
    pair.stopped_by(lands=True, rekordbox="skip", move=1)
    pair.takes_off(side, "5")
    pair.right()
    for _ in range(3):
        exited(sync())
    _settled_as(pair, "6", "1", "3", "2")


def _read_back_run() -> str:
    (one,), _problems = held_plan.carried()
    return one.run_id


# ── the records read together ───────────────────────────────────────────────


def _bases(*records: _Record) -> list[str]:
    return [one.run_id for one in _read(*records).bases]


def test_the_bases_are_read_from_the_latest_stop_that_wrote_rekordbox_and_each_since():
    one, two, three = _Record("one", 0), _Record("two", 1), _Record("three", 2, written=False)
    four = _Record("four", 3, written=False)
    beside = _Record("five", 4, written=False, finishes="four", beside=True)
    assert _bases(one) == ["one"] and _bases(one, two) == ["two"]
    assert _bases(four, beside, one, three, two) == ["two", "three", "four"]
    # One read for its moves over later stops is not alone in what it left.
    assert _bases(_Record("one", 0, moved=True), three) == ["one", "three"]
    # None wrote rekordbox by the one that stands, so neither base moves.
    assert _bases(three, four) == [] and _bases(_Record("one", 0, moved=True, written=False), two) == []


def test_a_stop_a_later_run_finished_gives_no_base():
    finished = _Record("two", 1)
    finished.done["pair"]["done"] = "pair"
    assert _bases(_Record("one", 0), finished, _Record("three", 2, written=False)) == []


def _dated(records: list[_Record]) -> pair_stopped.StoppedWrite:
    return pair_stopped.with_dates(_read(*records), records, new="new:", made="made", dates="dates")


def _left(*writes: dict, dates: tuple[dict, ...] = ()) -> pair_stopped.LeftOnBoth:
    """What these stops left, a track ``a`` on the account being the row ``a`` in rekordbox."""
    records = [_Record(f"run-{at}", at, written=not at, **one) for at, one in enumerate(writes)]
    for record, said in zip(records, dates, strict=False):
        record.done["pair"]["dates"] = said
    return pair_stopped.left_on_both(_dated(records).bases, track=str, row=str)


def test_a_later_stop_moves_only_a_track_both_sides_held_or_neither():
    first = {
        "start": ["both", "owed-a", "owed-r", "gone", "a-only"],
        "target": ["both", "unlanded", "owed-a", "owed-r", "gone", "a-only"],
        "rekordbox": [("both", "1"), ("owed-a", "2"), ("owed-r", "3"), ("gone", "4"), ("unlanded", "5")],
    }
    # Since: "owed-a" off Tidal, "owed-r" off rekordbox, "gone" off both, one new on each side.
    second = {
        "start": ["new-a", "both", "owed-r", "a-only", "added"],
        "target": ["added", "new-a", "both", "owed-r", "a-only"],
        "rekordbox": [("added", "6"), ("both", "9"), ("owed-a", "2"), ("unlanded", "5"), ("new-r", "7")],
    }
    alone = _left(first)
    assert alone.account == ("both", "owed-a", "owed-r", "gone", "a-only") and not alone.agreed
    assert alone.rekordbox == tuple(first["rekordbox"])
    both = _left(first, second)
    assert sorted(both.account) == ["a-only", "added", "both", "owed-a", "owed-r"]
    assert sorted(both.rekordbox, key=lambda one: one[1]) == [
        ("owed-a", "2"), ("owed-r", "3"), ("unlanded", "5"), ("added", "6"), ("both", "9"),
    ]
    assert both.agreed == dict.fromkeys(("added", "both"), NOON + timedelta(minutes=1))
    # A third moves them on from there: "added" off both, "unlanded" landed.
    third = {"start": ["both", "unlanded"], "target": ["both"], "rekordbox": [("both", "9"), ("unlanded", "5")]}
    last = _left(first, second, third)
    assert sorted(last.account) == ["both", "unlanded"]
    assert dict(last.rekordbox) == {"both": "9", "unlanded": "5"}
    assert last.agreed["unlanded"] == NOON + timedelta(minutes=2)


def test_a_tracks_date_is_from_the_stop_its_place_is_read_from():
    first = {
        "start": ["both", "owed", "alone"], "target": ["both", "owed", "alone"],
        "rekordbox": [("both", "1"), ("owed", "2"), ("alone", "3")],
    }
    # "owed" was off rekordbox as the second began, so its date there says nothing of the base.
    second = {
        "start": ["both", "owed", "new"], "target": ["both", "owed", "new"],
        "rekordbox": [("both", "1"), ("new", "4")],
    }
    dates = ({"both": "one", "owed": "one", "alone": "one"}, {"both": "two", "owed": "two", "new": "two"})
    assert dict(_left(first, dates=dates).dates) == dates[0]
    assert dict(_left(first, second, dates=dates).dates) == {"both": "two", "owed": "one", "alone": "one", "new": "two"}


@pytest.mark.parametrize("said, read", ((None, {}), ("t1", {}), ({"t1": 7, "t2": "", "t3": "x"}, {"t2": "", "t3": "x"})))
def test_a_date_that_does_not_read_is_as_one_never_kept(said, read):
    record, other = _Record("one", 0), _Record("one", 0)
    record.done["pair"]["dates"] = said
    other.done = {"another": {"dates": {"t9": "x"}}}
    (base,) = _dated([record]).bases
    assert dict(base.dates) == read
    # What the same run kept of another pair is not this one's.
    beside = pair_stopped.with_dates(_read(record), [record, other], new="new:", made="made", dates="dates")
    assert dict(beside.bases[0].dates) == read


@pytest.mark.parametrize("passed", (False, True))
def test_a_stop_the_pairs_snapshot_has_passed_gives_no_base(passed):
    """Its own steps can outlive the snapshot that let its carried record go."""
    write = _read(_Record("one", 0), _Record("two", 2, written=False))
    reader = SimpleNamespace(stopped=({"pair": (NOON + timedelta(minutes=2), write)}, ()), carried=())
    held = SimpleNamespace(marked="", synced=(NOON + timedelta(minutes=1 if passed else -1)).isoformat())
    found = pair_read._Reader.stopped_write(reader, "pair", held)
    assert found.run_id == "two" and bool(found.bases) is not passed


# ── R-3045: the date Tidal gave a stopped write's own add ───────────────────


class Dating:
    """Tidal's own clock, ``ahead`` of this one: it dates each track it takes, and serves the date to every read."""

    def __init__(self, pair: Twice, ahead: timedelta) -> None:
        self.pair, self.ahead = pair, ahead
        #: What a read of the write's serves in place of a track's date now.
        self.served: dict[str, datetime | None] = {}
        #: Each playlist says when its last track was added, as the client reads it inside an add (R-3059).
        self.says_last = False
        listed, sent = MovingPlaylist.tracks, MovingPlaylist.add

        def tracks(one, limit=None, offset=0):
            dates = {**pair.world.dates, **self.served}
            return [SimpleNamespace(id=x.id, date_added=dates.get(x.id)) for x in listed(one, limit, offset)]

        def add(one, media_ids, allow_duplicates=False):
            before = set(pair.provider.members)
            try:
                return sent(one, media_ids, allow_duplicates)
            finally:
                pair.world.dates.update(dict.fromkeys(set(pair.provider.members) - before, self.now()))
                one.num_tracks = pair.provider.declared

        pair.monkeypatch.setattr(MovingPlaylist, "tracks", tracks)
        def last(_one):
            return max((at for at in pair.world.dates.values() if at is not None), default=None) if self.says_last else None

        pair.monkeypatch.setattr(MovingPlaylist, "add", add)
        pair.monkeypatch.setattr(MovingPlaylist, "last_item_added_at", property(last), raising=False)

    def now(self) -> datetime:
        return datetime.now(UTC) + self.ahead


AHEAD = pytest.mark.parametrize("ahead", (0, 60), ids=("clocks-level", "clock-ahead"))
OUTRIGHT = pytest.mark.parametrize("outright", (False, True), ids=("flagged", "row-gone"))


def _own_adds_read_back(pair: Twice, *, move: int = 1, lands: bool = True) -> str:
    """One stop: its adds of 3 and 4 landed, and it read the list back before the move it stopped at."""
    pair.puts("1", "3", "2", "4", add=("3", "4"))
    run_id = pair.stopped_by(lands=lands, move=move)
    assert {"t3", "t4"} <= set(pair.provider.members) and pair.pair().account == ("t1", "t2")
    return run_id


def _before_its_last_move(pair: Twice) -> None:
    """A second stop with rekordbox skipped: its add of 4 landed, and every move of its order."""
    pair.puts("1", "4", "3", "2", "5", add=("4",))
    pair.stopped_by(lands=True, rekordbox="skip", move=3)
    assert pair.provider.members == ["t1", "t4", "t3", "t2", "t5"]


def _read_back_by_the_add(pair: Twice) -> None:
    """Tidal's answer left 3 out, so the add itself read the list back, and the connection dropped before the order's."""
    pair.puts("1", "3", "2", "4", add=("3", "4"))
    pair.provider.unsaid = {"t3"}
    with pair.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        failed(gated())
    assert {"t3", "t4"} <= set(pair.provider.members)


def _off_in_rekordbox(pair: Twice, row: str, outright: bool) -> None:
    if outright:
        pair.world.sql("DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = ?", pair.rekordbox, row)
    else:
        pair.takes_off("rekordbox", row)


def _synced(pair: Twice) -> str:
    """What both sides hold once the syncs after are done, the same on each."""
    pair.right()
    for _ in range(3):
        exited(sync())
    assert pair.provider.members == [f"t{one}" for one in pair.held]
    return "".join(sorted(pair.held))


STOPS = pytest.mark.parametrize(
    "stop",
    (
        _own_adds_read_back,
        lambda pair: _own_adds_read_back(pair, lands=False),
        lambda pair: _own_adds_read_back(pair, move=2),
        _read_back_by_the_add,
    ),
    ids=("a-move", "a-move-lost", "the-last-move", "read-by-the-add"),
)


@AHEAD
@STOPS
def test_a_stops_own_add_off_both_sides_and_put_back_on_tidal_is_kept(pair, ahead, stop):
    """The card: the list read back dated the add, and a person's date is later."""
    tidal = Dating(pair, timedelta(seconds=ahead))
    stop(pair)
    _put_back(pair, "3", tidal.now())
    assert _synced(pair) == "1234"


@AHEAD
@OUTRIGHT
@pytest.mark.parametrize("stop", (_own_adds_read_back, _read_back_by_the_add), ids=("a-move", "read-by-the-add"))
def test_a_stops_own_add_taken_off_in_rekordbox_alone_stays_off(pair, ahead, outright, stop):
    """Nobody touched 3 on Tidal, so its date is the one the write read, however late it reads."""
    Dating(pair, timedelta(seconds=ahead))
    stop(pair)
    _off_in_rekordbox(pair, "3", outright)
    assert _synced(pair) == "124"


@AHEAD
@OUTRIGHT
@pytest.mark.parametrize("back", (False, True), ids=("in-rekordbox-alone", "put-back"))
def test_a_second_stops_own_add_is_held_to_the_date_it_read(pair, ahead, outright, back):
    _first_wrote_rekordbox(pair)
    tidal = Dating(pair, timedelta(seconds=ahead))
    _before_its_last_move(pair)
    if back:
        _put_back(pair, "4", tidal.now())
    else:
        _off_in_rekordbox(pair, "4", outright)
    assert _synced(pair) == ("12345" if back else "1235")


@AHEAD
def test_a_continue_of_the_stop_forgets_no_date_it_asks_nothing_more_of(pair, ahead):
    """It finds the adds there and the moves sent, and is left pending again."""
    tidal = Dating(pair, timedelta(seconds=ahead))
    run_id = _own_adds_read_back(pair, lands=False)
    pair.right()
    kept = _kept_dates()
    pair.again("continued", run_id)
    assert _kept_dates() == kept and kept["t3"]
    _put_back(pair, "3", tidal.now())
    assert _synced(pair) == "1234"


@AHEAD
@pytest.mark.parametrize("back", (False, True), ids=("in-rekordbox-alone", "put-back"))
def test_a_continue_that_stops_before_its_reading_keeps_the_date_its_stop_read(pair, ahead, back):
    """In a new process, which remembers no reading: it asks for no add, begins its order and is lost again."""
    tidal = Dating(pair, timedelta(seconds=ahead))
    _read_back_by_the_add(pair)
    run_id = _read_back_run()
    kept = _kept_dates()
    pair.another_process()
    with pair.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        failed(pair.again("continued", run_id))
    assert _kept_dates() == kept and kept["t3"]
    if back:
        _put_back(pair, "3", tidal.now())
    else:
        pair.takes_off("rekordbox", "3")
    assert _synced(pair) == ("1234" if back else "124")


def test_a_continue_that_reads_the_list_again_keeps_the_date_it_reads(pair):
    """The stop came before any move, so the continue asks for no add and begins the order itself."""
    tidal = Dating(pair, timedelta(seconds=60))
    _read_back_by_the_add(pair)
    run_id = _read_back_run()
    pair.right()
    kept = _kept_dates()
    pair.provider.fails(lost, lands=True, move=1)
    pair.again("continued", run_id)
    assert pair.provider.moves and _kept_dates() == kept and kept["t3"]
    _put_back(pair, "3", tidal.now())
    assert _synced(pair) == "1234"


def test_a_stops_own_add_a_later_sync_asks_for_again_is_not_held_to_the_older_date(pair):
    """Off both sides and back in rekordbox, so that sync's add is dated later than the stop's, and by no person."""
    Dating(pair, timedelta(seconds=60))
    _own_adds_read_back(pair)
    pair.takes_off("rekordbox", "3")
    pair.takes_off("account", "3")
    pair.right()
    pair.add("3")
    for _ in range(3):
        gated(rekordbox="skip")
    assert "t3" in pair.provider.members
    pair.takes_off("rekordbox", "3")
    assert _synced(pair) == "124"


@pytest.mark.parametrize("back", (False, True), ids=("in-rekordbox-alone", "put-back"))
def test_a_stops_own_add_read_back_with_no_date_is_as_it_was(pair, back):
    """There is nothing to hold a later date to, and this clock says nothing of Tidal's."""
    tidal = Dating(pair, timedelta(seconds=60))
    tidal.served["t3"] = None
    _own_adds_read_back(pair)
    assert set(_kept_dates()) == {"t1", "t2", "t4"}
    if back:
        _put_back(pair, "3", tidal.now())
    else:
        pair.takes_off("rekordbox", "3")
    assert _synced(pair) == "124"


@pytest.mark.parametrize("back", (False, True), ids=("in-rekordbox-alone", "put-back"))
@pytest.mark.parametrize("how", ("answered", "raised"))
def test_a_stops_own_add_never_read_back_is_as_it_was(pair, how, back):
    """Nothing listed the playlist after it: named by Tidal's answer it goes, and one whose request raised is R-3026's."""
    tidal = Dating(pair, timedelta(seconds=60))
    pair.puts("1", "3", "2", "4", add=("3", "4"))
    if how == "raised":
        pair.stopped_by(lands=True, add=1)
    else:
        with pair.monkeypatch.context() as dropped:
            dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
            failed(gated())
    assert "t3" in pair.provider.members and set(_kept_dates()) == {"t1", "t2"}
    if back:
        _put_back(pair, "3", tidal.now())
    else:
        pair.takes_off("rekordbox", "3")
    assert _synced(pair) == ("1234" if how == "raised" else "124")


@pytest.mark.parametrize("back", (False, True), ids=("in-rekordbox-alone", "put-back"))
def test_a_track_tidal_listed_with_no_title_as_it_stopped_has_no_date_from_the_read_back(pair, back):
    """The write could not read it and did not add it, so it is as it was, though the read back shows its date."""
    tidal = Dating(pair, timedelta(seconds=60))
    pair.world.dates["t1"] = tidal.now()
    with pair.monkeypatch.context() as untitled:
        _listed_unread(untitled, "t1")
        _own_adds_read_back(pair)
    assert set(_kept_dates()) == {"t2", "t3", "t4"}
    if back:
        _put_back(pair, "1", tidal.now())
    else:
        pair.takes_off("rekordbox", "1")
    assert _synced(pair) == "234"


@pytest.mark.parametrize("known", ("by-the-snapshot", "by-an-earlier-stop", "by-the-list-it-planned-from"))
def test_a_list_from_before_the_add_says_no_date_of_it(pair, known):
    """3 was on Tidal before, so an older list served to the write shows it with the date it had then."""
    tidal = Dating(pair, timedelta(seconds=60))
    order = ("1", "5", "3", "2")
    if known == "by-an-earlier-stop":
        _own_adds_read_back(pair)
        order = (*order, "4")
    else:
        pair.world.dates["t3"] = tidal.now()
        pair.add("3")
        pair.right()
        exited(sync())
        if known == "by-the-list-it-planned-from":
            pair.world.dates["t2"] = tidal.now()
        # Whole, so its snapshot holds each date.
        pair.add("6")
        exited(sync())
        pair.world.dates["t6"] = None
        exited(sync())
        order = (*order, "6")
    old = pair.world.dates["t3"]
    pair.takes_off("rekordbox", "3")
    pair.takes_off("account", "3")
    if known == "by-the-list-it-planned-from":
        pair.right()
        pair.add("7")
        exited(sync())
        assert "t3" not in pair.pair().account_added
        order = (*order, "7")
    pair.puts(*order, add=("3", "5"))
    tidal.served["t3"] = old
    pair.stopped_by(lands=True, move=1)
    tidal.served.clear()
    assert all("t3" not in one for one in _every_kept_dates())
    pair.takes_off("rekordbox", "3")
    assert "3" not in _synced(pair)


@pytest.mark.parametrize("retry", ("none", "sync", "continue"))
def test_a_list_from_before_an_add_that_failed_and_was_tried_again_says_no_date_of_it(pair, retry):
    """The failed add forgot the date a stop kept of 3, which an older list still serves the one after it."""
    tidal = Dating(pair, timedelta(seconds=60))
    pair.puts("1", "3", "2", add=("3",))
    pair.stopped_by(lands=True, move=1)
    old = pair.world.dates["t3"]
    assert _kept_dates()["t3"] == old.isoformat()
    pair.takes_off("rekordbox", "3")
    pair.takes_off("account", "3")
    pair.right()
    pair.puts("1", "3", "2", add=("3",))
    if retry != "none":
        run_id = pair.stopped_by(lands=False, add=1)
        assert "t3" not in pair.provider.members
        pair.right()
    tidal.served["t3"] = old
    pair.provider.fails(lost, lands=True, move=1)
    failed(pair.again("continued", run_id) if retry == "continue" else gated())
    tidal.served.clear()
    assert all("t3" not in one for one in _every_kept_dates())
    pair.takes_off("rekordbox", "3")
    assert _synced(pair) == "12"


def test_a_continue_that_asks_again_is_held_to_the_date_its_own_stop_read(pair):
    """3 was taken off Tidal since, so the continue adds it once more, and an older list serves the first add's date."""
    tidal = Dating(pair, timedelta(seconds=60))
    _read_back_by_the_add(pair)
    run_id = _read_back_run()
    old = pair.world.dates["t3"]
    pair.right()
    pair.another_process()
    pair.takes_off("account", "3")
    tidal.served["t3"] = old
    with pair.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        pair.provider.unsaid = {"t3"}
        failed(pair.again("continued", run_id))
    tidal.served.clear()
    assert "t3" in pair.provider.members and all("t3" not in one for one in _every_kept_dates())


def test_a_date_kept_of_another_playlist_says_nothing_of_this_one(pair):
    """Its later date is of a list this write never read, so the add's own is kept."""
    tidal = Dating(pair, timedelta())
    pair.puts("1", "3", "2", add=("3",))
    earlier = held_plan.Steps("run-of-another", "digest", {
        "another": {STEP_DATES: {"t3": (tidal.now() + timedelta(days=1)).isoformat()}},
    })
    held_plan.carry(earlier, "another")
    pair.stopped_by(lands=True, move=1)
    assert {"t1", "t2", "t3"} in [set(one) for one in _every_kept_dates()]


def test_the_latest_date_known_is_read_from_what_every_write_kept_and_forgot(pair):
    at = [(datetime(2026, 12, 1, 12, tzinfo=UTC) + timedelta(hours=n)).isoformat() for n in range(4)]
    said = pair_write.Earlier(pair.world.cfg, "mine")
    assert said.latest_date() is None
    for run_id, dates, latest in (
        ("one", {"t1": at[0], "t2": ""}, at[0]),
        ("two", {"t1": at[1]}, at[1]),
        ("three", {"t1": at[0], "forgotten": [at[2], at[1]]}, at[2]),
    ):
        held_plan.carry(held_plan.Steps(run_id, "digest", {"mine": {STEP_DATES: dates}}), "mine")
        assert said.latest_date() == datetime.fromisoformat(latest)


def test_a_list_from_before_the_add_is_told_by_a_track_a_person_added_since(pair):
    """No sync ever listed 3 there, and 5, put on after it and listed as this one was planned, is the later of the two."""
    tidal = Dating(pair, timedelta(seconds=60))
    pair.world.dates["t3"] = old = tidal.now()
    pair.provider.members.append("t5")
    pair.world.dates["t5"] = tidal.now()
    pair.puts("1", "3", "2", add=("3",))
    tidal.served["t3"] = old
    pair.stopped_by(lands=True, move=1)
    tidal.served.clear()
    assert set(_kept_dates()) == {"t1", "t2", "t5"}
    pair.takes_off("rekordbox", "3")
    assert "3" not in _synced(pair)


@AHEAD
@pytest.mark.parametrize("back", (False, True), ids=("in-rekordbox-alone", "put-back"))
@pytest.mark.parametrize("track", ("3", "4", "7"), ids=("continued", "continued-another", "a-second-sync"))
@pytest.mark.parametrize("says_last", (False, True), ids=("ten-minutes", "dated-by-the-answer"))
def test_a_date_an_earlier_sync_moved_on_does_not_hide_the_date_of_a_later_add(pair, ahead, back, track, says_last):
    """The snapshot dated 3, and the sync that asked for it again put a later date there that is not Tidal's (R-3046, R-3059)."""
    tidal = Dating(pair, timedelta(seconds=ahead))
    tidal.says_last = says_last
    pair.world.dates["t3"] = tidal.now()
    pair.add("3")
    pair.right()
    exited(sync())
    pair.add("6")
    exited(sync())
    pair.takes_off("rekordbox", "3")
    pair.takes_off("account", "3")
    pair.puts("1", "3", "2", "6", "4", add=("3", "4"))
    with pair.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        run_id = failed(gated())["run_id"]
    assert datetime.fromisoformat(pair.pair().account_added["t3"]) > tidal.now()
    pair.right()
    pair.another_process()
    both = "12346"
    if track != "7":
        pair.provider.fails(lost, lands=True, move=1)
        failed(pair.again("continued", run_id))
    else:
        both = "1234678"
        pair.puts("1", "7", "3", "2", "6", "4", "8", add=("7", "8"))
        pair.stopped_by(lands=True, move=1)
    pair.right()
    assert any(f"t{track}" in one for one in _every_kept_dates())
    if back:
        _put_back(pair, track, tidal.now())
    else:
        pair.takes_off("rekordbox", track)
    assert _synced(pair) == (both if back else both.replace(track, ""))


def test_each_date_a_write_forgets_is_kept_apart_of_no_track(pair):
    held_plan.carry(held_plan.Steps("a-run", "digest", {"mine": {STEP_DATES: {"t1": "1", "t2": "", "t3": "3", "t4": "4"}}}), "mine")
    for asked in (("t3",), ("t2",), ("t4", "t9")):
        pair_write._forget_dates("mine", asked)
    assert _kept_dates() == {"t1": "1", "forgotten": ["3", "4"]}


def test_a_date_that_cannot_be_forgotten_stops_the_write_with_nothing_sent(pair):
    """A removal goes no more than the add does."""
    Dating(pair, timedelta())
    pair.puts("1", "3", "2", add=("3",))
    pair.stopped_by(lands=True, move=1)
    pair.takes_off("rekordbox", "3")
    pair.takes_off("account", "3")
    pair.right()
    pair.puts("3", "2", add=("3",))
    pair.takes_off("rekordbox", "1")
    with pair.monkeypatch.context() as full:
        full.setattr(held_plan, "carry", _no_room)
        failed(gated())
    assert pair.provider.members == ["t1", "t2"]


def _no_room(*_args, **_kwargs):
    raise OSError("no room")


def _every_kept_dates() -> list[dict]:
    return [steps[STEP_DATES] for one in held_plan.carried()[0] for steps in one.done.values()]
