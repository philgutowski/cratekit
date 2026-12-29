"""U1220: once the rekordbox database is replaced, the next playlist sync takes nothing off the account.

A pair remembers what each side held at its last sync, and an older database put
back reads as a person having taken out every track added since. The restore lets go
of the rekordbox side, and a sync does where the database counts fewer updates than
the pair says, which is a copy put back by hand. D1 applies.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from cratekit.core import config, library_identity, preflight, restore, session, state_files
from cratekit.core.cause import CratekitError, refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
from cratekit.modules.tools import backup
from cratekit.session import restore_cli
from cratekit.sync import pair_forget, pair_model, pair_read
from tests._sync_builders import exited
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_restore_cli import NEW_DRIVE, _gone, _recover, _Remote, _two_acts
from tests.test_sync_pair import _codes, sync
from tests.test_sync_pair_back import on_account
from tests.test_sync_pair_discover import db as db  # noqa: PLC0414
from tests.test_sync_pair_discover import world as world  # noqa: PLC0414
from tests.test_sync_pair_failed_add_request import _settled_as
from tests.test_sync_pair_order_since import _on_tidal, _skipping
from tests.test_sync_pair_two_stops import _first_sent_moves, _first_wrote_rekordbox
from tests.test_sync_pair_two_stops import pair as pair  # noqa: PLC0414

ALL = ["t1", "t2", "t3", "t4"]


def _store(cfg) -> Path:
    return config.state_path("playlist_pairs", cfg)


def _pair(cfg, account_id: str) -> pairs.Pair:
    held = pairs.PairStore(cfg).get(account_id)
    assert held is not None
    return held


def _edit(cfg, account_id: str, **said) -> None:
    """The recorded pair with ``said`` in place, a key given None left out."""
    raw = json.loads(_store(cfg).read_text())
    record = raw["pairs"][account_id]
    for key, value in said.items():
        record.pop(key, None)
        if value is not None:
            record[key] = value
    _store(cfg).write_text(json.dumps(raw))


def _copy(world, name: str = "kept.db") -> Path:
    """The database as it stands, kept aside as a person's own copy."""
    live = Path(world.cfg.library.db_path)
    held = live.parent.parent / name
    shutil.copy2(live, held)
    return held


def _put_back(world, held: Path) -> None:
    """The copy put over the live database by hand, with no verb run."""
    live = Path(world.cfg.library.db_path)
    for sidecar in ("-wal", "-shm"):
        live.with_name(live.name + sidecar).unlink(missing_ok=True)
    shutil.copy2(held, live)


def _counts_one_more(world) -> None:
    """The database's update count raised, as rekordbox raises it with each change it makes."""
    world.sql("UPDATE agentRegistry SET int_1 = int_1 + 1 WHERE registry_id = 'localUpdateCount'")


@pytest.fixture
def added(world):
    """A pair of three tracks synced, a copy kept, then a fourth added on the account and synced."""
    world.opener = world.in_gig_ready("Opener", "1", "2", "3")
    exited(sync())
    world.made = world.titled("GIG READY Opener")
    world.copy = _copy(world)
    world.account.playlists[world.made].append("t4")
    exited(sync())
    assert world.held(world.opener) == ["1", "2", "3", "4"]
    return world


def _nothing_left(world, envelope) -> None:
    """Both sides hold all four again, nothing was taken off either, and the pair is remembered anew."""
    assert world.account.playlists[world.made] == ALL
    assert world.held(world.opener) == ["1", "2", "3", "4"]
    assert envelope["data"]["totals"]["account_removed"] == 0
    held = _pair(world.cfg, world.made)
    assert held.rekordbox is not None and held.forgotten == "" and held.counted is not None


def _restored(argv=("restore", "run")) -> dict:
    code, _asked, envelope = _two_acts(list(argv))
    assert code == int(ExitCode.OK), envelope
    return envelope


# the restore


def test_a_restore_run_clears_the_rekordbox_side_and_the_next_sync_takes_nothing_off(added, cfg):
    before = _pair(cfg, added.made)
    said = _restored()
    assert added.held(added.opener) == ["1", "2", "3"]
    after = _pair(cfg, added.made)
    assert after.rekordbox is None and after.counted is None and after.forgotten
    assert after.account == before.account and after.links == before.links
    assert after.account_added == before.account_added and after.synced == before.synced
    assert said["data"]["totals"]["playlist_pairs"] == {"forgotten": 1}
    message = next(w["message"] for w in said["warnings"] if w["code"] == restore_cli.PAIRS_FORGOTTEN)
    assert message.startswith("1 playlist pair(s)") and "may come back" in message
    envelope = exited(sync())
    _nothing_left(added, envelope)
    assert pair_forget.FORGOTTEN in _codes(envelope)


def test_a_dry_run_an_abort_and_a_failed_restore_leave_the_pairs_as_they_were(added, cfg, monkeypatch):
    kept = _store(cfg).read_bytes()
    said = _restored(("restore", "run", "--dry-run"))
    assert "playlist_pairs" not in said["data"]["totals"] and _store(cfg).read_bytes() == kept
    _two_acts(["restore", "run"], option="abort")
    assert _store(cfg).read_bytes() == kept

    def failing(*_args, **_kwargs):
        raise OSError("the drive went away")

    monkeypatch.setattr(restore, "run", failing)
    code, _asked, _envelope = _two_acts(["restore", "run"])
    assert code != int(ExitCode.OK) and _store(cfg).read_bytes() == kept


def test_a_restore_that_fails_with_the_database_already_replaced_lets_go_and_says_so(added, cfg, monkeypatch):
    """No count here, as in a record from before it was kept, so the restore alone can tell the next sync."""
    _edit(cfg, added.made, counted=None)
    real = restore.os.replace
    live = Path(cfg.library.db_path)

    def then_full(source, target):
        real(source, target)
        if Path(target) == live:
            raise OSError(28, "No space left on device")

    monkeypatch.setattr(restore.os, "replace", then_full)
    code, _asked, envelope = _two_acts(["restore", "run"])
    monkeypatch.setattr(restore.os, "replace", real)
    assert code != int(ExitCode.OK), envelope
    held = _pair(cfg, added.made)
    assert held.rekordbox is None and held.account == tuple(ALL)


@pytest.mark.parametrize("how", ("unreadable", "unwritable"))
def test_a_pairs_record_that_cannot_be_let_go_of_is_said_and_the_restore_still_lands(
    added, cfg, monkeypatch, how
):
    if how == "unreadable":
        _store(cfg).write_text("{")
    else:

        def refused(*_args, **_kwargs):
            raise PermissionError("read only")

        monkeypatch.setattr(pairs.PairStore, "_write", refused)
    said = _restored()
    assert added.held(added.opener) == ["1", "2", "3"]
    assert said["data"]["totals"]["playlist_pairs"]["forgotten"] == 0
    assert said["data"]["totals"]["playlist_pairs"]["trouble"]
    assert restore_cli.PAIRS_KEPT in _codes(said)


def test_a_restore_with_no_pair_kept_writes_no_record_and_says_nothing_of_it(world, cfg):
    assert restore_cli._forget_pairs(cfg) == restore_cli.PairsForgotten()
    assert not _store(cfg).exists() and restore_cli.PairsForgotten().warnings() == ()


# a recovery onto a new drive (R-3307)


class _NewDrive(_Remote):
    """The remote of ``world`` as it stands, its mirror today's and its snapshot the copy kept earlier."""

    def __init__(self, world, kept: Path) -> None:
        super().__init__(world.cfg, mirrored=(), holds=("master.db",))
        self.tree, self.database = kept / "mirror", shutil.copy2(world.copy, kept / "snapshot.db")
        shutil.copytree(world.cfg.library.root, self.tree, ignore=shutil.ignore_patterns("master.db*"))

    def __call__(self, command):
        answered = super().__call__(command)
        if command.label == backup.RESTORE_MIRROR:
            shutil.copytree(self.tree, command.argv[3], dirs_exist_ok=True)
        elif command.label == backup.RESTORE_DATABASE:
            shutil.copy2(self.database, Path(command.argv[3]) / "master.db")
        return answered


def _recovered(world, tmp_path, monkeypatch) -> restore_cli.BareMetalReport:
    """The volume lost, the library recovered onto another, that one put where the library is read, and
    the new drive recorded as setup records it: ``world.cfg`` then names it, as every read here does."""
    root = Path(world.cfg.library.root)
    kept = tmp_path / "remote"
    kept.mkdir()
    remote = _NewDrive(world, kept)
    seams = _gone(world.cfg, identity_provider=lambda _path: NEW_DRIVE)
    (tmp_path / "replacement").mkdir()
    remotes = config.BackupConfig(remote="remote", dest="remote:mirror", archive_root="remote:archive", db_dest_root="remote:snapshots")
    report = _recover(replace(world.cfg, backup=remotes), tmp_path / "replacement", remote, **seams)
    (tmp_path / "replacement").rename(root)
    assert library_identity.recorded_volume(world.cfg) == NEW_DRIVE
    moved = replace(world.cfg, library=replace(world.cfg.library, volume_id=NEW_DRIVE))
    monkeypatch.setattr(config, "load", lambda *_args, **_kwargs: moved)
    monkeypatch.setattr(preflight, "default_identity_provider", lambda: (lambda _path: NEW_DRIVE))
    session.record_acknowledgment(moved, terminal=lambda: True)
    world.cfg = moved
    return report


@pytest.mark.parametrize("count", ("kept", "none"))
def test_a_recovery_clears_the_rekordbox_side_and_the_next_sync_takes_nothing_off(
    added, cfg, tmp_path, monkeypatch, count
):
    if count == "none":
        _edit(cfg, added.made, counted=None)
    before = _pair(cfg, added.made)
    assert _recovered(added, tmp_path, monkeypatch).pairs == restore_cli.PairsForgotten(1, volume=NEW_DRIVE)
    assert added.held(added.opener) == ["1", "2", "3"]
    after = _pair(added.cfg, added.made)
    assert after.rekordbox is None and after.counted is None and after.forgotten
    assert after.account == before.account and after.links == before.links
    assert after.account_added == before.account_added and after.synced == before.synced
    envelope = exited(sync())
    _nothing_left(added, envelope)
    assert pair_forget.FORGOTTEN in _codes(envelope)


def test_a_sync_after_a_recovery_that_could_not_read_the_pairs_takes_nothing_off(added, cfg, tmp_path, monkeypatch):
    _store(cfg).write_text("{")
    assert _recovered(added, tmp_path, monkeypatch).pairs.set_aside
    exited(sync())
    assert added.account.playlists[added.made] == ALL
    assert added.held(added.opener) == ["1", "2", "3"] and pairs.PairStore(added.cfg).all() == {}


# a copy put back by hand


def test_a_copy_put_back_by_hand_is_told_by_its_count_and_nothing_leaves_the_account(added, cfg):
    assert _pair(cfg, added.made).counted is not None
    _put_back(added, added.copy)
    envelope = exited(sync())
    _nothing_left(added, envelope)
    assert pair_forget.FORGOTTEN in _codes(envelope)


def test_the_plan_alone_already_plans_no_removal_from_the_copy(added, cfg):
    _put_back(added, added.copy)
    envelope = exited(sync(rekordbox="skip", account="skip"))
    assert not [item for item in envelope["data"]["items"] if item["action"] == "remove"]
    assert _pair(cfg, added.made).rekordbox is None


def test_a_record_with_no_count_reads_as_it_always_did(added, cfg):
    """A removal rekordbox made is still taken off the account, and a copy put back reads as one."""
    _edit(cfg, added.made, counted=None)
    added.rekordbox_remove(added.opener, "2")
    exited(sync())
    assert added.account.playlists[added.made] == ["t1", "t3", "t4"]
    assert _pair(cfg, added.made).counted is not None


def test_a_database_at_or_past_the_count_keeps_the_memory_and_a_removal_there_holds(added, cfg):
    added.rekordbox_remove(added.opener, "4")
    envelope = exited(sync())
    assert added.account.playlists[added.made] == ["t1", "t2", "t3"]
    assert pair_forget.FORGOTTEN not in _codes(envelope)


def test_only_the_pairs_remembered_from_a_later_database_are_let_go_of(added, cfg):
    store = pairs.PairStore(cfg)
    counted = _pair(cfg, added.made).counted
    assert store.forget_rekordbox(above=counted) == ()
    assert _pair(cfg, added.made).rekordbox is not None
    store.count(added.made, counted - 1)
    assert _pair(cfg, added.made).counted == counted
    assert store.forget_rekordbox(above=counted - 1) == (added.made,)


# a copy that counted past the pair (R-3308)


def _rekordbox(world, statement: str, *args) -> None:
    """One change as rekordbox makes it: its count raised, then ``statement``, whose ``:n`` is that number."""
    _counts_one_more(world)
    count = world.sql("SELECT int_1 FROM agentRegistry WHERE registry_id = 'localUpdateCount'")[0][0]
    world.sql(statement.replace(":n", str(count)), *args)


def _plays(world, times: int = 1) -> None:
    """``times`` tracks played, each a row of a history list rekordbox stamps."""
    for _each in range(times):
        said = world.sql("SELECT COUNT(*) FROM djmdSongHistory")[0][0]
        _rekordbox(
            world,
            "INSERT INTO djmdSongHistory (ID, HistoryID, ContentID, TrackNo, rb_local_deleted, rb_local_usn, "
            "created_at, updated_at) VALUES (?, 'h1', '5', 1, 0, :n, '2026-12-01', '2026-12-01')",
            f"{'copy' if getattr(world, 'back', False) else 'live'}-{said}",
        )


def _taken_off(world, content_id: str) -> None:
    """A track taken off the playlist in rekordbox: its row deleted outright, the ones after it renumbered (A86, A240)."""
    playlist, at = world.sql(
        "SELECT PlaylistID, TrackNo FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = ?",
        world.opener, content_id,
    )[0]
    _rekordbox(world, "DELETE FROM djmdSongPlaylist WHERE PlaylistID = ? AND ContentID = ?", playlist, content_id)
    _rekordbox(
        world,
        "UPDATE djmdSongPlaylist SET TrackNo = TrackNo - 1, rb_local_usn = :n WHERE PlaylistID = ? AND TrackNo > ?",
        playlist, at,
    )


def _back_and_past(world, by: int = 3) -> None:
    """The copy put back by hand, then played on until it has counted ``by`` past what the pair says."""
    counted = _pair(world.cfg, world.made).counted
    _put_back(world, world.copy)
    world.back = True
    now = world.sql("SELECT int_1 FROM agentRegistry WHERE registry_id = 'localUpdateCount'")[0][0]
    assert now < counted
    _plays(world, counted + by - now)


def test_a_copy_that_counted_past_the_pair_is_told_by_its_rows(added, cfg):
    _back_and_past(added)
    envelope = exited(sync())
    _nothing_left(added, envelope)
    assert pair_forget.FORGOTTEN in _codes(envelope)
    envelope = exited(sync())
    _nothing_left(added, envelope)
    assert pair_forget.FORGOTTEN not in _codes(envelope)


def test_a_track_taken_off_in_rekordbox_goes_off_the_account_with_every_row_since_stamped_later(added, cfg):
    _plays(added, 2)
    _taken_off(added, "2")
    _plays(added, 2)
    envelope = exited(sync())
    assert added.account.playlists[added.made] == ["t1", "t3", "t4"]
    assert added.held(added.opener) == ["1", "3", "4"]
    assert pair_forget.FORGOTTEN not in _codes(envelope)


def test_one_taken_off_with_no_count_and_no_stamps_kept_goes_off_as_it_always_did(added, cfg):
    raw = json.loads(_store(cfg).read_text())
    del raw["stamps"], raw["pairs"][added.made]["counted"]
    _store(cfg).write_text(json.dumps(raw))
    _taken_off(added, "2")
    envelope = exited(sync())
    assert added.account.playlists[added.made] == ["t1", "t3", "t4"]
    assert pair_forget.FORGOTTEN not in _codes(envelope)
    assert _pair(cfg, added.made).counted is not None and pairs.PairStore(cfg)._document().stamps is not None


def test_a_verb_that_plans_no_pair_and_sees_the_copy_first_leaves_the_sign_told(added, cfg):
    """``sync twins`` remembers the database it wrote, and the next sync still takes nothing off."""
    _back_and_past(added)
    pair_forget.remember(cfg, ["another-playlist"])
    assert _pair(cfg, added.made).forgotten
    _plays(added)
    envelope = exited(sync())
    _nothing_left(added, envelope)
    assert pair_forget.FORGOTTEN in _codes(envelope)


def test_rows_that_say_so_let_go_of_every_pair_one_with_no_count_too(added, cfg):
    second = added.in_gig_ready("Closer", "5")
    exited(sync())
    other = added.titled("GIG READY Closer")
    _edit(cfg, other, counted=None)
    _back_and_past(added)
    exited(sync(rekordbox="skip", account="skip"))
    for account_id in (added.made, other):
        held = _pair(cfg, account_id)
        assert held.rekordbox is None and held.forgotten and held.account is not None
    assert second and pairs.PairStore(cfg)._document().stamps is None


def test_a_copy_is_told_by_a_number_the_last_deletion_before_the_sync_had_taken(added, cfg):
    """A deletion is on no row, so what is kept reaches the count and not the last row stamped."""
    _plays(added)
    added.copy = _copy(added, "later.db")
    _taken_off(added, "4")
    pair_forget.remember(cfg, [added.made])
    kept = pairs.PairStore(cfg)._document().stamps
    assert kept.upto == _pair(cfg, added.made).counted == max(kept.rows) + 2
    _back_and_past(added, by=1)
    assert pair_forget.FORGOTTEN in _codes(exited(sync()))


def test_a_later_reading_with_rekordbox_open_takes_nothing_from_what_is_kept(added, cfg, monkeypatch):
    _plays(added)
    added.copy = _copy(added, "later.db")
    _plays(added)
    pair_forget.remember(cfg, [added.made])
    kept = pairs.PairStore(cfg)._document().stamps
    monkeypatch.setattr(pair_forget.rb_writer, "rekordbox_processes_running", _open)
    pair_forget.remember(cfg, [added.made])
    monkeypatch.setattr(pair_forget.rb_writer, "rekordbox_processes_running", lambda: "")
    assert pairs.PairStore(cfg)._document().stamps == kept
    _back_and_past(added, by=1)
    assert pair_forget.FORGOTTEN in _codes(exited(sync()))


def test_an_older_copy_lets_go_of_a_pair_with_no_count_beside_one_with(added, cfg):
    added.in_gig_ready("Closer", "5")
    exited(sync())
    _edit(cfg, added.made, counted=None)
    _put_back(added, added.copy)
    assert pair_forget.FORGOTTEN in _codes(exited(sync()))
    assert added.account.playlists[added.made] == ALL


def test_stamps_past_the_databases_count_go_with_a_pair_that_says_none(added, cfg):
    """No pair says a count, and what is kept is of a later database all the same."""
    _edit(cfg, added.made, counted=None)
    _plays(added)
    pair_forget.remember(cfg, ["another-playlist"])
    _put_back(added, added.copy)
    pair_forget.remember(cfg, ["another-playlist"])
    count = added.sql("SELECT int_1 FROM agentRegistry WHERE registry_id = 'localUpdateCount'")[0][0]
    assert pairs.PairStore(cfg)._document().stamps.upto == count
    assert _pair(cfg, added.made).rekordbox is None
    _plays(added, 6)
    exited(sync())
    assert added.account.playlists[added.made] == ALL


def test_stamps_past_the_databases_count_go_though_every_pair_counts_fewer(added, cfg):
    """They were kept with a pair the record no longer holds, and one synced before the copy keeps its memory."""
    held = _copy(added, "later.db")
    _plays(added, 2)
    pair_forget.remember(cfg, ["another-playlist"])
    _put_back(added, held)
    pair_forget.remember(cfg, ["another-playlist"])
    count = added.sql("SELECT int_1 FROM agentRegistry WHERE registry_id = 'localUpdateCount'")[0][0]
    assert pairs.PairStore(cfg)._document().stamps.upto == count
    assert _pair(cfg, added.made).rekordbox is not None


def _open() -> str:
    return "rekordbox"


def _unread() -> str:
    raise refuse("rekordbox-running", "a process could not be read", origin=("tests", "pairs"))


@pytest.mark.parametrize("asked", (_open, _unread))
def test_a_number_given_out_whose_row_was_not_yet_stamped_is_no_sign(added, cfg, monkeypatch, asked):
    """rekordbox open as the sync read it, or not known closed, which may count before it writes the row."""
    _plays(added)
    _counts_one_more(added)
    monkeypatch.setattr(pair_forget.rb_writer, "rekordbox_processes_running", asked)
    pair_forget.remember(cfg, [added.made])
    count = _pair(cfg, added.made).counted
    assert pairs.PairStore(cfg)._document().stamps.upto == count - 2
    monkeypatch.setattr(pair_forget.rb_writer, "rekordbox_processes_running", lambda: "")
    for number, content_id in ((count, "1"), (count - 1, "3")):
        added.sql("UPDATE djmdContent SET rb_local_usn = ? WHERE ID = ?", number, content_id)
    _taken_off(added, "2")
    exited(sync())
    assert added.account.playlists[added.made] == ["t1", "t3", "t4"]


def _renumbers(world) -> None:
    """Every row of the playlist given one number, as renumbering a long one does (A240)."""
    _rekordbox(world, "UPDATE djmdSongPlaylist SET rb_local_usn = :n WHERE PlaylistID = ?", world.opener)


@pytest.mark.parametrize("back", (True, False), ids=("the-copy-is-told", "a-removal-goes"))
def test_a_number_on_more_rows_than_are_kept_leaves_those_before_it(added, cfg, monkeypatch, back):
    monkeypatch.setattr(pair_forget, "ROWS_A_NUMBER", 3)
    monkeypatch.setattr(pair_forget, "STAMPS_KEPT", 3)
    _plays(added)
    _renumbers(added)
    pair_forget.remember(cfg, [added.made])
    kept, counted = pairs.PairStore(cfg)._document().stamps, _pair(cfg, added.made).counted
    assert kept.rows[counted] == frozenset() and len(kept.rows[counted - 1]) == 1
    assert kept.since < counted - 1 and kept.upto == counted
    if back:
        _back_and_past(added)
        envelope = exited(sync())
        _nothing_left(added, envelope)
        assert pair_forget.FORGOTTEN in _codes(envelope)
        return
    _taken_off(added, "2")
    exited(sync())
    assert added.account.playlists[added.made] == ["t1", "t3", "t4"]


def test_the_rows_kept_stop_at_a_whole_number_and_say_nothing_below_it(added, cfg, monkeypatch):
    """Tracks played beyond what is kept, and a number half of whose rows there is room for."""
    monkeypatch.setattr(pair_forget, "STAMPS_KEPT", 6)
    _plays(added, 9)
    pair_forget.remember(cfg, [added.made])
    kept, counted = pairs.PairStore(cfg)._document().stamps, _pair(cfg, added.made).counted
    assert (kept.since, sorted(kept.rows)) == (counted - 6, list(range(counted - 5, counted + 1)))
    _renumbers(added)
    _plays(added, 3)
    pair_forget.remember(cfg, [added.made])
    kept, counted = pairs.PairStore(cfg)._document().stamps, _pair(cfg, added.made).counted
    assert (kept.since, sorted(kept.rows)) == (counted - 3, [counted - 2, counted - 1, counted])
    _taken_off(added, "2")
    exited(sync())
    assert added.account.playlists[added.made] == ["t1", "t3", "t4"]


# what the next sync does


def test_a_removal_made_before_the_copy_still_holds(world, cfg):
    opener = world.in_gig_ready("Opener", "1", "2", "3")
    exited(sync())
    made = world.titled("GIG READY Opener")
    world.rekordbox_remove(opener, "2")
    exited(sync())
    held = _copy(world)
    world.account.playlists[made].append("t4")
    exited(sync())
    _put_back(world, held)
    exited(sync())
    assert world.account.playlists[made] == ["t1", "t3", "t4"]
    assert world.held(opener) == ["1", "3", "4"]


def test_a_removal_synced_since_the_copy_comes_back_on_both_and_is_said(added):
    added.account.playlists[added.made].remove("t1")
    exited(sync())
    assert added.held(added.opener) == ["2", "3", "4"]
    _put_back(added, added.copy)
    envelope = exited(sync())
    assert sorted(added.account.playlists[added.made]) == ALL
    assert sorted(added.held(added.opener)) == ["1", "2", "3", "4"]
    said = next(w["message"] for w in envelope["warnings"] if w["code"] == pair_forget.FORGOTTEN)
    assert "may come back" in said


def test_a_removal_made_after_the_next_sync_holds_again(added, cfg):
    _put_back(added, added.copy)
    exited(sync())
    added.rekordbox_remove(added.opener, "3")
    exited(sync())
    assert added.account.playlists[added.made] == ["t1", "t2", "t4"]


def test_a_pair_whose_sides_already_agree_is_remembered_anew(added, cfg):
    pairs.PairStore(cfg).forget_rekordbox()
    exited(sync())
    held = _pair(cfg, added.made)
    assert [one.content_id for one in held.rekordbox] == ["1", "2", "3", "4"] and not held.forgotten


def test_a_pair_first_synced_after_the_restore_adds_only(world, cfg):
    first = world.in_gig_ready("Opener", "1", "2")
    held = _copy(world)
    exited(sync())
    made = world.titled("GIG READY Opener")
    pairs.PairStore(cfg).unmark(made, first)
    _put_back(world, held)
    world.account.playlists[made].append("t5")
    exited(sync(["sync", "pair", made, "--rekordbox", first]))
    assert world.account.playlists[made] == ["t1", "t2", "t5"]
    assert world.held(first) == ["1", "2", "5"]


def test_the_accounts_order_leads_where_rekordbox_stands_in_the_restored_one(added, cfg):
    added.account.playlists[added.made][:] = ["t4", "t3", "t2", "t1"]
    exited(sync())
    assert added.held(added.opener) == ["4", "3", "2", "1"]
    _put_back(added, added.copy)
    exited(sync())
    assert added.account.playlists[added.made] == ["t4", "t3", "t2", "t1"]
    assert added.held(added.opener) == ["4", "3", "2", "1"]


def test_a_made_playlist_the_restored_database_lacks_is_made_again_and_never_released(world, cfg):
    gig = world.folder("GIG READY")
    held = _copy(world)
    world.playlist("Opener", "1", "2", under=gig)
    _counts_one_more(world)
    exited(sync())
    made = world.titled("GIG READY Opener")
    _put_back(world, held)
    envelope = exited(sync())
    assert pair_model.MADE_AGAIN in _codes(envelope)
    assert made not in pairs.PairStore(cfg).released().account
    exited(sync())
    again = _pair(cfg, made)
    assert world.held(again.rekordbox_id) == ["1", "2"]
    assert world.account.playlists[made] == ["t1", "t2"]


def test_a_playlist_made_in_rekordbox_with_the_account_left_is_made_again_too(world, cfg):
    world.in_gig_ready("Closer", "3")
    exited(sync())
    held = _copy(world)
    made = on_account(world, "GIG READY Opener", "GIG READY", "t1", "t2")
    _counts_one_more(world)
    _skipping("account")
    assert _pair(cfg, made).counted is not None
    _put_back(world, held)
    exited(sync())
    exited(sync())
    assert made not in pairs.PairStore(cfg).released().account
    assert world.held(_pair(cfg, made).rekordbox_id) == ["1", "2"]


def test_a_made_playlist_deleted_by_hand_is_still_released(added, cfg):
    pairs.PairStore(cfg).forget_rekordbox()
    added.delete_rekordbox(added.opener)
    exited(sync())
    assert added.made in pairs.PairStore(cfg).released().account


# a sync that stopped, or skipped rekordbox, before the database was replaced


def _replaced(pair, held: Path, how: str) -> None:
    """The copy ``held`` back in place, by the restore's own clearing or by hand."""
    if how == "restored":
        pairs.PairStore(pair.world.cfg).forget_rekordbox()
    _put_back(pair.world, held)
    pair.right()


HOW = pytest.mark.parametrize("how", ("restored", "by-hand"))


@HOW
def test_what_a_stopped_sync_put_on_the_account_stays_and_its_order_is_finished(pair, how):
    """Its row went with the old database, which reads as a person taking it off since."""
    held = _copy(pair.world)
    _first_wrote_rekordbox(pair)
    _replaced(pair, held, how)
    assert pair.held == ["1", "2"]
    exited(sync())
    _settled_as(pair, "1", "3", "2", "5")


@HOW
def test_a_stopped_order_is_finished_on_the_account_and_not_the_restored_one(pair, how):
    held = _copy(pair.world)
    _counts_one_more(pair.world)
    _first_sent_moves(pair)
    _replaced(pair, held, how)
    for _ in range(3):
        pair.right()
        exited(sync())
    _settled_as(pair, "1", "3", "2")


@HOW
def test_what_a_sync_that_skipped_rekordbox_put_on_the_account_stays(pair, how):
    held = _copy(pair.world)
    pair.puts("1", "2", "3", add=("3",))
    _counts_one_more(pair.world)
    _skipping("rekordbox")
    assert pair.provider.members == ["t1", "t2", "t3"]
    _replaced(pair, held, how)
    exited(sync())
    _settled_as(pair, "1", "2", "3")


@HOW
@pytest.mark.parametrize("move", (1, 2))
def test_an_order_the_old_rekordbox_led_is_finished_and_the_restored_one_is_no_reorder(pair, how, move):
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    held = _copy(pair.world)
    pair.puts(*"4321")
    _counts_one_more(pair.world)
    pair.stopped_by(lands=True, move=move)
    _replaced(pair, held, how)
    for _ in range(4):
        pair.right()
        exited(sync())
    _settled_as(pair, *"4321")


@pytest.mark.parametrize("stops", ("one", "two", "one-since"))
def test_a_stop_from_before_says_nothing_of_rekordbox_and_all_it_did_of_the_account(pair, monkeypatch, stops):
    store = pairs.PairStore(pair.world.cfg)
    _first_wrote_rekordbox(pair)
    if stops == "one-since":
        store.forget_rekordbox()
    if stops != "one":
        pair.stopped_by(lands=True, rekordbox="skip", move=1)
    if stops != "one-since":
        store.forget_rekordbox()
    read = []
    real = pair_read._Reader.stopped_write

    def kept(self, account_id, held):
        before = real(self, account_id, replace(held, forgotten=""))
        read.append((before, real(self, account_id, held)))
        return read[-1][1]

    monkeypatch.setattr(pair_read._Reader, "stopped_write", kept)
    pair.right()
    exited(sync())
    before, after = read[0]
    assert before.bases and after.bases == ()
    if stops == "one-since":
        return
    assert before.rekordbox and (before.written if stops == "one" else before.row_order)
    assert (after.written, after.rekordbox, after.row_order, after.leader) == (False, (), None, "account")
    assert after.owed is None or (after.owed.rekordbox, after.owed.leader) == ((), "account")
    assert after == replace(
        before, bases=(), written=False, rekordbox=(), row_order=None, leader="account", owed=after.owed
    )


def test_an_order_kept_by_a_sync_that_skipped_a_side_leaves_the_accounts_to_lead(pair):
    pair.puts("1", "2", "3", "4", add=("3", "4"))
    exited(sync())
    held = _copy(pair.world)
    pair.puts(*"4321")
    _counts_one_more(pair.world)
    _skipping("rekordbox")
    _replaced(pair, held, "by-hand")
    exited(sync())
    _settled_as(pair, *"4321")
    _on_tidal(pair, "1423")
    exited(sync())
    _settled_as(pair, *"1423")


# the record


def test_what_is_let_go_of_is_rekordboxs_and_everything_the_account_said_stays(cfg):
    order = pairs.OrderLeft(
        account=("t1", "t2"), rekordbox=("1", "2"), leader="rekordbox", at="2026-10-01T00:00:00Z",
        owed=("1",), returned=("t2",), finishing="a-run", added=("t2",),
        before=(pairs.OrderLeft(account=("t1",), rekordbox=("1",), leader="", at=""),),
    )
    pair = pairs.Pair(
        account_id="a", rekordbox_id="9", name="Opener", marked="2026-10-01T00:00:00Z",
        synced="2026-10-02T00:00:00Z", account=("t1", "t2"),
        rekordbox=(pairs.Membership("1", "11"),), links={"t1": "1"}, twin=True, made=True,
        folder="GIG READY", account_added={"t1": "2026-10-01"}, added_own=("t1",), on_hold={"t8": "x"},
        seen=("t1",), seen_at="2026-10-02T00:00:00Z", kept_off=("t3",), returned=("t4",),
        left=("t1",), left_at="2026-10-02T00:00:00Z", order_left=order, asked={"t2": {"row": "2"}},
        owed=("2",), put_before=("t1",), order_told=True, counted=7,
        matched={"t1": {"1": "a-uuid"}}, rows_out={"4": {"at": "2026-10-02T00:00:00Z"}},
    )
    left = pair.without_rekordbox("2026-10-03T00:00:00Z")
    gone = {"rekordbox", "owed", "order_told", "order_left", "counted", "forgotten", "matched", "rows_out"}
    for name in pairs.Pair.__dataclass_fields__:
        if name not in gone:
            assert getattr(left, name) == getattr(pair, name), name
    assert (left.rekordbox, left.owed, left.order_told, left.counted) == (None, (), False, None)
    assert dict(left.matched) == {} and replace(left, matched=pair.matched).remembers_rekordbox
    assert dict(left.rows_out) == {} and replace(left, rows_out=pair.rows_out).remembers_rekordbox
    assert left.forgotten == "2026-10-03T00:00:00Z"
    after = left.order_left
    assert (after.rekordbox, after.leader, after.owed, after.returned) == ((), "account", None, ())
    assert (after.account, after.finishing, after.added) == (("t1", "t2"), "a-run", ("t2",))
    assert (after.before[0].rekordbox, after.before[0].leader) == ((), "")
    assert pair.remembers_rekordbox and not left.remembers_rekordbox


@pytest.mark.parametrize("said", ({"counted": "7"}, {"counted": True}, {"forgotten": 3}))
def test_a_count_or_a_time_that_is_not_one_refuses_the_record(added, cfg, said):
    _edit(cfg, added.made, **said)
    with pytest.raises(CratekitError):
        pairs.PairStore(cfg).all()


@pytest.mark.parametrize(
    "said",
    (
        [],
        {"since": "7", "upto": 9, "rows": {}},
        {"since": 7, "rows": {}},
        {"since": 7, "upto": 9},
        {"since": 7, "upto": 9, "rows": {"x": ["a 1"]}},
        {"since": 7, "upto": 9, "rows": {"8": "a 1"}},
    ),
)
def test_stamps_that_are_not_a_record_of_them_refuse_it(added, cfg, said):
    raw = json.loads(_store(cfg).read_text())
    raw["stamps"] = said
    _store(cfg).write_text(json.dumps(raw))
    with pytest.raises(CratekitError):
        pairs.PairStore(cfg).all()


# the inventory


def test_the_inventory_says_the_pairs_are_cleared():
    entry = next(one for one in state_files.STATE_FILES if one.key == "playlist_pairs")
    assert entry.describes_database is state_files.DescribesDatabase.CLEARED
