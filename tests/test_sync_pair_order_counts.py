"""U1224: a sync that changes an order says how many tracks move, and keeps the earlier order 30 days.

The counts are read off the gate and the envelope the verb emits, over the
discover suite's disposable database and its fake account. D1 applies.
"""

from __future__ import annotations

import json
import os
import stat
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest

from cratekit.core import config
from cratekit.core.exit_codes import ExitCode
from cratekit.sync import held_plan, pair_cli, pair_merge, pair_orders
from tests._sync_builders import exited, failed, pair_decide
from tests.cli_drive import drive
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair import writing
from tests.test_sync_pair_discover import VERB, _said, sync
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_order import _reordered
from tests.test_sync_pair_order_since import four as four  # noqa: PLC0414
from tests.test_sync_pair_stopped_order import _ids, _stopping, _synced
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414
from tests.test_sync_pair_unread_added import _put_in

COUNTED = "tracks that change place"


@pytest.mark.parametrize(
    ("was", "now", "moves"),
    [
        ("1234", "1234", 0),
        ("1234", "4123", 1),
        ("1234", "2341", 1),
        ("1234", "4321", 3),
        ("12345", "21435", 2),
        # What only one of them holds never moves, and neither moves what it stands beside.
        ("1234", "1924", 0),
        ("1234", "9413", 1),
        ("", "12", 0),
        ("12", "", 0),
    ],
)
def test_the_fewest_moves_are_counted_over_what_both_orders_hold(was, now, moves):
    assert pair_merge.fewest_moves(was, now) == moves


def test_the_account_is_counted_from_its_whole_list_and_by_the_order_it_is_sent():
    """The list holds a track not read, and a sync that skips rekordbox sends its own order (R-3131)."""
    one: Any = SimpleNamespace(
        account_before=_ids("1", "2", "3", "4"), account_now=_ids("1", "3", "4"),
        account_order=_ids("2", "1", "3", "4"), order_skipping=_ids("4", "2", "1", "3"),
        adds_before=True,
    )
    assert pair_orders.account_moves(one) == 1
    assert pair_orders.account_moves(one, rekordbox=False) == 2
    one.adds_before = False
    assert pair_orders.account_moves(one, rekordbox=False) == 1


def _gates(args=VERB, *, rekordbox: str = "apply") -> tuple[str, dict[str, Any], dict[str, Any]]:
    """Both gates' screens of one sync, the first answered, nothing written: (run, first, second)."""
    first = exited(drive(args), ExitCode.DECISION_REQUIRED)
    run_id = first["run_id"]
    exited(pair_decide([run_id, pair_cli.REKORDBOX_GATE, rekordbox, "--actor", "a-person"]))
    second = exited(drive(["--run", run_id, *args]), ExitCode.DECISION_REQUIRED)
    detail = second["cause"]["detail"]
    assert detail["gate"] == pair_cli.ACCOUNT_GATE
    return run_id, first["cause"]["detail"]["shown"], detail["shown"]


def _counts(shown: dict[str, Any]) -> tuple[int, int]:
    (row,) = shown["pairs to sync"]
    return row["rekordbox_moves"], row["account_moves"]


def _orders(shown: dict[str, Any]) -> list[tuple[str, int]]:
    return [(item["side"], item["moved"]) for item in shown["items"] if item["action"] == "order"]


def _kept_files() -> list[Any]:
    return sorted(config.state_path("pair_orders").glob("*.json"))


def _kept() -> dict[str, Any]:
    (one,) = _kept_files()
    return json.loads(one.read_text())


def _moved(envelope: dict[str, Any]) -> tuple[int, int]:
    totals = envelope["data"]["totals"]
    return totals["rekordbox_moved"], totals["account_moved"]


# What each gate says


def test_an_order_made_on_tidal_is_counted_for_rekordbox_alone(world):
    _opener, made = _synced(world, "Opener", "1", "2", "3", "4")
    world.account.playlists[made] = _ids("4", "1", "2", "3")
    _run, first, second = _gates()
    assert _counts(first) == _counts(second) == (1, 0)
    assert _orders(first) == [("rekordbox", 1)]
    assert first[COUNTED] == second[COUNTED] == {"rekordbox": 1, "account": 0}


def test_an_order_made_in_rekordbox_is_counted_for_the_account_alone(world):
    opener, _made = _synced(world, "Opener", "1", "2", "3", "4")
    _reordered(world, opener, "2", "1", "4", "3")
    _run, first, _second = _gates()
    assert _counts(first) == (0, 2)
    assert _orders(first) == [("account", 2)]
    assert first[COUNTED] == {"rekordbox": 0, "account": 2}


def test_an_order_on_each_side_is_counted_on_each_pair_and_summed_at_the_gate(world):
    gig = world.folder("GIG READY")
    opener = world.playlist("Opener", "1", "2", "3", under=gig)
    world.playlist("Closer", "4", "5", "6", "7", under=gig)
    exited(sync())
    _reordered(world, opener, "3", "1", "2")
    world.account.playlists[world.titled("GIG READY Closer")] = _ids("7", "6", "5", "4")
    envelope = exited(sync())
    assert _moved(envelope) == (3, 1)
    totals = envelope["data"]["totals"]
    assert (totals["rekordbox_moves"], totals["account_moves"]) == (3, 1)
    said = _said(envelope, pair_cli.WRITTEN)
    assert "3 moved to another place in rekordbox, 1 moved to another place on the account" in said
    assert "the order 2 pair(s) had before is kept for 30 days in " in said


def test_a_track_added_or_taken_off_is_no_track_that_moves(world):
    """5 goes in at the front and 2 comes off, and of what stays 4 alone moves."""
    _opener, made = _synced(world, "Opener", "1", "2", "3", "4")
    world.account.playlists[made] = _ids("5", "4", "1", "3")
    _run, first, _second = _gates()
    (row,) = first["pairs to sync"]
    assert (row["rekordbox_adds"], row["rekordbox_removes"], row["rekordbox_moves"]) == (1, 1, 1)


def test_an_add_put_among_the_others_moves_none_of_them_and_keeps_no_order(world):
    _opener, made = _synced(world, "Opener", "1", "2", "3")
    world.account.playlists[made] = _ids("1", "5", "2", "3")
    envelope = exited(sync())
    assert _moved(envelope) == (0, 0)
    assert "moved to another place" not in _said(envelope, pair_cli.WRITTEN)
    assert envelope["data"]["totals"]["orders_kept"] == 0
    assert _kept_files() == []


def test_an_order_already_right_counts_nothing_and_keeps_nothing(world):
    opener, made = _synced(world, "Opener", "1", "2", "3")
    _reordered(world, opener, "3", "2", "1")
    world.account.playlists[made] = _ids("3", "2", "1")
    envelope = exited(sync())
    assert _moved(envelope) == (0, 0)
    assert _kept_files() == []


def test_the_counts_leave_the_digest_as_the_plan_alone_makes_it(world, monkeypatch):
    """An answer is bound to the orders themselves, never to what is said of them."""
    _opener, made = _synced(world, "Opener", "1", "2", "3")
    world.account.playlists[made] = _ids("3", "1", "2")
    digest = _gates()[1]["digest"]
    with monkeypatch.context() as patched:
        patched.setattr(pair_orders, "rekordbox_moves", lambda one: 99)
        said = _gates()[1]
    assert _counts(said) == (99, 0) and said["digest"] == digest
    # ANOTHER ORDER OF AS MANY MOVES IS ANOTHER PLAN.
    world.account.playlists[made] = _ids("2", "3", "1")
    other = _gates()[1]
    assert _counts(other) == (1, 0) and other["digest"] != digest


# A side skipped at its gate


def test_a_skipped_rekordbox_side_is_never_said_to_move(world):
    opener, made = _synced(world, "Opener", "1", "2", "3")
    world.account.playlists[made] = _ids("3", "1", "2")
    run_id, _first, second = _gates(rekordbox="skip")
    assert _counts(second) == (0, 0)
    assert second[COUNTED] == {"account": 0}
    exited(pair_decide([run_id, pair_cli.ACCOUNT_GATE, "apply", "--actor", "a-person"]))
    envelope = exited(drive(["--run", run_id, *VERB]))
    assert world.held(opener) == ["1", "2", "3"]
    assert _moved(envelope) == (0, 0)
    assert not any("moved to another place" in one["message"] for one in envelope["warnings"])
    assert _kept_files() == []


def test_a_skipped_account_side_is_never_said_to_move(world):
    opener, made = _synced(world, "Opener", "1", "2", "3")
    _reordered(world, opener, "3", "1", "2")
    envelope = exited(sync(account="skip"))
    assert world.account.playlists[made] == _ids("1", "2", "3")
    assert _moved(envelope) == (0, 0)
    assert not any("moved to another place" in one["message"] for one in envelope["warnings"])
    assert _kept_files() == []


# The earlier order


def test_both_earlier_orders_are_kept_privately_by_run_before_anything_moves(world, monkeypatch):
    opener, made = _synced(world, "Opener", "1", "2", "3")
    rows = world.sql(
        "SELECT ContentID, ID FROM djmdSongPlaylist WHERE PlaylistID = ? ORDER BY TrackNo", opener
    )
    world.account.playlists[made] = _ids("3", "1", "2")
    seen: list[list[str]] = []
    real = pair_cli.apply_pair

    def apply_pair(*args, **kwargs):
        assert len(_kept_files()) == 1, "the write began with no order kept"
        seen.append(world.held(opener))
        return real(*args, **kwargs)

    monkeypatch.setattr(pair_cli, "apply_pair", apply_pair)
    envelope = exited(sync())
    assert seen == [["1", "2", "3"]]
    assert world.held(opener) == ["3", "1", "2"]
    kept = _kept()
    assert kept["run_id"] == envelope["run_id"]
    assert (kept["rekordbox"]["id"], kept["rekordbox"]["moves"]) == (opener, 1)
    assert (kept["account"]["id"], kept["account"]["moves"]) == (made, 0)
    assert [(one["content_id"], one["row_id"]) for one in kept["rekordbox"]["tracks"]] == [
        (str(content_id), str(row_id)) for content_id, row_id in rows
    ]
    titles = dict(world.sql("SELECT ID, Title FROM djmdContent"))
    assert [one["title"] for one in kept["rekordbox"]["tracks"]] == [titles[one] for one in "123"]
    assert [one["remote_id"] for one in kept["account"]["tracks"]] == _ids("3", "1", "2")
    (where,) = _kept_files()
    assert stat.S_IMODE(where.stat().st_mode) == 0o600
    said = _said(envelope, pair_cli.WRITTEN)
    assert str(where.parent) in said and where.name.startswith(envelope["run_id"])
    assert f"starts with {envelope['run_id']}" in said


def test_a_track_with_no_title_is_kept_in_its_place_by_its_id(world):
    opener, made = _synced(world, "Opener", "1", "2", "3", "4")
    world.unreadable = {"t2"}
    _reordered(world, opener, "4", "1", "2", "3")
    envelope = exited(sync())
    assert _moved(envelope) == (0, 1)
    tracks = _kept()["account"]["tracks"]
    assert [one["remote_id"] for one in tracks] == _ids("1", "2", "3", "4")
    assert tracks[1]["title"] == "", tracks[1]
    assert world.account.playlists[made] == _ids("4", "1", "2", "3")


def test_an_order_that_cannot_be_kept_stops_the_sync_with_nothing_written(world, monkeypatch):
    opener, made = _synced(world, "Opener", "1", "2", "3")
    world.account.playlists[made] = _ids("3", "1", "2")
    real = config.atomic_write_bytes

    def refused(payload, path, **kwargs):
        if path.parent == config.state_path("pair_orders"):
            raise OSError(28, "No space left on device")
        return real(payload, path, **kwargs)

    monkeypatch.setattr(config, "atomic_write_bytes", refused)
    stopped = failed(sync())
    assert stopped["cause"]["reason"] == pair_cli.STEPS_UNWRITTEN
    assert "nothing was written" in stopped["cause"]["message"]
    assert world.held(opener) == ["1", "2", "3"], "rekordbox was reordered with no order kept"


def test_a_stopped_sync_continued_keeps_the_first_order_and_says_the_whole_runs_moves(
    world, monkeypatch
):
    opener, made = _synced(world, "Opener", "1", "2", "3", "4")
    _reordered(world, opener, "4", "3", "1", "2")
    _stopping(world, monkeypatch, made, 0)
    stopped = failed(sync())
    first = _kept()
    assert [one["remote_id"] for one in first["account"]["tracks"]] == _ids("1", "2", "3", "4")
    done = exited(drive(["--run", stopped["run_id"], *VERB]))
    assert world.account.playlists[made] == _ids("4", "3", "1", "2")
    assert _kept() == first, "the continue kept its order over the first"
    assert _moved(done) == (0, 2)
    assert done["data"]["totals"]["orders_kept"] == 1


def test_a_run_that_plans_again_keeps_the_later_order_beside_the_first(world, monkeypatch):
    """A person reorders both sides between a stop and its continue, whose write is over those orders."""
    opener, made = _synced(world, "Opener", "1", "2", "3", "4")
    _reordered(world, opener, "4", "3", "1", "2")
    _stopping(world, monkeypatch, made, 0)
    run_id = failed(sync())["run_id"]
    (first,) = _kept_files()
    was = first.read_bytes()
    # ANOTHER WHOLE SYNC, one more playlist marked by it, so the stopped run's plan is not taken up.
    (gig,) = world.sql("SELECT ID FROM djmdPlaylist WHERE Name = 'GIG READY'")
    world.playlist("New", "5", "6", under=gig[0])
    exited(sync())
    world.account.playlists[made] = _ids("1", "2", "4", "3")
    _reordered(world, opener, "2", "4", "3", "1")
    for _ in range(6):
        code, envelope = drive(["--run", run_id, *VERB])
        if code == ExitCode.OK:
            break
        cause = envelope["cause"]
        gate = (cause.get("detail") or {}).get("gate") or pair_cli.REKORDBOX_GATE
        exited(pair_decide([run_id, gate, "apply", "--actor", "a-person"]))
    assert code == ExitCode.OK, envelope
    assert world.held(opener) != ["2", "4", "3", "1"], "the continue moved nothing"
    assert first.read_bytes() == was
    (later,) = [one for one in _kept_files() if one != first and one.name.startswith(run_id)]
    tracks = json.loads(later.read_text())["rekordbox"]["tracks"]
    assert [one["content_id"] for one in tracks] == ["2", "4", "3", "1"]
    assert envelope["data"]["totals"]["orders_kept"] == 1


def test_an_add_put_mid_list_in_rekordbox_keeps_the_order_its_stopped_moves_disturb(
    world, monkeypatch
):
    """The add counts no track moved, though Tidal takes held tracks to the front to place it."""
    opener, made = _synced(world, "Opener", "1", "2", "3", "4")
    world.rekordbox_add(opener, "5")
    _reordered(world, opener, "1", "2", "5", "3", "4")
    _stopping(world, monkeypatch, made, 1)
    stopped = failed(sync())
    assert world.account.playlists[made] != _ids("1", "2", "3", "4", "5"), "the stop moved nothing"
    kept = _kept()
    assert kept["run_id"] == stopped["run_id"] and kept["account"]["moves"] == 0
    assert [one["remote_id"] for one in kept["account"]["tracks"]] == _ids("1", "2", "3", "4")


def test_a_skipped_rekordbox_whose_added_track_goes_last_on_tidal_keeps_no_order(four):
    """R-3131: the order placing that add is not sent, so nothing held there is moved."""
    _put_in(four)
    before = _kept_files()
    envelope = exited(sync(rekordbox="skip"))
    assert four.provider.moves == []
    assert envelope["data"]["totals"]["orders_kept"] == 0 and _kept_files() == before


def test_a_playlist_holding_a_track_twice_is_not_said_to_move(world):
    """Nothing of it is written, so another pair's sync neither counts it nor keeps its order."""
    gig = world.folder("GIG READY")
    twice = world.playlist("Twice", "1", "2", "3", under=gig)
    world.playlist("Other", "4", "5", under=gig)
    exited(sync())
    with writing(world) as handle:
        handle.add_to_playlist(handle.get_playlist(ID=twice), "1")
    rows = [str(row) for (row,) in world.sql(
        "SELECT ID FROM djmdSongPlaylist WHERE PlaylistID = ? ORDER BY TrackNo", twice
    )]
    for place, row in enumerate((rows[0], rows[3], rows[1], rows[2]), start=1):
        world.sql("UPDATE djmdSongPlaylist SET TrackNo = ? WHERE ID = ?", place, row)
    world.account.playlists[world.titled("GIG READY Other")] = _ids("4", "5", "6")
    _run, first, _second = _gates()
    assert [row["rekordbox_moves"] for row in first["pairs to sync"]] == [0] * len(first["pairs to sync"])
    envelope = exited(sync())
    assert _moved(envelope) == (0, 0) and _kept_files() == []
    assert world.held(twice) == ["1", "1", "2", "3"]


def test_a_title_no_text_file_can_hold_does_not_stop_the_sync(world, monkeypatch):
    _opener, made = _synced(world, "Opener", "1", "2", "3")
    world.account.playlists[made] = _ids("3", "1", "2")
    real = pair_orders.named

    def named(one):
        by_content, by_remote = real(one)
        return {key: replace(track, title="Bad \ud83d") for key, track in by_content.items()}, by_remote

    monkeypatch.setattr(pair_orders, "named", named)
    exited(sync())
    assert _kept()["rekordbox"]["tracks"][0]["title"] == "Bad \ud83d"


def test_a_run_continued_says_what_its_earlier_command_moved_too(world, monkeypatch):
    gig = world.folder("GIG READY")
    made = {name: world.playlist(name, *tracks, under=gig) for name, tracks in (("A", "123"), ("B", "456"), ("C", "789"))}
    exited(sync())
    of = {name: world.titled(f"GIG READY {name}") for name in made}
    _reordered(world, made["A"], "3", "1", "2")
    _reordered(world, made["B"], "6", "4", "5")
    world.account.playlists[of["C"]] = _ids("9", "8", "7")
    _stopping(world, monkeypatch, of["B"], 0)
    stopped = failed(sync())
    done = exited(drive(["--run", stopped["run_id"], *VERB]))
    totals = done["data"]["totals"]
    assert totals["finished_before"], "no pair was finished by the earlier command"
    assert (_moved(done), totals["orders_kept"]) == ((2, 2), 3)


def test_a_new_run_over_a_half_moved_order_leaves_the_stopped_runs_file(world, monkeypatch):
    opener, made = _synced(world, "Opener", "1", "2", "3", "4")
    _reordered(world, opener, "4", "3", "1", "2")
    _stopping(world, monkeypatch, made, 1)
    stopped = failed(sync())
    exited(sync())
    before, after = (
        json.loads(one.read_text()) for one in sorted(_kept_files(), key=lambda one: one.stat().st_mtime_ns)
    )
    assert before["run_id"] == stopped["run_id"]
    assert [one["remote_id"] for one in before["account"]["tracks"]] == _ids("1", "2", "3", "4")
    assert after["finishes"] == stopped["run_id"]


def test_an_order_not_yet_shown_by_the_account_is_not_said_as_moved(world):
    opener, made = _synced(world, "Opener", "1", "2", "3")
    _reordered(world, opener, "3", "1", "2")
    world.account.served[made] = _ids("1", "2", "3")
    envelope = exited(sync())
    assert envelope["data"]["totals"]["pending"] == [made]
    assert _moved(envelope) == (0, 0)
    assert envelope["data"]["totals"]["orders_kept"] == 1


def test_an_earlier_order_is_removed_after_30_days_by_the_next_sync(world):
    _opener, made = _synced(world, "Opener", "1", "2", "3")
    world.account.playlists[made] = _ids("3", "1", "2")
    exited(sync())
    (where,) = _kept_files()
    made_at = where.stat().st_mtime
    day = 24 * 60 * 60
    os.utime(where, (made_at - 29 * day, made_at - 29 * day))
    exited(sync())
    assert where.exists(), "an order was removed before its 30 days"
    os.utime(where, (made_at - 31 * day, made_at - 31 * day))
    exited(sync())
    assert not where.exists()


def test_pruning_the_earlier_orders_leaves_the_held_plans_and_back(world):
    held, order = held_plan.path("run-old"), pair_orders.path("run-old", "a pair/with any key")
    for one in (held, order):
        config.atomic_write_bytes(b"{}", one)
        os.utime(one, (0, 0))
    assert pair_orders.prune() == 1
    assert held.exists() and not order.exists()
    assert held_plan.prune() == 1


def test_the_earlier_orders_are_declared_in_the_state_inventory():
    entry = config.state_file("pair_orders")
    assert entry.root is config.StateRoot.INSTALLATION
    assert entry.medium is config.Medium.DIRECTORY
    assert pair_orders.folder() == config.state_path("pair_orders")
