"""R-3382: a whole sync with nothing to write begins the record of rows of a pair an older version wrote. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.modules.outbound import pairs
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import VERB, drive
from tests.test_sync_pair_another_row_put_in import KEPT, _nine_for_three
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_held import BLOCKED, _made
from tests.test_sync_pair_held import later as later  # noqa: PLC0414
from tests.test_sync_pair_held import stamped as stamped  # noqa: PLC0414
from tests.test_sync_pair_one_unread import _short
from tests.test_sync_pair_order_since import SIDES, _skipping
from tests.test_sync_pair_own_add_taken_off import _asked_for_3_in
from tests.test_sync_pair_put_back_after_skip import _edited, _ends, _off_tidal
from tests.test_sync_pair_put_back_after_skip import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _unnamed(pair: Twice) -> None:
    """The pair's record as a version from before it named rows left it."""
    _edited(pair.world.cfg, pair.account_id, lambda one: one.pop("matched"))


@pytest.fixture
def older(four) -> Twice:
    """A pair such a version last wrote, both sides as it left them."""
    exited(sync())
    _unnamed(four)
    return four


def _nothing_to_write() -> None:
    assert exited(sync())["outcome"] == "no_op"


def _nine_after_its_track_went(pair: Twice) -> None:
    _off_tidal(pair)
    _nine_for_three(pair)


def test_one_whole_sync_brings_an_older_pair_up_to_date(older, cfg):
    """The card. Nothing else of the pair is said anew."""
    was = older.pair().to_json()
    _nothing_to_write()
    now = older.pair().to_json()
    assert {track: list(rows) for track, rows in now.pop("matched").items()} == {f"t{one}": [one] for one in "1234"}
    assert now == was
    _nine_after_its_track_went(older)
    _ends(older, "1", "2", "4", "9", **KEPT)


def test_with_no_whole_sync_between_it_goes_as_it_did(older):
    _nine_after_its_track_went(older)
    _ends(older, "1", "2", "4")


@pytest.mark.parametrize("skipped", SIDES)
def test_a_sync_that_skipped_a_side_begins_nothing(older, skipped):
    older.puts("1", "2", "3", "4", "5", add=("5",))
    _skipping(skipped)
    assert not older.pair().matched
    _nine_after_its_track_went(older)
    older.puts("1", "2", "4", "5", "9")
    _ends(older, "1", "2", "4", "5")


@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
def test_nor_does_one_that_stopped(older, rekordbox):
    older.puts("1", "2", "3", "4", "5", add=("5",))
    older.stopped_by(lands=False, add=1, rekordbox=rekordbox)
    assert not older.pair().matched
    _nine_after_its_track_went(older)
    older.puts("1", "2", "4", "5", "9")
    _ends(older, "1", "2", "4", "5")


def test_nor_one_that_read_tidals_list_shorter_than_its_count(older):
    with older.monkeypatch.context() as patched:
        older.monkeypatch, own = patched, older.monkeypatch
        _short(older, "1234")
        _nothing_to_write()
        older.monkeypatch = own
    assert not older.pair().matched
    _nine_after_its_track_went(older)
    _ends(older, "1", "2", "4")


def test_one_put_in_and_seen_by_a_whole_sync_goes_with_its_track(older):
    _nothing_to_write()
    _nine_for_three(older)
    exited(sync())
    _nothing_to_write()
    assert older.held == ["1", "2", "4", "9"]
    _off_tidal(older)
    _ends(older, "1", "2", "4")


def test_one_put_in_before_the_record_began_stays_as_it_did(older):
    """R-3316. The link names 3, and whose 9 is was never written down, so nothing is begun of the track."""
    _nine_for_three(older)
    exited(sync())
    _unnamed(older)
    _nothing_to_write()
    assert sorted(older.pair().matched) == ["t1", "t2", "t4"]
    _off_tidal(older)
    _ends(older, "1", "2", "4", "9", **KEPT)


def test_a_record_that_names_every_row_is_not_written_again(older, monkeypatch):
    _nothing_to_write()
    written = []
    write = pairs.PairStore._write
    monkeypatch.setattr(pairs.PairStore, "_write", lambda *args, **kwargs: written.append(1) or write(*args, **kwargs))
    _nothing_to_write()
    assert written == []


def test_a_track_the_record_names_a_row_of_is_left_as_it_is(older, cfg):
    """9 seen beside 3 by a sync that skipped a side is still known to have been."""
    store = pairs.PairStore(cfg)
    store.began_rows(older.account_id, {"t3": {"3": "a", "9": "b"}})
    store.began_rows(older.account_id, {"t3": {"3": "a"}, "t4": {"4": "c"}})
    assert older.pair().matched == {"t3": {"3": "a", "9": "b"}, "t4": {"4": "c"}}
    store.began_rows("no-such-pair", {"t3": {"3": "a"}})


def test_a_rehearsal_begins_nothing(older):
    exited(drive([*VERB, "--rehearse"]))
    assert not older.pair().matched


def test_nor_does_one_that_waits_for_a_stopped_syncs_own_add(pair):
    """Its snapshot is not taken again either, though both sides stand as it says."""
    _asked_for_3_in(pair, ("1", "2", "3"), lands=False)
    pair.takes_off("rekordbox", "3")
    pair.right()
    _unnamed(pair)
    done = exited(sync())
    assert done["outcome"] == "no_op" and done["data"]["totals"]["pending"] == [pair.account_id]
    assert not pair.pair().matched


def test_nor_does_a_run_that_left_a_pair_unread_and_the_next_begins_them_all(stamped, later, cfg):
    made = _made(stamped, 4)
    for account in made.values():
        _edited(cfg, account, lambda one: one.pop("matched"))
    later()
    code, _envelope = drive(["--calls", "7", *VERB])
    store = pairs.PairStore(cfg)
    assert code == BLOCKED and not any(store.get(one).matched for one in made.values())
    _nothing_to_write()
    assert all(store.get(one).matched for one in made.values())
