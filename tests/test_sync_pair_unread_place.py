"""R-3043: a track Tidal lists with no title or artist keeps the place Tidal's order gave it. D1 applies."""

from __future__ import annotations

import json
from collections.abc import Sequence
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import (
    pair_check,
    pair_cli,
    pair_held,
    pair_merge,
    pair_model,
    pair_plan,
    pair_stopped,
    pair_write,
)
from tests._sync_builders import exited, failed, pair_decide
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import LANDS, _kept_orders, _settled_as
from tests.test_sync_pair_hidden_stop import _drops
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_order_since import (
    _on_tidal,
    _paired_at_the_root,
    _said_moved,
    _skipping,
    _stops_at_the_queue,
    _stops_before_a_move,
    _told,
)
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_stopped_add_moved import _dates, _serving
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
    _stands(four, "2431", "1243")
    _reads(four)
    exited(sync())
    _settled_as(four, *"2431")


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


@pytest.mark.parametrize("tidal, ends", (("1243", "2431"), ("2143", "2431"), ("1234", "2341")))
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


def test_an_order_made_after_a_place_rekordbox_was_skipped_for_leads(four):
    """R-3108. The sync that skipped rekordbox took the move as Tidal's order, and rekordbox's was made since."""
    _reads(four, "1")
    _on_tidal(four, "2341")
    _skipping("rekordbox")
    four.puts("1", "2", "4", "3")
    _reads(four)
    exited(sync())
    _settled_as(four, *"1243")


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
    "rekordbox, tidal, ends", (("2341", "1243", "2431"), ("2314", "1423", "4231"), ("2143", "1432", "4321"))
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
    _stands(four, "2431", "1243")
    _reads(four)
    exited(sync())
    _settled_as(four, *"2431")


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
    _stands(four, "2431", "1243")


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
    _stands(four, "2431", "1243")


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
    (("1", "2341", ("1243", "2143", "1243"), "2431"), ("14", "4123", ("1324", "3124", "2314"), "4231")),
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
    (("34", "1243", "2134", "3", "2143"), ("12", "2134", "1243", "2", "2143")),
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
    _stands(four, "2431", "1243")


def test_a_skipped_sync_finishing_a_stopped_order_says_again_what_is_owed(four):
    """R-3117. What the stop kept, so an order made on Tidal after it stands, 3's place among it."""
    _reads(four, "3")
    _on_tidal(four, "3124")
    _skipping("rekordbox")
    four.right()
    four.puts("2", "1", "3", "4")
    _stops_before_a_move(four, rekordbox="apply")
    four.right()
    owed = _owed(four)
    _skipping("account")
    assert four.pair().order_left.finishing and _owed(four) == owed == "213"
    _on_tidal(four, "1432")
    exited(sync())
    _stands(four, "1432", "1432")


def test_a_kept_order_from_before_this_is_judged_as_it_was(four):
    """What each side stood in is all it says, so rekordbox's place is taken for owed."""
    _reads(four, "1")
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1432")
    _skipping("rekordbox")
    _forgets_what_is_owed(four)
    exited(sync())
    _stands(four, "4321", "1432")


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
    _on_tidal(four, "1423")
    _skipping("rekordbox")
    four.puts("2", "1", "3", "4")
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


@pytest.mark.parametrize("again", ((), ("rekordbox",), ("account",), ("rekordbox", "account")))
@pytest.mark.parametrize(
    "unread, rekordbox, skipped, tidal",
    (
        ("1", "2341", "rekordbox", "2134"),
        ("1", "4321", "account", "2134"),
        ("14", "2341", "rekordbox", "4123"),
        ("14", "4321", "account", "4123"),
    ),
)
def test_one_moved_on_tidal_since_a_skipped_sync_leads_over_the_order_it_left_owed(
    four, unread, rekordbox, skipped, tidal, again
):
    """R-3110. The first is the card's: Tidal was put back to 2, 3, 4, 1 once it read."""
    _reads(four, *unread)
    four.puts(*rekordbox)
    _skipping(skipped)
    assert "".join(four.held) == rekordbox and four.provider.members == ["t1", "t2", "t3", "t4"]
    _on_tidal(four, tidal)
    assert "order follows the account's" in _gate(four)
    for side in again:
        _skipping(side)
    for _ in range(2):
        exited(sync())
        _stands(four, tidal, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


@pytest.mark.parametrize("put_back", (False, True))
@pytest.mark.parametrize("skipped, ends", (("rekordbox", "2341"), ("account", "4321")))
def test_an_order_a_skipped_sync_left_owed_leads_where_nobody_moved_one_on_tidal_since(four, skipped, ends, put_back):
    _reads(four, "1")
    four.puts(*ends)
    _skipping(skipped)
    if put_back:
        _on_tidal(four, "2134")
        _on_tidal(four, "1234")
    exited(sync())
    assert "".join(four.held) == ends
    _reads(four)
    exited(sync())
    _settled_as(four, *ends)


@pytest.mark.parametrize("moved, ends", ((False, "2341"), (True, "2134")))
def test_one_moved_on_tidal_since_a_sync_that_stopped_before_asking_tidal_anything_leads(four, moved, ends):
    """R-3110. No side was skipped, but that sync left rekordbox's order owed the same."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    _stops_at_the_queue(four)
    if moved:
        _on_tidal(four, "2134")
    exited(sync())
    assert "".join(four.held) == ends
    _reads(four)
    exited(sync())
    _settled_as(four, *ends)


@pytest.mark.parametrize("lands, moved, ends", ((True, True, "21345"), (True, False, "23415"), (False, True, "23415")))
@pytest.mark.parametrize("skipped", ("apply", "skip"))
def test_one_moved_on_tidal_since_a_stop_at_an_add_with_no_order_to_send_leads_where_the_add_shows(
    four, skipped, lands, moved, ends
):
    """R-3110. An add moves no other track. Where it is not listed the list may be from before it, so it is as it was."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1", "5", add=("5",))
    four.stopped_by(lands=lands, rekordbox=skipped, add=1)
    _dates(four, *"234", then="5" if lands else "")
    if moved:
        _on_tidal(four, "21345" if lands else "2134")
    four.right()
    exited(sync())
    exited(sync())
    assert "".join(four.held) == ends
    _reads(four)
    exited(sync())
    _settled_as(four, *ends)


@pytest.mark.parametrize("lands, ends", ((True, "213"), (False, "231")))
def test_one_moved_on_tidal_since_a_stop_at_a_removal_with_no_order_to_send_leads_where_it_shows(four, lands, ends):
    """R-3110. Nor does a removal move another track. Where 4 is still listed the list may be from before it."""
    _reads(four, "1")
    four.takes_off("rekordbox", "4")
    four.puts("2", "3", "1")
    four.stopped_by(lands=lands, remove=1)
    four.right()
    _on_tidal(four, "213" if lands else "2134")
    exited(sync())
    assert "".join(four.held) == ends
    _reads(four)
    exited(sync())
    _settled_as(four, *ends)


@pytest.mark.parametrize("stop", ("lands", "lost", "skips"))
@pytest.mark.parametrize("passed", (True, False), ids=("synced", "unread"))
def test_a_list_from_before_a_removal_served_again_is_no_move_since(four, stop, passed):
    """R-3110. As the add's: no sync since the last whole one read 2, 1, 3, 4, and only 4 tells that it is old."""
    _reads(four, "1")
    _on_tidal(four, "2134")
    if passed:
        exited(sync())
    _on_tidal(four, "1234")
    if passed:
        exited(sync())
    four.takes_off("rekordbox", "4")
    four.puts("2", "3", "1")
    _skipping("rekordbox") if stop == "skips" else four.stopped_by(lands=stop == "lands", remove=1)
    four.right()
    with _serving_untitled(four, "2134", {}):
        gated()
    assert four.held == ["2", "3", "1"]
    for _ in range(2):
        four.right()
        exited(sync())
        assert four.held == ["2", "3", "1"]
    _reads(four)
    exited(sync())
    _settled_as(four, *"231")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_one_moved_on_tidal_since_a_skipped_sync_leads_beside_a_removal_of_that_sync(four, skipped):
    """R-3110. Skipping Tidal asks nothing of it, so 4 being listed there says nothing."""
    _reads(four, "1")
    four.takes_off("rekordbox", "4")
    four.puts("2", "3", "1")
    _skipping(skipped)
    _on_tidal(four, "213" if skipped == "rekordbox" else "2134")
    exited(sync())
    _stands(four, "213", "213")
    _reads(four)
    exited(sync())
    _settled_as(four, *"213")


@contextmanager
def _serving_untitled(pair: Twice, order: str, dates: dict[str, datetime]):
    """An old list served at every read, the tracks that do not read untitled in it too."""
    with _serving(pair, order, dates), pair.monkeypatch.context() as untitled:
        listed = LivePlaylist.tracks

        def tracks(one, limit=None, offset=0):
            found = listed(one, limit, offset)
            for track in found:
                track.name = "" if track.id in pair.world.unreadable else track.name
            return found

        untitled.setattr(LivePlaylist, "tracks", tracks)
        yield


@pytest.mark.parametrize("stopped", (False, True))
def test_an_order_tidal_stood_in_before_a_skipped_sync_served_again_is_no_move_since(four, stopped):
    """R-3110. The snapshot's: 1 was first on Tidal then, and nobody moved it since rekordbox was reordered."""
    _reads(four, "1")
    _on_tidal(four, "2134")
    _skipping("account")
    four.puts("4", "3", "2", "1")
    _stops_at_the_queue(four) if stopped else _skipping("account")
    four.right()
    with _serving_untitled(four, "1234", {}):
        exited(sync())
    assert four.held == ["4", "3", "2", "1"]
    four.right()
    exited(sync())
    _reads(four)
    exited(sync())
    _settled_as(four, *"4321")


def test_an_order_between_a_skipped_syncs_own_moves_served_again_is_no_move_since(four):
    """R-3110. It put 4 second on Tidal by way of the head, past 1, which nobody moved."""
    _reads(four, "1")
    four.puts("1", "4", "2", "3")
    _skipping("rekordbox")
    assert four.provider.members == ["t1", "t4", "t2", "t3"]
    four.right()
    with _serving_untitled(four, "4123", {}):
        exited(sync())
    assert four.held == ["1", "4", "2", "3"]
    four.right()
    exited(sync())
    _reads(four)
    exited(sync())
    _settled_as(four, *"1423")


def test_a_track_a_skipped_sync_brought_to_tidal_leads_once_moved_there(four):
    """R-3110. The last whole sync's order never held 5, so it says nothing of where 5 stood."""
    four.puts("1", "2", "3", "4", "5", add=("5",))
    _skipping("rekordbox")
    _reads(four, "5")
    four.puts("4", "3", "2", "1", "5")
    _skipping("account")
    _on_tidal(four, "12534")
    exited(sync())
    _stands(four, "12534", "12534")
    _reads(four)
    exited(sync())
    _settled_as(four, *"12534")


def test_an_add_from_before_the_skipped_sync_is_not_asked_after(four):
    """R-3110. 5 was asked for by the stop before it, and is off both sides since."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1", "5", add=("5",))
    four.stopped_by(lands=True, add=1)
    four.right()
    _skipping("rekordbox")
    four.takes_off("account", "5")
    four.takes_off("rekordbox", "5")
    _on_tidal(four, "2134")
    exited(sync())
    _stands(four, "2134", "2134")


@pytest.mark.parametrize("old", ("21354", "2134"), ids=("held-it-before", "from-before-it"))
def test_a_list_from_before_a_stops_add_served_again_is_no_move_since(four, old):
    """R-3110, in R-3101's shape: a whole sync passed that list, so its order is not known, and only 5 tells."""
    _reads(four, "1")
    if "5" in old:
        four.puts(*"12345", add=("5",))
        exited(sync())
    _on_tidal(four, old)
    exited(sync())
    was = {f"t{one}": datetime.now(UTC) - timedelta(minutes=50) for one in old}
    if "5" in old:
        four.takes_off("account", "5")
        four.takes_off("rekordbox", "5")
        four.right()
        exited(sync())
    four.world.dates.update(was)
    _on_tidal(four, "1234")
    exited(sync())
    four.puts(*"23415", add=("5",))
    four.stopped_by(lands=True, add=1)
    _dates(four, *"234", then="5")
    four.right()
    with _serving_untitled(four, old, was):
        gated()
    assert "".join(four.held) == "23415"
    # THE TRUE LIST AFTER IT, which that sync's kept order reads as moved, is no move either.
    for _ in range(2):
        four.right()
        exited(sync())
        assert "".join(four.held) == "23415"
    _reads(four)
    exited(sync())
    _settled_as(four, *"23415")


@contextmanager
def _later(pair: Twice, hours: timedelta):
    """The clock ``hours`` on."""
    with pair.monkeypatch.context() as clock:
        now = pair_model._now
        clock.setattr(pair_model, "_now", lambda: now() + hours)
        yield


@pytest.mark.parametrize("later", (timedelta(0), pair_held.LATELY))
def test_one_put_back_where_tidal_is_known_to_have_had_it_leads_over_no_order_still_owed(four, later):
    """R-3110. It cannot be told from that order served again, or kept by a sync that read it, so it is as it was."""
    _reads(four, "1")
    _on_tidal(four, "2134")
    _skipping("account")
    four.puts("4", "3", "2", "1")
    _skipping("account")
    _on_tidal(four, "1234")
    with _later(four, later):
        exited(sync())
    assert "".join(four.held) == "4321"
    _reads(four)
    exited(sync())
    _settled_as(four, *"4321")


@pytest.mark.parametrize("later", (timedelta(0), pair_held.LATELY, 4 * pair_held.LATELY))
@pytest.mark.parametrize("skipped", ("account", "rekordbox"))
@pytest.mark.parametrize("unread, tidal, rekordbox", (("1", "2134", "2341"), ("4", "1243", "4123")))
def test_the_true_list_after_a_skipped_sync_that_read_an_old_one_is_no_move(
    four, unread, tidal, rekordbox, skipped, later
):
    """R-3110. That sync kept the old order as the one it left, and nobody touched Tidal since."""
    _reads(four, unread)
    _on_tidal(four, tidal)
    _skipping("account")
    four.puts(*rekordbox)
    _skipping("rekordbox")
    four.right()
    with _serving_untitled(four, "1234", {}):
        gated(**{skipped: "skip"})
    four.right()
    with _later(four, later):
        exited(sync())
        assert "".join(four.held) == rekordbox
        _reads(four)
        exited(sync())
    _settled_as(four, *rekordbox)


@pytest.mark.parametrize("later, ends", ((timedelta(0), "23415"), (pair_held.LATELY, "21534")))
def test_an_add_that_never_landed_is_asked_after_only_while_tidal_may_serve_an_old_list(four, later, ends):
    """R-3110. No list is then from before the stop that asked for it. 5 then goes behind 1, as with every track read."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1", "5", add=("5",))
    four.stopped_by(lands=False, add=1)
    _dates(four, *"234", then="")
    _on_tidal(four, "2134")
    four.right()
    with _later(four, later):
        exited(sync())
        exited(sync())
        _reads(four)
        exited(sync())
    _settled_as(four, *ends)


@pytest.mark.parametrize("moved, ends", ((False, "3421"), (True, "2134")))
def test_an_order_made_in_rekordbox_since_the_one_a_skipped_sync_left_owed_leads_as_it_did(four, moved, ends):
    """With both sides reordered since, Tidal's leads (R-3054)."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    _skipping("rekordbox")
    if moved:
        _on_tidal(four, "2134")
    four.puts("3", "4", "2", "1")
    exited(sync())
    assert "".join(four.held) == ends
    _reads(four)
    exited(sync())
    _settled_as(four, *ends)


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

@pytest.mark.parametrize("linked", ("", "1"))
@pytest.mark.parametrize("skipped", ("rekordbox", ""))
def test_one_given_its_row_since_the_last_sync_and_moved_on_tidal_leads_nothing(four, skipped, linked):
    """R-3054. No sync has linked 5 to that row, so rekordbox's order leads as it did."""
    four.provider.members.append("t5")
    _reads(four, "5", *linked)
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


def test_an_order_made_in_rekordbox_over_two_skipped_syncs_stays(four):
    """R-3108. The first sync took the move of 1, so the order made in rekordbox last leads."""
    _reads(four, "1")
    four.puts("1", "3", "2", "4")
    _on_tidal(four, "2134")
    _skipping("rekordbox")
    four.right()
    four.puts("3", "2", "1", "4")
    _skipping("account")
    _reads(four)
    exited(sync())
    _settled_as(four, *"3214")


def test_a_track_moved_unread_and_put_back_as_it_reads_is_an_order_on_tidal(four):
    """R-3109. The skipped sync took the move and kept where 3 stood, so both sides were reordered since."""
    _reads(four, "3")
    four.puts("2", "4", "3", "1")
    _on_tidal(four, "1243")
    _skipping("rekordbox")
    four.right()
    _reads(four)
    _on_tidal(four, "1234")
    four.puts("2", "1", "4", "3")
    exited(sync())
    _settled_as(four, *"1234")


def test_a_move_of_the_other_of_two_unread_tracks_that_passed_leads(four):
    """R-3109. Which of 3 and 4 had moved first is not known, but the skipped sync kept where both stood."""
    _reads(four, "3", "4")
    four.puts("2", "1", "4", "3")
    _on_tidal(four, "4123")
    _skipping("rekordbox")
    four.right()
    _on_tidal(four, "4132")
    four.puts("2", "4", "1", "3")
    exited(sync())
    _reads(four)
    exited(sync())
    _settled_as(four, *"4132")


#: R-3108. Each history, and the end the same history has with every track read.
TAKEN = (
    # The card: the first sync counts the move of 1, and the order made in rekordbox after it is the later.
    (("unread 1", "rekordbox 1324", "account 2134", "skips rekordbox", "rekordbox 3214", "skips account"), "3214"),
    (("unread 1", "rekordbox 1324", "account 2134", "skips rekordbox", "rekordbox 3214"), "3214"),
    (("unread 1", "rekordbox 1324", "account 2134", "skips rekordbox", "rekordbox 3214", "before apply"), "3214"),
    (("unread 1", "rekordbox 1324", "account 2134", "skips rekordbox", "rekordbox 3214", "move 1"), "3214"),
    # The move alone, with nothing made in rekordbox beside it.
    (("unread 4", "account 1243", "skips rekordbox", "rekordbox 3142", "skips rekordbox"), "3142"),
    # The first sync, from before R-3054, could not count it, though Tidal's order led.
    (("unread 1", "account 2134", "older skips rekordbox", "rekordbox 3214", "skips account"), "3214"),
    # Both sides made since the last whole sync, then a skipped side, then one more order in rekordbox.
    (("unread 4", "rekordbox 1324", "account 1243", "syncs", "rekordbox 3241", "account 2134", "skips rekordbox", "rekordbox 3421"), "3421"),
    (("unread 4", "account 1243", "rekordbox 1342", "skips rekordbox", "rekordbox 3142", "move 1"), "3142"),
    (
        ("unread 1", "account 2134", "rekordbox 3124", "skips rekordbox", "rekordbox 2314", "syncs", "account 1234")
        + ("rekordbox 2341", "skips rekordbox", "rekordbox 3241", "move 1"),
        "3241",
    ),
    # Put back on Tidal after a stop, whose order the next sync finishes, taking 4 first again.
    (
        ("unread 4", "account 4123", "rekordbox 2134", "skips account", "rekordbox 3214", "move 1", "account 2134")
        + ("syncs", "rekordbox 2314", "skips rekordbox", "rekordbox 1324"),
        "1324",
    ),
    # Tidal's order led by a track that reads, and that sync counted no move of 1 or 3.
    (
        ("unread 13", "account 2134", "syncs", "rekordbox 1342", "skips rekordbox", "rekordbox 4312", "account 2314")
        + ("skips rekordbox", "rekordbox 1432"),
        "1432",
    ),
    # Rekordbox's order, owed, led and was sent, which took 3 back to where it was last known.
    (
        ("unread 3", "rekordbox 2431", "skips rekordbox", "account 3241", "skips rekordbox", "rekordbox 1423", "skips rekordbox")
        + ("rekordbox 4231", "skips account"),
        "4231",
    ),
    (("unread 4", "rekordbox 2134", "skips rekordbox", "account 2143", "skips rekordbox", "rekordbox 2314", "skips rekordbox", "rekordbox 3214"), "3214"),
    # R-3109: an order made on Tidal after such a sync, with rekordbox reordered too.
    (("unread 3", "rekordbox 2431", "account 1243", "skips rekordbox", "unread", "account 1234", "rekordbox 2143"), "1234"),
    (("unread 34", "rekordbox 2143", "account 4123", "skips rekordbox", "account 4132", "rekordbox 2413", "syncs"), "4132"),
    (("unread 13", "account 2341", "rekordbox 1432", "skips rekordbox", "account 3241", "rekordbox 4321", "skips rekordbox"), "3241"),
    # A move no sync knew of, and one a sync counted while rekordbox's order, still owed, led: each still leads.
    (("unread 3", "rekordbox 2134", "skips account", "account 3124"), "3124"),
    (("unread 3", "rekordbox 2134", "skips rekordbox", "account 3214", "skips rekordbox"), "3214"),
    # A move let go, then a stopped write still in hand: where the account stands since is no later move of it.
    (
        ("unread 1", "account 2314", "skips rekordbox", "rekordbox 1342", "move 1", "account 4123", "syncs")
        + ("rekordbox 2314", "skips account"),
        "2314",
    ),
    (("unread 1", "account 2314", "skips rekordbox", "rekordbox 1342", "move 1", "account 4123", "syncs", "skips account"), "1342"),
    (("unread 2", "account 1342", "skips rekordbox", "rekordbox 2341", "move 1 skip", "account 1243", "syncs", "before apply", "rekordbox 4321"), "4321"),
    (("unread 2", "account 2134", "skips rekordbox", "rekordbox 4321", "move 1 skip", "account 1243", "syncs", "before apply"), "4321"),
    # The same with two not read that changed places, of which neither is said to be the one moved.
    (
        ("unread 34", "account 1243", "skips rekordbox", "rekordbox 3241", "move 1", "account 1234", "syncs")
        + ("rekordbox 2341", "skips account"),
        "2341",
    ),
    (
        ("unread 23", "account 1342", "skips rekordbox", "rekordbox 3241", "before skip", "account 1234", "skips account")
        + ("rekordbox 1243",),
        "1243",
    ),
    # With no stop, one let go and moved again on Tidal is a person's, though back where it first stood.
    (("unread 1", "account 2314", "skips rekordbox", "rekordbox 3214", "skips rekordbox", "account 1324", "skips rekordbox"), "1324"),
    # Two that changed places on Tidal then: which one moved is not known, and neither is let go.
    (("unread 12", "rekordbox 3124", "skips rekordbox", "account 2134", "skips rekordbox"), "2134"),
    # Put back where it first stood, with rekordbox's order still owed and no stop: Tidal's is the last made.
    (("unread 4", "account 1243", "skips rekordbox", "rekordbox 2134", "skips account", "account 1234", "skips account"), "1234"),
)


@pytest.mark.parametrize("every", (False, True), ids=("one-unread", "every-track-read"))
@pytest.mark.parametrize("steps, last", TAKEN)
def test_a_move_a_sync_took_as_tidals_order_leads_over_none_made_since(four, steps, last, every):
    """R-3108. Each ends as it does with every track read, which is what says the end is right."""
    if every:
        steps = [step for step in steps if not step.startswith("unread")]
    _told(four, *steps, "unread", "syncs", "syncs")
    _settled_as(four, *last)


def test_known_wrong_an_order_made_after_one_put_back_under_an_owed_order_ends_1243_not_4231(four):
    """R-3108's residual: that sync keeps the move back, which leads over the order made in rekordbox after it."""
    _told(four, "unread 2", "account 2134", "skips rekordbox", "rekordbox 1243", "skips account", "account 1234")
    _told(four, "skips rekordbox", "rekordbox 4231", "unread", "syncs", "syncs")
    _settled_as(four, "1", "2", "4", "3")


@pytest.mark.parametrize("synced, last", (((), "2134"), (("skips account",), "3214")), ids=("read-at-once", "synced-first"))
def test_an_order_kept_by_a_sync_from_before_this_reads_as_it_did(four, synced, last):
    """R-3108. It says nothing of what may lead, so all it kept as moved does, until a sync since lets go of it."""
    with four.monkeypatch.context() as older:
        older.setattr(pair_write, "_leading", lambda *given, **_said: given[-1])
        _told(four, "unread 1", "rekordbox 1324", "account 2134", "skips rekordbox")
    assert "leading" not in four.pair().order_left.to_json()
    _told(four, "rekordbox 3214", *synced, "unread", "syncs", "syncs")
    _settled_as(four, *last)


def test_a_place_guessed_for_a_track_a_sync_did_not_list_is_no_move_of_it(four):
    """R-3108. Tidal's order led without 4, whose place the order kept only guesses, so 4 back last is nobody's move."""
    _told(four, "unread 4", "account 2314")
    with four.monkeypatch.context() as short:
        four.provider.members.remove("t4")
        short.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
        _skipping("rekordbox")
    four.provider.members.append("t4")
    _told(four, "rekordbox 3421", "unread", "syncs", "syncs")
    _settled_as(four, *"3421")


@pytest.mark.parametrize("every", (False, True), ids=("one-unread", "every-track-read"))
@pytest.mark.parametrize(
    "steps, hid, last",
    (
        # The one let go is not listed, and is not named again from the order kept since.
        (("unread 1", "account 2134", "skips rekordbox", "rekordbox 2431", "pending", "account 1243"), "1", "2431"),
        (("unread 12", "account 1342", "skips rekordbox", "rekordbox 4213", "pending", "account 1243"), "2", "4213"),
        # 1 and 3 changed places over 2, which is not listed, so nothing says they did not.
        (("unread 13", "account 2314", "skips rekordbox", "rekordbox 1342", "before apply", "account 2134"), "2", "2134"),
    ),
)
def test_a_short_listing_after_a_stop_says_no_move_was_made_since(four, steps, hid, last, every):
    """R-3108. Tidal lists all but one track to a sync that skips it, after a stop, then all of them again."""
    if every:
        steps = [step for step in steps if not step.startswith("unread")]
    _told(four, *steps)
    listed = list(four.provider.members)
    with four.monkeypatch.context() as short:
        four.provider.members.remove(f"t{hid}")
        short.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
        _skipping("account")
    four.provider.members[:] = listed
    _told(four, "unread", "syncs", "syncs")
    _settled_as(four, *last)


def test_a_move_beside_a_short_listing_is_counted_once_all_is_listed(four):
    """R-3054. Off a short listing nothing is said of who moved, so rekordbox's order leads until a whole one."""
    _reads(four, "1")
    _on_tidal(four, "2341")
    four.puts("4", "3", "2", "1")
    with four.monkeypatch.context() as short:
        four.provider.members.remove("t3")
        short.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
        exited(sync())
    assert four.held == ["4", "3", "2", "1"]


def test_one_the_service_withdrew_and_brought_back_is_no_move_on_tidal(four):
    """R-3054. The record keeps 1 last, where no list held it, so 1 back first with no title is nobody's move."""
    four.world.account.withdrawn.add("t1")
    four.provider.members.remove("t1")
    exited(sync())
    four.right()
    four.world.account.withdrawn.discard("t1")
    four.provider.members.insert(0, "t1")
    _reads(four, "1")
    four.puts("1", "2", "4", "3")
    exited(sync())
    assert four.held == ["1", "2", "4", "3"]


def test_one_put_back_on_tidal_as_it_reads_leads_beside_another_that_does_not(four):
    """R-3108. A sync took the move of 3, unread, so putting it back is an order made on Tidal; 1 was never moved."""
    _reads(four, "1", "3")
    _on_tidal(four, "1243")
    _skipping("rekordbox")
    four.puts("4", "2", "1", "3")
    _on_tidal(four, "1234")
    _reads(four, "1")
    exited(sync())
    assert [one for one in four.held if one != "1"] == ["2", "3", "4"]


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


def test_nor_is_a_move_there_a_change_after_a_skipped_sync(world):
    """R-3110 leaves it too: rekordbox's order was never sent, and still leads."""
    rekordbox, account_id = _paired_at_the_root(world)
    world.unreadable = {"t1"}
    _reordered(world, rekordbox, "1", "3", "2")
    _skipping("account")
    world.account.playlists[account_id][:] = ["t2", "t1", "t3"]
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


def _approved_after(pair: Twice, tidal: Sequence[str]) -> dict:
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


# R-3111: moved while a plan rekordbox's order leads waits at its gate


def _stops(pair: Twice, tidal: str) -> None:
    """Moved to ``tidal`` at the gate, the write stops with nothing written, and the next plan takes it."""
    rekordbox, base = list(pair.held), pair.pair()
    stale = _approved_after(pair, tidal)["cause"]
    assert stale["reason"] == "decision-stale", stale
    assert "nothing was written" in stale["message"]
    assert "in another place than the plan read, so it may have been moved there since" in stale["message"]
    assert stale["remediation"]["steps"] == [pair_check.AGAIN]
    assert pair.held == rekordbox and pair.provider.members == [f"t{one}" for one in tidal]
    assert pair.provider.moves == [] and pair.pair() == base
    exited(sync())
    _stands(pair, tidal, tidal)
    _reads(pair)
    exited(sync())
    _settled_as(pair, *tidal)


@pytest.mark.parametrize(
    ("unread", "tidal"), (("1", "2134"), ("3", "1243"), ("14", "4231"), ("14", "2341")), ids=str
)
def test_one_moved_on_tidal_after_a_plan_rekordbox_led_is_a_list_that_moved(four, unread, tidal):
    """The first is the card's: both sides ended 4, 3, 2, 1 once it read."""
    _reads(four, *unread)
    four.puts("4", "3", "2", "1")
    _stops(four, tidal)


def test_nor_does_a_place_rekordbox_gave_it_before_hide_the_move(four):
    """Tidal is owed that place, and a plan made after the move takes it for the later one."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    four.puts("4", "3", "2", "1")
    _stops(four, "2134")


def test_nor_does_another_moved_beside_it_whose_row_no_sync_has_linked(four):
    """5's row is matched by its ISRC alone, and counts for nothing itself."""
    four.provider.members.append("t5")
    _reads(four, "1", "5")
    four.puts("2", "3", "4", "1")
    exited(sync())
    four.puts("4", "3", "2", "1", "5", add=("5",))
    _stops(four, "25134")


def test_one_owed_a_place_moved_beside_one_with_no_row_stops_nothing(four):
    """Which of two moves was a person's is not told, so a plan made of it keeps the place owed to Tidal."""
    four.provider.members.append("t5")
    _reads(four, "1", "5")
    four.puts("2", "3", "4", "1")
    exited(sync())
    four.puts("4", "3", "2", "1")
    _goes_ahead(four, "52134")


@pytest.mark.parametrize("skipped, tidal", (("account", "2134"), ("rekordbox", "4132")))
def test_one_moved_after_a_sync_that_skipped_a_side_is_judged_from_what_that_left(four, skipped, tidal):
    _reads(four, "1")
    four.puts("4", "3", "2", "1")
    _skipping(skipped)
    four.puts("3", "4", "2", "1")
    moves = len(four.provider.moves)
    four.provider.moves[:] = []
    assert bool(moves) == (skipped == "rekordbox")
    _stops(four, tidal)


def test_the_release_that_places_a_row_moved_alone_is_a_list_that_moved(four):
    """24, the row's other release, reads and stays, so no track that reads changed its place."""
    _of_two_releases(four, "t1", "t4", "t2", "t3", "t24")
    _reads(four, "4")
    exited(sync())
    four.puts("3", "2", "4", "1")
    assert _approved_after(four, ("1", "2", "3", "24", "4"))["cause"]["reason"] == "decision-stale"
    assert four.held == ["3", "2", "4", "1"] and four.provider.moves == []
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]


def _shown(pair: Twice) -> dict:
    code, asked = drive(["sync", "pair"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    return asked


def test_a_move_another_sync_read_while_the_gate_waited_still_stops_the_write(four):
    """That sync skipped rekordbox with Tidal's order leading, which this write would undo."""
    _reads(four, "1")
    four.puts("4", "3", "2", "1")
    asked = _shown(four)
    _on_tidal(four, "2134")
    _skipping("rekordbox")
    assert _approved(asked)["cause"]["reason"] == "decision-stale"
    assert four.held == ["4", "3", "2", "1"]
    exited(sync())
    _stands(four, "2134", "2134")


def test_a_move_since_another_sync_left_rekordboxs_order_owed_stops_the_write(four):
    """That sync skipped Tidal while the gate waited, and the move is the later of the two (R-3110)."""
    _reads(four, "1")
    four.puts("4", "3", "2", "1")
    asked = _shown(four)
    _skipping("account")
    _on_tidal(four, "2134")
    assert _approved(asked)["cause"]["reason"] == "decision-stale"
    assert four.held == ["4", "3", "2", "1"]
    exited(sync())
    _stands(four, "2134", "2134")


def test_a_move_since_another_sync_took_rekordboxs_order_to_tidal_stops_the_write(four):
    """That sync settled what the plan was to write, so the move is the later change of the two."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    asked = _shown(four)
    exited(sync())
    _on_tidal(four, "2134")
    assert _approved(asked)["cause"]["reason"] == "decision-stale"
    exited(sync())
    _stands(four, "2134", "2134")


def test_one_with_no_row_moved_since_another_sync_tidal_led_stops_nothing(four):
    four.provider.members.append("t5")
    _reads(four, "1", "5")
    four.puts("4", "3", "2", "1")
    asked = _shown(four)
    _on_tidal(four, "21345")
    _skipping("rekordbox")
    _on_tidal(four, "51234")
    assert not _approved(asked).get("cause")


def _goes_ahead(pair: Twice, tidal: str) -> None:
    """Tidal put to ``tidal`` at the gate, and the write lands in rekordbox's order."""
    rekordbox = list(pair.held)
    assert not _approved_after(pair, tidal).get("cause")
    assert pair.held == rekordbox


def test_one_not_moved_or_put_back_before_the_gate_is_answered_stops_nothing(four):
    _reads(four, "1")
    four.puts("4", "3", "2", "1")
    code, asked = drive(["sync", "pair"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    for tidal in ("2134", "1234"):
        four.provider.members[:] = [f"t{one}" for one in tidal]
    assert not _approved(asked).get("cause")
    _stands(four, "4321", "1432")


def test_one_with_no_row_moved_after_a_plan_rekordbox_led_stops_nothing(four):
    four.provider.members.append("t5")
    _reads(four, "5")
    four.puts("4", "3", "2", "1")
    _goes_ahead(four, "51234")


@pytest.mark.parametrize("linked", ("", "1"))
def test_one_whose_row_no_sync_has_linked_moved_there_stops_nothing(four, linked):
    """As a plan made after the move leaves it to rekordbox's order (R-3054), one linked beside it or not."""
    four.provider.members.append("t5")
    _reads(four, "5", *linked)
    exited(sync())
    four.puts("4", "3", "2", "1", "5", add=("5",))
    _goes_ahead(four, "51234")


def test_one_moved_while_rekordboxs_order_is_still_owed_is_a_list_that_moved(four):
    """A plan made after the move takes it over the order the skipped sync left owed (R-3110)."""
    _reads(four, "1")
    four.puts("4", "3", "2", "1")
    _skipping("account")
    _stops(four, "2134")


def test_one_put_back_at_the_gate_where_tidal_is_known_to_have_had_it_ends_no_order_still_owed(four):
    """R-3110. It cannot be told from an old list, so a plan made of it is led by rekordbox too."""
    _reads(four, "1")
    _on_tidal(four, "2134")
    _skipping("account")
    four.puts("4", "3", "2", "1")
    _skipping("account")
    _goes_ahead(four, "1234")


@pytest.mark.parametrize("lands, dated, stops", ((True, True, True), (True, False, False), (False, False, False)))
def test_one_moved_after_a_stop_at_an_add_stops_the_write_only_where_the_add_shows(four, lands, dated, stops):
    """R-3110. A list that does not show 5, dated since, may be from before the stop that asked for it."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1", "5", add=("5",))
    four.stopped_by(lands=lands, rekordbox="skip", add=1)
    _dates(four, *"234", then="5" if dated else "")
    four.right()
    if stops:
        stale = _approved_after(four, "21345")["cause"]
        assert "in another place than the plan read, so it may have been moved there since" in stale["message"]
        assert "".join(four.held) == "23415"
        exited(sync())
        assert "".join(four.held) == "21345"
    else:
        _goes_ahead(four, "21345" if lands else "2134")


def test_one_moved_where_a_stopped_order_waits_leads_over_no_order_made_since(four):
    """As R-3054 left it: the stop's own moves stand on Tidal, so no move there is told from them."""
    _reads(four, "1")
    four.puts("4", "3", "2", "1")
    _stops_before_a_move(four)
    four.right()
    four.provider.members[:] = ["t2", "t1", "t3", "t4"]
    four.puts("2", "1", "4", "3")
    exited(sync())
    _stands(four, "2143", "2143")


def test_one_moved_in_a_pair_whose_tidal_order_is_never_written_stops_nothing(world):
    rekordbox, account_id = _paired_at_the_root(world)
    world.unreadable = {"t1"}
    world.rekordbox_add(rekordbox, "4")
    _reordered(world, rekordbox, "4", "1", "3", "2")
    code, asked = drive(["sync", "pair"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    world.account.playlists[account_id][:] = ["t2", "t3", "t1"]
    assert not _approved(asked).get("cause")
    assert world.held(rekordbox) == ["4", "1", "3", "2"]


def test_one_moved_once_this_runs_own_write_reached_rekordbox_stops_the_rest(four):
    """That order is owed to Tidal from then on, and a new plan takes the later move over it (R-3110)."""
    _reads(four, "1")
    four.puts("4", "3", "2", "1")
    code, asked = drive(["sync", "pair"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked

    def unwritable(*_args, **_kwargs):
        raise OSError("the job store could not be written")

    with four.monkeypatch.context() as patched:
        patched.setattr(pair_write, "_queue", unwritable)
        assert _approved(asked).get("cause")
    four.provider.members[:] = ["t2", "t1", "t3", "t4"]
    code, stale = drive(["--run", asked["run_id"], "sync", "pair"])
    assert stale["cause"]["reason"] == "decision-stale" and "nothing more was written" in stale["cause"]["message"]
    assert four.held == ["4", "3", "2", "1"] and four.provider.members == ["t2", "t1", "t3", "t4"]
    exited(sync())
    _stands(four, "2134", "2134")


def test_an_older_order_served_again_at_the_check_stops_nothing(four):
    """Read again past its first track it shows for an old list, so the place in it is nobody's move."""
    _reads(four, "1")
    _on_tidal(four, "2134")
    exited(sync())
    four.puts("4", "3", "2", "1")
    code, asked = drive(["sync", "pair"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    four.provider.old = ["t1", "t2", "t3", "t4"]
    assert not _approved(asked).get("cause")
    assert four.held == ["4", "3", "2", "1"]


def test_an_older_order_that_has_a_track_that_reads_elsewhere_too_is_waited_on(four):
    _reads(four, "1")
    _on_tidal(four, "2134")
    exited(sync())
    four.puts("4", "3", "2", "1")
    asked = _shown(four)
    four.provider.old = ["t1", "t3", "t2", "t4"]
    said = _approved(asked)["cause"]["message"]
    assert "was served stale" in said and four.held == ["4", "3", "2", "1"]


def test_a_list_from_before_a_write_made_while_the_gate_waited_is_waited_on(four):
    """1 stands elsewhere in it, and so does the order that write left, which the plan's would undo."""
    _reads(four, "1")
    four.puts("4", "3", "2", "1", "5", add=("5",))
    asked = _shown(four)
    _on_tidal(four, "2134")
    _skipping("rekordbox")
    left = list(four.provider.members)
    four.right()
    four.provider.old, four.provider.before = ["t2", "t1", "t3", "t4"], 4
    four.provider.counted_before = True
    said = _approved(asked)["cause"]["message"]
    assert "was served stale" in said and four.provider.members == left
    assert four.held == ["4", "3", "2", "1", "5"]
    four.right()
    four.provider.counted_before = False
    exited(sync())
    assert [f"t{one}" for one in four.held] == four.provider.members == left


def test_an_older_order_served_short_is_waited_on(four):
    _reads(four, "1")
    _on_tidal(four, "2134")
    exited(sync())
    four.puts("4", "3", "2", "1")
    asked = _shown(four)
    four.provider.members.append("t9")
    four.provider.old = ["t1", "t2", "t3", "t4"]
    said = _approved(asked)["cause"]["message"]
    assert "was served stale" in said and "withholds" not in said
    assert four.held == ["4", "3", "2", "1"]


def test_an_older_order_served_after_a_stop_at_an_add_stops_nothing(four):
    """R-3111. It shows 5, which that stop added, and the pages after it show 1 where it was."""
    _reads(four, "1")
    four.puts("2", "3", "4", "1", "5", add=("5",))
    four.stopped_by(lands=True, rekordbox="skip", add=1)
    _dates(four, *"234", then="5")
    four.right()
    asked = _shown(four)
    four.provider.old = ["t2", "t1", "t3", "t4", "t5"]
    assert not _approved(asked).get("cause")
    assert "".join(four.held) == "23415"


def test_a_place_in_an_older_order_is_not_recorded_where_tidal_has_nothing_to_write(four):
    """The sync only brings 5 into rekordbox, so what it recorded of Tidal is what the check answered."""
    _reads(four, "1")
    _on_tidal(four, "2134")
    exited(sync())
    four.provider.members.append("t5")
    four.puts("2", "3", "4", "1")
    code, asked = drive(["sync", "pair"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    four.provider.old = ["t1", "t2", "t3", "t4", "t5"]
    assert not _approved(asked).get("cause")
    assert "".join(four.held) == "23451" and four.provider.moves == []
    assert "".join(one[1:] for one in four.base()) == "21345"


def test_an_older_order_served_from_every_offset_reads_as_a_move_there(four):
    """Nothing tells it from the track put back there by hand, and a plan made of it is led by Tidal."""
    _reads(four, "1")
    _on_tidal(four, "2134")
    exited(sync())
    four.puts("4", "3", "2", "1")
    assert _approved_after(four, "1234")["cause"]["reason"] == "decision-stale"
    _on_tidal(four, "2134")
    exited(sync())
    assert four.held == ["4", "3", "2", "1"]


def test_the_account_leads_where_only_a_track_it_cannot_read_was_moved():
    """R-3054. Against the last sync, and against what one that skipped a side left."""
    base = pair_merge.Base(account=("1", "2", "3"), rekordbox=("1", "2", "3"))
    left = pair_merge.Stopped(account=("1", "2", "3"), rekordbox=("1", "2", "3"), leader=pair_merge.REKORDBOX)
    rekordbox = pair_merge.Side(("2", "1", "3"))
    for stopped in (None, left):
        for moved, leader in ((False, pair_merge.REKORDBOX), (True, pair_merge.ACCOUNT)):
            account = pair_merge.Side(("1", "2", "3"), reordered=moved, newer=moved)
            assert pair_merge.merge(base, account, rekordbox, stopped=stopped).leader == leader
            # R-3110. AN ORDER STILL OWED, with rekordbox as it was: one a skipped sync left is the
            # older of the two. One the base alone owes is not ended by a move.
            owed = pair_merge.Side(("1", "2", "3"))
            apart = pair_merge.Base(account=("2", "1", "3"), rekordbox=("1", "2", "3"))
            still = pair_merge.Side(("2", "1", "3"), reordered=moved, newer=moved)
            assert pair_merge.merge(base, account, owed, stopped=left).leader == leader
            unsure = pair_merge.Side(("1", "2", "3"), reordered=moved)
            assert pair_merge.merge(base, unsure, owed, stopped=left).leader == pair_merge.REKORDBOX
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


@pytest.mark.parametrize("moved, ends", (("", "24513"), ("21435", "21453")))
def test_a_place_rekordbox_gave_it_is_still_owed_at_a_finish_unless_it_was_moved_on_tidal_since(four, moved, ends):
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _stands(four, "2341", "1234")
    _stopped(four, rows="23451", tidal="1243")
    if moved:
        _on_tidal(four, moved)
    exited(sync())
    assert "".join(four.held) == ends


@pytest.mark.parametrize(
    "unread, first, rows, tidal, since, ends",
    (
        # Rekordbox has 1 behind every other, and it ended between 4 and 2, where neither side had it (R-3107).
        ("13", "2341", "52341", "1432", "14253", ("53421", "15342")),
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


@pytest.mark.parametrize("moved, tidal", (("", "14352"), ("41325", "41352")))
def test_a_stop_that_wrote_rekordbox_is_finished_as_it_was(four, moved, tidal):
    """It had placed the row, and of 1 and 4 having changed sides alone, which was moved is a guess (R-3121)."""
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


# ── Tidal reordered since a stop that skipped rekordbox (R-3082) ─────────────


@pytest.mark.parametrize(
    "unread, tidal, since, not_landed, listed",
    (
        ("1", "1432", "13425", "13542", "13542"),
        ("1", "1432", "34215", "35421", "35421"),
        ("4", "1432", "34125", "35412", "34512"),
        ("14", "4321", "42315", "42351", "42315"),
    ),
)
@LANDS
def test_where_tidal_was_reordered_since_the_stop_it_goes_where_tidal_lists_it(
    four, lands, unread, tidal, since, not_landed, listed
):
    """The first is the card's: both sides were put to 3, 4, 2, 1, 5 once 1 read.

    Where 5 never landed, it is added since, behind 3 as rekordbox has it.
    """
    _stopped(four, unread=unread, tidal=tidal, lands=lands)
    assert "".join(four.held) == "21435"
    _on_tidal(four, since if lands else since.replace("5", ""))
    ends = since if lands else not_landed
    _ends(four, ends, since if lands else listed, ends)


def test_one_that_read_at_the_stop_goes_where_tidal_lists_it_too(four):
    _stopped(four, unread="")
    _reads(four, "1")
    _on_tidal(four, "13425")
    _ends(four, "13425", "13425", "13425")


def test_it_goes_there_over_a_place_rekordbox_gave_it_since_the_stop(four):
    """Tidal's order leads where both sides were reordered, as it does for a track that reads."""
    _stopped(four)
    four.puts("2", "4", "1", "3", "5")
    _on_tidal(four, "13425")
    _ends(four, "13425", "13425", "13425")


def test_a_reorder_after_a_second_stop_loses_no_place(four):
    _stopped(four)
    four.puts("2", "1", "4", "3", "5", "6", add=("6",))
    four.stopped_by(lands=True, rekordbox="skip", add=1)
    four.right()
    assert "".join(four.held) == "214356"
    _on_tidal(four, "134256")
    _ends(four, "134256", "134256", "134256")


def _stops_again(pair: Twice, *rows: str) -> None:
    """Another row put among the others, and its sync stopped at the add, rekordbox skipped."""
    pair.puts(*rows, add=(max(rows),))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    pair.right()
    assert pair.held == list(rows)


@pytest.mark.parametrize(
    "since, rows, last",
    (
        # Tidal already stands as the second stop owes it, so that stop records no order of its own.
        ("13425", ("214356",), "134256"),
        ("34251", ("216435",), "134256"),
        ("34251", ("216435",), "314256"),
        ("34251", ("216435", "2167435"), "1342567"),
    ),
)
def test_a_stop_after_the_reorder_that_owes_tidal_nothing_loses_no_place(four, since, rows, last):
    _stopped(four)
    _on_tidal(four, since)
    for order in rows:
        _stops_again(four, *order)
    _on_tidal(four, last)
    _ends(four, last, last, last)


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_side_skipped_by_the_sync_that_reads_the_cards_reorder_loses_no_place(four, skipped):
    _stopped(four)
    _on_tidal(four, "13425")
    _skipping(skipped)
    four.right()
    _ends(four, "13425", "13425", "13425")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
@pytest.mark.parametrize("rows, since, ends", (("23451", "14325", "43251"), ("23415", "42315", "42315")))
def test_a_side_skipped_then_changes_nothing_of_a_place_rekordbox_gave_it(four, skipped, rows, since, ends):
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _stopped(four, rows=rows, tidal="1243")
    _on_tidal(four, since)
    _skipping(skipped)
    four.right()
    _ends(four, ends, since, ends)


@pytest.mark.parametrize("skipped", (None, "rekordbox", "account"))
@pytest.mark.parametrize(
    "unread, first, rows, tidal, since",
    (
        ("14", "2314", "23451", "4312", "14235"),
        ("23", "1324", "51324", "3412", "23145"),
        ("34", "1423", "14235", "3214", "31254"),
    ),
)
def test_two_that_traded_places_on_tidal_are_placed_together(four, unread, first, rows, tidal, since, skipped):
    """One is owed rekordbox's place and one is not: half of the trade is an order nobody made."""
    _reads(four, *unread)
    four.puts(*first)
    exited(sync())
    assert "".join(four.held) == first
    _stopped(four, unread=unread, rows=rows, tidal=tidal)
    _on_tidal(four, since)
    if skipped:
        _skipping(skipped)
        four.right()
    _ends(four, since, since, since)


@pytest.mark.parametrize(
    "since, ends",
    (
        # ANOTHER MOVED: 1 is still owed the place rekordbox gave it, behind 4.
        ("14325", "43251"),
        # WHICH OF 1 AND 2 WAS MOVED past the other is a guess, 4 and 5 being moved too.
        ("21534", "25341"),
        # No move of another explains 1 behind 2 and 3 both.
        ("42315", "42315"),
    ),
)
def test_a_place_rekordbox_gave_it_before_the_stop_is_owed_unless_it_moved_on_tidal_since(four, since, ends):
    _reads(four, "1")
    four.puts("2", "3", "4", "1")
    exited(sync())
    _stands(four, "2341", "1234")
    _stopped(four, rows="23451", tidal="1243")
    _on_tidal(four, since)
    _ends(four, ends, since, ends)


def test_of_two_owed_a_place_the_one_moved_on_tidal_alone_gives_it_up(four):
    """1 follows Tidal past 4, 6 and 3, and 2 stays last, behind every other as rekordbox has it (R-3080)."""
    four.puts("1", "2", "3", "4", "6", add=("6",))
    exited(sync())
    _reads(four, "1", "2")
    four.puts("3", "4", "6", "1", "2")
    exited(sync())
    _stands(four, "34612", "12346")
    _stopped(four, unread="12", rows="354612", tidal="12436")
    _on_tidal(four, "246315")
    exited(sync())
    _stands(four, "463152", "246315")


def test_of_three_owed_a_place_one_moved_past_the_others_alone_keeps_it(four):
    """1 stands before every track that reads, as it did, so none of those shows it moved."""
    four.puts("1", "2", "3", "4", "6", add=("6",))
    exited(sync())
    _reads(four, "1", "2", "3")
    four.puts("4", "6", "1", "2", "3")
    exited(sync())
    _stands(four, "46123", "12346")
    _stopped(four, unread="123", rows="465123", tidal="12364")
    _on_tidal(four, "231465")
    exited(sync())
    _stands(four, "465123", "231465")


def _settled(pair: Twice, tidal: str) -> None:
    """The stop's own moves half done, then Tidal read as settled in this order, off their way."""
    _stopped(pair, add=99, move=2)
    _on_tidal(pair, tidal)
    # HELD ONCE, while the order the stop sent settles, and then read twice.
    for _ in range(3):
        drive(["sync", "pair"])
    assert pair.pair().stop_seen.settled and "".join(pair.held) == "21435"


@pytest.mark.parametrize(
    "settled, since, ends",
    (
        # 1 STANDS WHERE NOBODY IS KNOWN TO HAVE PUT IT, and stays behind 2 in rekordbox.
        ("23154", "13254", "32154"),
        ("43251", "34251", "34215"),
        # Moved since, it goes where it was moved.
        ("23154", "32541", "32541"),
        ("43251", "13425", "13425"),
    ),
)
def test_after_a_stop_among_its_moves_only_one_moved_since_is_placed(four, settled, since, ends):
    _settled(four, settled)
    _on_tidal(four, since)
    # HELD AGAIN, until later readings agree.
    for _ in range(2):
        exited(sync())
        assert "".join(four.held) == "21435"
    exited(sync())
    _stands(four, ends, since)


def test_after_a_stop_that_wrote_rekordbox_it_keeps_its_place_there(four):
    _stopped(four, rekordbox="apply")
    assert "".join(four.held) == "14352"
    _on_tidal(four, "31425")
    exited(sync())
    _stands(four, "13425", "31425")


def test_after_a_stop_rekordbox_led_it_keeps_its_place_there(four):
    _reads(four, "1")
    four.puts("2", "1", "4", "3", "5", add=("5",))
    four.stopped_by(lands=True, rekordbox="skip", add=1)
    four.right()
    _on_tidal(four, "13425")
    exited(sync())
    _stands(four, "34215", "13425")


def test_after_a_stop_an_earlier_version_recorded_it_keeps_its_place_there(four, monkeypatch):
    step = pair_stopped.ordering_step
    monkeypatch.setattr(pair_stopped, "ordering_step", lambda **kept: step(**{**kept, "row_order": None}))
    _stopped(four)
    _on_tidal(four, "13425")
    exited(sync())
    _stands(four, "34215", "13425")


def test_a_reorder_of_a_pair_whose_tidal_order_is_no_longer_written_places_nothing(four):
    _stopped(four)
    _on_tidal(four, "13425")
    four.world.sql("UPDATE djmdPlaylist SET ParentID = 'root' WHERE ID = ?", four.rekordbox)
    exited(sync())
    _stands(four, "34215", "13425")


def test_a_reorder_served_short_places_nothing(four):
    _stopped(four)
    _on_tidal(four, "13425")
    before = four.base()
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
    exited(sync())
    assert "".join(four.held) == "34215" and four.base() == before


def test_a_place_rekordbox_gave_it_at_a_sync_since_the_stop_is_not_undone_by_a_reorder(four):
    """That sync skipped Tidal, so the stop no longer says whose place each row stands in."""
    _stopped(four)
    four.puts("2", "4", "3", "5", "1")
    _skipping("account")
    four.right()
    assert "".join(four.held) == "24351"
    _on_tidal(four, "13425")
    exited(sync())
    assert "".join(four.held) == "34251"


def test_a_row_whose_first_release_left_tidal_is_not_moved_to_its_second_by_a_reorder(four):
    four.world.codes["t21"] = four.world.codes["t1"]
    four.provider.members.append("t21")
    exited(sync())
    _reads(four, "1", "21")
    four.puts("2", "1", "4", "3", "5", add=("5",))
    four.provider.members[:] = ["t1", "t4", "t3", "t2", "t21"]
    four.stopped_by(lands=True, rekordbox="skip", add=1)
    four.right()
    four.provider.members[:] = ["t21", "t3", "t4", "t2", "t5"]
    exited(sync())
    assert "".join(four.held) == "34215"


def test_the_gate_says_rekordbox_takes_tidals_place_for_it_after_a_stop(four):
    _stopped(four)
    _on_tidal(four, "13425")
    assert "except that rekordbox holds 1 of them where the account lists it" in _gate(four)


# ── moved on Tidal since a stop that wrote rekordbox (R-3121) ────────────────


@pytest.mark.parametrize(
    "unread, since, ends, listed",
    (
        ("1", "43125", "43152", "43152"),
        # Put last, behind 5, which the finish moves up. It stays behind 3 and 2, and is not carried up too.
        ("1", "43251", "43521", "43521"),
        # 4 STOOD BEHIND 1 in rekordbox and was not moved, so it is not carried off with it.
        ("14", "43215", "43521", "43521"),
        # Both moved, past 3 and 2.
        ("14", "32145", "35214", "35214"),
        # Of 3 and 4 having changed sides alone, which was moved is a guess, so 3 stays behind 4.
        ("13", "34215", "43521", "34521"),
    ),
)
def test_one_moved_on_tidal_since_a_stop_that_wrote_rekordbox_goes_where_it_was_moved(
    four, unread, since, ends, listed
):
    """The first is the card's: both sides were put to 1, 4, 3, 5, 2 once 1 read."""
    _stopped(four, unread=unread, rekordbox="apply")
    assert "".join(four.held) == "14352"
    _on_tidal(four, since)
    _ends(four, ends, listed, ends)


def test_the_same_where_the_stops_own_add_never_landed(four):
    _stopped(four, rekordbox="apply", lands=False)
    _on_tidal(four, "4312")
    _ends(four, "43152", "43152", "43152")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_side_skipped_by_the_sync_that_follows_it_loses_no_place(four, skipped):
    _stopped(four, rekordbox="apply")
    _on_tidal(four, "43125")
    _skipping(skipped)
    four.right()
    _ends(four, "43152", "43152", "43152")


@pytest.mark.parametrize(
    "unread, order, since, ends",
    (("14", "634512", "243516", "635241"), ("25", "416325", "521346", "524163"), ("25", "523146", "153246", "532146")),
)
def test_nor_does_one_beside_it_that_the_finish_leaves_where_a_person_put_it(four, unread, order, since, ends):
    """Moved as well, but not surely, so not followed. The order sent has it as Tidal does, not as the stop would (R-3137)."""
    four.puts(*"12345", add=("5",))
    exited(sync())
    _reads(four, *unread)
    four.puts(*order, add=("6",))
    four.stopped_by(lands=True, add=1)
    four.right()
    _on_tidal(four, since)
    _skipping("rekordbox")
    four.right()
    _ends(four, ends, ends, ends)


def test_one_put_back_since_a_sync_that_skipped_tidal_is_said_moved_where_the_finish_skips_rekordbox(four):
    """That sync put the row where Tidal had it, so the way back is still owed there, though the order sent has it (R-3137)."""
    _stopped(four, rekordbox="apply")
    _on_tidal(four, "43125")
    _skipping("account")
    four.right()
    _on_tidal(four, "14325")
    _skipping("rekordbox")
    four.right()
    assert "".join(four.held) == "43152" and four.provider.members == ["t1", "t4", "t3", "t5", "t2"]
    assert [(one.account, one.moved) for one in four.pair().order_left.unseen] == [(("t4", "t3", "t1", "t2", "t5"), ("t1",))]
    _reads(four)
    exited(sync())
    _settled_as(four, *"14352")


def test_one_moved_since_a_second_stop_that_wrote_rekordbox_goes_where_it_was_moved(four):
    """The first stop skipped rekordbox."""
    _stopped(four)
    four.puts("2", "1", "4", "3", "5", "6", add=("6",))
    four.stopped_by(lands=True, add=1)
    four.right()
    assert "".join(four.held) == "143562"
    _on_tidal(four, "431256")
    _ends(four, "431562", "431562", "431562")


def test_the_same_where_the_first_stop_sent_moves(four):
    """The second is read beside it, and says that it wrote rekordbox."""
    _settled(four, "23154")
    four.puts("2", "1", "4", "3", "5", "6", add=("6",))
    four.stopped_by(lands=True, add=1)
    four.right()
    assert "".join(four.held) == "143562" and four.pair().stop_seen.settled
    _on_tidal(four, "235416")
    for _ in range(2):
        # HELD, until later readings agree.
        exited(sync())
        assert "".join(four.held) == "143562"
    _ends(four, "435621", "435621", "435621")


def test_one_moved_before_that_second_stop_is_not_followed_over_rekordboxs_later_order(four):
    _settled(four, "23154")
    _on_tidal(four, "23541")
    for _ in range(2):
        exited(sync())
    four.puts("1", "2", "3", "4", "5", "6", add=("6",))
    four.stopped_by(lands=True, add=1)
    four.right()
    for _ in range(4):
        assert "".join(four.held) == "123456"
        exited(sync())


def test_nor_where_that_stop_was_of_tidals_order(four):
    _settled(four, "23154")
    _on_tidal(four, "23541")
    for _ in range(2):
        exited(sync())
    four.puts("2", "1", "4", "3", "5", "6", add=("6",))
    four.stopped_by(lands=True, add=1)
    four.right()
    assert "".join(four.held) == "413562"
    for _ in range(2):
        exited(sync())
    _ends(four, "413562", "413562", "413562")


@pytest.mark.parametrize("since, ends", (("54213", "43521"), ("51423", "14352"), ("15423", "14352")))
def test_after_a_stop_among_its_moves_that_wrote_rekordbox_only_one_moved_since_is_followed(four, since, ends):
    _stopped(four, rekordbox="apply", add=99, move=2)
    _on_tidal(four, "51423")
    for _ in range(3):
        drive(["sync", "pair"])
    assert four.pair().stop_seen.settled and "".join(four.held) == "14352"
    _on_tidal(four, since)
    for _ in range(4):
        exited(sync())
    assert "".join(four.held) == ends


def test_a_move_no_settled_reading_shows_after_a_stop_among_its_moves_is_not_followed(four):
    """The half done moves may be what put 1 where it stands."""
    _stopped(four, rekordbox="apply", add=99, move=2)
    _on_tidal(four, "35412")
    exited(sync())
    assert "".join(four.held) == "14352"


@pytest.mark.parametrize("skipped", ((), ("rekordbox",)))
def test_one_moved_since_a_stop_that_wrote_rekordbox_and_rekordbox_led_is_followed_too(four, skipped):
    """Tidal's is the later order of the two, and both sides were put to 2, 1, 4, 6, 3, 5 once 1 read.

    It was put past 2, 3 and 4, so it goes behind all three, 6 with them, which that stop's order has before 3.
    """
    _reads(four, "1")
    four.provider.members.append("t6")
    four.puts("2", "1", "4", "3", "5", add=("5",))
    four.stopped_by(lands=True, add=1)
    four.right()
    assert "".join(four.held) == "214635" and four.provider.members == ["t1", "t2", "t3", "t4", "t6", "t5"]
    _on_tidal(four, "234165")
    for side in skipped:
        # What that sync left says whose place the row stands in (R-3117).
        _skipping(side)
        four.right()
    _ends(four, "246315", "246315", "246315")


def test_an_order_made_in_rekordbox_since_a_stop_that_wrote_it_leads(four):
    _stopped(four, rekordbox="apply")
    _on_tidal(four, "43125")
    four.puts("5", "4", "3", "2", "1")
    exited(sync())
    assert "".join(four.held) == "54321"


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_nor_is_that_order_undone_after_a_sync_that_skipped_a_side(four, skipped):
    """It finished the stop by rekordbox's order, made after 1 was moved."""
    _stopped(four, rekordbox="apply")
    _on_tidal(four, "43125")
    four.puts("5", "4", "3", "2", "1")
    _skipping(skipped)
    four.right()
    _ends(four, "54321", "54312", "54321")


def test_one_moved_after_a_sync_that_finished_by_rekordboxs_order_stays_as_it_did(four):
    """The order owed is then that one, never the stop's."""
    _stopped(four, rekordbox="apply")
    four.puts("5", "4", "3", "2", "1")
    _skipping("account")
    assert four.pair().order_left.leader == pair_merge.REKORDBOX
    _on_tidal(four, "43125")
    exited(sync())
    _stands(four, "54321", "54312")


@pytest.mark.parametrize("back, ends", (("14325", "14352"), ("41325", "41352")))
def test_one_put_back_since_a_sync_that_followed_it_and_skipped_tidal_goes_back(four, back, ends):
    """That sync put the row where it had been moved, so the stop's own order no longer says where it goes."""
    _stopped(four, rekordbox="apply")
    _on_tidal(four, "43215")
    _skipping("account")
    assert "".join(four.held) == "43521"
    _on_tidal(four, back)
    _ends(four, ends, ends, ends)


def test_one_put_back_the_same_after_a_stop_rekordbox_led(four):
    _reads(four, "1")
    four.provider.members.append("t6")
    four.puts("2", "1", "4", "3", "5", add=("5",))
    four.stopped_by(lands=True, add=1)
    four.right()
    _on_tidal(four, "234165")
    _skipping("account")
    assert "".join(four.held) == "246315"
    _on_tidal(four, "123465")
    _ends(four, "124635", "124635", "124635")


def test_one_put_back_exactly_where_that_stop_had_it_goes_back(four):
    """Tidal then stands as that stop left it, so nothing was moved since the stop, only since that sync."""
    _reads(four, "2")
    four.provider.members.append("t6")
    four.puts("5", "2", "4", "3", "1", add=("5",))
    four.stopped_by(lands=True, add=1)
    four.right()
    assert "".join(four.held) == "524631" and four.provider.members == ["t1", "t2", "t3", "t4", "t6", "t5"]
    _on_tidal(four, "134265")
    _skipping("account")
    assert "".join(four.held) == "546312"
    _on_tidal(four, "123465")
    _ends(four, "254631", "254631", "254631")


def test_a_track_taken_off_in_rekordbox_has_no_say_in_where_the_moved_one_goes(four):
    """2 stood before 1 there, and 4, put behind 1, was put before 2 and so before 1 on both sides."""
    _reads(four, "4")
    four.provider.members.append("t6")
    four.puts("2", "1", "4", "5", "3", add=("5",))
    four.stopped_by(lands=True, add=1)
    four.right()
    _on_tidal(four, "142365")
    four.takes_off("rekordbox", "2")
    _ends(four, "14536", "14536", "14536")


def test_one_put_back_after_a_second_stop_that_skipped_rekordbox_leaves_its_row(four):
    """That stop never wrote the row there, so nothing owes it the place it was put back from."""
    _stopped(four, rekordbox="apply")
    _on_tidal(four, "43215")
    four.puts("1", "4", "3", "5", "7", "2", add=("7",))
    four.stopped_by(lands=True, add=1, rekordbox="skip")
    four.right()
    assert "".join(four.held) == "143572"
    _on_tidal(four, "143257")
    exited(sync())
    assert "".join(four.held) == "143572"
    _reads(four)
    exited(sync())
    _settled_as(four, *"143572")


def test_one_moved_where_the_order_owed_has_no_such_place_goes_by_the_tracks_it_was_moved_past(four):
    """Put behind 1 and before 5, it goes behind 1 and 4, where rekordbox's rows have 5 before 1."""
    _stopped(four, rows="15234", tidal="3241", unread="3")
    four.puts("2", "3", "5", "1", "4", "6", add=("6",))
    four.stopped_by(lands=True, add=1)
    four.right()
    assert "".join(four.held) == "235146"
    _on_tidal(four, "241356")
    _ends(four, "251436", "251436", "251436")


def test_a_finish_of_a_stop_that_wrote_rekordbox_off_a_short_listing_places_nothing(four):
    _stopped(four, rekordbox="apply")
    _on_tidal(four, "43125")
    before = four.base()
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
    exited(sync())
    assert "".join(four.held) == "14352" and four.base() == before
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: four.provider.declared))
    _ends(four, "43152", "43152", "43152")


def test_one_whose_first_release_left_tidal_since_a_stop_that_wrote_rekordbox_is_not_followed(four):
    four.world.codes["t21"] = four.world.codes["t1"]
    four.provider.members.append("t21")
    exited(sync())
    _reads(four, "1", "21")
    four.puts("2", "1", "4", "3", "5", add=("5",))
    four.provider.members[:] = ["t1", "t4", "t3", "t2", "t21"]
    four.stopped_by(lands=True, add=1)
    four.right()
    assert "".join(four.held) == "14352"
    four.provider.members[:] = ["t4", "t3", "t21", "t2", "t5"]
    exited(sync())
    assert "".join(four.held) == "14352"


def test_a_pair_whose_tidal_order_is_no_longer_written_follows_none(four):
    _stopped(four, rekordbox="apply")
    _on_tidal(four, "43125")
    four.world.sql("UPDATE djmdPlaylist SET ParentID = 'root' WHERE ID = ?", four.rekordbox)
    exited(sync())
    assert "".join(four.held) == "14352"


def test_the_gate_says_one_moved_since_a_stop_that_wrote_rekordbox_goes_where_it_was_moved(four):
    _stopped(four, rekordbox="apply")
    _on_tidal(four, "43125")
    said = _gate(four)
    assert "rekordbox holds 1 of them where it was moved to on the account" in said
    assert "already has where it was moved to on the account" in _said(exited(sync()))


def test_and_that_the_order_finished_is_rekordboxs_where_it_led_the_stop(four):
    _reads(four, "1")
    four.provider.members.append("t6")
    four.puts("2", "1", "4", "3", "5", add=("5",))
    four.stopped_by(lands=True, add=1)
    four.right()
    _on_tidal(four, "234165")
    said = _gate(four)
    assert "order follows rekordbox's; " in said and "where it was moved to on the account" in said
    envelope = exited(sync())
    assert "order follows rekordbox)" in " ".join(one["message"] for one in envelope["warnings"])
    assert "".join(four.held) == "246315"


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


def _owed_where_rekordbox_was_put_back(pair: Twice, unread: str = "4") -> None:
    """R-3115. Synced whole as 1, 4, 2, 3, and rekordbox in that order again after a sync that skipped Tidal.

    One that skipped rekordbox then put Tidal in it but for ``unread``, whose place there is where that write left it.
    """
    pair.puts("1", "4", "2", "3")
    exited(sync())
    _reads(pair, *unread)
    pair.puts("1", "3", "2", "4")
    _on_tidal(pair, "1342")
    _skipping("account")
    pair.puts("1", "4", "2", "3")
    _skipping("rekordbox")


@pytest.mark.parametrize("again", ((), ("account",), ("rekordbox",), ("rekordbox", "account")))
def test_a_place_owed_is_held_though_rekordbox_is_back_in_the_last_whole_syncs_order(four, again):
    """The card's, with a sync that skipped Tidal: both sides were left at 3, 2, 1, 4."""
    _owed_where_rekordbox_was_put_back(four)
    assert four.provider.members == ["t1", "t2", "t3", "t4"] and _owed(four) == "423"
    four.puts("4", "1", "3", "2")
    _on_tidal(four, "3214")
    for side in again:
        _skipping(side)
        assert _owed(four) == "4"
    for _ in range(2):
        exited(sync())
        _stands(four, "4321", "3214")
    _reads(four)
    exited(sync())
    _settled_as(four, *"4321")


def test_a_place_owed_is_held_with_neither_side_changed_since(four):
    _owed_where_rekordbox_was_put_back(four)
    exited(sync())
    _stands(four, "1423", "1234")


@pytest.mark.parametrize("tidal", ("4132", "4213"))
def test_a_track_moved_on_tidal_since_its_place_was_owed_goes_where_it_was_moved(four, tidal):
    _owed_where_rekordbox_was_put_back(four)
    _on_tidal(four, tidal)
    exited(sync())
    _stands(four, tidal, tidal)


def test_a_kept_order_that_does_not_say_what_is_owed_holds_no_place(four):
    _owed_where_rekordbox_was_put_back(four)
    _forgets_what_is_owed(four)
    four.puts("4", "1", "3", "2")
    _on_tidal(four, "3214")
    exited(sync())
    _stands(four, "3214", "3214")


def test_with_every_track_read_tidals_order_leads_there_as_it_did(four):
    _owed_where_rekordbox_was_put_back(four, unread="")
    four.puts("4", "1", "3", "2")
    _on_tidal(four, "3214")
    exited(sync())
    _settled_as(four, *"3214")


def _through(pair: Twice, order: str, unread: str, *steps: tuple[str, str, str]) -> None:
    """Synced whole in ``order``, then each sync's skipped side, if any, with where a person put each side before it."""
    pair.puts(*order)
    _on_tidal(pair, order)
    exited(sync())
    _reads(pair, *unread)
    for skipped, rekordbox, tidal in steps:
        pair.puts(*rekordbox)
        if tidal:
            _on_tidal(pair, tidal)
        _skipping(skipped) if skipped else exited(sync())


@pytest.mark.parametrize(
    "order, unread, steps, ends",
    (
        # 1 put 2 past 4 on Tidal and never past 1, so 1 may not have moved.
        ("1234", "1", (("account", "3241", "2314"), ("rekordbox", "1234", ""), ("", "1324", "2143")), ("1243", "2143")),
        # Tidal's own move of 4 left 3 between the others, on another side of 2 than rekordbox has it.
        (
            "4231",
            "3",
            (("rekordbox", "2431", "2431"), ("rekordbox", "4231", ""), ("rekordbox", "4231", "4312"), ("", "4231", "")),
            ("4123", "4312"),
        ),
        # Neither 3 nor 4 stands apart from a track that reads, and one of them is held.
        ("4312", "34", (("account", "4312", "3421"), ("rekordbox", "4312", ""), ("", "4312", "3421")), ("4321", "3421")),
    ),
    ids=("another-moved-past-it", "between-two-moved", "apart-from-each-other"),
)
def test_a_place_the_kept_order_says_is_owed_is_held_there(four, order, unread, steps, ends):
    _through(four, order, unread, *steps)
    _stands(four, *ends)


@pytest.mark.parametrize(
    "order, unread, steps, tidal",
    (
        ("2314", "3", (("rekordbox", "3142", "1234"), ("rekordbox", "2314", "2134"), ("", "2314", "")), "2134"),
        (
            "3142",
            "34",
            (("account", "3412", ""), ("rekordbox", "3142", ""), ("rekordbox", "3142", "1432"), ("", "3124", "4321")),
            "4321",
        ),
        ("3412", "31", (("account", "3412", "4132"), ("rekordbox", "3412", ""), ("", "1432", "4312")), "4312"),
        ("4132", "23", (("account", "4123", "1342"), ("rekordbox", "4132", ""), ("", "4312", "2413")), "2413"),
        (
            "2143",
            "14",
            (("account", "3214", "2341"), ("rekordbox", "2143", ""), ("rekordbox", "4123", "2431"), ("", "4123", "")),
            "2431",
        ),
        ("1234", "12", (("account", "1234", "2314"), ("rekordbox", "1234", ""), ("", "1243", "3124")), "3124"),
        (
            "2413",
            "34",
            (("rekordbox", "3421", "1234"), ("rekordbox", "2413", ""), ("rekordbox", "2413", "1342"), ("", "2413", "2341")),
            "2341",
        ),
        ("1342", "34", (("rekordbox", "4321", "3421"), ("rekordbox", "1342", ""), ("", "1342", "4321")), "4321"),
        ("4231", "24", (("account", "2431", ""), ("rekordbox", "4231", "2413"), ("", "4231", "2314")), "2314"),
    ),
    ids=(
        "never-owed",
        "apart-from-one-moved-there",
        "traded-there",
        "one-of-two-moved-there",
        "rekordbox-moved-since",
        "one-alone-moved-there",
        "one-alone-moved-there-before",
        "two-traded-there-and-two-that-read",
        "two-apart-from-each-other",
    ),
)
def test_a_place_tidal_has_stands_with_rekordbox_back_in_the_last_whole_syncs_order(four, order, unread, steps, tidal):
    """Each as before R-3115."""
    _through(four, order, unread, *steps)
    _stands(four, tidal, tidal)


@pytest.mark.parametrize("side", ("account", "rekordbox"))
def test_a_place_owed_only_past_a_track_taken_off_since_is_owed_no_more(four, side):
    _through(four, "1234", "1", ("account", "1234", "2134"), ("rekordbox", "1234", ""))
    assert _owed(four) == "12"
    four.puts("3", "1", "2", "4")
    _on_tidal(four, "2143")
    four.takes_off(side, "2")
    exited(sync())
    _stands(four, "143", "143")


@pytest.mark.parametrize(
    "skipped, moved, tidal", (("rekordbox", "", "12345"), ("account", "", "12345"), ("account", "1243", "23145"))
)
def test_a_place_owed_only_past_a_row_added_since_the_last_whole_sync_holds_no_row(four, skipped, moved, tidal):
    """Nobody moved 2, and 5, put before it in rekordbox, was moved on Tidal since."""
    _through(four, "1234", "2", (skipped, "1243", moved))
    four.puts("1", "5", "2", "3", "4", add=("5",))
    _skipping("rekordbox")
    assert "2" in _owed(four)
    _on_tidal(four, tidal)
    exited(sync())
    _stands(four, tidal, tidal)
    _reads(four)
    exited(sync())
    _settled_as(four, *tidal)


@pytest.mark.parametrize(
    "order, unread, steps, tidal",
    (
        ("2431", "3", (("account", "4231", "4231"), ("rekordbox", "2431", ""), ("", "2143", "4231")), "4231"),
        (
            "4123",
            "2",
            (("rekordbox", "3241", "4231"), ("account", "3241", "1432"), ("account", "4123", ""), ("", "2134", "3142")),
            "3142",
        ),
    ),
)
def test_a_place_owed_only_past_a_track_moved_on_tidal_since_is_owed_no_more(four, order, unread, steps, tidal):
    _through(four, order, unread, *steps)
    _stands(four, tidal, tidal)


@pytest.mark.parametrize("skipped, ends", (("rekordbox", "3142"), ("account", "2314")))
def test_a_place_is_owed_there_only_where_rekordboxs_order_was_written_to_tidal(four, skipped, ends):
    """Written, it moved 3 and 4 around 2 there. Skipped, nothing was moved, and Tidal's later order stands."""
    then = (skipped, "1432", ""), ("", "1432", "2314")
    _through(four, "1432", "2", ("account", "1432", "2134"), ("rekordbox", "1342", ""), *then)
    _stands(four, ends, "2314")


# ── What a sync that skips a side says of a place the stop followed Tidal for (R-3120) ──


def _owed_then_followed(pair: Twice, *, since: str | None = None) -> None:
    """The card's: 3 owed rekordbox's place, then moved on Tidal alone, and the stop that follows it there."""
    _reads(pair, "3")
    pair.puts("1", "2", "4", "3")
    exited(sync())
    _stands(pair, "1243", "1234")
    _stopped(pair, rows="51243", tidal="3124", unread="3")
    assert "".join(pair.held) == "51243" and "3" in _owed(pair)
    if since:
        _on_tidal(pair, since)


@pytest.mark.parametrize("skips", (("rekordbox",), ("account",), ("rekordbox", "rekordbox"), ("rekordbox", "account")))
def test_a_skipped_side_after_a_stop_that_followed_tidals_place_loses_it_not(four, skips):
    """The first is the card's: both sides ended 4, 3, 1, 2, 5."""
    _owed_then_followed(four, since="34125")
    for side in skips:
        _skipping(side)
        assert _owed(four) == ""
        four.right()
    _ends(four, "34125", "34125", "34125")


def test_nor_where_tidal_is_reordered_again_after_it(four):
    _owed_then_followed(four, since="34125")
    _skipping("rekordbox")
    _on_tidal(four, "43125")
    _ends(four, "43125", "43125", "43125")


def test_nor_where_another_row_and_a_second_stop_come_between(four):
    """The second owes Tidal no order, so the order it kept is what says whose place 3 stands in."""
    _owed_then_followed(four, since="34125")
    _stops_again(four, *"512436")
    assert _owed(four) == ""
    _on_tidal(four, "314256")
    _skipping("rekordbox")
    _ends(four, "314256", "314256", "314256")


@pytest.mark.parametrize("skipped", (None, "rekordbox", "account"))
def test_nor_where_it_is_put_back_on_tidal_since(four, skipped):
    """The stop took Tidal's place for it, so Tidal's stands wherever it is moved after."""
    _owed_then_followed(four, since="21345")
    if skipped:
        _skipping(skipped)
        assert _owed(four) == ""
        four.right()
    _ends(four, "21345", "21345", "21345")


@pytest.mark.parametrize("hidden", ("2", "3"))
def test_nor_where_tidal_is_served_short_between(four, hidden):
    _owed_then_followed(four, since="34125")
    _short_of(four, hidden, skips_rekordbox=True)
    assert "3" not in _owed(four)
    _ends(four, "34125", "34125", "34125")


@pytest.mark.parametrize("by", ("skipped", "stopped"))
def test_nor_where_a_sync_finishes_that_stopped_order_and_leaves_rekordbox(four, by):
    """With nothing moved on Tidal since the stop, its order is finished, and 3 stands where that one put it."""
    _owed_then_followed(four)
    if by == "skipped":
        _skipping("rekordbox")
        four.right()
        now, then = "35124", "34512"
    else:
        _stops_again(four, *"512436")
        now, then = "312456", "341256"
    assert "".join(one[1:] for one in four.provider.members) == now
    assert "3" not in _owed(four)
    _on_tidal(four, then)
    _skipping("rekordbox")
    _ends(four, then, then, then)


@pytest.mark.parametrize("skipped", (None, "rekordbox", "account"))
def test_a_place_the_stop_left_out_is_owed_still(four, skipped):
    """2 was moved on Tidal beside it, so that stop followed nothing for 3, and it stays behind every other."""
    _reads(four, "3")
    four.puts("1", "2", "4", "3")
    exited(sync())
    _stopped(four, rows="51243", tidal="2134", unread="3")
    _on_tidal(four, "24135")
    if skipped:
        _skipping(skipped)
        assert "3" in _owed(four)
        four.right()
    _ends(four, "24153", "24135", "24153")


@pytest.mark.parametrize("skipped", (None, "rekordbox", "account"))
def test_a_stop_rekordboxs_order_led_followed_nothing(four, skipped):
    _reads(four, "3")
    four.puts("1", "2", "4", "3")
    exited(sync())
    _stopped(four, rows="52143", tidal="1234", unread="3")
    assert four.pair().order_left.leader == pair_merge.REKORDBOX
    _on_tidal(four, "25134")
    if skipped:
        _skipping(skipped)
        assert _owed(four) == "3"
        four.right()
    _ends(four, "25143", "25134", "25143")


@pytest.mark.parametrize("skipped", ("rekordbox", "account"))
def test_a_place_rekordbox_gave_it_after_it_took_tidals_is_owed(four, skipped):
    """What the later sync kept says so, and the stop's own order is not read over it."""
    _owed_then_followed(four, since="34125")
    _skipping("account")
    assert "".join(four.held) == "34125"
    four.puts("4", "1", "2", "5", "3")
    _skipping(skipped)
    assert "3" in _owed(four)
    _on_tidal(four, "21345")
    _ends(four, "21453", "21345", "21453")


@pytest.mark.parametrize("skipped", (None, "rekordbox", "account"))
def test_a_row_whose_release_was_swapped_since_that_stop_is_owed_its_place_still(four, skipped):
    """The one that stop followed has gone, and where another stands on Tidal is nobody's move."""
    _owed_then_followed(four)
    _reads(four, "3", "31")
    four.world.codes["t31"] = four.world.codes["t3"]
    four.provider.members[:] = ["t31", "t4", "t1", "t2", "t5"]
    if skipped:
        _skipping(skipped)
        assert _owed(four) == "3"
        four.right()
    exited(sync())
    assert "".join(four.held) == "41253"


@pytest.mark.parametrize("skipped", (None, "rekordbox", "account"))
def test_a_row_of_two_releases_stands_where_the_first_does_after_that_stop(four, skipped):
    four.world.codes["t31"] = four.world.codes["t3"]
    four.provider.members.append("t31")
    exited(sync())
    _reads(four, "3", "31")
    four.puts("1", "2", "4", "3")
    exited(sync())
    four.puts("5", "1", "2", "4", "3", add=("5",))
    four.provider.members[:] = ["t3", "t1", "t2", "t4", "t31"]
    four.stopped_by(lands=True, rekordbox="skip", add=1)
    four.right()
    four.provider.members[:] = ["t3", "t4", "t1", "t2", "t5", "t31"]
    if skipped:
        _skipping(skipped)
        assert "3" not in _owed(four)
        four.right()
    exited(sync())
    assert "".join(four.held) == "34125"


@pytest.mark.parametrize("sent, owed", ((0, "4"), (1, "34")))
def test_only_a_stop_that_sent_no_move_is_read_as_one_that_followed_tidal(sent, owed):
    """Asked of the rule itself: no script found stops so after a move, where Tidal's order led."""
    at = datetime(2026, 12, 1, tzinfo=UTC)
    stop = pair_stopped.StoppedWrite(
        run_id="run", account_id="pl", at=at, start=tuple("3124"), target=tuple("3124"), leader=pair_merge.ACCOUNT,
        rekordbox=(), written=False, links={}, moving_at=at if sent else None, sent=sent, moves_recorded=True,
        row_order=("3",),
    )
    left = pairs.OrderLeft(tuple("3124"), tuple("1243"), pair_merge.ACCOUNT, at.isoformat(), owed=("3", "4"))
    said = pair_plan._says_owed(
        SimpleNamespace(order_left=left), stop, None, listed=tuple("3412"), unread={"3"}, whole=True, finishing=False, alias=str, as_key=str
    )
    assert "".join(said.owed) == owed


# ── a row beside it, added by the sync that stopped before its first move (R-3132) ──


def _stopped_adding(pair: Twice, rows: str = "432561", *, rekordbox: str = "skip", new: str = "6") -> None:
    """5 last on Tidal by a skipped sync, then more put beside it and a sync that adds them and moves nothing."""
    _added_behind(pair, "43251")
    pair.puts(*rows, add=tuple(new))
    _stops_before_a_move(pair, rekordbox=rekordbox)
    pair.right()
    # Before the add, so it says nothing of it.
    assert _owed(pair) == "5"
    assert pair.provider.members[:5] == ["t4", "t3", "t2", "t1", "t5"]


@pytest.mark.parametrize("rekordbox", ("skip", "apply"))
@pytest.mark.parametrize("rows, new", (("432561", "6"), ("4325671", "67")))
def test_each_row_a_stopped_sync_added_beside_it_stays_before_it(four, rekordbox, rows, new):
    """The card's: both sides were put to 4, 3, 2, 1, 5, 6."""
    _stopped_adding(four, rows, rekordbox=rekordbox, new=new)
    _ends(four, rows, rows, rows)


def test_the_stopped_run_continued_ends_so_too(four):
    _added_behind(four, "43251")
    four.puts(*"432561", add=("6",))
    with four.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        run_id = failed(gated(rekordbox="skip"))["run_id"]
    four.right()
    exited(four.again("continued", run_id))
    _ends(four, "432561", "432561", "432561")


@pytest.mark.parametrize("tidal, ends", (("432165", "432165"), ("543216", "543261")))
def test_one_of_the_two_moved_on_tidal_since_keeps_tidals_place(four, tidal, ends):
    """Two that traded places are neither moved, which of them was being a guess."""
    _stopped_adding(four)
    _on_tidal(four, tidal)
    _ends(four, ends, ends, ends)


@pytest.mark.parametrize("skipped", (("account",), ("rekordbox",), ("account", "rekordbox")))
def test_a_side_skipped_after_that_stop_forgets_neither(four, skipped):
    _stopped_adding(four)
    for side in skipped:
        _skipping(side)
    _ends(four, "432561", "432561", "432561")


def test_a_second_stop_adding_another_forgets_none(four):
    _stopped_adding(four)
    four.puts(*"4325671", add=("7",))
    _stops_before_a_move(four)
    four.right()
    _ends(four, "4325671", "4325671", "4325671")


@pytest.mark.parametrize("new, last", (("", "5"), ("6", "6")))
def test_one_taken_off_tidal_and_put_back_last_past_a_skipped_sync_since_keeps_tidals_place(four, new, last):
    """The skipped sync kept an order without it, so the stop's word on it is over."""
    _added_behind(four, "43251")
    if new:
        four.puts(*"432561", add=(new,))
    _stops_before_a_move(four, rekordbox="apply")
    if new:
        _on_tidal(four, "543216")
    four.right()
    four.takes_off("account", last)
    _skipping("rekordbox")
    four.provider.members.append(f"t{last}")
    ends = "543216" if new else "43215"
    _ends(four, ends, ends, ends)


@pytest.mark.parametrize("tidal", ("425136", "154236"))
def test_one_the_stopped_syncs_own_order_put_behind_one_stays_behind(four, tidal):
    """Tidal's order led it and had 3 before 1, the track 6 followed in rekordbox, so 6 was owed no place before 3."""
    _added_behind(four, "42513", tidal="4213", unread="13")
    four.puts(*"425163", add=("6",))
    _on_tidal(four, "42315")
    _stops_before_a_move(four)
    _on_tidal(four, tidal)
    _ends(four, tidal, tidal, tidal)


def test_known_wrong_beside_one_a_person_added_on_tidal_the_first_goes_behind_it(four):
    """6 was listed there when that sync began, so is none of its own. With no stop both end 4, 3, 2, 5, 1, 6."""
    _added_behind(four, "43251")
    four.provider.members.append("t6")
    four.puts(*"432561", add=("6",))
    _stops_before_a_move(four)
    four.right()
    _ends(four, "432156", "432156", "432156")


@pytest.mark.parametrize("stopped", (True, False))
def test_known_wrong_beside_one_a_person_added_on_tidal_that_does_not_read_either(four, stopped):
    """6 was listed before the first was added, and no stop makes it that sync's own. Read, both end 4, 3, 2, 5, 1, 6."""
    _reads(four, "1", "6")
    _on_tidal(four, "4321")
    exited(sync())
    four.provider.members.append("t6")
    four.puts(*"432561", add=("5", "6"))
    _skipping("rekordbox")
    if stopped:
        _stops_before_a_move(four)
        four.right()
    _ends(four, "432156", "432156", "432156")


@pytest.mark.parametrize("stopped", (True, False))
def test_known_wrong_beside_one_moved_on_tidal_since_the_first_goes_behind_it(four, stopped):
    """6 stands between it and 1 in rekordbox. With every track read both end 6, 4, 3, 2, 5, 1."""
    if stopped:
        _stopped_adding(four)
    else:
        _added_behind(four, "432561")
    _on_tidal(four, "643215")
    _ends(four, "643215", "643215", "643215")


def test_a_row_the_stopped_sync_added_and_taken_off_since_stays_off(four):
    _stopped_adding(four, rekordbox="apply")
    four.takes_off("account", "6")
    _ends(four, "43251", "43251", "43251")


# ── and where the track it was put before reads again by then (R-3133) ───────


def _reads_again(pair: Twice, ends: str) -> None:
    """Every track reads, and a sync leaves both sides so, as does the one after."""
    _reads(pair)
    exited(sync())
    _settled_as(pair, *ends)


def test_a_row_a_skipped_sync_added_last_goes_before_it_once_it_reads(four):
    """The card's: both sides were put to 4, 3, 2, 1, 6."""
    _added_behind(four)
    _reads_again(four, "43261")


@pytest.mark.parametrize("again", (("rekordbox",), ("account",), ("account", "account"), ("account", "rekordbox")))
def test_more_skipped_syncs_once_it_reads_forget_no_place(four, again):
    _added_behind(four)
    _reads(four)
    for side in again:
        _skipping(side)
        assert "".join(four.held) == "43261"
        # OWED UNTIL TIDAL HAS IT, as while it did not read.
        assert _owed(four) == ("6" if side == "account" else "")
    _reads_again(four, "43261")


def test_nor_does_one_between_while_it_did_not_read(four):
    _added_behind(four)
    _skipping("account")
    _reads_again(four, "43261")


@pytest.mark.parametrize("rows", ("34621", "34261"))
@pytest.mark.parametrize("still", ("1", "2"))
def test_of_two_that_did_not_read_one_that_does_now_is_passed_too(four, rows, still):
    _added_behind(four, rows, tidal="3421", unread="21")
    _reads(four, still)
    _ends(four, rows, rows, rows)


@pytest.mark.parametrize("rows, ends", (("432561", "432561"), ("432615", "432615"), ("436215", "436215")))
def test_each_of_two_rows_added_so_goes_where_it_was_put_once_it_reads(four, rows, ends):
    _reads(four, "1")
    _on_tidal(four, "4321")
    exited(sync())
    four.puts(*rows, add=("5", "6"))
    _skipping("rekordbox")
    _reads_again(four, ends)


@pytest.mark.parametrize("still", ("1", "8"))
def test_it_passes_a_track_with_no_row_once_either_reads(four, still):
    _reads(four, "1", "8")
    _on_tidal(four, "4321")
    four.provider.members.append("t8")
    exited(sync())
    four.puts("4", "3", "2", "6", "1", add=("6",))
    _skipping("rekordbox")
    _reads(four, still)
    exited(sync())
    assert four.provider.members == ["t4", "t3", "t2", "t6", "t1", "t8"]


@pytest.mark.parametrize("still, said", (("1", True), ("8", False)))
def test_the_gate_names_only_a_track_the_row_was_put_just_before(four, still, said):
    """6 passes 8, which rekordbox has no row for, on its way to 1, and nobody put it before 8."""
    _reads(four, "1", "8")
    _on_tidal(four, "4321")
    four.provider.members.insert(3, "t8")
    exited(sync())
    four.puts("4", "3", "2", "6", "1", add=("6",))
    _skipping("rekordbox")
    _reads(four, still)
    assert (BEHIND in _gate(four)) is said


def test_the_gate_names_no_track_the_row_passes_with_another_between_in_rekordbox(four):
    """6 goes before 2, which reads again, and 1 stands behind 2 in rekordbox."""
    _reads(four, "1", "2")
    _on_tidal(four, "4312")
    exited(sync())
    four.puts("4", "3", "6", "2", "1", add=("6",))
    _skipping("rekordbox")
    _reads(four, "1")
    assert BEHIND not in _gate(four)


def test_a_row_put_before_one_whose_place_a_person_gave_goes_before_it_once_it_reads(four):
    """Tidal still has 4 first there, where R-3114 holds it behind 1 as rekordbox does."""
    _reads(four, "4")
    _on_tidal(four, "4321")
    exited(sync())
    four.puts(*"3214")
    exited(sync())
    assert four.provider.members == [f"t{one}" for one in "4321"]
    four.puts(*"32164", add=("6",))
    _skipping("rekordbox")
    _reads_again(four, "32164")


def test_a_row_the_add_left_last_carries_no_held_track_past_another(four):
    """4 keeps its side of 3, which the last whole sync held, wherever 6 stands."""
    _reads(four, "3", "4")
    _on_tidal(four, "3421")
    exited(sync())
    four.puts(*"2413")
    exited(sync())
    four.puts(*"26413", add=("6",))
    _short_of(four, "4", skips_rekordbox=True)
    # The add that sync made, last there.
    four.provider.members.append("t6")
    four.right()
    _reads_again(four, "24163")


def test_two_rows_each_put_before_one_that_reads_again_go_before_their_own(four):
    """5 stood behind 2 when it was put there, so nobody moved it behind since."""
    _reads(four, "1", "2")
    _on_tidal(four, "4321")
    exited(sync())
    four.puts(*"436251", add=("5", "6"))
    _skipping("rekordbox")
    _reads_again(four, "436251")


@pytest.mark.parametrize("tidal", ("43621", "64321", "46321"))
def test_one_moved_on_tidal_since_keeps_tidals_place_once_the_other_reads(four, tidal):
    _added_behind(four)
    _on_tidal(four, tidal)
    _reads_again(four, tidal)


@pytest.mark.parametrize("tidal", ("14326", "43126", "41326", "43261"))
def test_the_one_that_reads_again_moved_on_tidal_since_keeps_tidals_place(four, tidal):
    _added_behind(four)
    _on_tidal(four, tidal)
    _reads_again(four, tidal)


@pytest.mark.parametrize("tidal, ends", (("34216", "34261"), ("32146", "32146")))
def test_another_moved_on_tidal_since_leads_beside_one_that_reads_again(four, tidal, ends):
    """In the second 4 was put between the two, by a person, so Tidal's place for all three stands."""
    _added_behind(four)
    _on_tidal(four, tidal)
    _reads_again(four, ends)


def test_one_that_read_all_along_moved_between_since_is_not_passed(four):
    """Rekordbox has 3 just behind 6, and 3 was put just before it on Tidal since."""
    _reads(four, "1")
    _on_tidal(four, "3421")
    exited(sync())
    four.puts("4", "2", "6", "3", "1", add=("6",))
    _on_tidal(four, "4321")
    _skipping("rekordbox")
    assert four.provider.members == ["t4", "t3", "t2", "t1", "t6"] and _owed(four) == "6"
    _on_tidal(four, "42136")
    _reads_again(four, "42136")


def test_an_order_made_in_rekordbox_since_leads_beside_one_that_reads_again(four):
    _added_behind(four)
    four.puts("6", "4", "3", "2", "1")
    _reads_again(four, "64321")


def test_a_row_a_person_added_on_tidal_too_keeps_its_place_once_the_other_reads(four):
    _reads(four, "1")
    _on_tidal(four, "4321")
    exited(sync())
    four.provider.members.append("t6")
    four.puts("4", "3", "2", "6", "1", add=("6",))
    _skipping("rekordbox")
    _reads_again(four, "43216")


def test_a_kept_order_that_does_not_say_what_is_owed_leaves_it_as_it_did(four):
    _added_behind(four)
    _forgets_what_is_owed(four)
    _reads_again(four, "43216")


def test_the_gate_says_nothing_of_a_track_not_read_where_all_read(four):
    _added_behind(four)
    _reads(four)
    code, asked = drive(["sync", "pair"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    assert BEHIND not in str(asked)
    done = exited(sync())
    assert BEHIND not in str(done)
    assert [(one["side"], one["action"]) for one in done["data"]["items"]] == [("account", "order")]


def test_nor_says_it_of_one_not_read_that_the_row_does_not_pass(four):
    """1 reads again and goes behind 6, while 2, not read, was ahead of 6 all along."""
    _added_behind(four, "34261", tidal="3421", unread="21")
    _reads(four, "2")
    assert BEHIND not in _gate(four)
    _ends(four, "34261", "34261", "34261")


def test_a_row_a_sync_served_the_whole_list_adds_goes_where_it_was_put(four):
    """Every track reads, so that sync writes Tidal the order itself."""
    _on_tidal(four, "4321")
    exited(sync())
    four.puts("4", "3", "2", "6", "1", add=("6",))
    _skipping("rekordbox")
    assert four.provider.members == ["t4", "t3", "t2", "t6", "t1"]
    _reads_again(four, "43261")


@pytest.mark.parametrize("absent", ("1", "3"))
def test_and_so_does_one_a_sync_served_a_short_list_added_last(four, absent):
    """Every track read all along, and both sides were put to 4, 3, 2, 1, 6."""
    _on_tidal(four, "4321")
    exited(sync())
    four.puts("4", "3", "2", "6", "1", add=("6",))
    four.provider.members.remove(f"t{absent}")
    with four.monkeypatch.context() as short:
        short.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
        _skipping("rekordbox")
    assert four.provider.members[-1] == "t6" and "6" in _owed(four)
    _on_tidal_again(four, "43216", absent)
    _reads_again(four, "43261")


def _on_tidal_again(pair: Twice, order: str, absent: str) -> None:
    """Tidal lists the track it had left out, where it stood."""
    pair.provider.members.append(f"t{absent}")
    _on_tidal(pair, order)


@pytest.mark.parametrize("unread", ("", "1"))
@pytest.mark.parametrize("rekordbox", ("skip", "apply"))
def test_a_stop_of_that_order_before_its_first_move_forgets_no_place(four, rekordbox, unread):
    """Whether the track reads after the stop or not."""
    _added_behind(four)
    _reads(four)
    _stops_before_a_move(four, rekordbox=rekordbox)
    four.right()
    _reads(four, *unread)
    exited(sync())
    _stands(four, "43261", "43261")
    _reads_again(four, "43261")


@pytest.mark.parametrize("unread", ("", "1"))
def test_a_stop_among_the_moves_of_that_order_is_finished(four, unread):
    _added_behind(four)
    _reads(four)
    four.stopped_by(lands=True, move=1)
    four.right()
    _reads(four, *unread)
    # The first may have read an old list, so it only waits.
    exited(sync())
    exited(sync())
    _stands(four, "43261", "43261")
    _reads_again(four, "43261")


@pytest.mark.parametrize("absent", ("1", "4"))
@pytest.mark.parametrize("skips_rekordbox", (False, True))
@pytest.mark.parametrize("tidal, ends", (("43216", "43261"), ("34216", "34261")))
def test_a_list_served_short_once_it_reads_forgets_no_place(four, tidal, ends, skips_rekordbox, absent):
    """Short of another track, that sync put 6 behind 1 in rekordbox, and nothing said it was owed after."""
    _added_behind(four)
    _reads(four)
    _on_tidal(four, tidal)
    _short_of(four, absent, skips_rekordbox=skips_rekordbox)
    assert "".join(four.held).index("6") < "".join(four.held).index("1")
    assert "6" in _owed(four)
    _on_tidal(four, tidal)
    _reads_again(four, ends)


@pytest.mark.parametrize("absent", ("1", "2", "3", "4"))
@pytest.mark.parametrize("skips_rekordbox", (False, True))
def test_a_list_served_short_takes_no_row_out_and_sends_tidal_nothing(four, skips_rekordbox, absent):
    """Beside a row owed its place, as beside none: only the order rekordbox is given is another."""
    _added_behind(four)
    _reads(four)
    _on_tidal(four, "34216")
    listed = [one for one in four.provider.members if one != f"t{absent}"]
    four.provider.members[:] = listed
    with four.monkeypatch.context() as short:
        short.setattr(LivePlaylist, "num_tracks", property(lambda one: len(four.provider.members) + 1))
        _skipping("rekordbox") if skips_rekordbox else exited(sync())
    assert sorted(four.held) == ["1", "2", "3", "4", "6"]
    assert four.provider.members == listed


@pytest.mark.parametrize("why, held", (("a person's", "43216"), ("moved", "64321"), ("reordered", "63421")))
def test_a_list_served_short_places_no_other_row(four, why, held):
    """A row a person added on Tidal, one moved there since and an order made in rekordbox since end as they did."""
    if why == "a person's":
        _reads(four, "1")
        _on_tidal(four, "4321")
        exited(sync())
        four.provider.members.append("t6")
        four.puts("4", "3", "2", "6", "1", add=("6",))
        _skipping("rekordbox")
    else:
        _added_behind(four)
        if why == "moved":
            _on_tidal(four, "36421")
        else:
            four.puts("6", "3", "4", "2", "1")
    _reads(four)
    four.right()
    _short_of(four, "3", skips_rekordbox=False)
    assert "".join(four.held) == held


@pytest.mark.parametrize("since", ("43216", "14326", "43162"))
@pytest.mark.parametrize("again", ((), ("account",), ("rekordbox",)))
def test_a_row_put_behind_it_in_rekordbox_since_stays_behind_once_it_reads(four, since, again):
    """Tidal was reordered too, so its order leads, and both sides have 6 behind 1: neither is put to 2, 6, 1."""
    _added_behind(four)
    _reads(four)
    four.puts(*since)
    _on_tidal(four, "34216")
    for side in again:
        _skipping(side)
    _reads_again(four, "34216")


def test_of_two_rows_added_so_one_put_behind_it_since_is_not_brought_back(four):
    _reads(four, "1")
    _on_tidal(four, "4321")
    exited(sync())
    four.puts(*"432561", add=("5", "6"))
    _skipping("rekordbox")
    _reads(four)
    four.puts(*"432516")
    _on_tidal(four, "342156")
    _reads_again(four, "342156")


@pytest.mark.parametrize("unread", ("", "1"))
def test_a_row_taken_off_tidal_and_put_back_last_there_goes_before_it(four, unread):
    """Tidal lists the same as before, so the row reads as never moved, whether the other reads or not."""
    _added_behind(four)
    _reads(four, *unread)
    four.right()
    four.takes_off("account", "6")
    four.provider.members.append("t6")
    exited(sync())
    _stands(four, "43261", "43261")
    _reads_again(four, "43261")


def _short_whole(pair: Twice, absent: str) -> None:
    """A whole sync served without this track, though Tidal counted it."""
    _short_of(pair, absent, skips_rekordbox=False)


@pytest.mark.parametrize("again", ((), ("rekordbox",), ("account",)))
@pytest.mark.parametrize("tidal", ("32146", "42136", "43126"))
def test_a_place_a_short_list_gave_the_row_itself_moves_nothing(four, tidal, again):
    """Without 6 that sync put it behind 1 in rekordbox, ahead of the one moved there, which no person did."""
    _added_behind(four)
    _reads(four)
    four.puts(*"43216")
    _on_tidal(four, tidal)
    _short_whole(four, "6")
    for side in again:
        _skipping(side)
    _reads_again(four, tidal)


@pytest.mark.parametrize("absent", ("5", "6"))
def test_two_rows_added_together_are_not_parted_by_a_short_list_without_one(four, absent):
    """Both end where they did, and never one before 1 and one behind it."""
    _reads(four, "1")
    _on_tidal(four, "4321")
    exited(sync())
    four.puts(*"432651", add=("5", "6"))
    _skipping("rekordbox")
    _reads(four)
    four.right()
    _short_whole(four, absent)
    exited(sync())
    assert "".join(four.held) == "432165"


def test_a_row_taken_off_in_rekordbox_since_comes_back_where_tidal_has_it(four):
    """As before: no sync recorded it on both sides, so Tidal's is an addition."""
    _added_behind(four)
    _reads(four)
    four.right()
    four.takes_off("rekordbox", "6")
    _on_tidal(four, "34216")
    _reads_again(four, "34216")


# ── and one that sync then moved up its list (R-3130) ────────────────────────


def _moved_behind(
    pair: Twice, rows: str = "46132", *, tidal: str = "4132", left: str = "41632", unread: str = "1"
) -> None:
    """Synced in this order, then rows put in rekordbox and a sync that skips it, which adds them and leaves Tidal so."""
    _reads(pair, *unread)
    _on_tidal(pair, tidal)
    exited(sync())
    pair.puts(*rows, add=tuple(one for one in rows if one not in tidal))
    _skipping("rekordbox")
    assert pair.provider.members == [f"t{one}" for one in left]


@pytest.mark.parametrize("again", ((), ("rekordbox",), ("account",), ("account", "account"), ("account", "rekordbox")))
def test_a_row_a_skipped_sync_added_and_moved_up_stays_before_it(four, again):
    """The card's: both sides were put to 4, 1, 6, 3, 2."""
    _moved_behind(four)
    assert _owed(four) == "6"
    for side in again:
        _skipping(side)
        assert _owed(four) == ("6" if side == "account" else "")
    _ends(four, "46132", "46132", "46132")


@pytest.mark.parametrize("rows, left", (("461532", "416532"), ("465132", "416532"), ("461325", "416325")))
def test_each_of_two_rows_added_and_moved_up_stays_where_it_was_put(four, rows, left):
    _moved_behind(four, rows, left=left)
    _ends(four, rows, rows, rows)


@pytest.mark.parametrize(
    "rows, left", (("46132", "41362"), ("41632", "41362"), ("465132", "413652"), ("416532", "413652"))
)
def test_a_row_moved_up_before_or_between_two_that_do_not_read_stays_there(four, rows, left):
    _moved_behind(four, rows, left=left, unread="13")
    _ends(four, rows, rows, rows)


@pytest.mark.parametrize("tidal", ("41362", "64132", "41326", "46132"))
def test_one_moved_up_so_and_moved_on_tidal_since_keeps_tidals_place(four, tidal):
    _moved_behind(four)
    _on_tidal(four, tidal)
    _ends(four, tidal, tidal, tidal)


@pytest.mark.parametrize("tidal", ("14632", "46312", "46321"))
def test_the_one_that_does_not_read_moved_on_tidal_since_is_followed_beside_one_moved_up(four, tidal):
    _moved_behind(four)
    _on_tidal(four, tidal)
    _ends(four, tidal, tidal, tidal)


@pytest.mark.parametrize(
    "tidal, ends", (("43162", "43612"), ("34162", "34612"), ("41623", "46123"), ("41632", "46132"))
)
def test_another_moved_on_tidal_since_leads_and_one_moved_up_stays_before(four, tidal, ends):
    """3 passed it on the way up the list, which is no move of 6."""
    _moved_behind(four)
    _on_tidal(four, tidal)
    _ends(four, ends, ends, ends)


def test_one_of_two_moved_up_so_moved_on_tidal_since_takes_no_place_from_the_other(four):
    """6 was put first there, past 1, which is no move of 1: 5 still goes before it."""
    _moved_behind(four, "465132", left="416532")
    _on_tidal(four, "641532")
    _ends(four, "645132", "645132", "645132")


def test_of_two_moved_up_so_that_traded_places_on_tidal_neither_is_moved(four):
    _moved_behind(four, "465132", left="416532")
    _on_tidal(four, "415632")
    _ends(four, "415632", "415632", "415632")


def test_one_moved_up_so_moved_and_put_back_past_a_skipped_sync_keeps_tidals_place(four):
    _moved_behind(four)
    _on_tidal(four, "41362")
    _skipping("account")
    assert _owed(four) == ""
    _on_tidal(four, "41632")
    _ends(four, "41632", "41632", "41632")


@pytest.mark.parametrize("skips_rekordbox", (True, False))
def test_a_list_served_short_between_leaves_one_moved_up_behind_it(four, skips_rekordbox):
    """What the short sync could not place it cannot say nobody moved, so Tidal's place stands from there on."""
    _moved_behind(four)
    _short_of(four, "2", skips_rekordbox=skips_rekordbox)
    assert "6" not in _owed(four)
    _ends(four, "41632", "41632", "41632")


@pytest.mark.parametrize("rekordbox", ("skip", "apply"))
@pytest.mark.parametrize("tidal, ends", (("41632", "46132"), ("64132", "64132"), ("14632", "14632")))
def test_a_stop_before_its_first_move_forgets_no_place_of_one_moved_up(four, rekordbox, tidal, ends):
    _moved_behind(four)
    _stops_before_a_move(four, rekordbox=rekordbox)
    four.right()
    _on_tidal(four, tidal)
    _ends(four, ends, ends, ends)


@pytest.mark.parametrize("skipped", ((), ("account",), ("rekordbox",)))
@pytest.mark.parametrize("rekordbox", ("skip", "apply"))
@pytest.mark.parametrize("rows", ("465132", "456132"))
def test_one_moved_up_and_one_a_stop_added_beside_it_since_both_stay_before_it(four, rows, rekordbox, skipped):
    """R-3132's stop, which added 5 last on Tidal and sent it no move, beside a row that is not last there."""
    _moved_behind(four)
    four.puts(*rows, add=("5",))
    _stops_before_a_move(four, rekordbox=rekordbox)
    four.right()
    for side in skipped:
        _skipping(side)
    _ends(four, rows, rows, rows)


@pytest.mark.parametrize("tidal, ends", (("41632", "46132"), ("34162", "34612"), ("64132", "64132"), ("14632", "14632")))
def test_one_moved_up_goes_before_one_that_reads_by_then_too(four, tidal, ends):
    """R-3133, of a row that is not last on Tidal."""
    _moved_behind(four)
    _on_tidal(four, tidal)
    _reads(four)
    _ends(four, ends, ends, ends)


@pytest.mark.parametrize(
    "rows, synced, left, tidal",
    (("4567132", "4132", "4156732", "4561732"), ("4325671", "4321", "4321567", "4325617")),
)
def test_one_that_reads_by_then_put_among_rows_added_so_stays_there(four, rows, synced, left, tidal):
    """1 was put before 7 on Tidal while it did not read, and 7 is not put before it again."""
    _moved_behind(four, rows, tidal=synced, left=left)
    _on_tidal(four, tidal)
    _reads(four)
    _ends(four, tidal, tidal, tidal)


def test_one_moved_up_and_one_a_stop_added_before_another_that_does_not_read_both_stay(four):
    """R-3132, of a row beside no other: 6 went up behind 1, and the stop added 5 last, behind 2."""
    _moved_behind(four, unread="12")
    four.puts(*"461352", add=("5",))
    _stops_before_a_move(four)
    four.right()
    assert [one[1:] for one in four.provider.members] == [*"416325"]
    _ends(four, "461352", "461352", "461352")


def test_the_gate_says_tidals_order_puts_it_behind_one_moved_up(four):
    _moved_behind(four)
    assert BEHIND in _gate(four)
    assert BEHIND in _said(exited(sync()))
    assert BEHIND not in _said(exited(sync()))


@pytest.mark.parametrize(
    "unread, rows, synced, left, tidal",
    (("4", "135642", "1342", "134562", "135462"), ("1", "432561", "4321", "432156", "432516")),
)
def test_the_one_that_does_not_read_put_between_two_rows_added_so_stays_there(four, unread, rows, synced, left, tidal):
    """Up the list and last on it: the row behind it there was put before it again."""
    _moved_behind(four, rows, tidal=synced, left=left, unread=unread)
    _on_tidal(four, tidal)
    _ends(four, tidal, tidal, tidal)


def test_the_one_that_does_not_read_moved_past_a_row_added_in_its_place_stays_there(four):
    """5 was added before 4 and is owed nothing: put last there, and 1 behind 3, 1 is where a person put it."""
    _moved_behind(four, "254613", tidal="2413", left="254136", unread="13")
    assert _owed(four) == "6"
    _on_tidal(four, "243165")
    _ends(four, "243165", "243165", "243165")


def test_a_row_added_so_passes_one_that_does_not_read_and_none_moved_there_since(four):
    """2 was put between 5 and 6 there: 5 still goes before 1, and 6 stays behind 2."""
    _moved_behind(four, "342561", tidal="3421", left="342156", unread="12")
    _on_tidal(four, "341526")
    _ends(four, "345126", "345126", "345126")


@pytest.mark.parametrize("skips_rekordbox", (True, False))
def test_a_list_served_short_between_forgets_no_move_of_the_one_that_does_not_read(four, skips_rekordbox):
    """1 was put between 6 and 5 there, and the short sync kept it as standing so: 5 was put before it again."""
    _moved_behind(four, "465132", left="416532")
    _on_tidal(four, "461532")
    _short_of(four, "2", skips_rekordbox=skips_rekordbox)
    _ends(four, "461532", "461532", "461532")


@pytest.mark.parametrize("skips_rekordbox", (True, False))
@pytest.mark.parametrize(
    "synced, rows, left, seen, short, then",
    (
        ("4132", "46132", "41632", "46321", "4", "41632"),
        ("4321", "43261", "43216", "41632", "3", "41632"),
        ("4132", "465132", "416532", "461532", "3", "461532"),
    ),
    ids=("moved_and_put_back", "after_the_row_moved", "between_two_rows"),
)
def test_a_list_served_short_leaves_tidals_place_for_the_one_a_person_moved(
    four, synced, rows, left, seen, short, then, skips_rekordbox
):
    _moved_behind(four, rows, tidal=synced, left=left)
    _on_tidal(four, seen)
    _short_of(four, short, skips_rekordbox=skips_rekordbox)
    _on_tidal(four, then)
    _ends(four, then, then, then)


@pytest.mark.parametrize(
    "rows, left, tidal, ends",
    (
        ("43261", "43216", "42163", "42163"),
        ("432561", "432156", "432165", "432165"),
        ("432561", "432156", "432516", "432561"),
    ),
    ids=("another_put_last", "two_traded", "put_between_them"),
)
def test_past_a_list_served_short_only_a_row_still_last_on_tidal_goes_before_it(four, rows, left, tidal, ends):
    """In doubt who moved what, R-3081's rule alone is asked, which reads no move of 1 between the two."""
    _moved_behind(four, rows, tidal="4321", left=left)
    _short_of(four, "2", skips_rekordbox=True)
    _on_tidal(four, tidal)
    _ends(four, ends, ends, ends)


def test_a_list_served_short_keeps_no_place_for_a_row_last_on_tidal_only_since(four):
    _moved_behind(four, "43612", tidal="4312", left="43162")
    _on_tidal(four, "42316")
    _short_of(four, "4", skips_rekordbox=True)
    assert "6" not in _owed(four)
    _ends(four, "42316", "42316", "42316")


@pytest.mark.parametrize(
    "unread, synced, rows, left, tidal, then",
    (("1", "4321", "43251", "43215", "43251", "432561"), ("2", "4312", "43152", "43125", "43152", "431562")),
)
def test_a_row_added_after_the_one_that_does_not_read_was_moved_stays_before_it(
    four, unread, synced, rows, left, tidal, then
):
    """It was moved past the row added before, and never past this one."""
    _moved_behind(four, rows, tidal=synced, left=left, unread=unread)
    _on_tidal(four, tidal)
    four.puts(*then, add=("6",))
    _skipping("rekordbox")
    _ends(four, then, then, then)


@pytest.mark.parametrize("skips_rekordbox", (True, False))
def test_a_place_guessed_for_the_one_that_does_not_read_moves_no_row_behind_it(four, skips_rekordbox):
    """Not listed, 1 was kept behind 2, which a person had moved to the head: no move of 1."""
    _added_behind(four)
    _on_tidal(four, "24316")
    _short_of(four, "1", skips_rekordbox=skips_rekordbox)
    _ends(four, "24361", "24361", "24361")


@pytest.mark.parametrize(
    "unread, rows, synced, left, tidal, ends",
    (("24", "31524", "3124", "31245", "31425", "31452"), ("12", "43621", "4321", "43216", "43126", "43162")),
)
def test_two_that_do_not_read_traded_on_tidal_since_hold_no_row_behind_them(
    four, unread, rows, synced, left, tidal, ends
):
    """Neither passed the row, so it stays before the one it was put before, whichever of the two was moved."""
    _moved_behind(four, rows, tidal=synced, left=left, unread=unread)
    _on_tidal(four, tidal)
    _ends(four, ends, ends, ends)
