"""R-3354, R-3386, R-3387: a row a person puts in after its track was taken off Tidal stays, whichever row of the
recording it is, and whatever a sync that skipped a side or stopped has seen of it. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.modules.outbound import pairs
from cratekit.sync import pair_merge
from tests import test_sync_pair_failed_add_request as one_stop
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import isrc, sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order_since import SIDES, _skipping
from tests.test_sync_pair_put_back_after_skip import (
    _another_of_its_recording,
    _edited,
    _ends,
    _off_tidal,
    _out_of_rekordbox,
    _soon,
    _stood_for_by_nine,
    _taken_out_by_a_sync,
)
from tests.test_sync_pair_put_back_after_skip import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import MovingClient, Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

#: Both sides keep the track, 9 its row.
KEPT = {"tidal": ("1", "2", "4", "3")}


def _nine_for_three(pair: Twice) -> None:
    """A person takes 3 out and puts 9, of the same recording, in last."""
    _out_of_rekordbox(pair, None)
    _another_of_its_recording(pair)
    pair.puts("1", "2", "4", "9")


@pytest.mark.parametrize("row", ("9", "3"), ids=("another-row", "the-same-row"))
@pytest.mark.parametrize("flagged", (True, False), ids=("removal-dated", "gone-outright"))
def test_a_row_put_in_after_its_track_went_stays(four, row, flagged):
    """The card, and the row itself put in again as it was. Tidal gives no moment of its removal, so it is kept."""
    _off_tidal(four)
    _out_of_rekordbox(four, _soon(0) if flagged else None)
    if row == "9":
        _another_of_its_recording(four)
    else:
        four.add("3")
    four.puts("1", "2", "4", row)
    done = _ends(four, "1", "2", "4", row, **KEPT)
    (call,) = [one for one in done["data"]["items"] if one["side"] == "merge"]
    assert (call["action"], call["added_on"]) == (pair_merge.TIME_UNKNOWN, "rekordbox")


def test_one_put_in_and_synced_before_its_track_went_goes(four):
    _nine_for_three(four)
    exited(sync())
    assert four.held == ["1", "2", "4", "9"]
    _off_tidal(four)
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("then", (None, *SIDES))
@pytest.mark.parametrize("skipped", SIDES)
def test_so_does_one_a_sync_that_skipped_a_side_saw_beside_its_track(four, skipped, then):
    """That sync moved no snapshot, and one after its track went forgets nothing of it."""
    _nine_for_three(four)
    _skipping(skipped)
    assert four.held == ["1", "2", "4", "9"]
    _off_tidal(four)
    if then:
        four.right()
        _skipping(then)
    _ends(four, "1", "2", "4")


@pytest.fixture
def unordered(world, monkeypatch) -> Twice:
    """A pair outside GIG READY, whose Tidal order is never written, synced as 1, 2, 3, 4."""
    monkeypatch.setattr(one_stop, "DroppingClient", MovingClient)
    titled = world.titled
    with monkeypatch.context() as outside:
        outside.setattr(world, "folder", lambda name: None)
        outside.setattr(world, "titled", lambda title: titled("Playlists Opener"))
        made = Twice(world, monkeypatch)
    made.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    exited(sync())
    assert made.held == ["1", "2", "3", "4"]
    return made


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
@pytest.mark.parametrize("lands", (True, False), ids=("add-landed", "add-lost"))
def test_so_does_one_a_stopped_sync_saw_where_the_tidal_order_is_never_written(unordered, lands, rekordbox):
    """That sync kept no order there, and the pair's record names the row all the same."""
    _nine_for_three(unordered)
    unordered.puts("1", "2", "4", "9", "5", add=("5",))
    unordered.stopped_by(lands=lands, add=1, rekordbox=rekordbox)
    assert unordered.pair().order_left is None
    unordered.right()
    _off_tidal(unordered)
    _ends(unordered, "1", "2", "4", "5")


@pytest.mark.parametrize("skipped", (None, *SIDES))
def test_in_a_pair_an_older_version_recorded_it_goes_as_it_did(four, cfg, skipped):
    """Nothing names its rows, so nothing says whether a sync saw this one beside its track."""
    _edited(cfg, four.account_id, lambda one: one.pop("matched"))
    _nine_for_three(four)
    if skipped:
        _skipping(skipped)
    _off_tidal(four)
    _ends(four, "1", "2", "4")


def _nine_again_after_its_track_went(pair: Twice) -> None:
    _off_tidal(pair)
    _out_of_rekordbox(pair, None, "9")
    pair.puts("1", "2", "4", "9", add=("9",))


@pytest.mark.parametrize("then", (None, *SIDES))
@pytest.mark.parametrize("skipped", SIDES)
def test_one_put_in_again_after_such_a_sync_stays(four, skipped, then):
    """R-3386: the record says the membership that sync saw, and one after its track went adds none."""
    _nine_for_three(four)
    _skipping(skipped)
    _nine_again_after_its_track_went(four)
    if then:
        _skipping(then)
        four.right()
    _ends(four, "1", "2", "4", "9", **KEPT)


@pytest.mark.parametrize("seen", (False, True), ids=("no-sync-between", "a-skipped-sync-between"))
def test_so_it_is_where_its_track_went_after_unless_a_sync_came_between(four, seen):
    """Tidal gives no moment of a removal, so the two orders read the same (R-3354)."""
    _nine_for_three(four)
    _skipping("rekordbox")
    _out_of_rekordbox(four, None, "9")
    four.add("9")
    if seen:
        _skipping("rekordbox")
    four.right()
    _off_tidal(four)
    _ends(four, "1", "2", "4", *(() if seen else ("9",)), **({} if seen else KEPT))


@pytest.mark.parametrize("said", (None, "9", []), ids=("none", "does-not-read", "not-of-this-row"))
def test_one_put_in_again_goes_as_it_did_where_the_record_says_no_membership_of_it(four, cfg, said):
    """As a version from before the record kept them leaves it."""
    _nine_for_three(four)
    _skipping("rekordbox")
    assert [one.content_id for one in four.pair().stood] == ["9"]
    _edited(cfg, four.account_id, lambda one: one.pop("stood") if said is None else one.update(stood=said))
    _nine_again_after_its_track_went(four)
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("then", (None, *SIDES))
def test_one_added_beside_the_first_after_their_track_went_stays(four, then):
    """R-3387: 3 goes and 9 stays, whichever side the sync between skipped."""
    _off_tidal(four)
    _another_of_its_recording(four)
    if then:
        _skipping(then)
    _ends(four, "1", "2", "4", "9", **KEPT)


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
def test_so_does_one_added_beside_it_before_a_sync_that_stopped(four, rekordbox):
    _off_tidal(four)
    _another_of_its_recording(four)
    four.add("5")
    four.stopped_by(lands=False, add=1, rekordbox=rekordbox)
    _ends(four, "1", "2", "4", "9", "5", tidal=("1", "2", "4", "3", "5"))


@pytest.mark.parametrize("skipped", SIDES)
def test_one_seen_beside_the_first_before_their_track_went_goes(four, skipped):
    """That sync saw both beside it, so the one after, which takes 3 out, leaves 9 as it was read."""
    _another_of_its_recording(four)
    _skipping(skipped)
    _off_tidal(four)
    _skipping("account")
    assert four.held == ["1", "2", "4", "9"]
    _ends(four, "1", "2", "4")


def _seen_since(pair: Twice, then: str) -> None:
    """A sync that skipped a side, or one that stopped at a lost add of 5, reads the playlist."""
    if then == "stopped":
        pair.add("5")
        pair.stopped_by(lands=False, add=1)
    else:
        _skipping(then)
    pair.right()


def _nine_seen_then_again(pair: Twice, then: str) -> None:
    """R-3397: 9 beside 3, seen by a sync that skipped rekordbox, then put in again once t3 went, and seen by another."""
    _another_of_its_recording(pair)
    _skipping("rekordbox")
    _off_tidal(pair)
    _out_of_rekordbox(pair, None, "9")
    pair.add("9")
    _seen_since(pair, then)


@pytest.mark.parametrize("then", (*SIDES, "stopped"))
def test_one_put_in_again_beside_the_first_and_seen_again_after_stays(four, then):
    """The second sync read 9 with its track gone, and says so of the membership it keeps."""
    _nine_seen_then_again(four, then)
    five = ("5",) if then == "stopped" else ()
    _ends(four, "1", "2", "4", "9", *five, tidal=("1", "2", "4", "3", *five))


def test_so_it_does_past_another_such_sync(four):
    """What the one before it said is kept."""
    _nine_seen_then_again(four, "account")
    _seen_since(four, "account")
    _ends(four, "1", "2", "4", "9", **KEPT)


@pytest.mark.parametrize("then", (*SIDES, "stopped"))
def test_so_does_a_second_copy_of_the_file_the_link_does_not_name(four, then):
    """R-3393: 9 beside 3 at the last whole sync, and once more after t3 went. Both copies stay."""
    _another_of_its_recording(four)
    exited(sync())
    exited(sync())
    assert four.pair().links["t3"] == "3"
    _off_tidal(four)
    four.add("9")
    _seen_since(four, then)
    five = ("5",) if then == "stopped" else ()
    _ends(four, "1", "2", "4", "9", *five, "9", tidal=("1", "2", "4", "3", *five))


@pytest.mark.parametrize("again", (False, True), ids=("a-copy", "put-in-again"))
def test_so_it_is_put_in_before_its_track_went_unless_a_sync_came_between(four, again):
    """Tidal gives no moment of a removal, so nothing tells this from the two above, and t3 comes back once."""
    _another_of_its_recording(four)
    _skipping("rekordbox") if again else exited(sync())
    if again:
        _out_of_rekordbox(four, None, "9")
    four.add("9")
    _off_tidal(four)
    _skipping("account")
    held = "1249" if again else "12499"
    _ends(four, *held, **KEPT)
    _off_tidal(four)
    four.right()
    exited(sync())
    exited(sync())
    assert "t3" not in four.provider.members


@pytest.mark.parametrize("said", (None, "9", [["9"]]), ids=("none", "does-not-read", "not-a-membership"))
def test_where_the_record_does_not_say_its_track_was_gone_it_goes_as_it_did(four, cfg, said):
    """As in one an older version wrote, which reads the memberships it knows: every one is named there too."""
    _nine_seen_then_again(four, "account")
    kept = four.pair()
    (nine,) = kept.stood_off
    assert nine in kept.stood and [one.content_id for one in kept.stood] == ["9", "9"]
    _edited(cfg, four.account_id, lambda one: one.pop("stood_off") if said is None else one.update(stood_off=said))
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("answer", ("withdrawn",))
def test_nor_is_it_said_of_a_track_not_known_to_be_taken_off(four, monkeypatch, answer):
    """Tidal did not say it offers t3 still, so nobody was known to have taken it off."""
    _another_of_its_recording(four)
    _skipping("rekordbox")
    _off_tidal(four)
    _out_of_rekordbox(four, None)
    _out_of_rekordbox(four, None, "9")
    four.add("9")
    with monkeypatch.context() as untold:
        untold.setattr(four.world.account, answer, {"t3"})
        _skipping("account")
    assert [one.content_id for one in four.pair().stood] == ["9", "9"] and four.pair().stood_off == ()
    _ends(four, "1", "2", "4")


def test_where_tidal_did_not_say_whether_it_offers_the_track_it_stays(four, monkeypatch):
    """R-3406. That sync keeps nothing of 9 as seen, and t3 taken off once more stays off."""
    _another_of_its_recording(four)
    _skipping("rekordbox")
    _off_tidal(four)
    _out_of_rekordbox(four, None)
    _out_of_rekordbox(four, None, "9")
    four.puts("1", "2", "4", "9", add=("9",))
    with monkeypatch.context() as untold:
        untold.setattr(four.world.account, "offer_unknown", {"t3"})
        _skipping("account")
    assert [one.content_id for one in four.pair().stood] == ["9"] and four.pair().stood_off == ()
    _ends(four, "1", "2", "4", "9", **KEPT)
    _off_tidal(four)
    _ends(four, "1", "2", "4")


def test_one_seen_since_with_its_track_back_on_tidal_goes_with_it(four):
    """That sync saw 9 beside t3, whatever the one before it found."""
    _nine_seen_then_again(four, "account")
    assert four.pair().stood_off
    four.provider.members.append("t3")
    _skipping("rekordbox")
    assert four.pair().stood_off == ()
    four.right()
    _off_tidal(four)
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
def test_one_put_in_after_its_track_went_stays_past_a_sync_that_stopped(four, rekordbox):
    """Its add of the track to Tidal was lost, and that it saw the row then says nothing against it."""
    _off_tidal(four)
    _nine_for_three(four)
    four.stopped_by(lands=False, add=1, rekordbox=rekordbox)
    four.right()
    assert four.held == ["1", "2", "4", "9"] and "t3" not in four.provider.members
    _ends(four, "1", "2", "4", "9", **KEPT)


def test_a_second_copy_beside_the_row_still_there_stays_with_it(four):
    """R-3383."""
    _off_tidal(four)
    four.add("3")
    assert four.held == ["1", "2", "3", "4", "3"]
    _ends(four, "1", "2", "3", "4", "3", tidal=("1", "2", "3", "4"))


@pytest.mark.parametrize("skipped", SIDES)
def test_one_put_in_after_its_track_went_stays_past_a_sync_that_skipped_a_side(four, skipped):
    _off_tidal(four)
    _nine_for_three(four)
    _skipping(skipped)
    assert four.held == ["1", "2", "4", "9"]
    _ends(four, "1", "2", "4", "9", **KEPT)


@pytest.fixture
def released_twice(world, monkeypatch) -> Twice:
    """Synced as 1, 2, 3, 4, 6, where 3 and 6 are two releases of one recording, 9 another row of 3's and 7 of 6's."""
    monkeypatch.setattr(one_stop, "DroppingClient", MovingClient)
    world.codes["t6"] = isrc("3")
    world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID IN ('6', '7', '9')", isrc("3"))
    world.account.catalog.update({"9": "t3", "7": "t6"})
    made = Twice(world, monkeypatch)
    made.puts("1", "2", "3", "4", "6", add=("3", "4", "6"))
    exited(sync())
    made.right()
    exited(sync())
    made.right()
    return made


@pytest.mark.parametrize("skipped", SIDES)
def test_nor_does_one_put_in_for_it_where_another_release_is_listed(released_twice, skipped):
    """9 carries that release's ISRC too, and stays with the track."""
    released_twice.takes_off("account", "3")
    _out_of_rekordbox(released_twice, None)
    released_twice.add("9")
    _skipping(skipped)
    for _ in range(3):
        released_twice.right()
        exited(sync())
    assert sorted(released_twice.held) == ["1", "2", "4", "6", "9"]
    assert sorted(released_twice.provider.members) == ["t1", "t2", "t3", "t4", "t6"]


def test_but_one_added_beside_the_first_there_goes_as_it_did(released_twice):
    """The recording stays by that release on both sides."""
    released_twice.takes_off("account", "3")
    released_twice.add("9")
    _skipping("account")
    released_twice.right()
    _ends(released_twice, "1", "2", "4", "6")


@pytest.mark.parametrize("skipped", SIDES)
def test_so_does_one_read_as_that_release(released_twice, skipped):
    """7 put in for 6 and seen as it by a sync that found 3 taken off: 6 taken off since stays off."""
    _out_of_rekordbox(released_twice, None, "6")
    released_twice.add("7")
    released_twice.takes_off("account", "3")
    _skipping(skipped)
    assert "7" in released_twice.held
    released_twice.right()
    released_twice.takes_off("account", "6")
    _ends(released_twice, "1", "2", "4")


def test_one_put_in_after_a_sync_took_the_first_out_stays(four):
    _taken_out_by_a_sync(four)
    _another_of_its_recording(four)
    _ends(four, "1", "2", "4", "9", **KEPT)


def test_a_second_row_there_at_the_last_sync_goes_with_its_track(four):
    """9 is no addition though 3 beside it is gone."""
    _another_of_its_recording(four)
    exited(sync())
    exited(sync())
    assert four.held == ["1", "2", "3", "4", "9"]
    _off_tidal(four)
    _out_of_rekordbox(four, None)
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize(
    "out, put, held",
    ((True, "9", "12369"), (True, "4", "12364"), (False, "4", "123644"), (False, "", "1236")),
    ids=("nine-back", "four-again", "four-a-second-time", "nothing"),
)
def test_one_put_in_past_the_row_a_stopped_sync_put_in_stays(four, out, put, held):
    """9 stood for 4, and the sync that stopped put 4 in for it: its row alone is no person's, and goes."""
    _stood_for_by_nine(four)
    four.add("6")
    four.stopped_by(lands=True, add=1)
    four.right()
    assert four.held == ["1", "2", "3", "6", "4"] and pairs.ROW_BACK in four.pair().rows_out["4"]
    four.takes_off("account", "4")
    four.world.dates.pop("t4")
    if out:
        _out_of_rekordbox(four, None, "4")
    if put:
        four.puts(*held, add=(put,))
    _ends(four, *held, tidal=("1", "2", "3", "6", *(("4",) if put else ())))


@pytest.mark.parametrize("skipped", SIDES)
def test_a_copy_of_the_other_release_s_row_seen_after_the_first_went_goes_with_that_release(released_twice, skipped):
    """A second copy of 6, seen beside its own track, is no addition once that is taken off."""
    released_twice.takes_off("account", "3")
    released_twice.add("6")
    _skipping(skipped)
    assert released_twice.held.count("6") == 2
    released_twice.right()
    released_twice.takes_off("account", "6")
    _ends(released_twice, "1", "2", "4")


@pytest.mark.parametrize("again", (False, True), ids=("a-copy", "put-in-again"))
def test_so_does_another_file_of_that_release_seen_again_after_the_first_went(released_twice, again):
    """7 beside 6, seen by a sync before 3 went and by one after, is no addition once 6 is off both sides."""
    released_twice.add("7")
    _skipping("rekordbox")
    released_twice.right()
    released_twice.takes_off("account", "3")
    if again:
        _out_of_rekordbox(released_twice, None, "7")
    released_twice.add("7")
    _skipping("account")
    released_twice.right()
    released_twice.takes_off("account", "6")
    _out_of_rekordbox(released_twice, None, "6")
    _ends(released_twice, "1", "2", "4")


def _nine_once_more_past_a_skipped_sync(pair: Twice) -> None:
    pair.takes_off("account", "3")
    pair.add("9")
    _skipping("account")
    pair.right()


def test_nor_is_a_copy_from_after_its_track_went_where_the_record_names_its_row_for_another_release(released_twice):
    """6 is out of the collection, so only the record says 9 was read as t6 too."""
    released_twice.add("9")
    exited(sync())
    released_twice.right()
    exited(sync())
    released_twice.right()
    released_twice.takes_off("account", "6")
    released_twice.world.sql("UPDATE djmdSongPlaylist SET rb_local_deleted = 1 WHERE ContentID = ?", "6")
    released_twice.world.sql("DELETE FROM djmdContent WHERE ID = ?", "6")
    _nine_once_more_past_a_skipped_sync(released_twice)
    _ends(released_twice, "1", "2", "4")


def test_nor_where_only_that_sync_reads_it_as_another_release(four):
    """6 came in since the last whole sync, so the record does not name 9 for its track."""
    _another_of_its_recording(four)
    exited(sync())
    exited(sync())
    four.world.codes["t6"] = isrc("3")
    four.world.sql("UPDATE djmdContent SET ISRC = ? WHERE ID = '6'", isrc("3"))
    four.add("6")
    _skipping("rekordbox")
    four.right()
    _nine_once_more_past_a_skipped_sync(four)
    _ends(four, "1", "2", "4", "6")
