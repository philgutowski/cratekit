"""R-3076: after a sync pair stopped at its add with an order owed, a move on Tidal of that track alone leads. D1 applies.

An added track lands last there, so one before a track that sync read was put there by a person, where Tidal's
own dates show the add to be that sync's.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import pair_stopped
from tests import test_outbound_unconfirmed_adds as adapted
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import VERB, Listed, LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order_since import WRITES, _on_tidal, _skipping
from tests.test_sync_pair_order_since import three as three  # noqa: PLC0414
from tests.test_sync_pair_settle import _listed_unread
from tests.test_sync_pair_two_stops import Twice, _first_sent_moves
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _dates(pair: Twice, *older: str, then: str = "") -> None:
    """Tidal dates ``older`` as there an hour before ``then``, which it dates as added now, in turn."""
    now = datetime.now(UTC)
    pair.world.dates.update({f"t{one}": now - timedelta(hours=1) for one in older})
    pair.world.dates.update({f"t{one}": now + timedelta(seconds=place) for place, one in enumerate(then)})


def _stops_adding(pair: Twice, *, lands: bool = True, rekordbox: str = "apply") -> None:
    """The card's stop: 3, 4, 2, 1 owed to Tidal's 1, 2, 3, the add of 4 sent and never answered."""
    sent = list(pair.provider.moves)
    pair.puts("3", "4", "2", "1", add=("4",))
    pair.stopped_by(lands=lands, rekordbox=rekordbox, add=1)
    assert pair.provider.members == ["t1", "t2", "t3", *(["t4"] if lands else [])]
    assert pair.provider.moves == sent
    _dates(pair, *"123", then="4")


def _settles(pair: Twice, order: str) -> None:
    exited(sync())
    exited(sync())
    _settled_as(pair, *order)


@WRITES
@pytest.mark.parametrize("last", ("1423", "4123", "1243"))
def test_a_move_on_tidal_of_the_track_a_stop_was_adding_leads(three, rekordbox, last):
    """The card's: both sides ended 3, 4, 2, 1."""
    _stops_adding(three, rekordbox=rekordbox)
    _on_tidal(three, last)
    exited(sync())
    _settled_as(three, *last)


@WRITES
@pytest.mark.parametrize("undated", ("4", "123"))
@pytest.mark.parametrize("last", ("1423", "1243"))
def test_with_a_date_missing_the_owed_order_is_finished(three, rekordbox, undated, last):
    """As it was: 3 put back on Tidal since stands after 4 too, and only its date tells."""
    _stops_adding(three, rekordbox=rekordbox)
    for one in undated:
        del three.world.dates[f"t{one}"]
    _on_tidal(three, last)
    _settles(three, "3421")


@WRITES
@pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))
def test_with_nothing_moved_since_the_owed_order_is_finished(three, rekordbox, lands):
    _stops_adding(three, lands=lands, rekordbox=rekordbox)
    three.right()
    _settles(three, "3421")


@WRITES
@pytest.mark.parametrize("last", ("1423", "4123"))
def test_both_sides_moved_since_tidal_leads(three, rekordbox, last):
    _stops_adding(three, rekordbox=rekordbox)
    _on_tidal(three, last)
    three.puts("4", "3", "2", "1")
    exited(sync())
    _settled_as(three, *last)


@pytest.mark.parametrize("rekordbox, last", (("apply", "4321"), ("skip", "3421")))
def test_tidal_put_by_hand_in_the_whole_order_owed_is_a_change_only_where_rekordbox_was_skipped(three, rekordbox, last):
    _stops_adding(three, rekordbox=rekordbox)
    _on_tidal(three, "3421")
    three.puts("4", "3", "2", "1")
    exited(sync())
    _settled_as(three, *last)


@pytest.mark.parametrize("last", ("1234", "1423", "4123"))
@pytest.mark.parametrize("chunk", (50, 1), ids=("one-request", "two-requests"))
@WRITES
def test_two_adds_of_which_one_landed(three, monkeypatch, rekordbox, chunk, last):
    """Not moved, the order owed is finished, and 5 goes on Tidal where it was owed."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", chunk)
    three.puts("3", "4", "2", "5", "1", add=("4", "5"))
    three.stopped_by(lands=chunk == 1, rekordbox=rekordbox, add=1)
    if chunk != 1:
        three.provider.members.append("t4")
    assert three.provider.members == ["t1", "t2", "t3", "t4"]
    _dates(three, *"123", then="4")
    _on_tidal(three, last)
    exited(sync())
    exited(sync())
    assert "".join(one for one in three.held if one != "5") == ("3421" if last == "1234" else last)
    assert "5" in three.held and three.provider.members == [f"t{one}" for one in three.held]


@pytest.mark.parametrize("last", ("12345", "15234", "12354"))
@WRITES
def test_a_second_add_that_stopped_after_a_first_was_answered(three, monkeypatch, rekordbox, last):
    """5 moved past 4 alone, which that sync added too, is not told from where Tidal put them."""
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    three.puts("3", "4", "2", "5", "1", add=("4", "5"))
    three.stopped_by(lands=True, rekordbox=rekordbox, add=2)
    _dates(three, *"123", then="45")
    _on_tidal(three, last)
    _settles(three, last if last == "15234" else "34251")


@pytest.mark.parametrize("later", (timedelta(seconds=1), timedelta(0)), ids=("later", "the-same-moment"))
@WRITES
def test_a_track_put_back_on_tidal_after_the_add_is_no_move_of_it(three, rekordbox, later):
    """3 stands after 4 because it was added no sooner."""
    _stops_adding(three, rekordbox=rekordbox)
    three.right()
    three.world.dates["t3"] = three.world.dates["t4"] + later
    _on_tidal(three, "1243")
    _settles(three, "3421")


@WRITES
def test_a_track_a_person_added_on_tidal_since_is_no_move_of_the_add(three, rekordbox):
    _stops_adding(three, rekordbox=rekordbox)
    three.right()
    three.provider.members.append("t9")
    exited(sync())
    exited(sync())
    assert [one for one in three.held if one != "9"] == ["3", "4", "2", "1"]


@pytest.mark.parametrize("unread, last", (("t2", "4123"), ("t4", "1423"), ("t3", "1243")))
def test_beside_a_track_that_does_not_read(three, unread, last):
    """The move leads where 4 reads and passed one that does; else the owed order is finished."""
    _stops_adding(three)
    _on_tidal(three, last)
    _listed_unread(three.monkeypatch, unread)
    exited(sync())
    read = [one for one in three.held if f"t{one}" != unread]
    wanted = last if unread == "t2" else "3421"
    assert read == [one for one in wanted if f"t{one}" != unread]


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@WRITES
def test_it_still_leads_after_a_sync_that_skipped_a_side_since(three, rekordbox, skipped):
    _stops_adding(three, rekordbox=rekordbox)
    _on_tidal(three, "1423")
    _skipping(skipped)
    three.right()
    _settles(three, "1423")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("last", (None, "1423"))
@WRITES
def test_a_sync_that_skipped_a_side_before_the_move(three, rekordbox, skipped, last):
    """That sync may put 4 where the owed order has it, which is no person's move."""
    _stops_adding(three, rekordbox=rekordbox)
    three.right()
    _skipping(skipped)
    three.right()
    if last:
        _on_tidal(three, last)
    _settles(three, last or "3421")


@pytest.mark.parametrize("last", ("12364", "16234"))
def test_a_move_of_the_track_a_second_stop_was_adding_leads(three, last):
    """The second skipped the rekordbox the first wrote, so it is read beside that one alone."""
    _stops_adding(three)
    three.puts("6", "3", "4", "2", "1", add=("6",))
    three.stopped_by(lands=True, rekordbox="skip", add=1)
    _dates(three, *"123", then="46")
    _on_tidal(three, last)
    _settles(three, last)


def test_a_second_stop_with_nothing_moved_since_is_finished_in_the_order_it_owed(three):
    _stops_adding(three)
    three.puts("6", "3", "4", "2", "1", add=("6",))
    three.stopped_by(lands=True, rekordbox="skip", add=1)
    _dates(three, *"123", then="46")
    three.right()
    _settles(three, "63421")


def test_a_track_moved_there_and_taken_out_of_rekordbox_moves_no_order_of_the_rest(three):
    then = datetime.now(UTC)
    _stops_adding(three)
    three.world.dates["t4"] = then
    _on_tidal(three, "1423")
    three.takes_off("rekordbox", "4")
    _settles(three, "321")


def test_an_order_the_last_whole_sync_held_that_tidal_serves_again_is_no_move(three):
    """4 was second then, off both sides and back in rekordbox since."""
    three.puts("1", "4", "2", "3", add=("4",))
    exited(sync())
    _settled_as(three, "1", "4", "2", "3")
    three.takes_off("account", "4")
    three.takes_off("rekordbox", "4")
    three.puts("3", "4", "2", "1", add=("4",))
    three.stopped_by(lands=True, add=1)
    assert three.provider.members == ["t1", "t2", "t3", "t4"]
    _dates(three, *"123", then="4")
    _on_tidal(three, "1423")
    exited(sync())
    assert three.held == ["3", "4", "2", "1"]


def test_a_stop_that_had_sent_a_move_is_as_it_was(pair):
    """Its own moves may have left any track anywhere, so the order it owed is finished."""
    _first_sent_moves(pair, move=1)
    pair.puts("1", "4", "3", "2", add=("4",))
    exited(sync())
    pair.stopped_by(lands=True, add=1)
    was = [one for one in pair.provider.members if one != "t4"]
    assert was == ["t3", "t1", "t2"]
    pair.right()
    _dates(pair, *"123", then="4")
    pair.provider.members[:] = ["t4", *was]
    _settles(pair, "1432")


@WRITES
def test_a_continue_of_that_stop_is_refused_as_moved_and_a_fresh_sync_takes_the_order(three, rekordbox):
    three.puts("3", "4", "2", "1", add=("4",))
    run_id = three.stopped_by(lands=True, rekordbox=rekordbox, add=1)
    _dates(three, *"123", then="4")
    _on_tidal(three, "1423")
    assert "was reordered since the plan" in failed(drive(["--run", run_id, *VERB]))["cause"]["message"]
    assert three.provider.members == ["t1", "t4", "t2", "t3"]
    exited(sync())
    _settled_as(three, *"1423")


@pytest.mark.parametrize("dated", ("in-turn", "one-moment", "the-later-first"))
@WRITES
def test_an_add_left_out_of_an_answer_that_named_a_later_one_is_no_move(three, rekordbox, dated):
    """4 stands before 5, which that write knew it had put there itself, after 4."""
    three.puts("3", "4", "2", "5", "1", add=("4", "5"))
    three.provider.unsaid, three.provider.stale = {"t4"}, True
    exited(gated(rekordbox=rekordbox))
    assert three.provider.members == ["t1", "t2", "t3", "t4", "t5"] and three.provider.moves == []
    three.provider.unsaid, three.provider.stale = set(), False
    three.right()
    _dates(three, *"123", then={"in-turn": "45", "the-later-first": "54"}.get(dated, "4"))
    three.world.dates.setdefault("t5", three.world.dates["t4"])
    _settles(three, "34251")


def test_a_track_moved_there_whose_row_is_gone_stays_where_it_is_and_moves_no_order_of_the_rest(three):
    """Dated after that sync, 4 may be a person's own by now, so it is kept."""
    _stops_adding(three)
    _on_tidal(three, "1423")
    three.takes_off("rekordbox", "4")
    exited(sync())
    exited(sync())
    assert [one for one in three.held if one != "4"] == ["3", "2", "1"]
    assert three.provider.members == [f"t{one}" for one in three.held]


@contextmanager
def _serving(pair: Twice, order: str, dates: dict[str, datetime]):
    """Every read of the playlist, whatever its offset, serves an old list with its own dates."""
    old = [f"t{one}" for one in order]
    with pair.monkeypatch.context() as serving:
        serving.setattr(LivePlaylist, "tracks", lambda one, limit=None, offset=0: [
            Listed(track, pair.world.codes.get(track, ""), dates.get(track))
            for track in old[offset : offset + (limit or 100)]
        ])
        serving.setattr(adapted.Playlist, "tracks", lambda one, limit=None, offset=0: [
            SimpleNamespace(id=track) for track in old[offset : offset + (limit or 100)]
        ])
        yield
    pair.right()


@WRITES
@pytest.mark.parametrize("ago", (50, 1), ids=("long-ago", "a-minute-ago"))
@pytest.mark.parametrize("old", ("1423", "4123"))
def test_a_list_from_before_the_last_whole_sync_served_again_is_no_move(three, rekordbox, ago, old):
    """4 was there then, so its date there is from before that sync and never the stopped one's."""
    then = datetime.now(UTC)
    was = {f"t{one}": then - timedelta(minutes=ago + 5 - int(one)) for one in "1234"}
    three.world.dates.update(was)
    three.puts(*old, add=("4",))
    exited(sync())
    three.takes_off("account", "4")
    three.takes_off("rekordbox", "4")
    three.right()
    exited(sync())
    assert three.provider.members == ["t1", "t2", "t3"] and three.held == ["1", "2", "3"]
    _stops_adding(three, rekordbox=rekordbox)
    with _serving(three, old, was):
        exited(sync())
    assert three.held == ["3", "4", "2", "1"]
    _settles(three, "3421")


@WRITES
@pytest.mark.parametrize("old", ("1423", "4123"), ids=("as-it-left-it", "between-its-moves"))
def test_an_order_a_skipped_sync_left_served_again_is_no_move(three, rekordbox, old):
    """4 was put second there by a sync the snapshot never knew of, minutes before it was added again."""
    three.puts("1", "4", "2", "3", add=("4",))
    _skipping("rekordbox")
    three.right()
    assert three.provider.members == ["t1", "t4", "t2", "t3"] and len(three.provider.moves) == 2
    _dates(three, *"123", then="4")
    was = dict(three.world.dates)
    three.takes_off("account", "4")
    three.takes_off("rekordbox", "4")
    _stops_adding(three, rekordbox=rekordbox)
    with _serving(three, old, was):
        exited(sync())
    _settles(three, "3421")


@WRITES
def test_beside_a_store_that_kept_no_order_at_the_stop(three, rekordbox):
    """One written before a stop kept its order (R-3044)."""
    _stops_adding(three, rekordbox=rekordbox)
    pairs.PairStore(three.world.cfg).leave_order(three.pair().account_id, None, ())
    _on_tidal(three, "1423")
    _settles(three, "1423")


NOON = datetime(2026, 1, 2, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    "dated, since, moved",
    (
        (NOON, NOON - timedelta(hours=1), ("t4",)),
        (NOON - timedelta(minutes=9), NOON - timedelta(hours=1), ("t4",)),
        (NOON - timedelta(minutes=11), NOON - timedelta(hours=1), ()),
        (NOON, NOON, ()),
    ),
    ids=("as-it-stopped", "its-retries", "long-before", "no-later-than-the-snapshot"),
)
def test_an_add_is_that_stops_only_where_it_is_dated_about_then(dated, since, moved):
    stop = pair_stopped.StoppedWrite(
        run_id="r", account_id="p", at=NOON, start=("t1", "t2"), target=("t4", "t2", "t1"),
        leader="rekordbox", rekordbox=(), written=True, links={}, moves_recorded=True,
    )
    dates = {"t1": NOON - timedelta(days=1), "t2": NOON - timedelta(days=1), "t4": dated}
    asked = pair_stopped.adds_moved(stop, ("t1", "t4", "t2"), added=dates.get, since=since, own=())
    assert asked == moved
