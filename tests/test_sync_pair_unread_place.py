"""R-3043: a track Tidal lists with no title or artist keeps the place Tidal's order gave it. D1 applies."""

from __future__ import annotations

import pytest

from cratekit.core.exit_codes import ExitCode
from cratekit.sync import pair_cli, pair_merge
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
from tests.test_sync_pair_failed_add_request import _settled_as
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


def test_one_moved_alone_on_tidal_over_two_skipped_syncs_beside_a_reordered_rekordbox_leads(four):
    """R-3054. The one order R-3043's last fuzz read as worse: both sides ended 1, 3, 2, 4."""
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
    _stands(four, "3124", "3124")
    _reads(four)
    exited(sync())
    _settled_as(four, *"3124")


@pytest.mark.parametrize(
    "unread, rekordbox, tidal",
    (("1", "1243", "2341"), ("1", "4321", "2134"), ("3", "2134", "1243"), ("14", "1324", "4231"), ("12", "3412", "2341")),
)
def test_one_moved_alone_on_tidal_leads_beside_a_reordered_rekordbox(four, unread, rekordbox, tidal):
    """R-3054. The first is the card's: rekordbox led, and both sides were put to 1, 2, 4, 3 once it read."""
    _reads(four, *unread)
    four.puts(*rekordbox)
    _on_tidal(four, tidal)
    assert "order follows the account's" in _gate(four)
    for _ in range(2):
        exited(sync())
        _stands(four, tidal, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


@pytest.mark.parametrize("skipped", (None, "rekordbox", "account"))
def test_one_only_the_syncs_own_order_moved_on_tidal_leads_nothing(four, skipped):
    """R-3054. The first order put 2 and 4 on the other side of 1 there, and nobody moved it."""
    _reads(four, "3")
    four.puts("4", "2", "1", "3")
    exited(sync()) if skipped is None else _skipping(skipped)
    # 3 IS KEPT BEHIND 2, the track before it there, where 1 stood before both.
    assert four.provider.members == [f"t{one}" for one in ("1234" if skipped == "account" else "4231")]
    four.puts("2", "4", "1", "3")
    exited(sync())
    assert "".join(four.held) == "2413"
    _reads(four)
    exited(sync())
    _settled_as(four, *"2413")


@pytest.mark.parametrize("again", ("4231", "2314"))
@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_one_moved_on_tidal_since_a_sync_that_skipped_a_side_leads(four, skipped, again):
    """R-3054. Both orders were made since that sync, as one of a track that reads would be."""
    _reads(four, "1")
    four.puts("4", "3", "2", "1")
    _skipping(skipped)
    stood = [one[1:] for one in four.provider.members if one != "t1"]
    tidal = "".join((*stood[:2], "1", *stood[2:]))
    _on_tidal(four, tidal)
    four.puts(*again)
    exited(sync())
    _stands(four, tidal, tidal)


def test_an_order_made_in_rekordbox_after_the_sync_that_read_the_move_leads(four):
    """That sync skipped rekordbox and took Tidal's order, so only rekordbox changed since, as with one that reads."""
    _reads(four, "1")
    _on_tidal(four, "2341")
    _skipping("rekordbox")
    four.puts("4", "1", "3", "2")
    exited(sync())
    assert four.held == ["4", "1", "3", "2"]
    _reads(four)
    exited(sync())
    _settled_as(four, *"4132")


def test_one_with_no_row_moved_on_tidal_leads_nothing(four):
    """R-3054. 5 was never in rekordbox, and 1 is taken off there."""
    four.provider.members.append("t5")
    _reads(four, "1", "5")
    four.takes_off("rekordbox", "1")
    exited(sync())
    _stands(four, "234", "12345")
    four.puts("4", "3", "2")
    four.provider.members[:] = ["t5", "t2", "t3", "t4", "t1"]
    exited(sync())
    assert four.held == ["4", "3", "2"]

@pytest.mark.parametrize("skipped", ("rekordbox", ""))
def test_one_given_its_row_since_the_last_sync_and_moved_on_tidal_leads_nothing(four, skipped):
    """R-3054. No sync has linked 5 to that row, so rekordbox's order leads as it did."""
    four.provider.members.append("t5")
    _reads(four, "5")
    if skipped:
        four.puts("2", "1", "3", "4")
    _skipping(skipped) if skipped else exited(sync())
    four.puts("4", "3", "2", "1", "5", add=("5",))
    four.provider.members.remove("t5")
    four.provider.members.insert(0, "t5")
    exited(sync())
    assert [one for one in four.held if one != "5"] == ["4", "3", "2", "1"]


def test_one_with_no_row_moved_beside_one_that_has_one_hides_no_move(four):
    four.provider.members.append("t5")
    _reads(four, "1", "5")
    exited(sync())
    four.puts("1", "2", "4", "3")
    four.provider.members[:] = ["t5", "t2", "t3", "t4", "t1"]
    exited(sync())
    _stands(four, "2341", "52341")


def test_one_with_no_row_moved_takes_no_place_rekordbox_gave_another(four):
    """1 was put last in rekordbox while it did not read, and only 5 moved on Tidal since."""
    four.provider.members.append("t5")
    _reads(four, "1", "5")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _stands(four, "2341", "12345")
    four.provider.members[:] = ["t5", "t1", "t2", "t3", "t4"]
    exited(sync())
    assert "".join(four.held) == "2341"


@pytest.mark.parametrize("ends", ("2314", "3241"))
def test_a_move_on_tidal_that_left_nothing_to_write_is_no_change_twice(four, ends):
    """R-3054. Tidal is put where rekordbox had it, and the snapshot moves or every sync after reads it as new."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _on_tidal(four, "2341")
    exited(sync())
    _stands(four, "2341", "2341")
    # NOTHING MOVED SINCE, so nothing is asked.
    assert exited(sync())["outcome"] == "no_op"
    four.puts(*ends)
    exited(sync())
    assert "".join(four.held) == ends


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


@pytest.mark.parametrize("unread, ends", (("5", "54321"), ("51", "54321")))
def test_a_row_only_its_isrc_names_takes_tidals_place_too(four, unread, ends):
    """5 is added on both sides while it does not read, and no past sync linked it (R-3051)."""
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


def test_a_row_whose_first_release_left_tidal_is_not_moved_there(four):
    """R-3054. The row is placed by its second release now, and nobody moved it."""
    _of_two_releases(four, "t1", "t2", "t3", "t24")
    four.puts("3", "1", "4", "2")
    exited(sync())
    assert four.held == ["3", "1", "4", "2"]

def test_a_release_the_service_brought_back_elsewhere_is_no_move_on_tidal(four):
    """1 was swapped for another release and back, with no title; the service placed it, so rekordbox's order leads."""
    world, members = four.world, four.provider.members
    world.codes["t1r"], world.unreadable = world.codes["t1"], {"t1", "t1r"}
    members[:] = ["t2", "t3", "t4", "t1r"]
    exited(sync())
    assert four.held == ["2", "3", "4", "1"]
    four.right()
    members[:] = ["t1", "t2", "t3", "t4"]
    four.puts("3", "2", "4", "1")
    exited(sync())
    assert [one for one in four.held if one != "1"] == ["3", "2", "4"]


def test_one_put_back_on_tidal_as_it_reads_counts_for_no_other(four):
    """R-3054. 3 was moved unread and is back; 1, still not read, was never moved, so rekordbox's order leads."""
    _reads(four, "1", "3")
    _on_tidal(four, "1243")
    _skipping("rekordbox")
    four.puts("4", "2", "1", "3")
    _on_tidal(four, "1234")
    _reads(four, "1")
    exited(sync())
    assert [one for one in four.held if one != "1"] == ["4", "2", "3"]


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


def test_a_pair_whose_tidal_order_is_never_written_is_led_as_it_was(world):
    """R-3054 leaves it: a track that does not read, moved there alone, is no change of its order."""
    rekordbox, account_id = _paired_at_the_root(world)
    world.unreadable = {"t1"}
    _reordered(world, rekordbox, "1", "3", "2")
    world.account.playlists[account_id][:] = ["t2", "t3", "t1"]
    exited(sync())
    assert world.held(rekordbox) == ["1", "3", "2"]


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


def test_the_account_leads_where_only_a_track_it_cannot_read_was_moved():
    """R-3054. Against the last sync, and against what one that skipped a side left."""
    base = pair_merge.Base(account=("1", "2", "3"), rekordbox=("1", "2", "3"))
    left = pair_merge.Stopped(account=("1", "2", "3"), rekordbox=("1", "2", "3"), leader=pair_merge.REKORDBOX)
    rekordbox = pair_merge.Side(("2", "1", "3"))
    for stopped in (None, left):
        for moved, leader in ((False, pair_merge.REKORDBOX), (True, pair_merge.ACCOUNT)):
            account = pair_merge.Side(("1", "2", "3"), reordered=moved)
            assert pair_merge.merge(base, account, rekordbox, stopped=stopped).leader == leader
            # AN ORDER STILL OWED, with rekordbox as it was, is not ended by one.
            owed = pair_merge.Side(("1", "2", "3"))
            apart = pair_merge.Base(account=("2", "1", "3"), rekordbox=("1", "2", "3"))
            still = pair_merge.Side(("2", "1", "3"), reordered=moved)
            assert pair_merge.merge(base, account, owed, stopped=left).leader == pair_merge.REKORDBOX
            assert pair_merge.merge(apart, still, owed).leader == pair_merge.REKORDBOX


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
