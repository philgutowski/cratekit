"""R-3067: a track new since the snapshot, put on Tidal by a sync with rekordbox skipped, taken off on Tidal since. D1 applies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.acquire import listing as provider_listing
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
from cratekit.sync import held_plan, pair_held, pair_plan, pair_stopped
from tests._sync_builders import exited, failed
from tests.cli_drive import drive
from tests.test_outbound_failed_add_read_back import lost
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import pair_cli, pair_decide
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import VERB, isrc, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _in
from tests.test_sync_pair_own_add_new_skipped import _ends, _off_in_rekordbox, _skipping
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _off_tidal(pair, *rows: str) -> None:
    for row in rows:
        pair.takes_off("account", row)


def _waits(pair, *, served: tuple[str, ...] = (), **sides: str) -> None:
    """The next sync leaves the pair out, both sides as they stood, saying it cannot tell (R-3093)."""
    pair.serves(*served) if served else pair.right()
    before = pair.held, list(pair.provider.members), pair.pair()
    said = exited(gated(**sides))
    (one,) = [one["message"] for one in said["warnings"] if one["code"] == pair_cli.LEFT_OUT]
    assert "either an old read or that track taken off on the account since" in one
    assert "waits for the account's list for up to six hours after that sync" in one and "nothing is lost" in one
    assert (pair.held, pair.provider.members, pair.pair()) == before and not said["data"]["items"]


def test_one_taken_off_on_tidal_since_stays_off_both_sides(pair):
    """R-3067: it read as added in rekordbox and went back on Tidal. R-3093: it waits out the six hours, once taken off."""
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    _waits(pair)
    _in(pair, 5.9)
    _waits(pair)
    _in(pair, 6.1)
    _ends(pair, "1", "2")


def test_the_same_a_day_later(pair):
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    _in(pair, 24)
    _ends(pair, "1", "2")


@pytest.mark.parametrize("hours", (0, 24))
@pytest.mark.parametrize("served", (("t1", "t2"), ("t2",), ()), ids=("before-the-add", "shorter", "empty"))
def test_an_old_list_served_again_never_takes_its_row_out(pair, served, hours):
    """6 is on both sides, and the list from before that add reads as it would without it."""
    _skipping(pair, "6")
    if hours:
        _in(pair, hours)
    pair.serves(*served)
    gated()
    assert "6" in pair.held and "t6" in pair.provider.members


def test_after_an_old_list_a_right_one_is_synced(pair):
    _skipping(pair, "6")
    pair.serves("t1", "t2")
    gated()
    _ends(pair, "1", "2", "6")


def test_one_left_on_both_sides_is_kept(pair):
    _skipping(pair, "6")
    _ends(pair, "1", "2", "6")


def test_its_row_taken_out_and_added_again_since_is_an_addition(pair):
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    _off_in_rekordbox(pair, "6", outright=True)
    pair.add("6")
    _ends(pair, "1", "2", "6")


def test_taken_off_in_rekordbox_instead_it_stays_off(pair):
    _skipping(pair, "6")
    _off_in_rekordbox(pair, "6")
    _ends(pair, "1", "2")


@pytest.mark.parametrize("kept", ("nothing", "no-membership"))
def test_state_written_before_the_change_reads_as_it_did(pair, kept):
    """Before R-3057 nothing was kept of that add, and since then not which membership it was."""
    _skipping(pair, "6")
    said = dict(pair.pair().asked["t6"])
    del said[pair_stopped.MEMBER]
    pairs.PairStore(pair.world.cfg).ask(pair.account_id, {} if kept == "nothing" else {"t6": said})
    _off_tidal(pair, "6")
    _ends(pair, "1", "2", "6")


def test_a_second_such_sync_neither_puts_it_back_nor_forgets_it(pair):
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    for hours in (0, 7):
        if hours:
            _in(pair, hours)
        pair.right()
        exited(gated(rekordbox="skip"))
        assert pair.provider.members == ["t1", "t2"] and pair.held == ["1", "2", "6"]
    _ends(pair, "1", "2")


def test_a_second_such_sync_that_adds_another_leaves_it_off(pair):
    """What that sync left on Tidal lacks 6, so the list agrees with it and is asked about all the same."""
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    _in(pair, 7)
    _skipping(pair, "7")
    assert pair.provider.members == ["t1", "t2", "t7"]
    _ends(pair, "1", "2", "7")


def test_one_a_person_adds_on_tidal_beside_that_is_added_to_rekordbox(pair):
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    pair.provider.members.append("t7")
    # LATER THAN THE ADD BY MORE THAN A CLOCK MAY BE AHEAD (R-3093).
    pair.world.dates["t7"] = datetime.now(UTC) + timedelta(minutes=11)
    _ends(pair, "1", "2", "7")


def test_put_back_on_tidal_after_that_and_an_old_list_served_it_is_kept(pair):
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    _in(pair, 7)
    _skipping(pair, "7")
    pair.provider.members.append("t6")
    pair.world.dates["t6"] = datetime.now(UTC)
    pair.serves("t1", "t2", "t7")
    gated()
    assert "6" in pair.held and "t6" in pair.provider.members
    _ends(pair, "1", "2", "7", "6")


def test_with_tidal_skipped_it_leaves_rekordbox_and_stays_off(pair):
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    _waits(pair, account="skip")
    _in(pair, 7)
    pair.right()
    exited(gated(account="skip"))
    assert pair.held == ["1", "2"] and pair.provider.members == ["t1", "t2"] and not pair.pair().asked
    _ends(pair, "1", "2")


def test_with_tidal_skipped_one_put_back_there_since_is_kept(pair):
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    _in(pair, 7)
    pair.right()
    exited(gated(account="skip"))
    pair.provider.members.append("t6")
    pair.world.dates["t6"] = datetime.now(UTC)
    _ends(pair, "1", "2", "6")


@pytest.mark.parametrize("when", ("before-that-sync", "since"))
def test_one_held_twice_is_read_as_before(pair, when):
    """Which of its two rows that add was for is not known, nor whether a person put the second there since."""
    if when == "before-that-sync":
        pair.add("6")
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    if when == "since":
        pair.add("6")
    else:
        ((last,),) = pair.world.sql(
            "SELECT ID FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = '6' ORDER BY TrackNo DESC LIMIT 1",
            pair.rekordbox,
        )
        pair.world.sql("DELETE FROM djmdSongPlaylist WHERE ID = ?", last)
    pair.right()
    exited(sync())
    assert "6" in pair.held and pair.provider.members == ["t1", "t2", "t6"]


# ── where the first place may hide it ────────────────────────────────────────


def test_an_old_list_that_a_read_past_the_first_track_agrees_with_takes_nothing_out(pair):
    """6 stands first on Tidal with 1 taken off, so 1, 2 and 6, 2 differ in that place alone."""
    _skipping(pair, "6", order=("6", "1", "2"))
    _off_tidal(pair, "1")
    assert pair.provider.members == ["t6", "t2"]
    pair.serves("t1", "t2")
    gated()
    assert "6" in pair.held and "t6" in pair.provider.members


def test_nor_does_one_of_a_single_track(pair):
    _skipping(pair, "6")
    _off_tidal(pair, "1", "2")
    pair.serves("t1")
    gated()
    assert "6" in pair.held and "t6" in pair.provider.members


@pytest.mark.parametrize("hours", (0, 7))
def test_one_left_first_is_read_as_before_until_no_such_list_is_served(pair, hours):
    _skipping(pair, "6", order=("6", "1", "2"))
    _off_tidal(pair, "6")
    if hours:
        _in(pair, hours)
    pair.right()
    exited(sync())
    pair.right()
    assert ("6" in pair.held) is ("t6" in pair.provider.members) is (not hours)


@pytest.mark.parametrize(
    ("left", "left_ago", "asked_ago", "told"),
    (
        (None, 9, 9, False),
        (("t1", "t6"), 1, 9, False),
        (("t1", "t6"), 9, 1, False),
        (("t1", "t6"), 9, 9, True),
        (("t1", "t2", "t6"), 1, 1, True),
        (("t1", "t6", "t2"), 1, 1, False),
        (("t1", "t2"), 1, 1, True),
    ),
    ids=("no-record", "left-lately", "asked-lately", "both-old", "last", "second", "not-left"),
)
def test_what_the_first_place_may_hide_is_told_by_the_last_write(left, left_ago, asked_ago, told):
    """The list served is 1 and 2, whose second place alone is known."""
    now = datetime.now(UTC)
    held = SimpleNamespace(left=left, left_at=(now - timedelta(hours=left_ago)).isoformat())
    one = pair_stopped.Asked("t6", "6", now - timedelta(hours=asked_ago), landed=True, member="m")
    assert pair_held.known_gone(held, one, ("t1", "t2"), {"t2": now.isoformat()}) is told


@pytest.mark.parametrize(
    ("dated", "ago", "told"), ((1, 2, True), (3, 2, False), (None, 2, False), (None, 9, True)),
    ids=("since", "before", "undated", "undated-six-hours-on"),
)
def test_a_track_the_last_write_did_not_leave_is_told_by_its_date(dated, ago, told):
    """9 is listed, and that write left 1, 2 and 6: put there since, or the list is from before that write."""
    now = datetime.now(UTC)
    held = SimpleNamespace(left=("t1", "t2", "t6"), left_at=(now - timedelta(hours=ago)).isoformat())
    one = pair_stopped.Asked("t6", "6", now - timedelta(hours=ago), landed=True, member="m")
    dates = {} if dated is None else {"t9": (now - timedelta(hours=dated)).isoformat()}
    assert pair_held.known_gone(held, one, ("t1", "t2", "t9"), dates) is told


# ── what else says no person took it off ─────────────────────────────────────


def test_one_tidal_no_longer_offers_is_kept(pair):
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    pair.world.account.withdrawn.add("t6")
    pair.right()
    # NOT LEFT OUT EITHER, the row being kept whichever it is (R-3093).
    assert pair_cli.LEFT_OUT not in {one["code"] for one in exited(sync())["warnings"]}
    assert pair.held == ["1", "2", "6"] and pair.provider.members == ["t1", "t2"]
    exited(sync())
    assert pair.held == ["1", "2", "6"] and pair.provider.members == ["t1", "t2"]


@pytest.mark.parametrize("read", (True, False), ids=("read", "listed-with-no-title"))
def test_one_tidal_swapped_for_another_release_is_kept(pair, read):
    _skipping(pair, "6")
    if not read:
        pair.world.unreadable.add("t6r")
    pair.world.codes["t6r"] = isrc("6")
    pair.provider.members[-1] = "t6r"
    # NOT DATED SINCE, so within six hours the list reads as before.
    _in(pair, 7)
    pair.right()
    exited(sync())
    assert pair.held == ["1", "2", "6"] and pair.provider.members == ["t1", "t2", "t6r"]


def test_a_list_served_short_takes_nothing_out(pair, monkeypatch):
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    pair.right()
    monkeypatch.setattr(type(pair.provider), "declared", property(lambda one: len(one.members) + 1, lambda one, _: None))
    exited(sync())
    assert "6" in pair.held


@pytest.mark.parametrize("order", (True, False), ids=("order-owed", "add-alone"))
def test_one_asked_for_again_since_and_never_answered_is_read_as_before(pair, order):
    """Its later add may be landing, so a list without it says nothing of a person."""
    _skipping(pair, "6", order=("6", "1", "2") if order else ())
    _off_tidal(pair, "6")
    # LEFT FIRST, OR WITH A TRACK NO DATE IS KNOWN OF, so the next sync reads it as before and asks for it.
    if not order:
        pair.provider.members.insert(0, "t8")
    pair.right()
    pair.stopped_by(lands=False, rekordbox="skip", add=1)
    _in(pair, 7)
    pair.right()
    exited(sync())
    assert "6" in pair.held


def test_one_that_sync_took_off_itself_whose_row_came_back_is_kept(pair):
    """Its row undone in rekordbox, the same membership, after the sync took it off Tidal for its removal."""
    _skipping(pair, "6")
    _off_in_rekordbox(pair, "6")
    pair.right()
    exited(gated(rekordbox="skip"))
    assert pair.provider.members == ["t1", "t2"]
    pair.world.sql(
        "UPDATE djmdSongPlaylist SET rb_local_deleted = 0 WHERE PlaylistID = ? AND ContentID = '6'", pair.rekordbox
    )
    _ends(pair, "1", "2", "6")


def test_while_an_order_stands_stopped_it_is_read_as_before(pair):
    pair.puts("6", "2", "1", add=("6",))
    pair.stopped_by(lands=True, rekordbox="skip", move=1)
    _off_tidal(pair, "6")
    pair.right()
    exited(sync())
    assert "6" in pair.held


def test_several_that_one_sync_added_are_each_read_alone(pair):
    _skipping(pair, "5", "6", "7")
    _off_tidal(pair, "5", "7")
    # 6 IS NO PROOF: one write's adds may be several requests, said at one moment (R-3093).
    _waits(pair)
    _in(pair, 7)
    _ends(pair, "1", "2", "6")


@pytest.mark.parametrize("sides", ({}, {"rekordbox": "skip"}, {"account": "skip"}), ids=("both", "tidal-alone", "rekordbox-alone"))
def test_one_moved_first_beside_a_removal_is_kept_over_the_list_from_before_its_add(pair, sides):
    """R-3093's card: 1, 2 and 6, 2 differ in the first place alone, so 6 left rekordbox and came back six hours on."""
    _skipping(pair, "6")
    pair.provider.members[:] = ["t6", "t2"]
    _waits(pair, served=("t1", "t2"), **sides)
    pair.right()
    exited(sync())
    assert sorted(pair.held) == ["2", "6"] and sorted(pair.provider.members) == ["t2", "t6"]
    assert not pair.pair().asked


def test_a_named_pair_that_waits_refuses_and_says_when_a_removal_syncs(pair):
    _skipping(pair, "6")
    _off_tidal(pair, "6")
    pair.right()
    cause = exited(sync([*VERB, pair.account_id]), ExitCode.UPSTREAM_UNAVAILABLE)["cause"]
    assert cause["reason"] == "sync-pair-account-lagging"
    assert cause["detail"] == {"account_id": pair.account_id, "problem": "own-add-unsure"}
    (step,) = cause["remediation"]["steps"]
    assert f"run crate sync pair {pair.account_id}" in step and "six hours" in step


def test_a_later_track_joined_to_an_old_first_page_does_not_take_the_row_out(pair, monkeypatch):
    """The review's: 7 put last beside the move and the removal, on a page read as it stands now after an old one."""
    monkeypatch.setitem(provider_listing.PAGE_SIZES, "playlist_tracks", 2)
    _skipping(pair, "6")
    pair.provider.members[:] = ["t6", "t2", "t7"]
    pair.world.dates["t7"] = datetime.now(UTC) + timedelta(minutes=11)
    _waits(pair, served=("t1", "t2"))
    pair.right()
    exited(sync())
    assert sorted(pair.held) == ["2", "6", "7"] and sorted(pair.provider.members) == ["t2", "t6", "t7"]


def test_the_same_without_the_move_is_left_out_as_an_old_list(pair):
    """The read past the first track shows 6, so the list is said to be old, as before R-3093."""
    _skipping(pair, "6")
    _off_tidal(pair, "1")
    pair.serves("t1", "t2")
    said = exited(gated())
    (one,) = [one["message"] for one in said["warnings"] if one["code"] == pair_cli.LEFT_OUT]
    assert "what it served is from before a recent change" in one
    assert pair.held == ["1", "2", "6"] and pair.provider.members == ["t2", "t6"]


@pytest.mark.parametrize(
    ("asked_ago", "dates", "told"),
    (
        (1, {}, True),
        (5.9, {}, True),
        (6.1, {}, False),
        (1, {"t1": 9, "t2": 1.1}, True),
        (1, {"t2": 5 / 6}, True),
        (1, {"t2": 0.83}, False),
        (1, {"t9": 0.5}, True),
    ),
    ids=("undated", "under-six-hours", "past-six-hours", "dated-before", "ten-minutes-after", "since", "not-listed"),
)
def test_a_list_is_from_after_the_add_where_it_shows_a_track_dated_since(asked_ago, dates, told):
    now = datetime.now(UTC)
    one = pair_stopped.Asked("t6", "6", now - timedelta(hours=asked_ago), landed=True, member="m")
    said = {track: (now - timedelta(hours=ago)).isoformat() for track, ago in dates.items()}
    assert pair_held.from_before_its_add(one, ("t1", "t2"), said) is told


@pytest.mark.parametrize("count", (99, 100, 120))
def test_from_a_hundred_tracks_a_date_past_the_first_page_proves_nothing(pair, count):
    """The review's: 6 moved first, 1 taken off and 7 put last; the old first page is joined to 7 as it stands now."""
    others = [f"t{n}" for n in range(1000, 1000 + count - 2)]
    now = datetime.now(UTC)
    one = pair_stopped.Asked("t6", "6", now - timedelta(hours=1), landed=True, member="m")
    listed = ("t1", *others, "t7")
    assert len(listed) == count
    assert pair_held.from_before_its_add(one, listed, {"t7": now.isoformat()}) is (count >= 100)


def test_one_put_back_first_beside_a_removal_comes_back_once_the_first_place_is_told(pair):
    """What the rule cannot see: past those hours, the list from between a person's own edits takes the row out for six."""
    _skipping(pair, "6")
    _in(pair, 7)
    pair.provider.members[:] = ["t6", "t2"]
    pair.serves("t1", "t2")
    gated()
    assert pair.held == ["1", "2"] and pair.provider.members == ["t6", "t2"]
    _in(pair, 14)
    pair.right()
    exited(sync())
    assert sorted(pair.held) == ["2", "6"] and sorted(pair.provider.members) == ["t2", "t6"]


@pytest.mark.parametrize("beside", ("tidal-skipped", "a-failed-add"))
def test_one_taken_out_wrongly_beside_an_unfinished_write_comes_back(pair, beside):
    """Tidal holds 6 and nobody took it off, so no later sync may read its row, which this one took out, as a removal."""
    _skipping(pair, "6")
    _in(pair, 7)
    if beside == "a-failed-add":
        pair.add("7")
    pair.provider.members[:] = ["t6", "t2"]
    pair.serves("t1", "t2")
    if beside == "a-failed-add":
        pair.provider.fails(lost, lands=False, add=1)
        failed(gated())
    else:
        exited(gated(account="skip"))
    assert "6" not in pair.held
    pair.right()
    exited(sync())
    assert "6" in pair.held and "t6" in pair.provider.members


@pytest.mark.parametrize("account", ("apply", "skip"))
@pytest.mark.parametrize("before", ("seven-hours", "a-second-skip"))
def test_one_put_back_on_tidal_as_the_gate_waits_is_never_taken_out_over_an_old_list(pair, before, account):
    """The check is served the plan's own list, from before a person put 6 back."""
    _skipping(pair, "6")
    _in(pair, 7)
    _off_tidal(pair, "6")
    if before == "a-second-skip":
        _skipping(pair, "7")
    pair.right()
    served = tuple(pair.provider.members)
    run_id = drive(VERB)[1]["run_id"]
    exited(pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "a-person"]))
    pair.provider.members.append("t6")
    pair.world.dates["t6"] = datetime.now(UTC) + timedelta(hours=7)
    pair.serves(*served)
    code, said = drive(["--run", run_id, *VERB])
    if said["cause"]["detail"].get("gate"):
        exited(pair_decide([run_id, pair_cli.ACCOUNT_GATE, account, "--actor", "a-person"]))
        code, said = drive(["--run", run_id, *VERB])
    assert code != 0 and f"it served the {len(served)} track(s) the plan read" in said["cause"]["message"]
    assert "6" in pair.held and "t6" in pair.provider.members


@pytest.mark.parametrize("old", ((), ("1",)), ids=("none", "one"))
@pytest.mark.parametrize("hours", (0, 7))
def test_a_list_of_one_track_or_none_never_takes_the_row_out(pair, old, hours):
    """All are taken off and 6 is put back alone: the list from between has nothing past its first track to tell it."""
    _skipping(pair, "6")
    if hours:
        _in(pair, hours)
    _off_tidal(pair, "6", *(one for one in ("1", "2") if one not in old))
    served = tuple(pair.provider.members)
    _off_tidal(pair, *old)
    pair.provider.members.append("t6")
    pair.world.dates["t6"] = datetime.now(UTC) + timedelta(hours=hours)
    pair.serves(*served)
    gated()
    assert "6" in pair.held and "t6" in pair.provider.members


def test_one_of_two_of_its_own_put_back_leaves_that_pair_out_over_an_old_list(pair):
    """The list still shows 5, the sync's other add, and is asked about for 6 alone."""
    _skipping(pair, "5", "6")
    _in(pair, 7)
    _off_tidal(pair, "6")
    served = tuple(pair.provider.members)
    pair.provider.members.append("t6")
    pair.world.dates["t6"] = datetime.now(UTC) + timedelta(hours=7)
    pair.serves(*served)
    code, said = gated()
    assert code == 0 and "sync-pair-left-out" in {one["code"] for one in said["warnings"]}
    assert "6" in pair.held and "t6" in pair.provider.members


@pytest.mark.parametrize("record", ("read", "unreadable"))
def test_moves_a_stopped_order_sent_may_have_put_it_first(pair, record):
    """What the pair last left has 6 last, and the stopped order put it first with 1 taken off since."""
    _skipping(pair, "6")
    pair.puts("6", "1", "2")
    pair.stopped_by(lands=True, rekordbox="skip", move=1)
    _off_tidal(pair, "1")
    assert pair.provider.members == ["t6", "t2"]
    if record == "unreadable":
        for folder in (held_plan.carried_dir(), held_plan.carried_dir().parent):
            for kept in folder.glob("*"):
                if kept.is_file():
                    kept.write_text("{")
    pair.serves("t1", "t2")
    gated()
    assert "6" in pair.held and "t6" in pair.provider.members


def test_the_place_after_a_hundred_tracks_is_asked_about():
    """An old list a person's edits left looking right on its first page still lacks 6 at its end."""
    held = SimpleNamespace(asked={"t6": pair_stopped.asked_row("6", datetime.now(UTC).isoformat(), landed=True, member="m")})
    doubt = pair_held._doubted(held, None)
    assert [list(doubt([f"o{n}" for n in range(count)])) for count in (0, 2, 100, 101, 250)] == [
        [1], [1], [1], [1, 101], [1, 101, 201],
    ]
    assert doubt(["t1", "t6"]) is None


def test_a_row_that_is_another_track_now_is_never_taken_out_for_it():
    """The key of 6 stands on another row, so nothing kept of that add speaks for it."""
    now = datetime.now(UTC)
    one = pair_stopped.Asked("t6", "6", now, landed=True, member="m6")
    held = SimpleNamespace(left=("t1", "t2", "t6"), left_at=now.isoformat())
    rows = [SimpleNamespace(content_id="6", row_id="m6"), SimpleNamespace(content_id="7", row_id="m7")]
    for on, listed, off in (("6", ("t1", "t2"), ("t6",)), ("7", ("t1", "t2"), ()), ("6", ("t1", "t2", "t6"), ())):
        said = pair_plan._own_adds_off_there(
            (one,), held, rekordbox=rows, content_of={"t6": on}, listed=listed, dates={}, alias=str
        )
        assert said == off
