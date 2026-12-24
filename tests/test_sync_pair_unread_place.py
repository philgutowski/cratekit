"""R-3043: a track Tidal lists with no title or artist keeps the place Tidal's order gave it. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.sync import pair_cli, pair_merge, pair_stopped
from tests._sync_builders import exited, pair_decide
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import LANDS, _kept_orders, _settled_as
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_order_since import _on_tidal, _paired_at_the_root, _skipping
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _reads(pair: Twice, *unread: str) -> None:
    """Every track reads but these, from now on."""
    pair.world.unreadable = {f"t{one}" for one in unread}


def _stands(pair: Twice, rekordbox: str, tidal: str) -> None:
    """Each side in this order, and the snapshot moved to it."""
    assert "".join(pair.held) == rekordbox
    assert pair.provider.members == [f"t{one}" for one in tidal] == list(pair.base())


@pytest.mark.parametrize(
    ("unread", "rekordbox", "tidal"),
    (
        ("1", "2143", "1432"),
        ("1", "2143", "4132"),
        ("4", "2143", "1432"),
        ("3", "1234", "4312"),
        ("3", "1234", "3124"),
        ("14", "2143", "4321"),
        ("14", "1234", "4231"),
    ),
)
def test_a_track_that_does_not_read_keeps_tidals_place_where_tidal_leads(four, unread, rekordbox, tidal):
    """The first is the card's: both sides were put to 4, 3, 2, 1 once it read."""
    _reads(four, *unread)
    four.puts(*rekordbox)
    _on_tidal(four, tidal)
    exited(sync())
    _stands(four, tidal, tidal)
    exited(sync())
    _stands(four, tidal, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


def _gate(pair: Twice) -> str:
    code, asked = drive(["sync", "pair"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    (fact,) = [str(one) for key, one in asked["cause"]["detail"]["shown"].items() if key.startswith("pair ")]
    assert "with no title or no artist, so each is left where it is on both sides" in fact
    return fact


def _said(envelope: dict) -> str:
    (said,) = [one["message"] for one in envelope["warnings"] if one["code"] == pair_cli.UNREAD]
    return said


def test_the_gate_says_rekordbox_takes_tidals_place_for_it(four):
    _reads(four, "1")
    _on_tidal(four, "1432")
    assert "where the account lists it" in _gate(four)
    assert "where the account lists it" in _said(exited(sync()))
    # NOTHING LEFT TO WRITE THERE, nor where rekordbox leads: it stays where it is on both.
    assert "where the account lists it" not in _said(exited(sync()))
    four.puts("4", "3", "2", "1")
    assert "where the account lists it" not in _gate(four)


@pytest.mark.parametrize("last", ("3421", "2143"))
def test_where_rekordbox_leads_it_keeps_rekordboxs_place_as_it_did(four, last):
    _reads(four, "1")
    four.puts(*last)
    exited(sync())
    left = "".join(one for one in last if one != "1")
    # The account keeps it at the front, where it listed it.
    _stands(four, last, f"1{left}")
    for _ in range(2):
        # NEITHER SIDE CHANGED SINCE, so the account leads and the place it is owed still stands.
        exited(sync())
        _stands(four, last, f"1{left}")
    _reads(four)
    exited(sync())
    _settled_as(four, *last)


def test_a_place_rekordbox_gave_it_stands_over_a_tidal_order_that_left_it_alone(four):
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _stands(four, "2341", "1234")
    _on_tidal(four, "1243")
    exited(sync())
    _stands(four, "2413", "1243")
    _reads(four)
    exited(sync())
    _settled_as(four, *"2413")


def test_a_place_tidal_gave_it_after_rekordbox_did_leads(four):
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _on_tidal(four, "2134")
    exited(sync())
    _stands(four, "2134", "2134")
    _reads(four)
    exited(sync())
    _settled_as(four, *"2134")


@pytest.mark.parametrize("tidal, ends", (("1243", "2413"), ("2143", "2413"), ("2134", "2341")))
def test_a_place_rekordbox_gave_it_at_a_sync_that_skipped_rekordbox_is_owed_the_same(four, tidal, ends):
    """Only the order that sync kept says so, the snapshot being from before it."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    _skipping("rekordbox")
    _on_tidal(four, tidal)
    exited(sync())
    _stands(four, ends, tidal)


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_side_skipped_while_tidal_leads_loses_no_place(four, skipped):
    _reads(four, "1")
    _on_tidal(four, "2143")
    exited(sync())
    _on_tidal(four, "1432")
    _skipping(skipped)
    exited(sync())
    _stands(four, "1432", "1432")
    _reads(four)
    exited(sync())
    _settled_as(four, *"1432")


def test_tidals_order_skipped_for_rekordbox_reads_as_no_place_rekordbox_gave_it(four):
    """The sync skipped kept an order of others moved around 3, and rekordbox's is as it was."""
    _reads(four, "3")
    _on_tidal(four, "2134")
    _skipping("rekordbox")
    exited(sync())
    _stands(four, "2134", "2134")


def test_a_place_rekordbox_was_skipped_for_still_leads(four):
    """Not taken, so once it reads both sides changed and Tidal's order leads, though rekordbox's was made since."""
    _reads(four, "1")
    _on_tidal(four, "2341")
    _skipping("rekordbox")
    four.puts("1", "2", "4", "3")
    _reads(four)
    exited(sync())
    _settled_as(four, *"2341")


@pytest.mark.parametrize(
    "unread, first, tidal",
    (("3", ("2341", "3412"), "3412"), ("21", ("4123", "1243"), "4123"), ("23", ("1234", "3124"), "2314")),
)
def test_a_move_on_tidal_no_sync_has_taken_yet_owes_rekordbox_nothing(four, unread, first, tidal):
    """The skipped syncs kept it as moved (R-3042), so the sides stand apart on it by that move."""
    _reads(four, *unread)
    four.puts(*first[0])
    _on_tidal(four, first[1])
    _skipping("account")
    if tidal != first[1]:
        _on_tidal(four, tidal)
        _skipping("rekordbox")
    exited(sync())
    _stands(four, tidal, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


def test_one_moved_on_tidal_among_others_is_followed_once_it_is_known_to_have_moved(four):
    """Rekordbox gave 3 a place first, so the sync that reads Tidal's order leaves it, and keeps it as moved."""
    _reads(four, "3")
    four.puts("2", "1", "3", "4")
    exited(sync())
    _on_tidal(four, "3421")
    _skipping("account")
    assert four.held == ["4", "2", "1", "3"]
    exited(sync())
    _stands(four, "3421", "3421")


@pytest.mark.parametrize("second", ("rekordbox", "account"))
@pytest.mark.parametrize(
    "rekordbox, tidal, ends", (("2341", "1243", "2413"), ("2314", "1423", "4231"), ("2143", "1432", "4321"))
)
def test_a_place_rekordbox_gave_it_is_owed_over_every_skipped_sync(four, rekordbox, tidal, ends, second):
    """The second is led by Tidal, and what it kept says nothing of whose place the first left owed."""
    _reads(four, "1")
    four.puts(*rekordbox)
    _skipping("rekordbox")
    _on_tidal(four, tidal)
    _skipping(second)
    for _ in range(2):
        exited(sync())
        _stands(four, ends, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *ends)


def test_both_sides_reordered_before_a_skipped_sync_is_judged_as_it_was(four):
    """What it costs is filed (docs/restart/r3043.md): the place Tidal gave it is lost. A fix of that changes this."""
    _reads(four, "1")
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("rekordbox")
    exited(sync())
    _stands(four, "4312", "1432")


def test_two_others_swapped_around_it_on_tidal_do_not_move_it(four):
    """Its place in rekordbox, last, was never given to Tidal, where it stands second as it did."""
    _on_tidal(four, "4132")
    exited(sync())
    _reads(four, "1")
    four.puts("4", "3", "2", "1")
    exited(sync())
    _stands(four, "4321", "4132")
    _on_tidal(four, "3142")
    exited(sync())
    _stands(four, "3421", "3142")


@pytest.mark.parametrize(
    "unread, rekordbox, tidal", (("34", "3412", "1243"), ("34", "1342", "1243"), ("12", "3412", "2134"), ("23", "1423", "1324"))
)
def test_two_that_do_not_read_traded_on_tidal_are_both_followed(four, unread, rekordbox, tidal):
    """Rekordbox gave them places first, and Tidal's order was made since."""
    _reads(four, *unread)
    four.puts(*rekordbox)
    exited(sync())
    assert "".join(four.held) == rekordbox
    _on_tidal(four, tidal)
    exited(sync())
    _stands(four, tidal, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


@pytest.mark.parametrize("tidal", ("2314", "1234", "1432"))
@pytest.mark.parametrize("again", ((), ("account",)))
def test_the_place_a_sync_that_skipped_tidal_wrote_in_rekordbox_is_nobodys_move(four, tidal, again):
    _reads(four, "1")
    _on_tidal(four, "2134")
    _skipping("account")
    assert four.held == ["2", "1", "3", "4"]
    _on_tidal(four, tidal)
    for side in again:
        _skipping(side)
    exited(sync())
    assert "".join(four.held) == tidal
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


def test_an_order_made_in_rekordbox_after_it_took_tidals_place_leads(four):
    """The move on Tidal was taken by the sync that skipped Tidal, so only rekordbox changed since."""
    _reads(four, "1")
    _on_tidal(four, "2134")
    _skipping("account")
    four.puts("4", "3", "2", "1")
    _reads(four)
    exited(sync())
    _settled_as(four, *"4321")


def test_one_moved_alone_on_tidal_beside_a_reordered_rekordbox_ends_as_it_did(four):
    """What it costs is filed (docs/restart/r3043.md): rekordbox's order leads and the move on Tidal is lost.

    The one order the last fuzz read as worse, from the synced state it had reached, where
    the code before R-3043 ends the same. A fix of that changes this.
    """
    _on_tidal(four, "3214")
    exited(sync())
    _stands(four, "3214", "3214")
    _reads(four, "1")
    four.puts("1", "3", "2", "4")
    _on_tidal(four, "1324")
    _skipping("rekordbox")
    _on_tidal(four, "3124")
    _skipping("rekordbox")
    exited(sync())
    _stands(four, "1324", "3124")
    _reads(four)
    exited(sync())
    _settled_as(four, *"1324")


def test_a_track_added_on_tidal_beside_it_goes_on_the_side_of_it_tidal_has(four):
    _reads(four, "3")
    four.provider.members[:] = ["t1", "t2", "t5", "t3", "t4"]
    exited(sync())
    _stands(four, "12534", "12534")
    _reads(four)
    exited(sync())
    _settled_as(four, *"12534")


def test_a_row_only_rekordbox_holds_stays_behind_it(four):
    """Tidal has no match for 6."""
    four.world.account.catalog.pop("6")
    four.puts("1", "6", "2", "3", "4", add=("6",))
    exited(sync())
    _reads(four, "1")
    _on_tidal(four, "4132")
    exited(sync())
    _stands(four, "41632", "4132")


def test_a_track_that_never_reads_holds_no_snapshot_back_and_a_removal_is_no_addition(four):
    """R-1264."""
    _reads(four, "1")
    four.puts("2", "1", "4", "3")
    _on_tidal(four, "1432")
    exited(sync())
    _stands(four, "1432", "1432")
    four.takes_off("rekordbox", "3")
    exited(sync())
    _stands(four, "142", "142")
    four.takes_off("account", "4")
    exited(sync())
    _stands(four, "12", "12")
    # Taken off in rekordbox itself, it is not brought back while it does not read.
    four.takes_off("rekordbox", "1")
    for _ in range(2):
        exited(sync())
        _stands(four, "2", "12")


def test_a_track_with_no_row_in_the_pair_moves_nothing_and_is_not_brought_in(four):
    _reads(four, "5")
    four.provider.members[:] = ["t5", "t4", "t3", "t2", "t1"]
    exited(sync())
    _stands(four, "4321", "54321")


@pytest.mark.parametrize("unread, ends", (("5", "43521"), ("51", "43521")))
def test_a_row_no_past_sync_linked_to_it_stays_behind_its_neighbour_as_it_did(four, unread, ends):
    """5 is added on both sides while it does not read, so only its ISRC names its row."""
    _reads(four, *unread)
    four.puts("1", "2", "3", "5", "4", add=("5",))
    four.provider.members[:] = ["t5", "t4", "t3", "t2", "t1"]
    exited(sync())
    _stands(four, ends, "54321")


def test_a_row_read_through_another_release_is_not_one_that_does_not_read(four):
    four.world.codes["t24"] = four.world.codes["t4"]
    four.provider.members.append("t24")
    exited(sync())
    four.world.unreadable = {"t24"}
    four.provider.members[:] = ["t4", "t1", "t2", "t3", "t24"]
    assert "where the account lists it" not in _gate(four)
    exited(sync())
    assert four.held == ["4", "1", "2", "3"]


def _of_two_releases(pair: Twice, *listed: str) -> None:
    """Row 4 linked to t4, listed second, and to t24, listed last; then Tidal lists ``listed``."""
    pair.world.codes["t24"] = pair.world.codes["t4"]
    pair.puts("1", "4", "2", "3")
    pair.provider.members[:] = ["t1", "t4", "t2", "t3", "t24"]
    exited(sync())
    pair.world.unreadable = {"t4", "t24"}
    pair.provider.members[:] = listed


def test_a_row_whose_first_release_left_tidal_is_not_moved_to_its_second(four):
    _of_two_releases(four, "t1", "t2", "t3", "t24")
    exited(sync())
    assert four.held == ["1", "4", "2", "3"]


def test_a_row_of_two_releases_follows_the_first(four):
    _of_two_releases(four, "t4", "t1", "t2", "t3", "t24")
    exited(sync())
    assert four.held == ["4", "1", "2", "3"]


def test_a_second_release_moved_after_the_plan_holds_nothing(four):
    _of_two_releases(four, "t4", "t1", "t2", "t3", "t24")
    code, asked = drive(["sync", "pair"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    four.provider.members[:] = ["t4", "t1", "t24", "t2", "t3"]
    assert not _approved(asked).get("cause")


def test_tracks_the_service_withdrew_make_no_place_look_owed(four):
    """The record keeps 1 and 2 last, after 3 and 4, where rekordbox holds them first."""
    for one in ("t1", "t2"):
        four.world.account.withdrawn.add(one)
        four.provider.members.remove(one)
    exited(sync())
    assert list(four.base()) == ["t3", "t4", "t1", "t2"] and four.held == ["1", "2", "3", "4"]
    _reads(four, "3")
    four.provider.members[:] = ["t5", "t3", "t4"]
    exited(sync())
    assert four.held == ["1", "2", "5", "3", "4"]


@pytest.mark.parametrize("move", (1, 2))
def test_a_half_done_order_is_never_brought_into_rekordbox_to_place_one(four, move):
    """The stop's own moves left Tidal as nobody ordered it, and rekordbox was skipped."""
    _reads(four, "1")
    four.puts("5", "6", "2", "1", "4", "3", add=("5", "6"))
    _on_tidal(four, "1432")
    four.stopped_by(lands=True, rekordbox="skip", move=move)
    four.right()
    # HELD ONCE, while the order it sent settles.
    exited(sync())
    exited(sync())
    readable = [one for one in four.held if one != "1"]
    assert readable == ["5", "6", "4", "3", "2"]
    assert [one for one in four.provider.members if one != "t1"] == [f"t{one}" for one in readable]


def test_a_pair_whose_tidal_order_is_never_written_places_nothing(world):
    rekordbox, account_id = _paired_at_the_root(world)
    world.unreadable = {"t1"}
    _reordered(world, rekordbox, "2", "1", "3")
    world.account.playlists[account_id][:] = ["t1", "t3", "t2"]
    exited(sync())
    assert world.held(rekordbox) == ["3", "2", "1"]


def test_a_short_listing_places_nothing(four):
    """Nothing is recorded off it, so the place is taken by the sync that is served whole."""
    _reads(four, "1")
    four.puts("2", "1", "4", "3")
    four.provider.members[:] = ["t1", "t4", "t2"]
    four.monkeypatch.setattr(
        LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1)
    )
    before = four.base()
    exited(sync())
    assert four.held.index("1") > 0 and four.base() == before
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: four.provider.declared))
    four.provider.members[:] = ["t1", "t4", "t3", "t2"]
    exited(sync())
    _stands(four, "1432", "1432")


def test_another_that_moved_after_the_plan_holds_nothing(four):
    """5 has no row in rekordbox, so where Tidal lists it places nothing."""
    _reads(four, "1", "5")
    four.provider.members[:] = ["t5", "t1", "t4", "t3", "t2"]
    assert not _approved_after(four, "15432").get("cause")
    _stands(four, "1432", "15432")


def _approved(asked: dict) -> dict:
    """Each gate ``asked`` waits at applied, to the end of its run."""
    run_id, code = asked["run_id"], int(ExitCode.DECISION_REQUIRED)
    while code == int(ExitCode.DECISION_REQUIRED):
        exited(pair_decide([run_id, asked["cause"]["detail"]["gate"], "apply", "--actor", "a-person"]))
        code, asked = drive(["--run", run_id, "sync", "pair"])
    return asked


def _approved_after(pair: Twice, tidal: str) -> dict:
    """A plan shown while Tidal was as it is, both gates approved once Tidal was put to ``tidal``."""
    code, asked = drive(["sync", "pair"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    pair.provider.members[:] = [f"t{one}" for one in tidal]
    return _approved(asked)


def test_one_moved_on_tidal_after_the_plan_placed_it_is_a_list_that_moved(four):
    _reads(four, "1")
    _on_tidal(four, "1432")
    stale = _approved_after(four, "4321")
    assert stale["cause"]["reason"] == "decision-stale", stale
    assert "lists a track it cannot read in another place" in stale["cause"]["message"]
    assert four.held == ["1", "2", "3", "4"]
    exited(sync())
    _stands(four, "4321", "4321")


def test_one_moved_on_tidal_after_a_plan_that_did_not_place_it_is_not(four):
    _reads(four, "1")
    four.puts("4", "3", "2", "1")
    assert not _approved_after(four, "2134").get("cause")


@pytest.mark.parametrize(
    ("was", "now", "among", "moved"),
    (
        ("1234", "1432", "1", ""),
        ("1234", "2341", "1", "1"),
        ("1234", "2341", "", ""),
        ("1234", "2143", "12", "2"),
        ("125", "2153", "1", "1"),
        ("", "12", "1", ""),
    ),
)
def test_which_of_some_keys_moved(was, now, among, moved):
    assert pair_merge.out_of_run(was, now, among) == frozenset(moved)


# ── a stop that skipped rekordbox, Tidal's order leading (R-3052) ────────────


def _stopped(pair: Twice, *, rows: str = "21435", tidal: str = "1432", unread: str = "1", **how) -> None:
    """5 added among the rows, both sides reordered, and the sync that stops, rekordbox skipped unless said."""
    _reads(pair, *unread)
    pair.puts(*rows, add=("5",))
    _on_tidal(pair, tidal)
    pair.stopped_by(**{"lands": True, "rekordbox": "skip", "add": 1, **how})
    pair.right()


def _ends(pair: Twice, rekordbox: str, tidal: str, read: str) -> None:
    """The finish leaves each side so, a sync since the same, and once every track reads both are ``read``."""
    for _ in range(2):
        exited(sync())
        _stands(pair, rekordbox, tidal)
    _reads(pair)
    exited(sync())
    _settled_as(pair, *read)


@LANDS
@pytest.mark.parametrize(
    "unread, rekordbox, tidal, ends",
    (
        ("1", "21435", "1432", "14352"),
        ("1", "21435", "4132", "41352"),
        ("4", "21435", "1432", "14352"),
        ("14", "21435", "4321", "43521"),
        ("3", "12534", "4312", "43125"),
    ),
)
def test_a_finish_of_a_stop_that_skipped_rekordbox_takes_tidals_place(four, lands, unread, rekordbox, tidal, ends):
    """The first is the card's: rekordbox was left at 4, 3, 5, 2, 1, and Tidal was put there once 1 read."""
    _stopped(four, unread=unread, rows=rekordbox, tidal=tidal, lands=lands)
    assert "".join(four.held) == rekordbox
    _ends(four, ends, ends, ends)


@pytest.mark.parametrize(
    "unread, rekordbox, tidal, ends, listed",
    (("23", "15234", "1234", "15234", "12354"), ("41", "45123", "4132", "45132", "41532")),
)
def test_a_row_a_person_put_beside_it_in_rekordbox_stays_beside_it(four, unread, rekordbox, tidal, ends, listed):
    """An order written on Tidal keeps each unread track behind the one it follows there, ahead of 5."""
    _stopped(four, unread=unread, rows=rekordbox, tidal=tidal)
    _ends(four, ends, listed, ends)


@pytest.mark.parametrize("move, tidal", ((1, "14352"), (2, "14352"), (3, "43512")))
def test_it_goes_where_the_stopped_order_was_taking_it_never_where_the_moves_left_it(four, move, tidal):
    """Where every other track stands right already no order is written, so Tidal owes it until it reads."""
    _stopped(four, add=99, move=move)
    # HELD ONCE, while the order it sent settles.
    exited(sync())
    assert "".join(four.held) == "21435"
    _ends(four, "14352", tidal, "14352")


def test_one_that_read_at_the_stop_and_does_not_since_goes_there_too(four):
    _stopped(four, unread="")
    _reads(four, "1")
    _ends(four, "14352", "14352", "14352")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_finish_that_skips_a_side_loses_no_place(four, skipped):
    _stopped(four)
    _skipping(skipped)
    _ends(four, "14352", "14352", "14352")


@pytest.mark.parametrize("moves", (False, True))
def test_a_second_stop_that_skipped_it_too_loses_no_place(four, moves):
    _stopped(four, **({"add": 99, "move": 1} if moves else {}))
    four.puts("2", "1", "4", "3", "5", "6", add=("6",))
    if moves:
        exited(sync())
    four.stopped_by(lands=True, rekordbox="skip", add=1)
    four.right()
    assert "".join(four.held) == "214356"
    if moves:
        exited(sync())
    _ends(four, "143562", "143562", "143562")


def test_a_second_stop_that_wrote_rekordbox_had_placed_it(four):
    _stopped(four, add=99, move=1)
    four.puts("2", "1", "4", "3", "5", "6", add=("6",))
    exited(sync())
    four.stopped_by(lands=True, add=1)
    four.right()
    assert "".join(four.held) == "143562"
    exited(sync())
    _ends(four, "143562", "143562", "143562")


def test_one_moved_on_tidal_since_the_stop_goes_where_it_was_moved(four):
    """No track that reads moved, so the stopped order is still finished (R-1446)."""
    _stopped(four)
    assert four.provider.members == ["t1", "t4", "t3", "t2", "t5"]
    _on_tidal(four, "43125")
    _ends(four, "43152", "43152", "43152")


@pytest.mark.parametrize("moved, ends", (("", "24153"), ("21435", "21453")))
def test_a_place_rekordbox_gave_it_is_still_owed_at_a_finish_unless_it_was_moved_on_tidal_since(four, moved, ends):
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _stands(four, "2341", "1234")
    _stopped(four, rows="23415", tidal="1243")
    if moved:
        _on_tidal(four, moved)
    exited(sync())
    assert "".join(four.held) == ends


@pytest.mark.parametrize(
    "unread, first, rows, tidal, since, ends",
    (
        ("13", "2341", "23415", "1432", "14253", ("41532", "14532")),
        ("14", "2314", "23145", "1432", "13254", ("54312", "15432")),
    ),
)
def test_another_moved_on_tidal_since_undoes_no_place_rekordbox_gave_one(
    four, unread, first, rows, tidal, since, ends
):
    """1 keeps the place rekordbox gave it, and the one moved goes where it was moved."""
    _reads(four, *unread)
    four.puts(*first)
    exited(sync())
    assert "".join(four.held) == first
    _stopped(four, unread=unread, rows=rows, tidal=tidal)
    _on_tidal(four, since)
    _ends(four, *ends, ends[0])


def test_of_two_places_rekordbox_gave_one_moved_on_tidal_since_undoes_neither(four):
    """Two that traded places there read as one moved, and which is a guess."""
    _reads(four, "1", "2")
    four.puts("3", "4", "1", "2")
    exited(sync())
    _stands(four, "3412", "1234")
    _stopped(four, unread="12", rows="53412", tidal="1243")
    _on_tidal(four, "21435")
    exited(sync())
    assert "".join(four.held) == "54123"


@pytest.mark.parametrize("again", ("stop", "skip"))
def test_a_row_put_before_it_since_the_stop_stays_before_it(four, again):
    """Tidal adds 6 last, behind it, and that sync owes no order, so it records none."""
    _stopped(four, tidal="4321", add=99, move=3)
    four.puts("2", "6", "1", "4", "3", "5", add=("6",))
    if again == "stop":
        four.stopped_by(lands=True, rekordbox="skip", add=1)
        four.right()
    else:
        _skipping("rekordbox")
    exited(sync())
    assert "".join(four.held) == "435261"
    _reads(four)
    exited(sync())
    exited(sync())
    _settled_as(four, *"435261")


@pytest.mark.parametrize("beside", ("a-track-with-no-row", "its-second-release"))
def test_a_row_put_before_it_stays_there_past_another_that_does_not_read(four, beside):
    if beside == "its-second-release":
        four.world.codes["t21"] = four.world.codes["t1"]
        four.provider.members.append("t21")
        exited(sync())
    _reads(four, "1", "8", "21")
    four.puts("2", "1", "4", "3", "5", add=("5",))
    four.provider.members[:] = ["t4", "t3", "t2", "t1", "t21" if beside == "its-second-release" else "t8"]
    four.stopped_by(lands=True, rekordbox="skip", move=3)
    four.puts("2", "6", "1", "4", "3", "5", add=("6",))
    _skipping("rekordbox")
    exited(sync())
    exited(sync())
    assert "".join(four.held) == "435261"


@pytest.mark.parametrize("rows", ("512364", "512634"))
def test_a_row_put_among_two_that_do_not_read_stays_where_it_was_put(four, rows):
    _stopped(four, unread="34", rows="51234", tidal="1234")
    four.puts(*rows, add=("6",))
    _skipping("rekordbox")
    exited(sync())
    exited(sync())
    assert "".join(four.held) == rows
    assert four.provider.members == ["t5", "t1", "t2", "t3", "t4", "t6"]


def test_an_order_made_in_rekordbox_since_the_stop_leads(four):
    _stopped(four)
    four.puts("5", "4", "3", "2", "1")
    exited(sync())
    _stands(four, "54321", "15432")


def test_a_stop_rekordbox_led_leaves_it_where_rekordbox_has_it(four):
    _stopped(four, tidal="1234")
    exited(sync())
    _stands(four, "21435", "12435")


def test_a_track_that_reads_moved_on_tidal_since_the_stop_ends_as_it_did(four):
    """Nothing is finished then, so the row stays behind its neighbour in rekordbox: a residual's cost."""
    _stopped(four)
    _on_tidal(four, "13425")
    exited(sync())
    _stands(four, "34215", "13425")


def test_a_finish_off_a_short_listing_ends_as_it_did(four):
    """It places nothing and moves no snapshot, and the place is lost all the same: a residual's cost."""
    _stopped(four)
    before = four.base()
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
    exited(sync())
    assert "".join(four.held) == "43521" and four.base() == before
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: four.provider.declared))
    exited(sync())
    _reads(four)
    exited(sync())
    _settled_as(four, *"43521")


def test_a_stop_of_a_pair_whose_tidal_order_is_no_longer_written_is_finished_as_it_was(four):
    """The playlist moved out of the folder whose pairs keep it, between the stop and the finish."""
    _stopped(four)
    four.world.sql("UPDATE djmdPlaylist SET ParentID = 'root' WHERE ID = ?", four.rekordbox)
    exited(sync())
    _stands(four, "43521", "14325")


@pytest.mark.parametrize("moved, tidal", (("", "14352"), ("43125", "43152")))
def test_a_stop_that_wrote_rekordbox_is_finished_as_it_was(four, moved, tidal):
    """It had placed the row. Moved on Tidal since, rekordbox keeps it where that write put it."""
    _stopped(four, rekordbox="apply")
    assert "".join(four.held) == "14352"
    if moved:
        _on_tidal(four, moved)
    exited(sync())
    _stands(four, "14352", tidal)


def test_a_stop_an_earlier_version_recorded_is_finished_as_it_was(four, monkeypatch):
    step = pair_stopped.ordering_step
    monkeypatch.setattr(pair_stopped, "ordering_step", lambda **kept: step(**{**kept, "row_order": None}))
    _stopped(four)
    (kept,) = _kept_orders()
    assert pair_stopped.ROW_ORDER not in kept
    exited(sync())
    _stands(four, "43521", "14352")


def test_a_finish_places_a_row_of_two_releases_by_the_first(four):
    _of_two_releases(four, "t4", "t1", "t3", "t2", "t24")
    four.puts("1", "4", "5", "2", "3", add=("5",))
    four.stopped_by(lands=True, rekordbox="skip", add=1)
    assert _kept_orders()
    four.right()
    exited(sync())
    assert four.held == ["4", "5", "1", "3", "2"]


def test_a_row_whose_first_release_left_tidal_since_the_stop_is_not_moved_to_its_second(four):
    _of_two_releases(four, "t4", "t1", "t3", "t2", "t24")
    four.puts("1", "4", "5", "2", "3", add=("5",))
    four.stopped_by(lands=True, rekordbox="skip", add=1)
    assert _kept_orders()
    four.right()
    four.provider.members.remove("t4")
    exited(sync())
    assert four.held == ["5", "1", "4", "3", "2"]


def test_the_gate_says_rekordbox_takes_the_stopped_orders_place_for_it(four):
    _stopped(four)
    said = _gate(four)
    assert "rekordbox holds 1 of them where the stopped order has it" in said
    assert "where the account lists it" not in said
    said = _said(exited(sync()))
    assert "already has where the stopped order has it, except" in said
    assert "where the account lists it" not in said


@pytest.mark.parametrize(
    "unread, tidal, held, there",
    (
        ("1", "43125", 1, "it was moved to on the account"),
        ("13", "43251", 2, "the stopped order has it, or it was moved to on the account since"),
    ),
)
def test_the_gate_says_one_moved_since_the_stop_goes_where_it_was_moved(four, unread, tidal, held, there):
    _stopped(four, unread=unread)
    _on_tidal(four, tidal)
    assert f"rekordbox holds {held} of them where {there}" in _gate(four)
    assert f"already has where {there}" in _said(exited(sync()))


def test_one_moved_on_tidal_after_a_plan_that_finishes_a_stop_is_a_list_that_moved(four):
    _stopped(four)
    stale = _approved_after(four, "43125")
    assert stale["cause"]["reason"] == "decision-stale", stale
    assert "".join(four.held) == "21435"
    _ends(four, "43152", "43152", "43152")
