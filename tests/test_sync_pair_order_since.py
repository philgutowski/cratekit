"""R-3038: an order a person made leads the next sync though one since the snapshot skipped a side. D1 applies."""

from __future__ import annotations

import json

import pytest

from cratekit.core.cause import CratekitError
from cratekit.modules.outbound import pairs, tidal_account
from cratekit.sync import pair_cli, pair_merge, pair_model, pair_plan
from tests._sync_builders import exited, failed
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import sync as gated
from tests.test_sync_pair_discover import LivePlaylist, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_hidden_stop import _drops
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_two_stops import Twice
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414


def _on_tidal(pair: Twice, order: str) -> None:
    pair.right()
    assert sorted(pair.provider.members) == sorted(f"t{one}" for one in order)
    pair.provider.members[:] = [f"t{one}" for one in order]


@pytest.fixture
def three(pair) -> Twice:
    """The pair synced whole as 1, 2, 3."""
    pair.puts("1", "2", "3", add=("3",))
    exited(sync())
    assert list(pair.base()) == ["t1", "t2", "t3"]
    return pair


def _reorders(pair: Twice, side: str, order: str) -> None:
    pair.puts(*order) if side == "rekordbox" else _on_tidal(pair, order)


def _skipping(side: str) -> None:
    exited(gated(**{side: "skip"}))


SIDES = ("rekordbox", "account")


@pytest.mark.parametrize("last", ("321", "213", "123"))
@pytest.mark.parametrize("then", SIDES)
@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("first", SIDES)
def test_the_order_made_last_leads_whichever_side_the_sync_between_skipped(three, first, skipped, then, last):
    _reorders(three, first, "132")
    _skipping(skipped)
    before = "".join(three.held if then == "rekordbox" else [one[1:] for one in three.provider.members])
    # THE SIDE THE SYNC NEVER GAVE THE FIRST ORDER still stands as 1, 2, 3, which is no change of it.
    assert (before == "123") is (then == skipped != first)
    _reorders(three, then, last)
    three.right()
    exited(sync())
    _settled_as(three, *(last if last != before else "132"))


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("first", SIDES)
@pytest.mark.parametrize("times", (1, 3))
def test_an_order_owed_to_the_skipped_side_is_still_owed(three, first, skipped, times):
    _reorders(three, first, "132")
    for _ in range(times):
        three.right()
        _skipping(skipped)
    three.right()
    exited(sync())
    _settled_as(three, "1", "3", "2")


@pytest.mark.parametrize("skipped", SIDES)
def test_both_sides_reordered_since_a_skip_the_account_leads(three, skipped):
    three.puts("1", "3", "2")
    _skipping(skipped)
    three.puts("3", "2", "1")
    _on_tidal(three, "213")
    exited(sync())
    _settled_as(three, "2", "1", "3")


@pytest.mark.parametrize("side", SIDES)
def test_with_no_skip_the_order_made_last_leads(three, side):
    _reorders(three, "rekordbox", "132")
    exited(sync())
    _reorders(three, side, "321")
    three.right()
    exited(sync())
    _settled_as(three, "3", "2", "1")


def _stops_before_a_move(pair: Twice, *, rekordbox: str = "skip") -> None:
    """The connection dropped as its order began, its add landed, rekordbox skipped unless said."""
    with pair.monkeypatch.context() as dropped:
        dropped.setattr(tidal_account.TidalAccount, "order_tracks", _drops)
        failed(gated(rekordbox=rekordbox))


def _the_first_wrote_a_new_order(pair: Twice) -> None:
    pair.provider.members.append("t5")
    pair.puts("2", "3", "1", add=("3",))
    pair.stopped_by(lands=True, add=1)


@pytest.mark.parametrize("last", ("51234", "14253"))
def test_a_tidal_order_after_two_stops_leads_though_the_snapshots_own_tracks_kept_theirs(pair, last):
    """The second moves only 4, which the last stop alone knows it added."""
    _the_first_wrote_a_new_order(pair)
    pair.puts("2", "4", "3", "1", "5", add=("4",))
    _stops_before_a_move(pair)
    assert pair.held == ["2", "4", "3", "1", "5"]
    _on_tidal(pair, last)
    exited(sync())
    _settled_as(pair, *last)


def test_one_stop_alone_and_a_tidal_order_since_leads(pair):
    _the_first_wrote_a_new_order(pair)
    _on_tidal(pair, "5123")
    exited(sync())
    exited(sync())
    _settled_as(pair, *"5123")


def test_one_stop_alone_that_skipped_rekordbox_is_judged_by_the_snapshot_as_it_was(pair):
    """What it costs is filed (docs/restart/r3038.md): the Tidal order is undone. A fix of that changes this."""
    pair.puts("2", "3", "1", add=("3",))
    _stops_before_a_move(pair)
    _on_tidal(pair, "132")
    exited(sync())
    _settled_as(pair, "2", "3", "1")


# ── what is kept, and when it is not ─────────────────────────────────────────


def _left(pair: Twice) -> tuple[str, str, str] | None:
    kept = pair.pair().order_left
    return kept and ("".join(one[1:] for one in kept.account), "".join(kept.rekordbox), kept.leader)


def test_what_each_side_was_left_in_is_kept_until_a_whole_sync(three):
    three.puts("1", "3", "2")
    _skipping("account")
    assert _left(three) == ("123", "132", "rekordbox")
    three.right()
    _skipping("rekordbox")
    assert _left(three) == ("132", "132", "rekordbox")
    _on_tidal(three, "321")
    _skipping("rekordbox")
    assert _left(three) == ("321", "132", "account")
    base = three.pair()
    assert [one[1:] for one in base.account] == ["1", "2", "3"], "a skipped sync moved the bases"
    assert [one.content_id for one in base.rekordbox] == ["1", "2", "3"]
    exited(sync())
    assert _left(three) is None
    _settled_as(three, "3", "2", "1")


def test_no_skip_keeps_no_order(pair):
    pair.puts("1", "3", "2", add=("3",))
    pair.stopped_by(lands=True, add=1)
    assert _left(pair) is None
    pair.right()
    exited(sync())
    assert _left(pair) is None


def test_an_order_a_stopped_write_put_in_rekordbox_is_not_read_as_a_persons(three):
    """It wrote Tidal's order there and stopped at its add, no order owed, so its own record says none."""
    three.puts("1", "3", "2")
    _skipping("rekordbox")
    _on_tidal(three, "213")
    three.puts("1", "3", "4", "2", add=("4",))
    three.stopped_by(lands=False, add=1)
    assert three.held == ["2", "1", "3", "4"]
    _on_tidal(three, "132")
    exited(sync())
    _settled_as(three, "1", "3", "4", "2")


@pytest.mark.parametrize("lands", (True, False))
def test_a_stop_after_the_skipped_sync_is_what_a_later_tidal_order_is_judged_by(three, lands):
    """4, which that stop asked for, is all the person moved, so what the skipped sync left says nothing of it."""
    three.puts("1", "3", "2")
    _skipping("rekordbox")
    three.provider.members.append("t5")
    three.puts("2", "4", "3", "1", add=("4",))
    three.stopped_by(lands=lands, add=1)
    _on_tidal(three, "51432" if lands else "5132")
    exited(sync())
    exited(sync())
    assert [one for one in three.held if one != "4"] == ["5", "1", "3", "2"]
    assert three.provider.members == [f"t{one}" for one in three.held]


@pytest.mark.parametrize("last", ("1432", "1423"))
def test_only_the_track_the_last_stop_added_moved_on_tidal_leads(three, last):
    """Neither the skipped sync's order nor the snapshot's knows 4, and each stands as one of them had it."""
    three.puts("1", "3", "2")
    _skipping("rekordbox")
    three.puts("2", "4", "3", "1", add=("4",))
    _stops_before_a_move(three)
    _on_tidal(three, last)
    exited(sync())
    _settled_as(three, *last)


def test_rekordbox_put_back_to_where_a_stop_had_it_leads_after_a_sync_reordered_it(three):
    """That sync finished the stopped order in rekordbox, its Tidal side skipped."""
    _on_tidal(three, "132")
    three.puts("1", "4", "2", "3", add=("4",))
    _stops_before_a_move(three)
    three.right()
    _skipping("account")
    assert three.held == ["1", "4", "3", "2"]
    three.right()
    three.puts("1", "4", "2", "3")
    exited(sync())
    _settled_as(three, "1", "4", "2", "3")


@pytest.mark.parametrize("side, last", (("account", "13524"), ("rekordbox", "34251"), ("both", "13524")))
def test_a_sync_that_skipped_tidal_after_a_stop_is_what_a_later_order_is_judged_by(pair, side, last):
    """That sync ends no stop, and 1, 3, 5, 2, 4 is an order the stopped one's moves would have passed."""
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    _on_tidal(pair, "1324")
    pair.puts("3", "4", "2", "5", "1", add=("5",))
    pair.stopped_by(lands=True, rekordbox="skip", add=1)
    _on_tidal(pair, "25143")
    _skipping("account")
    assert pair.held == list("25143")
    if side != "account":
        pair.puts(*(last if side == "rekordbox" else "35241"))
    if side != "rekordbox":
        _on_tidal(pair, last)
    pair.right()
    exited(sync())
    _settled_as(pair, *last)


@pytest.mark.parametrize("skipped", SIDES)
def test_a_whole_sync_over_two_sides_put_back_ends_what_a_skipped_one_kept(three, skipped):
    """Both stand as the snapshot says again, so nothing but the kept order is left to record."""
    _on_tidal(three, "132")
    _skipping(skipped)
    _on_tidal(three, "123")
    three.puts("1", "2", "3")
    exited(sync())
    assert _left(three) is None
    three.puts("3", "2", "1")
    exited(sync())
    _settled_as(three, "3", "2", "1")


def _a_stop_then_a_tidal_order_a_skipped_sync_took(pair: Twice, *, skipped: str = "account") -> None:
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    pair.puts("1", "2", "4", "3")
    _stops_before_a_move(pair, rekordbox="apply")
    _on_tidal(pair, "2134")
    _skipping(skipped)
    pair.right()


@pytest.mark.parametrize("skipped", SIDES)
@pytest.mark.parametrize("off", SIDES)
def test_a_stopped_order_a_later_sync_moved_past_never_comes_back(pair, skipped, off):
    """2 taken off leaves the rest standing on Tidal as the stopped write began."""
    _a_stop_then_a_tidal_order_a_skipped_sync_took(pair, skipped=skipped)
    pair.takes_off(off, "2")
    if off == "rekordbox":
        _skipping("rekordbox")
        pair.right()
    exited(sync())
    _settled_as(pair, "1", "3", "4")


def test_tidal_put_back_to_where_a_stopped_order_began_leads(pair):
    _a_stop_then_a_tidal_order_a_skipped_sync_took(pair)
    _on_tidal(pair, "1234")
    _skipping("account")
    pair.right()
    exited(sync())
    _settled_as(pair, "1", "2", "3", "4")


def test_the_warning_of_a_stop_a_later_sync_moved_past_says_the_side_that_leads(pair):
    _a_stop_then_a_tidal_order_a_skipped_sync_took(pair)
    pair.puts("4", "3", "2", "1")
    said = " ".join(one["message"] for one in exited(sync())["warnings"])
    assert pair.held == ["4", "3", "2", "1"]
    assert "each side's order is read against the one that sync left it in; order follows rekordbox" in said
    assert "so the account's order leads" not in said


@pytest.mark.parametrize("skipped", SIDES)
def test_a_track_unread_at_the_skipped_sync_and_moved_since_leads(three, skipped):
    three.puts("1", "3", "2")
    three.world.unreadable = {"t3"}
    _skipping(skipped)
    three.world.unreadable = set()
    assert _left(three)[0] == "123"
    _on_tidal(three, "312")
    exited(sync())
    _settled_as(three, "3", "1", "2")


@pytest.mark.parametrize("skipped", SIDES)
def test_a_track_withheld_at_the_skipped_sync_and_moved_since_leads(three, monkeypatch, skipped):
    """An add beside it is what that sync has to write, no order going to a list served short."""
    if skipped == "rekordbox":
        three.puts("1", "3", "2", "4", add=("4",))
    else:
        three.puts("1", "3", "2")
        three.provider.members.append("t4")
    three.provider.members.remove("t3")
    with monkeypatch.context() as patched:
        patched.setattr(LivePlaylist, "num_tracks", property(lambda one: len(three.provider.members) + 1))
        _skipping(skipped)
    assert _left(three)[0] == "1234"
    assert three.provider.members == ["t1", "t2", "t4"]
    three.provider.members[:] = ["t3", "t1", "t2", "t4"]
    exited(sync())
    _settled_as(three, "3", "1", "2", "4")


def _said_moved(pair: Twice) -> list[tuple[str, str, str]]:
    """Each order a track not read was last known in, those tracks, and which of them had been moved."""
    return [
        tuple("".join(one[1:] for one in said) for said in (unseen.account, unseen.tracks, unseen.moved))
        for unseen in pair.pair().order_left.unseen
    ]


@pytest.fixture
def four(pair) -> Twice:
    """The pair synced whole as 1, 2, 3, 4."""
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    return pair


def _served_short(pair: Twice, hidden: str, track: str = "3"):
    """Track 3 listed with no title and artist, or not listed though counted, until undone."""
    if hidden == "unread":
        pair.world.unreadable = {f"t{track}"}
    else:
        pair.provider.members.remove(f"t{track}")
        pair.monkeypatch.setattr(
            LivePlaylist, "num_tracks", property(lambda one: len(pair.provider.members) + 1)
        )


def _served_whole(pair: Twice, order: str) -> None:
    pair.world.unreadable = set()
    pair.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: pair.provider.declared))
    pair.provider.members[:] = [f"t{one}" for one in order]


@pytest.mark.parametrize("track, moved, ends", (("3", "3124", "3214"), ("4", "4123", "4213"), ("3", "1243", "2143")))
def test_a_move_of_a_track_unread_at_the_skipped_sync_leads_once_it_reads(four, track, moved, ends):
    """Made before that sync, whose own order went to Tidal around it."""
    _served_short(four, "unread", track)
    four.puts("2", "1", "3", "4")
    _on_tidal(four, moved)
    _skipping("rekordbox")
    assert _said_moved(four) == [("1234", track, track)]
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, *ends)


@pytest.mark.parametrize("hidden", ("unread", "withheld"))
def test_a_move_of_a_track_not_read_at_two_skipped_syncs_leads(four, hidden):
    _served_short(four, hidden)
    four.provider.members[:] = ["t2", "t1", "t3", "t4"] if hidden == "unread" else ["t2", "t1", "t4"]
    _skipping("account")
    # LISTED BESIDE THE REST IT IS KNOWN UNMOVED; not listed, nothing says so.
    assert _said_moved(four) == ([] if hidden == "unread" else [("1234", "3", "")])
    four.puts("4", "1", "2", "3")
    _skipping("account")
    _served_whole(four, "3214")
    exited(sync())
    _settled_as(four, "3", "2", "1", "4")


def test_a_track_unread_and_never_moved_is_no_change_of_tidals_once_it_reads(four):
    _served_short(four, "unread")
    _on_tidal(four, "2134")
    _skipping("account")
    four.puts("4", "1", "2", "3")
    _skipping("account")
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "4", "1", "2", "3")


def test_a_kept_order_says_an_unread_track_moved_before_the_next_skipped_sync(four):
    four.puts("2", "1", "3", "4")
    _skipping("rekordbox")
    assert _left(four)[0] == "2134"
    _served_short(four, "unread")
    _on_tidal(four, "3214")
    _skipping("rekordbox")
    assert _said_moved(four) == [("2134", "3", "3")]
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "3", "2", "1", "4")


def test_the_order_from_before_a_skipped_sync_served_again_is_not_brought_into_rekordbox(three):
    three.puts("1", "3", "2")
    _skipping("rekordbox")
    three.provider.old = ["t1", "t2", "t3"]
    assert pair_cli.LEFT_OUT in {one["code"] for one in exited(sync())["warnings"]}
    assert three.held == ["1", "3", "2"]
    three.right()
    exited(sync())
    _settled_as(three, "1", "3", "2")


def test_a_pair_whose_tidal_order_is_never_written_is_read_as_it_was(world, monkeypatch):
    """R-1414 and R-1415 are its own: after a Tidal reorder, Tidal still leads over a later one in rekordbox."""
    rekordbox, account_id = _paired_at_the_root(world)
    world.account.playlists[account_id][:] = ["t1", "t3", "t2"]
    exited(gated(rekordbox="skip"))
    _reordered(world, rekordbox, "3", "2", "1")
    exited(sync())
    assert world.held(rekordbox) == ["1", "3", "2"]


def _paired_at_the_root(world) -> tuple[str, str]:
    rekordbox = world.playlist("Opener", "1", "2", "3")
    exited(sync())
    account_id = world.titled("Playlists Opener")
    assert world.account.playlists[account_id] == ["t1", "t2", "t3"]
    return rekordbox, account_id


def test_a_kept_order_reads_back_and_one_that_is_not_one_refuses(three):
    three.puts("1", "3", "2")
    _skipping("rekordbox")
    kept = three.pair().order_left
    store = pairs.PairStore(three.world.cfg)
    document = json.loads(store.path.read_text())
    held = document["pairs"][three.account_id]
    assert kept is not None and held["order_left"] == kept.to_json()
    for field, wrong in (("account", ["t1", ""]), ("rekordbox", "132"), ("leader", "both"), ("at", ""), ("finishing", 1)):
        said = {**held, "order_left": {**kept.to_json(), field: wrong}}
        store.path.write_text(json.dumps({**document, "pairs": {three.account_id: said}}))
        with pytest.raises(CratekitError) as refused:
            store.get(three.account_id)
        assert refused.value.cause.reason == "sync-pair-store-unusable"
    unseen = {"account": ["t1", "t2", "t3"], "tracks": ["t1", "t3"], "moved": ["t3"]}
    for wrong in (unseen, [unseen["tracks"]], [{**unseen, "account": ["t1"]}], [{**unseen, "tracks": ["t1"]}],
                  [{**unseen, "moved": [3]}], [{"account": ["t1"], "tracks": ["t1"]}]):
        said = {**held, "order_left": {**kept.to_json(), "unseen": wrong}}
        store.path.write_text(json.dumps({**document, "pairs": {three.account_id: said}}))
        with pytest.raises(CratekitError) as refused:
            store.get(three.account_id)
        assert refused.value.cause.reason == "sync-pair-store-unusable"
    said = {**held, "order_left": {**kept.to_json(), "unseen": [unseen]}}
    store.path.write_text(json.dumps({**document, "pairs": {three.account_id: said}}))
    assert three.pair().order_left.unseen == (pairs.Unseen(("t1", "t2", "t3"), ("t1", "t3"), ("t3",)),)
    assert three.pair().order_left.to_json() == said["order_left"]
    # ONE FROM BEFORE THIS WAS KEPT is judged by the snapshot, as it was.
    del held["order_left"]
    store.path.write_text(json.dumps(document))
    assert three.pair().order_left is None


@pytest.mark.parametrize("side", SIDES)
def test_a_pair_waiting_for_its_own_add_says_the_kept_order_again_and_the_next_order_leads(pair, side):
    """R-3035's wait records nothing, so the order a skipped sync kept is said again beside it, once."""
    pair.puts("2", "1")
    _skipping("account")
    pair.puts("1", "2", "3", add=("3",))
    pair.stopped_by(lands=False, add=1)
    pair.takes_off("rekordbox", "3")
    pair.right()
    for again in (False, True):
        done = exited(sync())
        assert done["data"]["totals"]["pending"] == [pair.account_id]
        assert _left(pair)[:2] == ("12", "12")
        (said,) = [one["message"] for one in done["warnings"] if one["code"] == pair_model.NOTHING]
        assert said.startswith("1 pair(s) are pending" if again else "0 pair(s) synced on rekordbox"), "a gate was asked"
    _reorders(pair, side, "21")
    exited(sync())
    _settled_as(pair, "2", "1")


# ── a track not read at the skipped sync, and an order made since (R-3042) ───


def _moved_unread_at_a_skip(four: Twice, *, moved: str = "3124") -> None:
    """The card: 3 moved while Tidal does not name it, and 2 put before 1 in rekordbox, that side skipped."""
    _served_short(four, "unread")
    four.puts("2", "1", "3", "4")
    _on_tidal(four, moved)
    _skipping("rekordbox")
    four.right()


def test_an_order_made_since_leads_while_the_track_moved_unread_still_does_not_read(four):
    _moved_unread_at_a_skip(four)
    four.puts("4", "2", "1", "3")
    exited(sync())
    assert four.held == ["4", "2", "1", "3"]
    assert [one for one in four.provider.members if one != "t3"] == ["t4", "t2", "t1"]


def test_a_track_moved_unread_and_put_back_does_not_undo_an_order_made_since(four):
    _moved_unread_at_a_skip(four)
    four.puts("4", "2", "1", "3")
    _on_tidal(four, "2134")
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "4", "2", "1", "3")


@pytest.mark.parametrize("again", (1, 3))
def test_a_move_kept_over_later_skipped_syncs_leads_once_it_reads(four, again):
    _moved_unread_at_a_skip(four)
    for _ in range(again):
        four.puts("2", "4", "1", "3")
        _skipping("rekordbox")
        four.right()
    four.world.unreadable = set()
    stood = [one[1:] for one in four.provider.members]
    assert stood[0] == "3"
    exited(sync())
    _settled_as(four, *stood)


@pytest.mark.parametrize("hidden", ("unread", "withheld"))
@pytest.mark.parametrize("side, last", (("rekordbox", "4213"), ("account", "4213"), ("rekordbox", "1234")))
def test_with_a_track_never_read_again_the_order_made_last_leads(four, hidden, side, last):
    four.puts("2", "1", "3", "4")
    _served_short(four, hidden)
    # THE ACCOUNT'S OWN ORDER MOVED TOO, so before this nothing was kept.
    _on(four, "1423" if hidden == "unread" else "142")
    _skipping("account")
    four.right()
    assert [one for one in four.held if one != "3"] == ["1", "4", "2"]
    if side == "rekordbox":
        four.puts(*last)
    else:
        _on(four, last if hidden == "unread" else last.replace("3", ""))
    exited(sync())
    assert [one for one in four.held if one != "3"] == [one for one in last if one != "3"]


def _on(pair: Twice, order: str) -> None:
    pair.right()
    pair.provider.members[:] = [f"t{one}" for one in order]


@pytest.mark.parametrize("hidden", ("unread", "withheld"))
@pytest.mark.parametrize("beside", ("4123", "2314"))
def test_a_track_others_were_moved_past_is_no_change_of_tidals_once_it_reads(four, hidden, beside):
    """The tracks beside it were reordered on Tidal before the skipped sync."""
    _served_short(four, hidden)
    _on(four, beside if hidden == "unread" else beside.replace("3", ""))
    _skipping("account")
    four.puts("4", "2", "1", "3")
    _served_whole(four, beside)
    exited(sync())
    _settled_as(four, "4", "2", "1", "3")


def test_of_two_tracks_not_read_only_the_one_moved_is_a_change_of_tidals(four):
    four.world.unreadable = {"t3", "t4"}
    four.puts("2", "1", "3", "4")
    _on(four, "3124")
    _skipping("rekordbox")
    four.right()
    assert _said_moved(four) == [("1234", "3", "3")]
    four.puts("4", "2", "1", "3")
    four.world.unreadable = {"t3"}
    exited(sync())
    assert four.held == ["4", "2", "1", "3"], "4 reads again where it stood, so rekordbox's order leads"


@pytest.mark.parametrize("read_between", (False, True))
def test_a_track_moved_unread_and_then_moved_elsewhere_leads(four, read_between):
    """2, 3, 1, 4 is 1 moved past 3 as much as 3 moved, but that sync put 2 before 1 itself."""
    _moved_unread_at_a_skip(four)
    assert [one[1:] for one in four.provider.members] == ["3", "2", "1", "4"]
    four.puts("4", "2", "1", "3")
    _on(four, "2314")
    if read_between:
        _skipping("account")
        four.right()
        assert _said_moved(four) == [("1234", "3", "3")]
        four.puts("4", "1", "2", "3")
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "2", "3", "1", "4")


def test_a_track_moved_unread_and_then_not_listed_at_all_leads_where_it_shows_again(four):
    _moved_unread_at_a_skip(four)
    _served_short(four, "withheld")
    four.world.unreadable = set()
    four.puts("4", "2", "1", "3")
    _skipping("account")
    assert _said_moved(four) == [("1234", "3", "3")]
    _served_whole(four, "3214")
    exited(sync())
    _settled_as(four, "3", "2", "1", "4")


def test_a_track_not_listed_and_then_listed_with_no_title_is_judged_by_where_it_last_stood(four):
    _served_short(four, "withheld")
    _on(four, "214")
    _skipping("account")
    assert _said_moved(four) == [("1234", "3", "")]
    _served_whole(four, "2134")
    _served_short(four, "unread")
    four.puts("4", "1", "2", "3")
    _skipping("account")
    assert _said_moved(four) == [], "it is known to stand where it did"
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "4", "1", "2", "3")


@pytest.mark.parametrize("shown", (False, True))
def test_a_stop_after_the_skipped_sync_does_not_hide_a_move_made_before_it(four, shown):
    """The stop, 3 still not reading, knows only where it found it."""
    _moved_unread_at_a_skip(four)
    four.puts("4", "2", "1", "3")
    _stops_before_a_move(four, rekordbox="apply")
    assert four.provider.members == ["t3", "t2", "t1", "t4"]
    four.right()
    # A TIDAL ORDER SINCE ends the stop's own, so what is judged is what that stop left.
    _on(four, "3241")
    four.puts("1", "2", "4", "3")
    four.world.unreadable = set() if shown else {"t3"}
    exited(sync())
    assert [one for one in four.held if one != "3"] == ["2", "4", "1"]


def test_a_pair_with_a_track_withheld_and_nothing_else_to_do_is_asked_nothing(four):
    _served_short(four, "withheld")
    _on(four, "412")
    _skipping("account")
    four.right()
    exited(sync())
    kept = four.pair().order_left
    done = exited(sync())
    assert four.pair().order_left == kept and _said_moved(four) == [("1234", "3", "")]
    (said,) = [one["message"] for one in done["warnings"] if one["code"] == pair_model.NOTHING]
    assert not said.startswith("0 pair(s) synced on rekordbox"), said


@pytest.mark.parametrize("one_reads_first", (False, True))
def test_two_tracks_not_read_that_changed_places_lead_once_both_read(four, one_reads_first):
    """Which of them moved is not known, and one that reads alone stands as it did."""
    four.world.unreadable = {"t2", "t3"}
    four.puts("4", "1", "2", "3")
    _on(four, "1324")
    _skipping("account")
    four.right()
    assert _said_moved(four) == [("1234", "23", "")]
    if one_reads_first:
        four.world.unreadable = {"t3"}
        _skipping("account")
        four.right()
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "1", "3", "2", "4")


@pytest.mark.parametrize(
    "was, now, tracks, beside, moved, in_doubt",
    [
        ("1234", "3124", "3", "124", "3", "3"),
        ("1234", "1234", "3", "124", "", ""),
        # 4 was moved past it.
        ("1234", "4123", "3", "124", "", ""),
        # 1 was moved past 2 and it, or 2 and it past 1.
        ("1234", "2314", "3", "124", "", "3"),
        ("1234", "2134", "3", "124", "", ""),
        # The rest reordered too, and no one move explains where it stands.
        ("1234", "3214", "3", "124", "3", "3"),
        # Two not read that changed places with each other alone.
        ("1234", "1324", "23", "14", "", ""),
        ("1234", "1324", "23", "23", "23", "23"),
        # One moved past two others not read, or each of those past it.
        ("1234", "2314", "123", "123", "1", "123"),
        # New to one of the orders, or nothing beside it.
        ("124", "3124", "3", "124", "", ""),
        ("124", "3142", "3", "124", "", ""),
        ("1234", "3124", "3", "", "", ""),
    ],
)
def test_a_track_moved_is_told_from_one_others_were_moved_past(was, now, tracks, beside, moved, in_doubt):
    assert pair_merge.moved_among(was, now, tracks, beside) == set(moved)
    assert pair_merge.moved_among(was, now, tracks, beside, in_doubt=True) == set(in_doubt)


def test_a_track_put_back_after_a_stop_since_the_skipped_sync_does_not_undo_an_order_made_after(four):
    """That stop knows where it found 3 and not that a person had moved it there."""
    _moved_unread_at_a_skip(four)
    four.puts("4", "2", "1", "3")
    _stops_before_a_move(four, rekordbox="apply")
    four.right()
    _on(four, "2134")
    four.world.unreadable = set()
    four.puts("1", "2", "4", "3")
    exited(sync())
    _settled_as(four, "1", "2", "4", "3")


def test_a_track_moved_unread_before_a_stop_a_skipped_sync_was_finishing_leads(four):
    _served_short(four, "unread")
    four.puts("2", "1", "3", "4")
    _on_tidal(four, "3124")
    _stops_before_a_move(four, rekordbox="apply")
    four.right()
    _skipping("account")
    kept = four.pair().order_left
    assert kept.finishing and _said_moved(four) == [("1234", "3", "3")]
    four.right()
    four.world.unreadable = set()
    four.puts("4", "2", "1", "3")
    exited(sync())
    _settled_as(four, "3", "2", "1", "4")


def test_a_track_taken_off_at_the_skipped_sync_and_added_since_is_no_move(four):
    """The list was served whole, so 3 was taken off, not left out."""
    four.takes_off("account", "3")
    _skipping("rekordbox")
    assert _said_moved(four) == []
    four.right()
    four.puts("4", "2", "1", "3")
    four.provider.members.append("t3")
    exited(sync())
    _settled_as(four, "4", "2", "1", "3")


def test_a_pair_with_a_track_withheld_that_needs_no_write_still_keeps_the_order_both_sides_took(four):
    _served_short(four, "withheld")
    _on(four, "214")
    _skipping("account")
    four.right()
    four.puts("4", "1", "2", "3")
    _on(four, "412")
    exited(sync())
    assert _left(four)[1] == "4123"
    four.puts("1", "2", "3", "4")
    exited(sync())
    assert four.held == ["1", "2", "3", "4"]


@pytest.mark.parametrize("skipped", SIDES)
def test_a_move_past_a_track_that_stops_reading_as_the_moved_one_reads_still_leads(four, skipped):
    """2 was put before 1 with no title; at the next sync 2 reads and 1 does not, so no sync read both."""
    four.world.unreadable = {"t2"}
    four.puts("1", "2", "4", "3")
    _on(four, "2134")
    _skipping("rekordbox")
    four.right()
    assert _said_moved(four) == [("1234", "2", "2")]
    four.world.unreadable = {"t1"}
    exited(gated(**{skipped: "skip"}))
    four.right()
    assert [one[1] for one in _said_moved(four)] == ["1"]
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "2", "1", "4", "3")


def test_a_move_past_one_of_two_not_read_leads_though_another_is_not_read_next(four):
    four.world.unreadable = {"t2", "t4"}
    four.puts("4", "1", "2", "3")
    _on(four, "1243")
    _skipping("account")
    four.right()
    four.world.unreadable = {"t2", "t3"}
    _skipping("account")
    four.right()
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "1", "2", "4", "3")


@pytest.mark.parametrize("again", (False, True))
def test_a_moved_track_our_own_order_left_where_it_first_stood_still_leads(four, again):
    """1 was put last; the order sent puts 4 first and 1 behind it, which nobody asked for."""
    four.world.unreadable = {"t1"}
    _on(four, "2341")
    _skipping("rekordbox")
    four.puts("1", "4", "2", "3")
    _skipping("rekordbox")
    four.right()
    stood = [one[1:] for one in four.provider.members]
    assert stood == ["4", "1", "2", "3"] and _said_moved(four) == [("1234", "1", "1")]
    if again:
        four.puts("1", "4", "3", "2")
        _skipping("rekordbox")
        four.right()
        stood = ["4", "1", "3", "2"]
        assert _said_moved(four) == [("1234", "1", "1")]
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, *stood)


def test_two_tracks_withheld_are_said_again_alike(four):
    """The order the two are kept in is not one more change to ask a gate for."""
    _served_short(four, "withheld", "2")
    _on(four, "31")
    four.monkeypatch.setattr(LivePlaylist, "num_tracks", property(lambda one: 4))
    _skipping("account")
    four.right()
    kept = four.pair().order_left
    done = exited(sync())
    assert four.pair().order_left == kept
    (said,) = [one["message"] for one in done["warnings"] if one["code"] == pair_model.NOTHING]
    assert "no gate was asked" in said


def test_a_row_whose_other_release_reads_is_not_one_that_did_not_read(four):
    """Tidal lists 3 twice, as two releases, and that sync read where the row stands through one of them."""
    four.world.codes["t9"] = four.world.codes["t3"]
    four.provider.members.append("t9")
    exited(sync())
    four.right()
    four.world.unreadable = {"t3"}
    four.puts("2", "1", "3", "4")
    four.provider.members[:] = ["t3", "t1", "t2", "t4", "t9"]
    _skipping("rekordbox")
    four.right()
    assert _said_moved(four) == []
    four.puts("4", "2", "1", "3")
    four.world.unreadable = set()
    exited(sync())
    assert four.held == ["4", "2", "1", "3"]


@pytest.mark.parametrize(
    "unread, tidal, first, since, then_unread, last",
    [
        ("1", "2134", "1243", "", "2", "1243"),
        ("1", "2134", "1243", "3124", "2", "3124"),
        ("1", "2134", "3124", "", "2", "3124"),
        ("3", "1243", "1324", "", "4", "1324"),
    ],
)
def test_a_move_past_a_track_that_does_not_read_now_undoes_no_order_among_those_that_do(
    four, unread, tidal, first, since, then_unread, last
):
    """The moved track reads and the only one it passed does not, so nothing that reads was moved on Tidal."""
    four.world.unreadable = {f"t{unread}"}
    four.puts(*first)
    _on(four, tidal)
    _skipping("account" if unread == "1" else "rekordbox")
    four.right()
    if since:
        four.puts(*since)
    four.world.unreadable = {f"t{then_unread}"}
    exited(sync())
    four.right()
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, *last)


def test_a_stop_served_short_of_a_moved_track_is_read_once_it_shows_again(four):
    """That stop's own record of Tidal never held 3."""
    _moved_unread_at_a_skip(four)
    four.world.unreadable = set()
    _served_short(four, "withheld")
    four.puts("2", "1", "3", "4", "5", add=("5",))
    four.stopped_by(lands=True, add=1)
    four.right()
    _served_whole(four, "32145")
    exited(sync())
    exited(sync())
    _settled_as(four, "3", "2", "1", "4", "5")


# ── a stop after the skipped sync, its order still owed (R-3049) ─────────────


def _moved_unread_then_a_stop(
    four: Twice, *, moved: str = "1243", rekordbox: str = "apply", move: int = 0
) -> None:
    """4 moved on Tidal while it does not read, that sync's rekordbox side skipped, then a stop owing 1, 3, 2."""
    _served_short(four, "unread", "4")
    _on(four, moved)
    four.puts("2", "1", "3", "4")
    _skipping("rekordbox")
    four.puts("1", "3", "2", "4")
    if move:
        four.stopped_by(lands=True, rekordbox=rekordbox, move=move)
    else:
        _stops_before_a_move(four, rekordbox=rekordbox)
    assert [bool(moves) for _known, _tracks, moves in _said_moved(four)] == [True] * (moved != "1234")
    four.right()


@pytest.mark.parametrize("last", ("1432", "4321", "1324"))
@pytest.mark.parametrize("rekordbox", ("apply", "skip"))
def test_a_move_made_before_the_skipped_sync_leads_over_a_stop_since(four, rekordbox, last):
    """The card. The stopped order is finished with the move in it, 4 behind the 2 it was put after."""
    _moved_unread_then_a_stop(four, rekordbox=rekordbox)
    four.puts(*last)
    four.world.unreadable = set()
    exited(sync())
    _settled_as(four, "1", "3", "2", "4")


@pytest.mark.parametrize("move", (1, 2))
def test_a_move_leads_though_the_stop_had_sent_some_of_its_own(four, move):
    """What it sent reordered the rest, so where 4 stands now does not say whether a person moved it."""
    _moved_unread_then_a_stop(four, moved="4123", move=move)
    four.puts("1", "2", "3", "4")
    four.world.unreadable = set()
    exited(sync())
    exited(sync())
    _settled_as(four, "4", "1", "3", "2")


def test_a_move_leads_though_the_stops_own_moves_put_the_track_back(four):
    """Every one of them landed, the last with no answer, so 4 is last again and nobody put it there."""
    _moved_unread_then_a_stop(four, move=2)
    assert four.provider.members == ["t1", "t3", "t2", "t4"]
    four.puts("4", "3", "2", "1")
    four.world.unreadable = set()
    exited(sync())
    exited(sync())
    _settled_as(four, "1", "3", "2", "4")


@pytest.mark.parametrize("move", (0, 1, 2))
@pytest.mark.parametrize("last", ("1432", "4321"))
def test_a_track_unread_and_never_moved_leads_nothing_after_a_stop(four, move, last):
    _moved_unread_then_a_stop(four, moved="1234", move=move)
    four.puts(*last)
    four.world.unreadable = set()
    exited(sync())
    exited(sync())
    _settled_as(four, *last)


@pytest.mark.parametrize("skipped", SIDES)
def test_a_move_ends_no_stopped_order_a_skipped_sync_is_finishing(four, skipped):
    _moved_unread_then_a_stop(four)
    four.world.unreadable = set()
    done = exited(gated(**{skipped: "skip"}))
    assert "order follows the account)" in " ".join(one["message"] for one in done["warnings"])
    four.right()
    kept = four.pair().order_left
    assert kept.finishing and kept.leader == pair_merge.ACCOUNT
    exited(sync())
    _settled_as(four, "1", "3", "2", "4")


def test_a_move_past_a_track_that_still_does_not_read_leads_nothing_after_a_stop(four):
    """3 passed 4 alone, and 4 is what does not read now."""
    _moved_unread_at_a_skip(four, moved="1243")
    assert [one[1:] for one in four.provider.members] == ["2", "1", "4", "3"]
    four.puts("1", "2", "4", "3")
    _stops_before_a_move(four, rekordbox="apply")
    four.puts("3", "2", "1", "4")
    four.world.unreadable = {"t4"}
    exited(sync())
    assert [one for one in four.held if one != "4"] == ["3", "2", "1"]


def test_a_moved_track_put_back_after_a_stop_that_sent_moves_undoes_no_order_since(four):
    """Tidal stands where none of those moves leaves it, 4 last again as it was before a person moved it."""
    _moved_unread_then_a_stop(four, moved="4123", move=1)
    _on(four, "2134")
    four.puts("3", "2", "1", "4")
    four.world.unreadable = set()
    exited(sync())
    exited(sync())
    _settled_as(four, "3", "2", "1", "4")


def test_a_pair_whose_tidal_order_is_no_longer_written_is_finished_as_it_was(four):
    """The setting that kept every pair's order turned off since the stop."""
    _moved_unread_then_a_stop(four)
    four.puts("4", "3", "2", "1")
    four.world.unreadable = set()
    four.monkeypatch.setattr(pair_plan, "_keeps_order", lambda *_args: False)
    exited(sync())
    assert four.held == ["4", "3", "2", "1"]


# ── a stopped write's own moves are nobody's (R-3049) ────────────────────────


def _left_pending(pair: Twice) -> None:
    """Its moves landed and Tidal still served the order from before them, so the sync leaves the pair pending."""
    served = tuple(pair.provider.members)
    with pair.monkeypatch.context() as lagging:
        lagging.setattr(tidal_account.TidalAccount, "settled_order", lambda *_args, **_said: served)
        exited(sync())
    pair.right()


def _told(four: Twice, *steps: str) -> None:
    """One history, a step a word: what does not read, an order on a side, or a sync and how it ends."""
    for step in steps:
        what, _, how = step.partition(" ")
        four.right()
        if what == "unread":
            four.world.unreadable = {f"t{one}" for one in how}
        elif what in SIDES:
            _reorders(four, what, how)
        elif what == "skips":
            _skipping(how)
        elif what == "pending":
            _left_pending(four)
        elif what == "move":
            move, _, rekordbox = how.partition(" ")
            stopped = four.stopped_by(lands=True, move=int(move), rekordbox=rekordbox or "apply")
        elif what == "continued":
            exited(four.again("continued", stopped))
        elif what == "before":
            _stops_before_a_move(four, rekordbox=how)
        else:
            exited(sync())
    four.right()


@pytest.mark.parametrize(
    "steps, last",
    [
        (("unread 4", "rekordbox 2134", "skips account", "rekordbox 3124", "pending", "rekordbox 3214", "pending", "rekordbox 1324"), "1324"),
        (("unread 4", "rekordbox 2134", "skips account", "rekordbox 3124", "move 2", "rekordbox 3214", "before skip", "rekordbox 1324"), "1324"),
        (("unread 2", "rekordbox 2314", "skips account", "rekordbox 3421", "move 2", "rekordbox 4321", "before apply"), "4321"),
        (("unread 2", "rekordbox 2314", "skips account", "rekordbox 3421", "move 2", "rekordbox 4321", "skips account", "rekordbox 3241"), "3241"),
        # A second stop kept the order the first one's moves left, and a third sync skips a side.
        (("unread 4", "rekordbox 2134", "skips account", "rekordbox 3124", "move 2", "rekordbox 2314", "before skip", "rekordbox 2134", "skips account", "rekordbox 2314"), "2314"),
        (("unread 4", "rekordbox 2134", "skips account", "rekordbox 3124", "move 2", "rekordbox 2314", "before skip", "rekordbox 2134", "before skip", "rekordbox 2314"), "2314"),
        # Another track not read by the second skipped sync, which kept its order after the stop.
        (("unread 1", "rekordbox 4123", "move 2", "rekordbox 1234", "skips account", "unread 4", "skips rekordbox", "rekordbox 3214"), "3214"),
        # Neither of two not read was moved, and a skipped sync after a finished one says so.
        (("unread 12", "rekordbox 3124", "skips rekordbox", "rekordbox 4123", "move 2 skip", "rekordbox 1423", "syncs")
         + ("rekordbox 1432", "skips rekordbox", "rekordbox 1324"), "1324"),
    ],
)
def test_what_two_writes_moved_themselves_is_no_move_of_a_track_not_read(four, steps, last):
    """Nobody touched Tidal: the first one's own moves are what the second found."""
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        # Put back where the stop's next move, never sent, would have left it too.
        (("unread 1", "account 2134", "rekordbox 3142", "skips account", "rekordbox 2413", "move 1", "account 1423", "rekordbox 4213"), "4213"),
        # The same order, where that move was sent, is the write's own.
        (("unread 1", "account 2134", "rekordbox 3142", "skips account", "rekordbox 2413", "move 2", "rekordbox 4213"), "2143"),
        # Put last, where the skipped sync's own order had it before the stop's moves landed.
        (("unread 4", "account 1423", "rekordbox 2341", "skips rekordbox", "rekordbox 2143", "move 2", "account 1234", "rekordbox 4312"), "4312"),
        # Put back, or past, with the track it stood beside moved too.
        (("unread 3", "account 1243", "rekordbox 4123", "skips rekordbox", "rekordbox 1243", "move 2", "account 4123", "rekordbox 1234"), "1234"),
        # Moved again, not back: the order finished is not where it was put, so it does not lead.
        (("unread 1", "account 2341", "rekordbox 4123", "skips account", "rekordbox 2413", "move 2", "account 4312", "rekordbox 1243"), "1243"),
        # Of two not read, never known which was moved: one is judged where the stop found it.
        (("unread 34", "account 1243", "rekordbox 2134", "skips account", "move 1", "skips account", "rekordbox 2314", "pending", "account 2413"), "2314"),
        # Put back over a move known to have landed.
        (("unread 2", "account 1324", "rekordbox 3124", "skips account", "rekordbox 3214", "move 2", "account 3124", "rekordbox 3412"), "3412"),
        # Put back, and carried past the same track again by a second stop's own move.
        (("unread 1", "account 2134", "rekordbox 3124", "skips rekordbox", "rekordbox 2314", "move 2", "account 1234", "rekordbox 2341", "skips rekordbox", "rekordbox 3241", "move 1"), "3241"),
        # Put back where the stop's move left it too, after its run was continued.
        (("unread 1", "account 2341", "rekordbox 2314", "skips rekordbox", "rekordbox 2143", "move 1 skip", "continued")
         + ("account 1234", "rekordbox 2134", "skips rekordbox", "rekordbox 1234"), "1234"),
        # Put back, then moved to where only the orders the stop's moves made say it had been.
        (("unread 1", "rekordbox 1324", "skips rekordbox", "rekordbox 1432", "move 1", "account 1234", "syncs")
         + ("account 2341", "skips rekordbox", "rekordbox 3142", "skips account", "rekordbox 4312"), "4312"),
    ],
)
def test_a_track_put_back_after_the_stop_is_told_from_one_its_moves_put_there(four, steps, last):
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        # Neither of two not read that traded places is known to be the one moved.
        (("unread 12", "account 2134", "rekordbox 4123", "skips rekordbox", "rekordbox 1234", "move 2", "rekordbox 1432"), "2134"),
        # Another track was moved since the stop, which took this one nowhere.
        (("unread 2", "account 1324", "rekordbox 1243", "skips account", "rekordbox 1432", "move 1", "account 4312", "rekordbox 4312"), "1432"),
        # Two orders in a row left it back where it began, by the moves of the first alone.
        (("unread 4", "account 1423", "rekordbox 2314", "skips rekordbox", "rekordbox 1432", "pending", "rekordbox 2143", "move 1", "rekordbox 1243"), "2143"),
        # Known from what the first said, not from where the last of several put it back.
        (
            ("unread 4", "account 4123", "rekordbox 1243", "skips rekordbox", "rekordbox 2143", "before skip")
            + ("rekordbox 2431", "before skip", "rekordbox 4231", "move 1 skip", "rekordbox 2341", "syncs")
            + ("rekordbox 2314", "move 1 skip", "rekordbox 2134", "syncs", "rekordbox 2143", "move 2", "rekordbox 1423"),
            "4213",
        ),
        # Another track was moved since, to where the same change could be this one's.
        (("unread 4", "account 4123", "rekordbox 2134", "skips account", "rekordbox 3124", "move 1", "account 3421", "rekordbox 1324"), "4312"),
        # Another track was moved since, past it: it is read against where it was known, not where those moves left it.
        (("unread 4", "account 4123", "rekordbox 2134", "skips account", "rekordbox 3124", "move 1", "account 3421", "syncs", "rekordbox 2314", "skips account", "rekordbox 1324"), "4312"),
    ],
)
def test_a_move_still_there_leads_over_the_order_the_stop_was_making(four, steps, last):
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        # Kept again as moved by the sync that finds it put back, which keeps its order twice.
        (("unread 4", "account 4123", "rekordbox 2134", "skips account", "rekordbox 3214", "move 1", "account 2134", "syncs", "rekordbox 2314", "skips rekordbox", "rekordbox 1324"), "1324"),
        # Moved only since the first stop, and kept by the second, which had moved nothing.
        (("unread 4", "rekordbox 2134", "skips account", "rekordbox 3214", "move 1", "account 4213", "syncs", "before apply", "account 2134", "rekordbox 1324"), "1324"),
        (("unread 1", "rekordbox 3214", "skips account", "rekordbox 4231", "move 1", "account 4213", "syncs", "rekordbox 4132", "before apply", "account 4123", "syncs", "rekordbox 3241"), "3241"),
    ],
)
def test_a_track_put_back_leads_for_no_order_a_later_sync_kept(four, steps, last):
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


@pytest.mark.parametrize(
    "steps, last",
    [
        (("unread 4", "account 4123", "rekordbox 3214", "move 1", "account 2134", "syncs", "skips account"), "3214"),
        (("unread 3", "account 1324", "rekordbox 2143", "move 1", "skips rekordbox", "rekordbox 3142"), "3142"),
        # The write's own moves, read as a person's: as it was before R-3049, and a residual.
        (("unread 2", "rekordbox 3421", "move 2", "rekordbox 1324", "skips account", "rekordbox 4321"), "3412"),
    ],
)
def test_a_stop_with_no_skipped_sync_before_it_is_read_as_it_was(four, steps, last):
    _told(four, *steps, "unread", "syncs", "syncs", "syncs")
    _settled_as(four, *last)


def test_a_move_is_kept_where_a_stop_took_the_rest_past_it(four):
    """It stands as the skipped sync left it, though the fewest moves could now say others moved."""
    _told(four, "unread 4", "account 1243", "rekordbox 1342", "skips rekordbox", "rekordbox 3142", "move 1")
    assert _said_moved(four) == [("1234", "4", "4")]


def test_a_moved_track_put_back_is_not_kept_as_moved_where_it_alone_stands_as_a_stop_would_have_it(four):
    """Only the whole list standing so says the stop's own moves put it there."""
    _told(four, "unread 3", "account 1324", "rekordbox 2314", "skips account", "rekordbox 2134", "move 1")
    _told(four, "account 2314", "rekordbox 4213", "pending", "account 1234", "skips rekordbox")
    assert _said_moved(four) == [("1234", "3", "3")]
    _stops_before_a_move(four, rekordbox="apply")
    assert _said_moved(four) == []


def test_a_stops_own_moves_judge_no_track_once_a_later_sync_kept_the_order(four):
    """Two do not read and 4 was moved: 2, which nobody moved, stays known where it was last known to stand."""
    _told(four, "unread 24", "account 1243", "rekordbox 1324", "skips rekordbox", "rekordbox 3124", "move 1")
    _told(four, "skips rekordbox", "rekordbox 2314", "skips account")
    assert _said_moved(four) == [("1234", "4", "4"), ("3412", "2", "")]


def test_a_move_leads_though_the_stopped_run_was_continued_since(four):
    """The continue left the pair pending and kept its order later than the stop."""
    _served_short(four, "unread", "4")
    _on(four, "4123")
    four.puts("2", "1", "3", "4")
    _skipping("rekordbox")
    four.puts("1", "3", "2", "4")
    run_id = four.stopped_by(lands=True, move=1)
    four.right()
    exited(four.again("continued", run_id))
    four.puts("3", "2", "1", "4")
    four.world.unreadable = set()
    exited(sync())
    exited(sync())
    assert four.held[0] == "4" and four.provider.members == [f"t{one}" for one in four.held]
