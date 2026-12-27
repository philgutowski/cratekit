"""R-3057: a track new since the snapshot, put on Tidal by a sync with rekordbox skipped, is no person's. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from cratekit.core.cause import Scope, refuse
from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import held_plan, pair_stopped
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _in, _settled_as
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

SECOND = timedelta(seconds=1)


def _sides(pair: Twice):
    held = pair.pair()
    return held.account, held.rekordbox, held.synced, dict(held.account_added)


def _skipping(pair: Twice, *rows: str, order: tuple[str, ...] = ()) -> None:
    """``rows`` added in rekordbox by a person and put on Tidal by a sync with rekordbox skipped, dated while it ran."""
    before = _sides(pair)
    pair.right()
    pair.add(*rows)
    if order:
        pair.puts(*order)
    asked = datetime.now(UTC)
    exited(gated(rekordbox="skip"))
    assert {f"t{row}" for row in rows} <= set(pair.provider.members)
    pair.world.dates.update(dict.fromkeys((f"t{row}" for row in rows), asked))
    assert _sides(pair) == before, "a sync that skipped a side moved what each side held"


def _answered(pair: Twice, row: str) -> datetime:
    """When the pair says the sync's own add of ``row`` was answered."""
    said = pair.pair().asked[f"t{row}"]
    assert said[pair_stopped.ROW] == row
    return datetime.fromisoformat(said[pair_stopped.AT])


def _off_in_rekordbox(pair: Twice, row: str, *, outright: bool = False) -> None:
    if outright:
        pair.world.sql("DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = ?", pair.rekordbox, row)
    else:
        pair.takes_off("rekordbox", row)


def _ends(pair: Twice, *order: str) -> None:
    """The next sync alone leaves both sides holding ``order``, and says no pair is pending."""
    pair.right()
    done = exited(sync())
    assert done["data"]["totals"]["pending"] == []
    _settled_as(pair, *order)
    assert not pair.pair().asked and held_plan.carried() == ([], [])


@pytest.mark.parametrize("outright", (False, True), ids=("flagged", "row-gone"))
def test_a_new_track_such_a_sync_put_on_tidal_taken_off_in_rekordbox_since_stays_off(pair, outright):
    """The card: neither base held it, so it read as a person's addition on Tidal."""
    _skipping(pair, "6")
    _off_in_rekordbox(pair, "6", outright=outright)
    _ends(pair, "1", "2")


def test_one_left_in_rekordbox_is_kept_on_both_sides(pair):
    _skipping(pair, "6")
    _ends(pair, "1", "2", "6")


@pytest.mark.parametrize("dated", ("at-once", "the-moment-after", "never"))
@pytest.mark.parametrize("off_tidal", (True, False), ids=("off-both", "off-rekordbox-alone"))
def test_one_a_person_put_on_tidal_since_is_kept_and_added_to_rekordbox(pair, dated, off_tidal):
    """Tidal dates it past that sync's own add, however little, or does not date it at all."""
    _skipping(pair, "6")
    _off_in_rekordbox(pair, "6")
    if off_tidal:
        pair.takes_off("account", "6")
        pair.provider.members.append("t6")
    if dated == "never":
        del pair.world.dates["t6"]
    elif dated == "at-once":
        # BY THE CLOCK AND NOT BY WHAT IS KEPT, so minutes added to that would fail here.
        pair.world.dates["t6"] = datetime.now(UTC)
    else:
        pair.world.dates["t6"] = _answered(pair, "6") + timedelta(microseconds=1)
    _ends(pair, "1", "2", "6")


def test_tidal_dating_the_add_the_very_moment_it_was_answered_is_that_syncs_own(pair):
    _skipping(pair, "6")
    pair.world.dates["t6"] = _answered(pair, "6")
    _off_in_rekordbox(pair, "6")
    _ends(pair, "1", "2")


@pytest.mark.parametrize("off", (False, True), ids=("6-left", "6-taken-off"))
def test_one_a_person_adds_on_tidal_beside_it_is_added_to_rekordbox(pair, off):
    _skipping(pair, "6")
    pair.provider.members.append("t7")
    pair.world.dates["t7"] = datetime.now(UTC)
    if off:
        _off_in_rekordbox(pair, "6")
    _ends(pair, "1", "2", *(() if off else ("6",)), "7")


def test_state_written_before_the_change_reads_as_it_did(pair):
    """Nothing kept of that add, so its track reads as added on Tidal."""
    _skipping(pair, "6")
    pairs.PairStore(pair.world.cfg).ask(pair.account_id, {})
    _off_in_rekordbox(pair, "6")
    _ends(pair, "1", "2", "6")


def test_the_same_where_that_sync_also_sent_an_order(pair):
    _skipping(pair, "6", order=("6", "2", "1"))
    assert pair.provider.members == ["t6", "t2", "t1"]
    _off_in_rekordbox(pair, "6")
    _ends(pair, "2", "1")


def test_taken_off_both_sides_it_is_synced_at_once(pair):
    """That add is known to have landed, so no list is waited for (R-3047)."""
    _skipping(pair, "6")
    for side in ("rekordbox", "account"):
        pair.takes_off(side, "6")
    _ends(pair, "1", "2")


def test_each_of_two_such_syncs_keeps_its_own(pair):
    _skipping(pair, "6")
    first = _answered(pair, "6")
    _skipping(pair, "7")
    assert _answered(pair, "6") == first < _answered(pair, "7")
    for row in ("6", "7"):
        _off_in_rekordbox(pair, row)
    _ends(pair, "1", "2")


@pytest.mark.parametrize("back", (False, True), ids=("left-off", "put-back"))
def test_a_second_such_sync_takes_it_off_tidal_itself(pair, back):
    """And one a person puts there after that is theirs."""
    _skipping(pair, "6")
    _off_in_rekordbox(pair, "6")
    pair.right()
    exited(gated(rekordbox="skip"))
    assert pair.provider.members == ["t1", "t2"]
    if back:
        pair.provider.members.append("t6")
        pair.world.dates["t6"] = datetime.now(UTC)
    _ends(pair, "1", "2", *(("6",) if back else ()))


def test_put_back_in_rekordbox_it_is_kept_and_a_later_removal_holds(pair):
    _skipping(pair, "6")
    _off_in_rekordbox(pair, "6")
    pair.right()
    pair.add("6")
    _ends(pair, "1", "2", "6")
    _off_in_rekordbox(pair, "6")
    _ends(pair, "1", "2")


def test_a_day_after_that_sync_it_still_stays_off(pair):
    _skipping(pair, "6")
    _off_in_rekordbox(pair, "6")
    _in(pair, 24)
    _ends(pair, "1", "2")


def test_a_sync_of_both_sides_keeps_nothing_past_its_snapshot(pair):
    pair.right()
    pair.add("6")
    exited(sync())
    assert not pair.pair().asked


# ── the write that stopped after its add was answered ─────────────────────────


@pytest.mark.parametrize("rekordbox", ("skip", "apply"))
def test_an_order_that_stops_after_the_add_was_answered_leaves_it_told(pair, rekordbox):
    pair.puts("6", "2", "1", add=("6",))
    asked = datetime.now(UTC)
    pair.stopped_by(lands=True, rekordbox=rekordbox, move=1)
    pair.world.dates["t6"] = asked
    assert _answered(pair, "6") >= asked
    _off_in_rekordbox(pair, "6")
    # MOVES WERE SENT, so one sync reads the order again and waits (U234).
    pair.right()
    exited(sync())
    _ends(pair, "2", "1")


def test_every_track_one_such_sync_added_is_told(pair):
    _skipping(pair, "5", "6", "7")
    for row in ("5", "7"):
        _off_in_rekordbox(pair, row)
    _ends(pair, "1", "2", "6")


@pytest.mark.parametrize("rekordbox", ("skip", "apply"))
@pytest.mark.parametrize("lands", (True, False), ids=("landed", "not-landed"))
def test_the_part_of_an_add_that_was_answered_before_a_later_request_failed_is_told(
    pair, monkeypatch, lands, rekordbox
):
    monkeypatch.setattr(tidal_account, "ADD_CHUNK", 1)
    pair.right()
    pair.add("6", "7")
    asked = datetime.now(UTC)
    pair.stopped_by(lands=lands, rekordbox=rekordbox, add=2)
    assert pair.provider.members == ["t1", "t2", "t6", *(["t7"] if lands else [])]
    assert set(pair.pair().asked) == {"t6"}, "one no answer named is kept as landed"
    pair.world.dates.update(dict.fromkeys(("t6", "t7"), asked))
    for row in ("6", "7"):
        _off_in_rekordbox(pair, row)
    pair.right()
    for _ in range(2):
        exited(sync())
    assert pair.held == ["1", "2"] and pair.provider.members == ["t1", "t2"]


@pytest.mark.parametrize("beside", (False, True), ids=("alone", "beside-an-addition"))
def test_a_next_sync_served_the_list_from_before_that_add_still_ends_without_it(pair, beside):
    _skipping(pair, "6")
    _off_in_rekordbox(pair, "6")
    if beside:
        pair.add("7")
    pair.serves("t1", "t2")
    gated()
    pair.right()
    exited(sync())
    _ends(pair, "1", "2", *(("7",) if beside else ()))


def test_one_that_cannot_be_kept_is_added_all_the_same_and_reads_as_it_did(pair, monkeypatch):
    def full(*_args, **_kept):
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as unwritten:
        unwritten.setattr(pairs.PairStore, "ask", full)
        _skipping(pair, "6")
    assert not pair.pair().asked
    _off_in_rekordbox(pair, "6")
    _ends(pair, "1", "2", "6")


def test_an_earlier_add_not_known_to_have_landed_is_still_waited_for_beside_it(pair):
    """7 was never answered for, 6 was: taken off everywhere, only 7 may be there unlisted."""
    pair.right()
    pair.add("7")
    pair.stopped_by(lands=False, rekordbox="skip", add=1)
    _off_in_rekordbox(pair, "7")
    _skipping(pair, "6")
    for side in ("rekordbox", "account"):
        pair.takes_off(side, "6")
    pair.right()
    exited(sync())
    assert set(pair.pair().asked) == {"t7"}
    assert exited(sync())["data"]["totals"]["pending"] == [pair.account_id]


def test_a_first_sync_still_only_adds(pair):
    """With no snapshot nothing is known to have been taken off, so it brings 6 back as it did."""
    store = pairs.PairStore(pair.world.cfg)
    store._replace(pair.account_id, account=None, rekordbox=None, synced="", account_added={})
    _skipping(pair, "6")
    assert store.get(pair.account_id).first
    _off_in_rekordbox(pair, "6")
    _ends(pair, "1", "2", "6")


def test_one_off_both_sides_over_an_order_refused_is_recorded_beside_one_still_in_doubt(pair, monkeypatch):
    """6 was left on both sides by that write, so a sync that waited for 7 and recorded nothing would keep 6 in its base."""
    pair.right()
    pair.add("7")
    pair.stopped_by(lands=False, add=1)
    _off_in_rekordbox(pair, "7")
    pair.puts("6", "1", "2", add=("6",))

    def refused(*_args, **_kept):
        raise refuse("outbound-remove-refused", "the order was not sent", scope=Scope.RUN, origin=("test", "order"))

    with monkeypatch.context() as unordered:
        unordered.setattr(tidal_account.TidalAccount, "order_tracks", refused)
        sync()
    assert pair.held == ["6", "1", "2"] and pair.provider.members == ["t1", "t2", "t6"]
    for side in ("rekordbox", "account"):
        pair.takes_off(side, "6")
    pair.right()
    before = pair.pair().synced
    assert exited(sync())["data"]["totals"]["pending"] == []
    assert pair.pair().synced > before and set(pair.pair().asked) == {"t7"}


@pytest.mark.parametrize("back", (True, False), ids=("put-back", "left-off"))
@pytest.mark.parametrize("stop", ("removal-raised", "add-after-it-raised"))
@pytest.mark.parametrize("way", ("afresh", "continued"))
def test_one_a_person_puts_back_after_the_sync_that_took_it_off_stopped_is_kept(pair, way, stop, back):
    """That run's plan asks to take 6 off, so continued it is refused, nothing written: Tidal dates 6 anew."""
    _skipping(pair, "6")
    _off_in_rekordbox(pair, "6")
    pair.right()
    if stop == "removal-raised":
        run_id = pair.stopped_by(lands=True, remove=1)
    else:
        pair.add("7")
        run_id = pair.stopped_by(lands=False, add=1)
    assert pair.provider.members == ["t1", "t2"]
    if back:
        pair.provider.members.append("t6")
        pair.world.dates["t6"] = datetime.now(UTC)
    pair.right()
    code, envelope = pair.again(way, run_id)
    if back and way == "continued":
        assert code != 0 and envelope["cause"]["reason"] == "decision-stale"
        assert "put there again since the plan" in envelope["cause"]["message"]
        assert "t6" in pair.provider.members
    else:
        assert code == 0
    pair.right()
    exited(sync())
    pair.right()
    exited(sync())
    wanted = {"1", "2", *(("6",) if back else ()), *(("7",) if stop != "removal-raised" else ())}
    assert set(pair.held) == wanted and set(pair.provider.members) == {f"t{one}" for one in wanted}


def test_added_by_two_such_syncs_the_later_answer_stands(pair):
    """Taken off both and added again between them, 6 is put there twice, the second add dated past the first one's answer."""
    _skipping(pair, "6")
    pair.takes_off("account", "6")
    _off_in_rekordbox(pair, "6", outright=True)
    pair.add("6")
    first = _answered(pair, "6")
    pair.right()
    asked = datetime.now(UTC)
    exited(gated(rekordbox="skip"))
    pair.world.dates["t6"] = asked
    assert first < asked < _answered(pair, "6")
    _off_in_rekordbox(pair, "6")
    _ends(pair, "1", "2")
