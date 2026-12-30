"""R-3354: a row a person puts in after its track was taken off Tidal stays, whichever row of the recording it is. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.modules.outbound import pairs
from cratekit.sync import pair_merge
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order_since import SIDES, _skipping
from tests.test_sync_pair_put_back_after_skip import (
    _another_of_its_recording,
    _ends,
    _off_tidal,
    _out_of_rekordbox,
    _soon,
    _stood_for_by_nine,
    _taken_out_by_a_sync,
)
from tests.test_sync_pair_put_back_after_skip import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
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


@pytest.mark.parametrize("skipped", SIDES)
def test_so_does_one_a_sync_that_skipped_a_side_left_beside_its_track(four, skipped):
    """That sync moved no snapshot, and the order it kept has both."""
    _nine_for_three(four)
    _skipping(skipped)
    assert four.held == ["1", "2", "4", "9"]
    _off_tidal(four)
    _ends(four, "1", "2", "4")


@pytest.mark.parametrize("skipped", SIDES)
def test_one_put_in_again_after_such_a_sync_stays(four, skipped):
    _nine_for_three(four)
    _skipping(skipped)
    _off_tidal(four)
    _out_of_rekordbox(four, None, "9")
    four.puts("1", "2", "4", "9", add=("9",))
    _ends(four, "1", "2", "4", "9", **KEPT)


@pytest.mark.parametrize("saw", (True, False), ids=("there-then", "put-in-since"))
def test_with_no_moment_of_its_own_that_sync_says_whether_it_was_there(four, saw):
    if saw:
        _nine_for_three(four)
    four.puts(*four.held, "5", add=("5",))
    _skipping("rekordbox")
    assert ("9" in four.pair().order_left.rekordbox) is saw
    if not saw:
        _nine_for_three(four)
    four.puts("1", "2", "4", "5", "9")
    four.world.sql(
        "UPDATE djmdSongPlaylist SET created_at = NULL WHERE PlaylistID = ? AND ContentID = '9'", four.rekordbox
    )
    _off_tidal(four)
    _ends(four, "1", "2", "4", "5", *(() if saw else ("9",)), tidal=("1", "2", "4", "5", *(() if saw else ("3",))))


@pytest.mark.parametrize("skipped", SIDES)
def test_one_put_in_after_its_track_went_stays_past_a_sync_that_skipped_a_side(four, skipped):
    _off_tidal(four)
    _nine_for_three(four)
    _skipping(skipped)
    assert four.held == ["1", "2", "4", "9"]
    _ends(four, "1", "2", "4", "9", **KEPT)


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
