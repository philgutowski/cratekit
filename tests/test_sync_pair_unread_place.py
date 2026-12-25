"""R-3043: a track Tidal lists with no title or artist keeps the place Tidal's order gave it. D1 applies."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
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
from tests.test_sync_pair_order_since import (
    _on_tidal,
    _paired_at_the_root,
    _said_moved,
    _skipping,
    _stops_before_a_move,
)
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


def _owed(pair: Twice) -> str:
    """The rows the kept order says rekordbox's place is still owed for."""
    return "".join(pair.pair().order_left.owed)


def _asks_nothing() -> None:
    """A sync that stops at no gate."""
    code, said = drive(["sync", "pair"])
    assert code == 0, said


def _forgets_what_is_owed(pair: Twice) -> None:
    """The kept order as a version before R-3053 wrote it."""
    store = pairs.PairStore(pair.world.cfg)
    kept = pair.pair().order_left
    assert kept.owed is not None
    store.leave_order(pair.account_id, replace(kept, owed=None), pair.pair().order_ways)
    assert "owed" not in store.get(pair.account_id).order_left.to_json()


@pytest.mark.parametrize("again", ((), ("rekordbox",), ("account",), ("rekordbox", "account")))
@pytest.mark.parametrize(
    "unread, rekordbox, tidal",
    (("1", "2431", "1432"), ("1", "2341", "1243"), ("14", "2431", "4132"), ("3", "4312", "1423")),
)
def test_tidals_place_stands_after_a_skipped_sync_its_order_led_over_both(four, unread, rekordbox, tidal, again):
    """R-3053. The first is the card's: both sides were put to 4, 3, 1, 2 once it read."""
    _reads(four, *unread)
    four.puts(*rekordbox)
    _on_tidal(four, tidal)
    _skipping("rekordbox")
    assert "".join(four.held) == rekordbox and _owed(four) == ""
    for side in again:
        _skipping(side)
    exited(sync())
    _stands(four, tidal, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


def test_a_place_tidal_gave_it_while_it_read_stands_once_it_does_not(four):
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("rekordbox")
    _reads(four, "1")
    exited(sync())
    _stands(four, "1432", "1432")


@pytest.mark.parametrize("second", (None, "rekordbox", "account"))
def test_a_place_rekordbox_gave_it_while_it_read_is_owed_once_it_does_not(four, second):
    four.puts("2", "3", "4", "1")
    _skipping("account")
    assert "1" in _owed(four)
    _reads(four, "1")
    _on_tidal(four, "1243")
    if second:
        _skipping(second)
        assert _owed(four) == "1"
    exited(sync())
    _stands(four, "2413", "1243")
    _reads(four)
    exited(sync())
    _settled_as(four, *"2413")


def test_a_place_rekordbox_gives_it_after_tidals_led_a_skipped_sync_is_owed(four):
    _reads(four, "1")
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("rekordbox")
    four.puts("4", "1", "2", "3")
    _skipping("rekordbox")
    assert _owed(four) == "41"
    _on_tidal(four, "1324")
    exited(sync())
    _stands(four, "3241", "1324")


def test_one_rekordbox_moved_nothing_past_is_not_owed_a_place(four):
    """Rekordbox's order led the skipped sync, and both sides had 1 first."""
    _reads(four, "1")
    four.puts("1", "2", "4", "3")
    _skipping("account")
    assert _owed(four) == "43"
    _on_tidal(four, "4132")
    exited(sync())
    _stands(four, "4132", "4132")


def test_a_place_owed_at_the_last_sync_is_said_again_by_a_skipped_one_tidal_led(four):
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    four.puts("3", "2", "4", "1")
    _on_tidal(four, "1243")
    _skipping("rekordbox")
    assert _owed(four) == "1"
    exited(sync())
    _stands(four, "2413", "1243")


def test_a_short_listing_between_keeps_whose_place_it_is(four):
    """Two syncs served short: 1 listed with no title at the first, not listed at all at the second."""
    _reads(four, "1")
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("rekordbox")
    for listed in (["t1", "t4", "t3"], ["t4", "t3", "t2"]):
        four.provider.members[:] = listed
        with four.monkeypatch.context() as short:
            short.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
            exited(sync())
        assert _owed(four) == ""
    four.provider.members[:] = ["t1", "t4", "t3", "t2"]
    exited(sync())
    _stands(four, "1432", "1432")


def test_a_short_listing_between_keeps_a_place_rekordbox_gave_it(four):
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    _skipping("rekordbox")
    _on_tidal(four, "1243")
    four.provider.members.remove("t1")
    with four.monkeypatch.context() as short:
        short.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
        _skipping("rekordbox")
    assert _owed(four) == "1"
    four.provider.members[:] = ["t1", "t2", "t4", "t3"]
    exited(sync())
    _stands(four, "2413", "1243")


def test_a_place_owed_outlasts_a_move_on_tidal_that_was_put_back(four):
    """The move no sync took outranks it only while it stands (R-3042)."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    _skipping("rekordbox")
    _on_tidal(four, "2143")
    for _ in range(2):
        _skipping("rekordbox")
        assert _said_moved(four) == [("1234", "1", "1")] and _owed(four) == "1"
    _on_tidal(four, "1234")
    _skipping("rekordbox")
    assert _said_moved(four) == [] and _owed(four) == "1"
    exited(sync())
    _stands(four, "2341", "1234")


def _short_of(pair: Twice, row: str, *, skips_rekordbox: bool) -> None:
    """A sync that Tidal served without this track, though it counted it."""
    whole = list(pair.provider.members)
    pair.provider.members.remove(f"t{row}")
    with pair.monkeypatch.context() as short:
        short.setattr(LivePlaylist, "num_tracks", property(lambda one: len(pair.provider.members) + 1))
        _skipping("rekordbox") if skips_rekordbox else exited(sync())
    pair.provider.members[:] = whole


@pytest.mark.parametrize("skips_rekordbox", (False, True))
def test_another_moved_past_it_while_a_third_is_not_listed_takes_no_place_from_it(four, skips_rekordbox):
    """Without 2, 3 moved past 1 reads as 1 moved alone."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _on_tidal(four, "1243")
    _skipping("rekordbox")
    _on_tidal(four, "3124")
    _short_of(four, "2", skips_rekordbox=skips_rekordbox)
    exited(sync())
    _stands(four, "3241", "3124")


@pytest.mark.parametrize(
    "unread, rekordbox, tidal, ends",
    (("1", "2341", ("1243", "2143", "1243"), "2413"), ("14", "4123", ("1324", "3124", "2314"), "4231")),
)
def test_a_move_of_one_alone_that_no_sync_took_forgets_no_place_owed(four, unread, rekordbox, tidal, ends):
    """Tidal's order led each skipped sync. The one moved alone was put back, or another took its place."""
    _reads(four, *unread)
    four.puts(*rekordbox)
    _skipping("account")
    for order in tidal:
        _on_tidal(four, order)
        _skipping("rekordbox")
    exited(sync())
    _stands(four, ends, tidal[-1])


def test_the_place_guessed_for_one_not_listed_settles_nothing(four):
    """Behind 3, where it last stood, 4 reads as rekordbox has it, and Tidal had it last throughout."""
    _reads(four, "4")
    four.puts("3", "1", "4", "2")
    _skipping("account")
    _on_tidal(four, "1324")
    _short_of(four, "4", skips_rekordbox=True)
    assert "4" in _owed(four)
    _on_tidal(four, "3124")
    exited(sync())
    _stands(four, "3142", "3124")


def test_nor_where_rekordboxs_order_led_the_sync_served_short(four):
    """3 was moved alone on Tidal, so 4, guessed behind it, reads as rekordbox put it that day."""
    _reads(four, "3")
    _on_tidal(four, "3124")
    four.puts("3", "4", "2", "1", "5", add=("5",))
    _short_of(four, "4", skips_rekordbox=True)
    assert "4" in _owed(four)
    _reads(four, "3", "4")
    four.provider.members[:] = ["t3", "t2", "t1", "t4", "t5"]
    exited(sync())
    _stands(four, "34215", "32145")


@pytest.mark.parametrize("skipped", (False, True))
@pytest.mark.parametrize(
    "unread, rekordbox, tidal, read, ends",
    (("34", "1243", "2134", "3", "2413"), ("12", "2134", "1243", "2", "2143")),
)
def test_each_of_two_traded_in_rekordbox_is_owed_its_place(four, unread, rekordbox, tidal, read, ends, skipped):
    """Which one was moved is not known, so the one that still does not read keeps it as the other reads."""
    _reads(four, *unread)
    four.puts(*rekordbox)
    exited(sync())
    _on_tidal(four, tidal)
    if skipped:
        _skipping("rekordbox")
        assert set(_owed(four)) == set(unread)
    _reads(four, *unread.replace(read, ""))
    exited(sync())
    _stands(four, ends, tidal)


@pytest.mark.parametrize("skipped", (False, True))
def test_a_place_the_kept_order_says_is_owed_stands_as_the_other_stops_reading_again(four, skipped):
    """Rekordbox stands as at the snapshot, which cannot tell which of the two was moved."""
    _reads(four, "1", "2")
    four.puts("2", "1", "3", "4")
    exited(sync())
    _reads(four, "1")
    _on_tidal(four, "1243")
    if skipped:
        _skipping("rekordbox")
        assert _owed(four) == "1"
    _reads(four, "1", "2")
    exited(sync())
    _stands(four, "2143", "1243")


@pytest.mark.parametrize("skipped", (False, True))
def test_two_the_kept_order_says_are_owed_end_as_they_do_with_no_side_skipped(four, skipped):
    """1 was moved past 4 in rekordbox, so each stands on another side of the other, and 1 alone is held back."""
    _reads(four, "1", "4")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _on_tidal(four, "3124")
    if skipped:
        _skipping("rekordbox")
        assert _owed(four) == "41"
    exited(sync())
    _stands(four, "3241", "3124")


def test_the_one_the_kept_order_says_is_owed_is_held_though_the_snapshot_says_two(four):
    four.puts("1", "3", "4", "2")
    exited(sync())
    _reads(four, "3", "4")
    four.puts("3", "4", "1", "2")
    exited(sync())
    _stands(four, "3412", "1342")
    _on_tidal(four, "3142")
    _skipping("rekordbox")
    assert _owed(four) == "4"
    _on_tidal(four, "2314")
    exited(sync())
    # 3 goes where Tidal has it, and 4 keeps behind it and before 1, as rekordbox put it.
    _stands(four, "2341", "2314")


def test_two_others_moved_on_tidal_take_no_place_from_one_beside_another(four):
    _reads(four, "2", "4")
    four.puts("4", "1", "2", "3")
    exited(sync())
    _on_tidal(four, "2431")
    _skipping("account")
    exited(sync())
    _stands(four, "4231", "2431")


def test_a_place_owed_outlives_one_that_reads_as_the_snapshots(four):
    _reads(four, "3")
    four.puts("1", "2", "4", "3")
    _skipping("rekordbox")
    four.puts("4", "1", "2", "3")
    _on_tidal(four, "2134")
    _short_of(four, "3", skips_rekordbox=False)
    _skipping("rekordbox")
    exited(sync())
    _stands(four, "2314", "2134")


def test_a_place_guessed_beside_one_not_listed_is_owed_for_every_row(four):
    _reads(four, "1")
    _on_tidal(four, "1243")
    _skipping("rekordbox")
    four.puts("1", "4", "2", "3")
    _short_of(four, "2", skips_rekordbox=False)
    _on_tidal(four, "3124")
    exited(sync())
    _stands(four, "1324", "3124")


def test_sides_that_read_alike_at_a_sync_served_short_owe_no_new_row(four):
    _reads(four, "3")
    four.puts("1", "4", "2", "3")
    _skipping("rekordbox")
    _short_of(four, "1", skips_rekordbox=False)
    _on_tidal(four, "4213")
    _short_of(four, "4", skips_rekordbox=False)
    exited(sync())
    assert "".join(four.held) == "4213"


def test_a_row_linked_by_the_skipped_sync_is_owed_its_place(four):
    four.puts("5", "2", "1", "3", "4", add=("5",))
    four.provider.members.append("t5")
    _skipping("account")
    assert _owed(four) == "52134"


def test_a_row_linked_by_a_sync_that_stopped_on_tidal_is_owed_its_place(four):
    """The order kept before the first call to Tidal, whose links are not yet in the pair's record."""
    four.puts("2", "1", "3", "4")
    _skipping("account")
    four.puts("5", "2", "1", "3", "4", add=("5",))
    four.provider.members.append("t5")
    _stops_before_a_move(four, rekordbox="apply")
    assert _owed(four) == "52134"


def test_a_row_whose_first_release_left_tidal_at_a_skipped_sync_is_not_moved_to_its_second(four):
    _of_two_releases(four, "t1", "t2", "t3", "t24")
    _skipping("rekordbox")
    assert _owed(four) == "4"
    exited(sync())
    assert four.held == ["1", "4", "2", "3"]


def test_nor_where_the_kept_order_said_its_place_was_not_owed(four):
    """4 stood alike by its first release, which left Tidal since: nobody moved it to where its second is."""
    _of_two_releases(four, "t1", "t4", "t2", "t3", "t24")
    four.puts("1", "4", "3", "2")
    _skipping("account")
    assert _owed(four) == "32"
    four.provider.members[:] = ["t2", "t1", "t3", "t24"]
    _skipping("rekordbox")
    assert "4" in _owed(four)
    exited(sync())
    assert four.held == ["2", "1", "4", "3"]


def test_a_kept_order_that_lacked_it_on_tidal_says_nothing_of_its_place(four):
    """1 was taken off Tidal at the skipped sync and put back since, so the snapshot still says it is owed."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    four.provider.members.remove("t1")
    _skipping("rekordbox")
    assert _owed(four) == "" and four.held == ["2", "3", "4", "1"]
    four.provider.members[:] = ["t1", "t2", "t4", "t3"]
    exited(sync())
    _stands(four, "2413", "1243")


def test_a_skipped_sync_finishing_a_stopped_order_does_not_say_what_is_owed(four):
    _reads(four, "3")
    four.puts("2", "1", "3", "4")
    _on_tidal(four, "3124")
    _stops_before_a_move(four, rekordbox="apply")
    four.right()
    _skipping("account")
    kept = four.pair().order_left
    assert kept.finishing and kept.owed is None


def test_a_kept_order_from_before_this_is_judged_as_it_was(four):
    """What each side stood in is all it says, so rekordbox's place is taken for owed."""
    _reads(four, "1")
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("rekordbox")
    _forgets_what_is_owed(four)
    exited(sync())
    _stands(four, "4312", "1432")


def test_a_kept_order_from_before_this_asks_nothing_new(four):
    """One track is not listed and nothing else is to be done, so there is nothing to approve."""
    four.puts("1", "2", "4", "3")
    _skipping("rekordbox")
    four.provider.members.remove("t3")
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
    exited(sync())
    _forgets_what_is_owed(four)
    _asks_nothing()


def test_a_list_served_short_that_guesses_at_what_is_owed_asks_nothing_new(four):
    """Rekordbox's order led, and both sides stand alike among the tracks listed."""
    _reads(four, "4")
    four.puts("2", "1", "3", "4")
    _skipping("account")
    _on_tidal(four, "1423")
    _skipping("rekordbox")
    assert four.provider.members == ["t2", "t1", "t4", "t3"] and _owed(four) == "34"
    four.provider.members[:] = ["t2", "t1", "t3"]
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: 4))
    _asks_nothing()


def test_what_is_owed_that_is_no_list_of_rows_refuses(four):
    four.puts("2", "1", "3", "4")
    _skipping("account")
    store = pairs.PairStore(four.world.cfg)
    document = json.loads(store.path.read_text())
    kept = document["pairs"][four.account_id]["order_left"]
    assert sorted(kept["owed"]) == ["1", "2"]
    for wrong in ("1", [1], None):
        kept["owed"] = wrong
        store.path.write_text(json.dumps(document))
        with pytest.raises(CratekitError) as refused:
            store.get(four.account_id)
        assert refused.value.cause.reason == "sync-pair-store-unusable"


@pytest.mark.parametrize(
    ("one", "other", "apart"),
    (("1234", "1234", ""), ("1234", "2341", "1234"), ("1234", "1243", "34"), ("1234", "2143", "1234"),
     ("15342", "1234", "234"), ("12", "34", ""), ("", "12", "")),
)
def test_which_keys_stand_on_another_side_of_one(one, other, apart):
    assert pair_merge.crossed(one, other) == pair_merge.crossed(other, one) == frozenset(apart)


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


def test_a_finish_off_a_short_listing_places_nothing(four):
    """It moves no snapshot, so the sync served whole finishes the order still, and places it."""
    _stopped(four)
    before = four.base()
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
    exited(sync())
    assert "".join(four.held) == "43521" and four.base() == before
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: four.provider.declared))
    _ends(four, "14352", "14352", "14352")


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


# ── a row a sync that skipped rekordbox added last on Tidal (R-3081) ─────────


def _added_behind(pair: Twice, rows: str = "43261", *, tidal: str = "4321", unread: str = "1") -> None:
    """Synced in this order, then rows put in rekordbox and a sync that skips it, which adds them last on Tidal."""
    _reads(pair, *unread)
    _on_tidal(pair, tidal)
    exited(sync())
    before, new = list(pair.provider.members), tuple(one for one in rows if f"t{one}" not in pair.provider.members)
    pair.puts(*rows, add=new)
    _skipping("rekordbox")
    assert pair.provider.members == [*before, *(f"t{one}" for one in new)]


@pytest.mark.parametrize("again", ((), ("rekordbox",), ("account",), ("rekordbox", "account")))
def test_a_row_a_skipped_sync_added_last_stays_before_it(four, again):
    """The card's: both sides were put to 4, 3, 2, 1, 6."""
    _added_behind(four)
    assert _owed(four) == "6"
    for side in again:
        _skipping(side)
        # OWED UNTIL TIDAL HAS IT, which only a sync that skips Tidal leaves so.
        assert _owed(four) == ("6" if again[0] == "account" else "")
    _ends(four, "43261", "43261", "43261")


@pytest.mark.parametrize(
    "rows, ends", (("432561", "432561"), ("432615", "432615"), ("543261", "543261"), ("436215", "436215"))
)
def test_each_of_two_rows_added_so_stays_where_it_was_put(four, rows, ends):
    _reads(four, "1")
    _on_tidal(four, "4321")
    exited(sync())
    four.puts(*rows, add=("5", "6"))
    _skipping("rekordbox")
    exited(sync())
    assert "".join(four.held) == ends
    _reads(four)
    exited(sync())
    _settled_as(four, *ends)


@pytest.mark.parametrize("rows", ("34621", "34261"))
def test_a_row_added_so_before_or_between_two_that_do_not_read_stays_there(four, rows):
    _added_behind(four, rows, tidal="3421", unread="21")
    _ends(four, rows, rows, rows)


def test_it_passes_a_track_with_no_row_that_does_not_read(four):
    _reads(four, "1", "8")
    _on_tidal(four, "4321")
    four.provider.members.append("t8")
    exited(sync())
    four.puts("4", "3", "2", "6", "1", add=("6",))
    _skipping("rekordbox")
    assert four.provider.members == ["t4", "t3", "t2", "t1", "t8", "t6"]
    exited(sync())
    assert "".join(four.held) == "43261"
    assert four.provider.members == ["t4", "t3", "t2", "t6", "t1", "t8"]


def test_it_passes_a_row_with_no_track_on_tidal(four):
    _reads(four, "1")
    _on_tidal(four, "4321")
    exited(sync())
    four.world.sql("UPDATE djmdContent SET ISRC = '' WHERE ID = '8'")
    four.world.account.catalog.pop("8", None)
    four.world.account.reasons["8"] = "none"
    four.puts("4", "3", "2", "6", "8", "1", add=("6", "8"))
    _skipping("rekordbox")
    exited(sync())
    assert "".join(four.held) == "432681"
    assert four.provider.members == ["t4", "t3", "t2", "t6", "t1"]


@pytest.mark.parametrize("tidal", ("64321", "46321", "43621"))
def test_one_moved_on_tidal_once_it_was_put_there_moves_alone(four, tidal):
    """The unread track stayed behind it in rekordbox, and was taken along on both sides."""
    _added_behind(four)
    exited(sync())
    _stands(four, "43261", "43261")
    _on_tidal(four, tidal)
    _ends(four, tidal, tidal, tidal)


def test_of_two_added_so_that_traded_places_on_tidal_neither_is_moved(four):
    _added_behind(four, "432561")
    _on_tidal(four, "432165")
    _ends(four, "432165", "432165", "432165")


def test_one_the_skipped_syncs_own_order_put_behind_it_stays_behind(four):
    """Tidal's order led that sync, and had 5 behind the track it followed in rekordbox, 2, and so behind 3."""
    _reads(four, "3")
    _on_tidal(four, "4123")
    exited(sync())
    four.puts("4", "1", "2", "5", "3", add=("5",))
    _on_tidal(four, "4132")
    _skipping("rekordbox")
    assert four.provider.members == ["t4", "t1", "t3", "t2", "t5"] and _owed(four) == ""
    _on_tidal(four, "24135")
    _ends(four, "24135", "24135", "24135")


def test_it_passes_no_unread_track_rekordbox_has_ahead_of_it(four):
    """1 was moved before 3 on Tidal since, and 6 was put between them."""
    _added_behind(four, "42361", tidal="4231", unread="13")
    _on_tidal(four, "42136")
    _ends(four, "42136", "42136", "42136")


@pytest.mark.parametrize("second", ("rekordbox", "account"))
def test_the_one_that_does_not_read_moved_since_rekordboxs_order_led_is_followed(four, second):
    _reads(four, "1")
    _on_tidal(four, "1432")
    exited(sync())
    four.puts("4", "2", "3", "6", "1", add=("6",))
    _skipping("rekordbox")
    assert "6" in _owed(four)
    _on_tidal(four, "42316")
    _skipping(second)
    _on_tidal(four, "24316")
    _ends(four, "24316", "24316", "24316")


@pytest.mark.parametrize("tidal", ("43621", "64321", "46321"))
def test_one_moved_on_tidal_since_it_was_added_keeps_tidals_place(four, tidal):
    _added_behind(four)
    _on_tidal(four, tidal)
    _ends(four, tidal, tidal, tidal)


def test_one_moved_on_tidal_and_put_back_last_past_a_skipped_sync_keeps_tidals_place(four):
    _added_behind(four)
    _on_tidal(four, "46321")
    _skipping("account")
    assert _owed(four) == ""
    _on_tidal(four, "43216")
    _ends(four, "43216", "43216", "43216")


@pytest.mark.parametrize("tidal, ends", (("14326", "14326"), ("43126", "43126"), ("43261", "43261")))
def test_the_one_that_does_not_read_moved_on_tidal_since_is_followed(four, tidal, ends):
    _added_behind(four)
    _on_tidal(four, tidal)
    _ends(four, ends, ends, ends)


def test_another_moved_on_tidal_since_leads_and_it_stays_before(four):
    _added_behind(four)
    _on_tidal(four, "34216")
    behind = "where the account lists it, behind any row put just before it here that a sync added after it there"
    assert behind in _gate(four)
    assert behind in _said(exited(sync()))
    assert "where the account lists it" not in _said(exited(sync()))
    _ends(four, "34261", "34261", "34261")


@pytest.mark.parametrize("since", ("64321", "14326", "46321"))
def test_where_tidals_order_leads_it_stays_where_the_skipped_sync_found_it(four, since):
    """Both sides were put in another order since, so Tidal's leads and rekordbox's says nothing of either."""
    _added_behind(four)
    four.puts(*since)
    _on_tidal(four, "34216")
    _ends(four, "34261", "34261", "34261")


def test_one_moved_on_tidal_between_two_that_do_not_read_keeps_tidals_place(four):
    _added_behind(four, "34621", tidal="3421", unread="21")
    _on_tidal(four, "34261")
    _ends(four, "34261", "34261", "34261")


def test_a_track_a_person_added_on_tidal_since_stays_last(four):
    _added_behind(four)
    four.right()
    four.provider.members.append("t5")
    _ends(four, "432615", "432615", "432615")


def test_a_row_a_person_added_on_tidal_too_keeps_tidals_place(four):
    """Tidal listed it before the skipped sync, so its place there is a person's."""
    _reads(four, "1")
    _on_tidal(four, "4321")
    exited(sync())
    four.provider.members.append("t6")
    four.puts("4", "3", "2", "6", "1", add=("6",))
    _skipping("rekordbox")
    _ends(four, "43216", "43216", "43216")


def test_a_row_the_last_whole_sync_held_keeps_tidals_place(four):
    """2 was last on Tidal and put before 1 in rekordbox, and Tidal was then reordered: its order leads."""
    _reads(four, "1")
    _on_tidal(four, "4312")
    exited(sync())
    four.puts("4", "3", "2", "1")
    _on_tidal(four, "3412")
    _skipping("rekordbox")
    _ends(four, "3412", "3412", "3412")


def test_a_kept_order_that_does_not_say_what_is_owed_places_it_as_it_did(four):
    _added_behind(four)
    _forgets_what_is_owed(four)
    exited(sync())
    assert "".join(four.held) == "43216"


def test_a_list_served_short_between_forgets_it_not(four):
    _added_behind(four)
    _short_of(four, "1", skips_rekordbox=True)
    assert "6" in _owed(four)
    _ends(four, "43261", "43261", "43261")


def test_an_order_made_in_rekordbox_since_it_was_added_leads(four):
    _added_behind(four)
    four.puts("6", "4", "3", "2", "1")
    exited(sync())
    assert "".join(four.held) == "64321"
    _reads(four)
    exited(sync())
    _settled_as(four, *"64321")


BEHIND = "the account's order puts a row put just before it in rekordbox, which an earlier sync added after it there, before it"


def test_where_rekordboxs_order_leads_the_one_that_does_not_read_is_left_on_tidal(four):
    _added_behind(four)
    four.puts("3", "4", "2", "6", "1")
    assert BEHIND not in _gate(four)
    assert BEHIND not in _said(exited(sync()))
    _ends(four, "34261", "34216", "34261")


def test_the_gate_says_tidals_order_puts_it_behind_the_row(four):
    """Rekordbox has it right already, so this is all the sync writes."""
    _added_behind(four)
    assert BEHIND in _gate(four)
    assert BEHIND in _said(exited(sync()))
    assert BEHIND not in _said(exited(sync()))


@pytest.mark.parametrize("rows", ("432561", "432651"))
def test_a_row_the_same_sync_adds_goes_before_it_too(four, rows):
    """Added last, 6 would stand behind it on Tidal alone, and take it along when it is moved there."""
    _added_behind(four, "43251")
    four.puts(*rows, add=("6",))
    exited(sync())
    _stands(four, rows, rows)
    _on_tidal(four, "643251")
    _ends(four, "643251", "643251", "643251")


@pytest.mark.parametrize("rekordbox", ("skip", "apply"))
@pytest.mark.parametrize("tidal, ends", (("43215", "43251"), ("54321", "54321"), ("14325", "14325"), ("45321", "45321")))
def test_a_stop_before_its_first_move_forgets_no_place(four, rekordbox, tidal, ends):
    """Finished as stopped it sent nothing, the tracks that read standing right, and the pair was said synced."""
    _added_behind(four, "43251")
    _stops_before_a_move(four, rekordbox=rekordbox)
    four.right()
    _on_tidal(four, tidal)
    _ends(four, ends, ends, ends)


@pytest.mark.parametrize("tidal, ends", (("34215", "34251"), ("53421", "53421")))
def test_nor_one_that_wrote_rekordbox_first(four, tidal, ends):
    _added_behind(four, "43251")
    _on_tidal(four, "34215")
    _stops_before_a_move(four, rekordbox="apply")
    assert "".join(four.held) == "34251"
    four.right()
    _on_tidal(four, tidal)
    _ends(four, ends, ends, ends)


@pytest.mark.parametrize("rekordbox", ("skip", "apply"))
def test_nor_after_a_sync_that_skipped_rekordbox_put_it_there(four, rekordbox):
    """The stop stays on record until a whole sync, its order long there."""
    _added_behind(four, "43251")
    _stops_before_a_move(four, rekordbox=rekordbox)
    _skipping("rekordbox")
    assert four.provider.members == ["t4", "t3", "t2", "t5", "t1"]
    _on_tidal(four, "54321")
    _ends(four, "54321", "54321", "54321")


@pytest.mark.parametrize("side", ("rekordbox", "account"))
def test_a_row_taken_off_after_a_stop_that_wrote_rekordbox_stays_off(four, side):
    """Both sides held it at that stop, though its order is set aside."""
    _added_behind(four, "43251")
    _stops_before_a_move(four, rekordbox="apply")
    four.right()
    four.takes_off(side, "5")
    exited(sync())
    _stands(four, "4321", "4321")


@pytest.mark.parametrize("landed", (1, 2, 3))
def test_a_stop_among_its_moves_is_finished(four, landed):
    _added_behind(four, "43251")
    four.stopped_by(lands=True, move=landed)
    four.right()
    exited(sync())
    _ends(four, "43251", "43251", "43251")
