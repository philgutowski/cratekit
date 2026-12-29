"""U1238: a playlist renamed on the account has its twin renamed in rekordbox by ``crate sync pair``."""

from __future__ import annotations

from contextlib import suppress
from dataclasses import replace

import pytest

from cratekit.core import rb_writer
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_cli, pair_rename
from cratekit.write import playlist_pair
from tests._sync_builders import exited, pair_decide
from tests.cli_drive import drive
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_twins import World, _codes, backfill, sync_pair
from tests.test_sync_twins import db as db  # noqa: PLC0414
from tests.test_sync_twins import world as world  # noqa: PLC0414

ACCOUNT = "acc-mia"
VERB = ["sync", "pair"]


def tidal(w: World, name: str, account: str = ACCOUNT) -> None:
    """The account playlist renamed there."""
    w.account.titles[account] = name
    w.catalogue.account = [
        type(one)(playlist_id=one.playlist_id, name=name) if one.playlist_id == account else one
        for one in w.catalogue.account
    ]


def by_hand(w: World, twin: str, name: str) -> None:
    """The twin renamed in rekordbox."""
    w.write("UPDATE djmdPlaylist SET Name = ? WHERE ID = ?", name, twin)


def name(w: World, twin: str) -> str:
    return str(w.sql("SELECT Name FROM djmdPlaylist WHERE ID = ?", twin)[0][0])


def held(w: World, account: str = ACCOUNT) -> pairs.Pair:
    return pairs.PairStore(w.cfg).get(account)


def rows(w: World, twin: str) -> list[tuple]:
    """Every membership of the twin as the database holds it, marked ones and numbers included."""
    return w.sql(
        "SELECT ID, ContentID, TrackNo, rb_local_deleted FROM djmdSongPlaylist WHERE PlaylistID = ? "
        "ORDER BY ID", twin,
    )


def gate(*args: str) -> dict:
    """The verb stopped at its rekordbox gate."""
    envelope = exited(drive([*VERB, *args]), ExitCode.DECISION_REQUIRED)
    assert envelope["cause"]["detail"]["gate"] == pair_cli.REKORDBOX_GATE
    return envelope


def quiet(envelope: dict) -> None:
    """The sync planned nothing, asked nothing and said nothing of a name."""
    assert envelope["outcome"] == "no_op", envelope
    assert not {pair_rename.KEPT, pair_rename.REFUSED} & _codes(envelope), envelope["warnings"]


def message(envelope: dict, code: str) -> str:
    (found,) = [one["message"] for one in envelope["warnings"] if one["code"] == code]
    return found


@pytest.fixture
def mia(world) -> str:
    """``Mia Warmup`` on the account, its twin made and both sides synced: the twin's id."""
    world.playlist(ACCOUNT, "DOWNLOADED Mia Warmup", ["t3", "t1", "t2"])
    exited(backfill())
    exited(sync_pair())
    twin = world.twin("Mia Warmup")
    tidal(world, "Mia Warmup")
    pairs.PairStore(world.cfg).named(ACCOUNT, name="Mia Warmup")
    assert held(world).twin and held(world).name == "Mia Warmup"
    return twin


# The brief's scenarios


def test_renamed_on_the_account_renames_the_twin_and_nothing_else(world, mia):
    tidal(world, "Mia Peak")
    before, pair = rows(world, mia), held(world)
    envelope = exited(sync_pair())
    assert envelope["data"]["totals"]["rekordbox_renamed"] == 1
    assert "1 renamed in rekordbox" in message(envelope, pair_cli.WRITTEN)
    assert name(world, mia) == "Mia Peak" and rows(world, mia) == before
    after = held(world)
    assert (after.name, after.own_name) == ("Mia Peak", "")
    assert (after.rekordbox_id, after.rekordbox, after.account) == (mia, pair.rekordbox, pair.account)
    quiet(exited(drive(VERB)))


def test_renamed_on_both_sides_keeps_the_rekordbox_name_and_says_so_once(world, mia):
    tidal(world, "Mia Peak")
    by_hand(world, mia, "Mia Floor")
    envelope = exited(drive(VERB))
    assert envelope["outcome"] == "no_op"
    said = message(envelope, pair_rename.KEPT)
    assert "'Mia Floor', on the account 'Mia Peak'" in said and "1 custom playlist twin(s)" in said
    assert name(world, mia) == "Mia Floor"
    quiet(exited(drive(VERB)))
    # A LATER RENAME ON THE ACCOUNT is said again, once, and the name stands.
    tidal(world, "Mia Late")
    assert "on the account 'Mia Late'" in message(exited(drive(VERB)), pair_rename.KEPT)
    quiet(exited(drive(VERB)))
    assert name(world, mia) == "Mia Floor"


def test_a_name_both_sides_took_is_still_the_persons_when_the_account_moves_on(world, mia):
    tidal(world, "Mia Peak")
    by_hand(world, mia, "Mia Peak")
    quiet(exited(drive(VERB)))
    tidal(world, "Mia Late")
    assert "'Mia Peak', on the account 'Mia Late'" in message(exited(drive(VERB)), pair_rename.KEPT)
    assert name(world, mia) == "Mia Peak"


def test_a_persons_name_the_account_takes_later_is_still_the_persons(world, mia):
    by_hand(world, mia, "Mia Floor")
    assert pair_rename.KEPT in _codes(exited(drive(VERB)))
    tidal(world, "Mia Floor")
    quiet(exited(drive(VERB)))
    tidal(world, "Mia Late")
    assert pair_rename.KEPT in _codes(exited(drive(VERB)))
    assert name(world, mia) == "Mia Floor"


def test_renamed_by_hand_in_rekordbox_alone_stands_and_is_said_once(world, mia):
    by_hand(world, mia, "Mia Floor")
    envelope = exited(drive(VERB))
    assert "'Mia Floor', on the account 'Mia Warmup'" in message(envelope, pair_rename.KEPT)
    quiet(exited(drive(VERB)))
    assert name(world, mia) == "Mia Floor" and held(world).own_name == "Mia Floor"


def test_a_twin_given_its_account_name_back_follows_again(world, mia):
    by_hand(world, mia, "Mia Floor")
    exited(drive(VERB))
    by_hand(world, mia, "Mia Warmup")
    quiet(exited(drive(VERB)))
    tidal(world, "Mia Floor")
    exited(sync_pair())
    assert name(world, mia) == "Mia Floor" and held(world).own_name == ""
    tidal(world, "Mia Peak")
    exited(sync_pair())
    assert name(world, mia) == "Mia Peak"


def test_back_to_the_first_name_is_carried_back_or_was_never_a_change(world, mia):
    tidal(world, "Mia Peak")
    tidal(world, "Mia Warmup")
    quiet(exited(drive(VERB)))
    tidal(world, "Mia Peak")
    exited(sync_pair())
    tidal(world, "Mia Warmup")
    exited(sync_pair())
    assert name(world, mia) == "Mia Warmup"


@pytest.mark.parametrize("folder", [False, True])
def test_a_name_the_folder_holds_is_refused_by_name_until_it_is_free(world, mia, folder):
    other = world.make("Mia Peak", parent=world.folder()[0], folder=folder)
    tidal(world, "Mia Peak")
    for _ in range(2):
        envelope = exited(drive(VERB))
        assert envelope["outcome"] == "no_op"
        said = message(envelope, pair_rename.REFUSED)
        assert "'Mia Warmup', since its folder already holds" in said and "'Mia Peak'" in said
    assert (name(world, mia), held(world).name) == ("Mia Warmup", "Mia Warmup")
    by_hand(world, other, "Other")
    exited(sync_pair())
    assert name(world, mia) == "Mia Peak"


def test_a_refused_name_holds_back_nothing_else_of_the_pair(world, mia):
    world.make("Mia Peak", parent=world.folder()[0])
    tidal(world, "Mia Peak")
    world.account.playlists[ACCOUNT].append("t4")
    envelope = exited(sync_pair())
    assert pair_rename.REFUSED in _codes(envelope)
    assert world.held(mia) == ["3", "1", "2", "4"]
    assert (name(world, mia), held(world).name) == ("Mia Warmup", "Mia Warmup")


@pytest.mark.parametrize("why", ["elsewhere", "removed"])
def test_a_name_held_in_another_folder_or_by_a_removed_node_is_free(world, mia, why):
    other = world.make("Mia Peak", parent=world.folder()[0] if why == "removed" else "")
    if why == "removed":
        world.write("UPDATE djmdPlaylist SET rb_local_deleted = 1 WHERE ID = ?", other)
    tidal(world, "Mia Peak")
    exited(sync_pair())
    assert name(world, mia) == "Mia Peak"


def test_a_pair_recorded_with_no_name_is_never_renamed(world, mia):
    pairs.PairStore(world.cfg).named(ACCOUNT, name="")
    tidal(world, "Mia Peak")
    assert pair_rename.KEPT in _codes(exited(drive(VERB)))
    assert name(world, mia) == "Mia Warmup"
    tidal(world, "Mia Late")
    assert pair_rename.KEPT in _codes(exited(drive(VERB)))
    assert name(world, mia) == "Mia Warmup"


def test_a_pair_recorded_with_no_name_whose_sides_agree_is_said_nothing_of(world, mia):
    pairs.PairStore(world.cfg).named(ACCOUNT, name="")
    quiet(exited(drive(VERB)))
    assert held(world).own_name == ""


# The gate, the rehearsal and the write


def test_the_gate_the_digest_and_the_rule_carry_the_rename(world, mia):
    tidal(world, "Mia Peak")
    first = gate()["cause"]["detail"]["shown"]
    (item,) = first["items"]
    assert item == {
        "pair": ACCOUNT, "side": "rekordbox", "action": "rename", "was": "Mia Warmup",
        "name": "Mia Peak", "rekordbox_id": mia,
    }
    (row,) = first["pairs to sync"]
    assert row["renamed_to"] == "Mia Peak" and row["writes"] is True
    assert "renamed in rekordbox from 'Mia Warmup' to 'Mia Peak'" in first[f"pair {ACCOUNT}"]
    assert first["plan writes"] == {"adds": 0, "changes": 1}
    tidal(world, "Mia Late")
    assert gate()["cause"]["detail"]["shown"]["digest"] != first["digest"]


def test_a_rename_is_refused_unrehearsed_and_its_rehearsal_writes_the_copy_alone(world, mia):
    tidal(world, "Mia Peak")
    run_id = gate()["run_id"]
    exited(drive(["run", "decide", run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "a-person"]))
    refused = drive(["--run", run_id, *VERB])[1]
    assert refused["cause"]["reason"] == "rehearsal-required", refused
    rehearsed = exited(drive(["--run", run_id, *VERB, "--rehearse"]))
    assert rehearsed["data"]["totals"]["rehearsal"]["renamed"] == 1
    assert rehearsed["data"]["totals"]["rekordbox_renames"] == 1
    assert "1 renamed" in message(rehearsed, pair_cli.REHEARSED)
    assert (name(world, mia), held(world).name) == ("Mia Warmup", "Mia Warmup")


@pytest.mark.parametrize("skipped", [pair_cli.REKORDBOX_GATE, pair_cli.ACCOUNT_GATE])
def test_a_side_skipped_leaves_the_rename_owed_or_done(world, mia, skipped):
    tidal(world, "Mia Peak")
    run_id = gate()["run_id"]
    for one in (pair_cli.REKORDBOX_GATE, pair_cli.ACCOUNT_GATE):
        exited(pair_decide([run_id, one, "skip" if one == skipped else "apply", "--actor", "a-person"]))
        code, envelope = drive(["--run", run_id, *VERB])
    assert code == int(ExitCode.OK), envelope
    done = "Mia Warmup" if skipped == pair_cli.REKORDBOX_GATE else "Mia Peak"
    assert (name(world, mia), held(world).name) == (done, done)
    exited(sync_pair())
    assert (name(world, mia), held(world).name) == ("Mia Peak", "Mia Peak")


@pytest.mark.parametrize("since", ["renamed", "taken"])
def test_a_twin_renamed_or_a_name_taken_since_the_gate_refuses_with_nothing_written(world, mia, since):
    tidal(world, "Mia Peak")
    run_id = gate()["run_id"]
    exited(pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "a-person"]))
    exited(drive(["--run", run_id, *VERB]), ExitCode.DECISION_REQUIRED)
    if since == "renamed":
        by_hand(world, mia, "Mia Floor")
    else:
        world.make("Mia Peak", parent=world.folder()[0])
    exited(pair_decide([run_id, pair_cli.ACCOUNT_GATE, "apply", "--actor", "a-person"]))
    refused = drive(["--run", run_id, *VERB])[1]
    assert refused["cause"]["reason"] == "decision-stale", refused
    assert ("was renamed in rekordbox since" if since == "renamed" else "already holds") in refused["cause"]["message"]
    assert name(world, mia) == ("Mia Floor" if since == "renamed" else "Mia Warmup")
    assert held(world).name == "Mia Warmup"


def test_a_rename_beside_a_changed_list_writes_both_and_alone_leaves_a_gap(world, mia):
    world.write("UPDATE djmdSongPlaylist SET TrackNo = TrackNo + 4 WHERE PlaylistID = ?", mia)
    before = rows(world, mia)
    tidal(world, "Mia Peak")
    exited(sync_pair())
    assert name(world, mia) == "Mia Peak" and rows(world, mia) == before
    tidal(world, "Mia Late")
    world.account.playlists[ACCOUNT].append("t4")
    exited(sync_pair())
    assert name(world, mia) == "Mia Late" and world.held(mia) == ["3", "1", "2", "4"]


def test_two_twins_that_would_take_one_name_are_both_refused(world, mia):
    world.playlist("acc-two", "DOWNLOADED Ola Warmup", ["t4"])
    exited(backfill())
    exited(sync_pair())
    two = world.twin("Ola Warmup")
    for account in (ACCOUNT, "acc-two"):
        tidal(world, "Same Name", account)
    said = message(exited(drive(VERB)), pair_rename.REFUSED)
    assert said.startswith("2 custom playlist twin(s)") and "would take the name 'Same Name'" in said
    assert (name(world, mia), name(world, two)) == ("Mia Warmup", "Ola Warmup")


def test_a_pair_made_by_hand_keeps_its_rekordbox_name_and_is_said_nothing_of(world, cfg):
    made = world.make("Rekordbox Name")
    world.rekordbox_add(made, "1")
    world.playlist(ACCOUNT, "Mia Warmup", ["t1"])
    exited(sync_pair(ACCOUNT, "--rekordbox", made))
    tidal(world, "Mia Peak")
    quiet(exited(drive(VERB)))
    assert name(world, made) == "Rekordbox Name"


def test_the_old_downloaded_prefix_is_no_part_of_the_name(world):
    world.playlist(ACCOUNT, "DOWNLOADED Mia Warmup", ["t1"])
    exited(backfill())
    exited(sync_pair())
    twin = world.twin("Mia Warmup")
    tidal(world, "Mia Warmup")
    quiet(exited(drive(VERB)))
    tidal(world, "DOWNLOADED Mia Peak")
    exited(sync_pair())
    assert name(world, twin) == "Mia Peak"


# The writer and the store, alone


def test_the_write_refuses_a_name_moved_or_taken_on_its_own_handle(world, mia, cfg):
    before = tuple(tuple(map(str, row[:2]))[::-1] for row in sorted(rows(world, mia), key=lambda r: r[2]))
    change = playlist_pair.Change(
        mia, before, order=tuple(key for key, _row in before), named="Mia Warmup", rename="Mia Peak"
    )
    assert change.empty
    world.make("Mia Peak", parent=world.folder()[0])
    for one in (change, replace(change, named="Older", rename="Free")):
        with world.opened() as handle, pytest.raises(CratekitError) as caught:
            playlist_pair.apply(cfg, handle, one, source="t", analysis_roots=[cfg.library.root])
        assert caught.value.cause.reason == "decision-stale"
        assert "was renamed since" in caught.value.cause.message
    assert name(world, mia) == "Mia Warmup"


def test_a_name_that_did_not_read_back_is_refused():
    written = playlist_pair.Written("1", 0, 0, 0, "s", name="Mia Warmup")
    with pytest.raises(CratekitError) as caught:
        playlist_pair.assert_read_back(written, playlist_pair.Change("1", (), named="x", rename="Mia Peak"))
    assert caught.value.cause.reason == "session-committed-unverified"


def test_a_handle_marked_adds_only_refuses_a_rename(world, mia, cfg):
    tidal(world, "Mia Peak")
    before = tuple(tuple(map(str, row[:2]))[::-1] for row in sorted(rows(world, mia), key=lambda r: r[2]))
    change = playlist_pair.Change(
        mia, before, order=tuple(key for key, _row in before), named="Mia Warmup", rename="Mia Peak"
    )
    with world.opened() as handle, rb_writer.adds_only(handle, True), pytest.raises(CratekitError) as caught:
        playlist_pair.apply(cfg, handle, change, source="t", analysis_roots=[cfg.library.root])
    assert caught.value.cause.reason == "adds-only-violated"
    assert name(world, mia) == "Mia Warmup"


def test_the_store_keeps_a_persons_name_and_reads_a_record_without_one(cfg):
    store = pairs.PairStore(cfg)
    assert store.named("a", name="x") is None
    store.mark("a", "1", name="x", twin=True)
    assert store.get("a").own_name == "" and "own_name" not in store.get("a").to_json()
    store.named("a", name="y", own="z")
    assert (store.get("a").name, store.get("a").own_name) == ("y", "z")


# A rename that landed in a command that then failed


def approved() -> list[str]:
    """The verb with both sides approved, its write next."""
    run_id = gate()["run_id"]
    exited(pair_decide([run_id, pair_cli.REKORDBOX_GATE, "apply", "--actor", "a-person"]))
    exited(drive(["--run", run_id, *VERB]), ExitCode.DECISION_REQUIRED)
    exited(pair_decide([run_id, pair_cli.ACCOUNT_GATE, "apply", "--actor", "a-person"]))
    return ["--run", run_id, *VERB]


@pytest.mark.parametrize("at", ["save", "record"])
def test_a_rename_that_landed_before_its_command_failed_is_still_ours(world, mia, monkeypatch, at):
    tidal(world, "Mia Peak")
    write = approved()
    with monkeypatch.context() as patch:
        if at == "save":
            real = rb_writer.commit_guarded

            def lands_then_raises(db, *args, **kwargs):
                real(db, *args, **kwargs)
                raise IsADirectoryError("the legacy playlist file could not be saved")

            patch.setattr(rb_writer, "commit_guarded", lands_then_raises)
        else:

            def full(*_args, **_kwargs):
                raise OSError(28, "No space left on device")

            patch.setattr(pairs.PairStore, "named", full)
        assert drive(write)[1]["outcome"] == "failed"
    assert (name(world, mia), held(world).name, held(world).naming) == ("Mia Peak", "Mia Warmup", "Mia Peak")
    quiet(exited(drive(VERB)))
    assert (held(world).name, held(world).own_name, held(world).naming) == ("Mia Peak", "", "")
    tidal(world, "Mia Late")
    exited(sync_pair())
    assert name(world, mia) == "Mia Late"


@pytest.mark.parametrize("how", [OSError, KeyboardInterrupt])
def test_a_rename_that_failed_with_nothing_landed_leaves_a_persons_name_theirs(world, mia, monkeypatch, how):
    tidal(world, "Mia Peak")
    write = approved()
    with monkeypatch.context() as patch:

        def refuses(*_args, **_kwargs):
            raise how("not written")

        patch.setattr(rb_writer, "commit_guarded", refuses)
        with suppress(KeyboardInterrupt):
            assert drive(write)[1]["outcome"] != "ok"
    assert (name(world, mia), held(world).naming) == ("Mia Warmup", "")
    by_hand(world, mia, "Mia Peak")
    quiet(exited(drive(VERB)))
    assert held(world).own_name == "Mia Peak"


def test_a_rename_killed_before_its_commit_is_offered_again_and_its_note_forgotten(world, mia):
    pairs.PairStore(world.cfg).naming(ACCOUNT, "Mia Peak")
    quiet(exited(drive(VERB)))
    assert (held(world).name, held(world).naming) == ("Mia Warmup", "")
    tidal(world, "Mia Peak")
    pairs.PairStore(world.cfg).naming(ACCOUNT, "Mia Peak")
    exited(sync_pair())
    assert (name(world, mia), held(world).name, held(world).naming) == ("Mia Peak", "Mia Peak", "")


@pytest.mark.parametrize("person", [False, True])
def test_an_older_run_continued_after_a_rename_puts_no_older_name_back(world, mia, person):
    world.playlist("acc-ola", "DOWNLOADED Ola Warmup", ["t4"])
    exited(backfill())
    exited(sync_pair())
    world.account.playlists["acc-ola"].append("t5")
    older = approved()
    tidal(world, "Mia Peak")
    exited(sync_pair(ACCOUNT))
    if person:
        by_hand(world, mia, "Mia Warmup")
    exited(drive(older))
    assert held(world).name == "Mia Peak"
    if not person:
        quiet(exited(drive(VERB)))
        tidal(world, "Mia Late")
    exited(sync_pair())
    assert name(world, mia) == ("Mia Warmup" if person else "Mia Late")
