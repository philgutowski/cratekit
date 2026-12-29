"""R-3131: a row a sync adds stays just before the unread track it was put before, on both sides. D1 applies."""

from __future__ import annotations

import json

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import sync
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import LANDS, WAYS
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_order_since import (
    _on_tidal,
    _paired_at_the_root,
    _skipping,
    _stops_before_a_move,
)
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_first import Hand
from tests.test_sync_pair_unread_place import _ends, _gate, _moved_behind, _reads, _said, _stands


def _tidal(pair: Twice) -> str:
    return "".join(one[1:] for one in pair.provider.members)


def _put_in(pair: Twice, rows: str = "43261", *, tidal: str = "4321", unread: str = "1") -> None:
    """Both sides synced in this order, then rows added in rekordbox, which no sync has read."""
    _reads(pair, *unread)
    _on_tidal(pair, tidal)
    exited(sync())
    _stands(pair, tidal, tidal)
    pair.puts(*rows, add=tuple(one for one in rows if one not in tidal))


@pytest.mark.parametrize(
    "rows, after",
    (("43261", ("64321", "24136", "43612", "46321")), ("34261", ("63421", "24136", "34612"))),
    ids=("tidal-leads", "rekordbox-leads"),
)
def test_a_row_moved_on_tidal_once_a_sync_added_it_moves_alone(four, rows, after):
    """The card's: 6 to the head took 1 along behind it, and 1 and then 2 moved left 1 last."""
    _put_in(four, rows)
    exited(sync())
    _stands(four, rows, rows)
    for tidal in after:
        _on_tidal(four, tidal)
        _ends(four, tidal, tidal, tidal)
        _reads(four, "1")


@pytest.mark.parametrize("tidal", ("14326", "41326", "43126"))
def test_the_unread_track_moved_on_tidal_is_followed(four, tidal):
    _put_in(four)
    exited(sync())
    _on_tidal(four, tidal)
    _ends(four, tidal, tidal, tidal)


@pytest.mark.parametrize(
    "unread, tidal, rows",
    (
        ("1", "4321", "432561"),
        ("1", "4312", "436512"),
        ("1", "1432", "61432"),
        ("21", "4321", "43261"),
        ("21", "4321", "43621"),
        ("21", "4321", "435261"),
    ),
)
def test_every_row_put_before_one_that_does_not_read_is_there_on_both_sides(four, unread, tidal, rows):
    _put_in(four, rows, tidal=tidal, unread=unread)
    exited(sync())
    _ends(four, rows, rows, rows)


def test_it_goes_before_it_where_rekordbox_moved_the_unread_track_at_an_earlier_sync(four):
    """Tidal is still owed 1's place from then, though rekordbox has put it back."""
    _put_in(four, "4312")
    exited(sync())
    _stands(four, "4312", "4321")
    four.puts("4", "3", "2", "6", "1", add=("6",))
    exited(sync())
    _ends(four, "43261", "43261", "43261")


def test_a_row_with_no_track_on_tidal_between_them_ends_nothing(four):
    _put_in(four)
    four.world.sql("UPDATE djmdContent SET ISRC = '' WHERE ID = '8'")
    four.world.account.catalog.pop("8", None)
    four.world.account.reasons["8"] = "none"
    four.puts("4", "3", "2", "6", "8", "1", add=("8",))
    exited(sync())
    assert "".join(four.held) == "432681" and _tidal(four) == "43261"


def test_a_track_a_person_added_on_tidal_since_stays_behind_it(four):
    _put_in(four)
    four.provider.members.append("t5")
    _ends(four, "432615", "432615", "432615")


def test_a_row_put_behind_it_stays_behind(four):
    _put_in(four, "43216")
    assert ADDS not in _gate(four)
    exited(sync())
    assert four.provider.moves == []
    _ends(four, "43216", "43216", "43216")


def test_a_sync_that_skips_rekordbox_adds_it_last_as_it_did(four):
    """R-3081's ground: the next whole sync puts it there."""
    _put_in(four)
    _skipping("rekordbox")
    assert _tidal(four) == "43216" and four.provider.moves == []
    _ends(four, "43261", "43261", "43261")


def test_one_that_skips_rekordbox_is_given_the_rest_of_the_order(four):
    _put_in(four, "34261")
    _skipping("rekordbox")
    assert _tidal(four) == "34216"


def test_after_a_sync_that_skipped_tidal_it_goes_there_too(four):
    _put_in(four)
    _skipping("account")
    assert _tidal(four) == "4321"
    _ends(four, "43261", "43261", "43261")


def test_a_pair_whose_tidal_order_is_never_written_is_added_last_as_it_was(world):
    rekordbox, account_id = _paired_at_the_root(world)
    world.unreadable = {"t3"}
    world.rekordbox_add(rekordbox, "4")
    _reordered(world, rekordbox, "1", "2", "4", "3")
    exited(sync())
    assert world.account.playlists[account_id] == ["t1", "t2", "t3", "t4"]


ADDS = "the account's order puts a row a sync adds there before the one it stands just before in rekordbox"


def test_the_gate_says_so(four):
    _put_in(four)
    assert ADDS in _gate(four)
    assert ADDS in _said(exited(sync()))
    assert ADDS not in _said(exited(sync()))


@pytest.mark.parametrize(
    "rows, since", (("43261", ""), ("34261", ""), ("43261", "64321"), ("43261", "14326"), ("43261", "46321"))
)
def test_a_stop_before_its_first_move_forgets_no_place(four, rows, since):
    """Finished as stopped it would send nothing, the tracks that read standing right."""
    _put_in(four, rows)
    _stops_before_a_move(four, rekordbox="apply")
    assert "".join(four.held) == rows and _tidal(four) == "43216"
    four.right()
    ends = since or rows
    if since:
        _on_tidal(four, since)
    _ends(four, ends, ends, ends)


def test_nor_two_of_them(four):
    _put_in(four)
    _stops_before_a_move(four, rekordbox="apply")
    four.puts("4", "3", "2", "5", "6", "1", add=("5",))
    _stops_before_a_move(four, rekordbox="apply")
    assert _tidal(four) == "432165"
    four.right()
    _ends(four, "432561", "432561", "432561")


@pytest.mark.parametrize("rows, then", (("61432", "651432"), ("43261", "432651")))
def test_a_row_put_in_after_such_a_stop_just_behind_the_one_it_left_stands_there_too(four, rows, then):
    """Tidal's list had 5 behind 1, or both of them, which the next move there took along."""
    _put_in(four, rows, tidal=rows.replace("6", ""))
    _stops_before_a_move(four, rekordbox="apply")
    four.right()
    four.puts(*then, add=("5",))
    exited(sync())
    _stands(four, then, then)


def test_a_track_that_reads_moved_on_tidal_after_such_a_stop_leads(four):
    _put_in(four)
    _stops_before_a_move(four, rekordbox="apply")
    _on_tidal(four, "34216")
    _ends(four, "34261", "34261", "34261")


def test_one_that_reads_moved_on_tidal_after_a_stop_at_the_add_leads_too(four):
    """Rekordbox led the stopped order, which its reorder on Tidal ends."""
    _put_in(four, "34261")
    four.stopped_by(lands=True, add=1)
    four.right()
    _on_tidal(four, "24316")
    _ends(four, "24361", "24361", "24361")


@pytest.mark.parametrize("rows", ("43261", "34261"), ids=("tidal-leads", "rekordbox-leads"))
def test_unless_the_row_was_moved_in_rekordbox_since_too(four, rows):
    """Tidal's order leads, which has 6 last, and rekordbox no longer has it just before 1."""
    _put_in(four, rows)
    four.stopped_by(lands=True, add=1)
    four.right()
    four.puts(*("6" + rows.replace("6", "")))
    _on_tidal(four, "24316")
    _ends(four, "24316", "24316", "24316")


@LANDS
@WAYS
def test_a_stop_at_the_add_forgets_no_place(four, lands, way):
    _put_in(four)
    run_id = four.stopped_by(lands=lands, add=1)
    four.right()
    exited(four.again(way, run_id))
    _ends(four, "43261", "43261", "43261")


@WAYS
@pytest.mark.parametrize("move", (1, 2, 3))
@pytest.mark.parametrize("rows", ("43261", "34261"), ids=("tidal-leads", "rekordbox-leads"))
def test_a_stop_among_its_moves_is_finished(four, rows, move, way):
    """Where only the unread track is left to pass, the finish says so too."""
    _put_in(four, rows)
    run_id = four.stopped_by(lands=True, move=move)
    four.right()
    four.again(way, run_id)
    _ends(four, rows, rows, rows)


@pytest.mark.parametrize(
    "stop, lands",
    (({"add": 1}, True), ({"add": 1}, False), ({"move": 1}, True)),
    ids=("at-the-add", "at-the-add-lost", "at-a-move"),
)
@pytest.mark.parametrize("rows", ("43261", "34261"), ids=("tidal-leads", "rekordbox-leads"))
@pytest.mark.parametrize("since", ("head", "among", "behind"))
def test_a_row_moved_in_rekordbox_after_a_stop_takes_no_unread_track_along(four, rows, since, stop, lands):
    """The stopped order has 1 just behind 6: finished so, 1 went wherever 6 did and the next move there took it."""
    _put_in(four, rows)
    four.stopped_by(lands=lands, **stop)
    four.right()
    a, b, c = rows[:3]
    ends = {"head": f"6{a}{b}{c}1", "among": f"{a}6{b}{c}1", "behind": f"{a}{b}{c}16"}[since]
    four.puts(*ends)
    exited(sync())
    if "move" in stop:
        # Its first reading after a move with no answer writes nothing.
        exited(sync())
    _stands(four, ends, ends)
    tidal = "2" + ends.replace("2", "")
    _on_tidal(four, tidal)
    _ends(four, tidal, tidal, tidal)


@pytest.mark.parametrize(
    "rows, moved, tidal",
    (
        ("34261", "63421", "26341"),
        ("34261", "36421", "64213"),
        ("43261", "64321", "43216"),
        ("342651", "653421", "265341"),
        ("342651", "534261", "253461"),
    ),
)
def test_a_row_moved_in_rekordbox_once_added_takes_no_unread_track_along(four, rows, moved, tidal):
    """With no stop: 1 stood behind 6 on Tidal, whose order followed rekordbox's with 1 still behind it."""
    _put_in(four, rows, tidal=rows.translate({ord("5"): None, ord("6"): None}))
    exited(sync())
    four.puts(*moved)
    exited(sync())
    _stands(four, moved, moved)
    _on_tidal(four, tidal)
    _ends(four, tidal, tidal, tidal)


def test_a_row_put_back_behind_it_in_rekordbox_goes_behind_it_on_tidal_too(four):
    """No track that reads moved, and unsent 1 followed 2 at 2's next move there."""
    _put_in(four, "34261", tidal="3421")
    exited(sync())
    four.puts(*"34216")
    exited(sync())
    _stands(four, "34216", "34216")
    _on_tidal(four, "23416")
    _ends(four, "23416", "23416", "23416")


def test_unless_tidal_was_reordered_since_too(four):
    _put_in(four, "34261", tidal="3421")
    exited(sync())
    sent = len(four.provider.moves)
    four.puts(*"34216")
    _on_tidal(four, "23461")
    exited(sync())
    assert _tidal(four) == "23461" and len(four.provider.moves) == sent


def test_nor_where_the_sync_between_skipped_tidal(four):
    """The order a person gave Tidal's list stands as they left it."""
    _put_in(four, "34261", tidal="3421")
    exited(sync())
    four.puts(*"34216")
    _skipping("account")
    _on_tidal(four, "61342")
    exited(sync())
    assert _tidal(four) == "61342"


def test_nor_once_a_sync_since_has_read_it_there(four):
    """The snapshot of that sync keeps which row an order of ours put there."""
    _put_in(four)
    exited(sync())
    _on_tidal(four, "34261")
    exited(sync())
    four.puts(*"63421")
    exited(sync())
    _stands(four, "63421", "63421")


def test_nor_one_a_sync_put_there_after_another_skipped_rekordbox(four):
    _put_in(four)
    _skipping("rekordbox")
    exited(sync())
    _stands(four, "43261", "43261")
    four.puts(*"64321")
    exited(sync())
    _stands(four, "64321", "64321")


@pytest.mark.parametrize("on_tidal", (True, False), ids=("on-tidal", "in-rekordbox"))
@pytest.mark.parametrize("moved", ("64132", "41362", "41326"))
def test_nor_one_a_skipped_sync_moved_up_its_list_once_a_whole_one_put_it_there(four, moved, on_tidal):
    """R-3130's rule puts 6 before 1 on both sides, and a move of 6 after that moves it alone."""
    _moved_behind(four)
    _ends(four, "46132", "46132", "46132")
    _reads(four, "1")
    if on_tidal:
        _on_tidal(four, moved)
    else:
        four.puts(*moved)
    exited(sync())
    _stands(four, moved, moved)
    _on_tidal(four, then := "2" + moved.replace("2", ""))
    _ends(four, then, then, then)


def test_the_word_kept_of_it_ends_with_what_it_says(four):
    def kept() -> tuple[str, ...]:
        return pairs.PairStore(four.world.cfg).get(four.account_id).put_before

    _put_in(four, "435261")
    exited(sync())
    assert kept() == ("t6",)
    four.puts(*"643521")
    exited(sync())
    assert kept() == ()


def test_a_word_of_it_that_is_no_list_of_tracks_refuses(four):
    _put_in(four)
    exited(sync())
    store = pairs.PairStore(four.world.cfg)
    document = json.loads(store.path.read_text())
    kept = document["pairs"][four.account_id]
    assert kept["put_before"] == ["t6"]
    for wrong in ("t6", [6]):
        kept["put_before"] = wrong
        store.path.write_text(json.dumps(document))
        with pytest.raises(CratekitError) as refused:
            store.get(four.account_id)
        assert refused.value.cause.reason == "sync-pair-store-unusable"


def test_one_it_always_stood_behind_still_takes_it_along(four):
    """R-1264's rule, as on a pair no sync of ours put a row before it on."""
    _put_in(four, "3421", tidal="3421")
    four.puts(*"2341")
    exited(sync())
    _stands(four, "2341", "2134")


def test_where_another_was_moved_past_it_the_unread_track_stays_behind_the_one_it_followed(four):
    """R-1264's rule: 2 stood still, and 3 was moved to just before 1."""
    _put_in(four, "3421", tidal="3421")
    four.puts(*"4231")
    exited(sync())
    _stands(four, "4231", "4213")


@pytest.mark.parametrize("moved, tidal", (("13426", "34261"), ("32641", "32614")), ids=("the-unread-track", "another"))
def test_nor_does_it_leave_a_row_a_sync_put_before_it_that_stood_still(four, moved, tidal):
    """6 was not moved, so 1 stays behind it on Tidal, as behind a row that always stood there."""
    _put_in(four, "34261", tidal="3421")
    exited(sync())
    four.puts(*moved)
    exited(sync())
    _stands(four, moved, tidal)


def test_a_finish_moves_no_unread_track_ahead_for_another_with_no_row(four):
    """Round two: 1 went to the head of Tidal's list, though no row was added or moved after the stop."""
    four.world.unreadable = {"t1", "t21"}
    _on_tidal(four, "2314")
    exited(sync())
    four.provider.members.append("t21")
    exited(sync())
    four.puts(*"4231")
    _stops_before_a_move(four, rekordbox="apply")
    four.right()
    exited(sync())
    assert "".join(four.held) == "4231" and four.provider.members == ["t4", "t21", "t2", "t3", "t1"]


@pytest.mark.parametrize("rows", ("342561", "342651", "3426"), ids=("before-both", "between", "1-taken-out"))
def test_a_change_beside_it_after_a_stop_keeps_it_before(four, rows):
    _put_in(four, "34261")
    four.stopped_by(lands=True, move=1)
    four.right()
    if "5" in rows:
        four.puts(*rows, add=("5",))
    else:
        four.takes_off("rekordbox", "1")
    exited(sync())
    stands = _tidal(four)
    assert stands.index("6") < (stands + "1").index("1")


def test_a_first_sync_puts_it_there_too(world):
    hand = Hand(world, "43261", "4321")
    hand.unread("1")
    hand.syncs()
    hand.stands("43261", "43261")
    hand.lists("64321")
    hand.syncs()
    hand.stands("64321", "64321")
