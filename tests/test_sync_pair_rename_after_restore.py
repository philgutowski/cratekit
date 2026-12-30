"""R-3336: a twin an older database gave back a name of Cratekit's follows its account playlist again.

Each older database is put back both ways, by ``crate restore run`` and by a copy over the live one.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cratekit.core import config, session
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.outbound import pairs
from cratekit.sync import pair_cli, pair_forget, pair_rename
from cratekit.write import playlist_pair
from tests._sync_builders import exited, pair_decide
from tests.cli_drive import drive
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414
from tests.test_rebuild import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_rebuild import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_rebuild import cfg as cfg  # noqa: PLC0414
from tests.test_rebuild import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_rebuild import library as library  # noqa: PLC0414
from tests.test_sync_pair_after_restore import _copy, _put_back, _restored
from tests.test_sync_pair_rename import (
    ACCOUNT,
    VERB,
    approved,
    gate,
    held,
    message,
    name,
    quiet,
    rows,
    tidal,
)
from tests.test_sync_pair_rename import mia as mia  # noqa: PLC0414
from tests.test_sync_twins import _codes, sync_pair
from tests.test_sync_twins import db as db  # noqa: PLC0414
from tests.test_sync_twins import world as world  # noqa: PLC0414

HOW = pytest.mark.parametrize("how", ["restore", "copy"])


def typed(w, twin: str, name: str) -> None:
    """The twin renamed in rekordbox, which stamps the row with its next number and the time."""
    w.write("UPDATE agentRegistry SET int_1 = int_1 + 1 WHERE registry_id = 'localUpdateCount'")
    w.write(
        "UPDATE djmdPlaylist SET Name = ?, updated_at = strftime('%Y-%m-%d %H:%M:%f', 'now') || ' +00:00', "
        "rb_local_usn = (SELECT int_1 FROM agentRegistry WHERE registry_id = 'localUpdateCount') WHERE ID = ?",
        name, twin,
    )


def renamed(w, to: str) -> None:
    """The account playlist renamed, and the twin with it by a sync."""
    tidal(w, to)
    exited(sync_pair())


def kept(w) -> tuple[Path, frozenset[str]]:
    """The database as it stands: a person's copy, and the sessions before it, whose next one snapshots it."""
    return _copy(w, f"kept-{len(list(Path(w.cfg.library.db_path).parent.parent.glob('kept-*')))}.db"), _sessions(w)


def _sessions(w) -> frozenset[str]:
    return frozenset(one.session_id for one in session.records(w.cfg))


def back(w, how: str, older: tuple[Path, frozenset[str]]) -> None:
    """The database as :func:`kept` found it, put back by hand or by the verb."""
    copy, before = older
    if how == "copy":
        _put_back(w, copy)
    else:
        since = sorted(
            (one for one in session.records(w.cfg) if one.session_id not in before), key=lambda one: one.started
        )
        first, *later = [one.session_id for one in since]
        _restored(("restore", "run", first, *(word for one in later for word in ("--discard", one))))


@pytest.fixture
def older(world, mia) -> tuple[Path, frozenset[str]]:
    """The database with the twin named ``Mia Warmup``, which a sync has since renamed ``Mia Peak``."""
    found = kept(world)
    renamed(world, "Mia Peak")
    assert name(world, mia) == "Mia Peak"
    return found


# The brief's scenarios


@HOW
@pytest.mark.parametrize("now", ["Mia Peak", "Mia Late"])
def test_a_name_a_backup_brought_back_follows_the_account_again(world, mia, older, how, now):
    back(world, how, older)
    assert name(world, mia) == "Mia Warmup"
    tidal(world, now)
    before = rows(world, mia)
    said = gate()["cause"]["detail"]["shown"][f"pair {ACCOUNT}"]
    assert f"renamed in rekordbox from 'Mia Warmup' to '{now}'" in said
    envelope = exited(sync_pair())
    assert pair_rename.KEPT not in _codes(envelope)
    assert name(world, mia) == now and rows(world, mia) == before
    assert (held(world).name, held(world).own_name, held(world).forgotten) == (now, "", "")
    quiet(exited(drive(VERB)))
    renamed(world, "Mia Dawn")
    assert name(world, mia) == "Mia Dawn"


@HOW
@pytest.mark.parametrize("now", ["Mia Floor", "Mia Warmup"])
def test_a_name_typed_after_the_restore_stands_and_is_said_once(world, mia, older, how, now):
    """``Mia Warmup`` is one Cratekit gave the twin, and a person typed it all the same."""
    back(world, how, older)
    typed(world, mia, "Mia Middle")
    typed(world, mia, now)
    assert f"{now!r}, on the account 'Mia Peak'" in message(exited(sync_pair()), pair_rename.KEPT)
    assert held(world).own_name == now
    quiet(exited(drive(VERB)))
    tidal(world, "Mia Late")
    assert pair_rename.KEPT in _codes(exited(drive(VERB)))
    assert name(world, mia) == now


@HOW
@pytest.mark.parametrize("now", ["Mia Floor", "Mia Warmup"])
@pytest.mark.parametrize("synced", [True, False])
def test_a_name_a_person_gave_before_the_backup_stands(world, mia, older, how, now, synced):
    typed(world, mia, now)
    if synced:
        exited(drive(VERB))
        assert held(world).own_name == now
    found = kept(world)
    world.account.playlists[ACCOUNT].append("t4")
    exited(sync_pair())
    back(world, how, found)
    exited(sync_pair())
    tidal(world, "Mia Late")
    exited(sync_pair())
    assert name(world, mia) == now and held(world).own_name == now


@HOW
def test_a_name_kept_for_a_person_is_not_followed_past(world, mia, older, how):
    """The person's name went with the later database, and whose the twin is to name is a doubt."""
    typed(world, mia, "Mia Floor")
    exited(drive(VERB))
    back(world, how, older)
    assert pair_rename.KEPT in _codes(exited(sync_pair()))
    assert name(world, mia) == "Mia Warmup"


@HOW
def test_the_new_name_taken_in_the_backups_folder_is_refused_by_name_until_free(world, mia, how):
    other = world.make("Mia Peak", parent=world.folder()[0])
    found = kept(world)
    tidal(world, "Mia Peak")
    world.account.playlists[ACCOUNT].append("t4")
    exited(sync_pair())
    typed(world, other, "Other")
    exited(sync_pair())
    assert name(world, mia) == "Mia Peak"
    back(world, how, found)
    assert (name(world, mia), name(world, other)) == ("Mia Warmup", "Mia Peak")
    for _ in range(2):
        envelope = exited(sync_pair())
        said = message(envelope, pair_rename.REFUSED)
        assert "'Mia Warmup', since its folder already holds" in said and "'Mia Peak'" in said
        assert pair_rename.KEPT not in _codes(envelope)
    assert name(world, mia) == "Mia Warmup" and world.held(mia) == ["3", "1", "2", "4"]
    typed(world, other, "Other")
    exited(sync_pair())
    assert name(world, mia) == "Mia Peak"


@HOW
def test_a_pair_recorded_before_the_change_keeps_the_name_that_stands(world, mia, older, how):
    path = config.state_path("playlist_pairs", world.cfg)
    raw = json.loads(path.read_text())
    assert len(raw["pairs"][ACCOUNT].pop("given")) == 2
    path.write_text(json.dumps(raw))
    back(world, how, older)
    assert "'Mia Warmup', on the account 'Mia Peak'" in message(exited(sync_pair()), pair_rename.KEPT)
    quiet(exited(drive(VERB)))
    assert name(world, mia) == "Mia Warmup"


# Beside them


def test_a_name_back_on_a_database_nothing_told_was_replaced_follows_too(world, mia, older, monkeypatch):
    """The row says it alone, so it says it after the first sync has remembered the pair anew as well."""
    monkeypatch.setattr(pair_forget, "current", lambda _store, document, _db: document)
    back(world, "copy", older)
    exited(sync_pair())
    assert name(world, mia) == "Mia Peak" and held(world).own_name == ""


def skipping(w) -> None:
    """A sync with the rekordbox side skipped and the account's written."""
    run_id = gate()["run_id"]
    for one, said in ((pair_cli.REKORDBOX_GATE, "skip"), (pair_cli.ACCOUNT_GATE, "apply")):
        exited(pair_decide([run_id, one, said, "--actor", "a-person"]))
        code, envelope = drive(["--run", run_id, *VERB])
    assert code == int(ExitCode.OK), envelope


def refused(w) -> None:
    """A sync whose name another playlist of the folder holds, which then gives it up."""
    other = w.make("Mia Peak", parent=w.folder()[0])
    assert pair_rename.REFUSED in _codes(exited(sync_pair()))
    typed(w, other, "Other")


FIRST = pytest.mark.parametrize("first", [skipping, refused, lambda _w: gate()], ids=["skipped", "refused", "gate-left"])


@FIRST
def test_a_first_sync_that_renamed_nothing_leaves_the_rename_owed(world, mia, older, first):
    back(world, "restore", older)
    first(world)
    assert name(world, mia) == "Mia Warmup"
    exited(sync_pair())
    assert name(world, mia) == "Mia Peak"


@FIRST
def test_the_name_brought_back_typed_after_that_first_sync_stands(world, mia, older, first):
    back(world, "restore", older)
    first(world)
    typed(world, mia, "Mia Middle")
    typed(world, mia, "Mia Warmup")
    assert pair_rename.KEPT in _codes(exited(sync_pair()))
    assert name(world, mia) == "Mia Warmup" == held(world).own_name


def test_the_name_brought_back_typed_since_the_gate_refuses_with_nothing_written(world, mia, older):
    back(world, "restore", older)
    write = approved()
    typed(world, mia, "Mia Middle")
    typed(world, mia, "Mia Warmup")
    stale = drive(write)[1]
    assert stale["cause"]["reason"] == "decision-stale", stale
    assert "was renamed in rekordbox since" in stale["cause"]["message"]
    assert name(world, mia) == "Mia Warmup"


def test_a_backup_of_the_name_typed_put_back_after_one_of_the_name_given_stands(world, mia, older):
    """Two backups, the name of each ``Mia Warmup``, the first given by Cratekit and the second typed."""
    typed(world, mia, "Mia Warmup")
    persons = kept(world)
    back(world, "copy", older)
    gate()
    back(world, "copy", persons)
    assert pair_rename.KEPT in _codes(exited(sync_pair()))
    assert name(world, mia) == "Mia Warmup"


@FIRST
def test_the_name_from_before_the_restore_typed_after_that_first_sync_stands(world, mia, older, first):
    """The last name a sync gave is no more the twin's once the older database is read."""
    back(world, "restore", older)
    first(world)
    typed(world, mia, "Mia Peak")
    exited(sync_pair())
    tidal(world, "Mia Late")
    assert "'Mia Peak', on the account 'Mia Late'" in message(exited(sync_pair()), pair_rename.KEPT)
    assert name(world, mia) == "Mia Peak"


@pytest.mark.parametrize("typing", ["Mia Peak", "Mia Warmup", ""])
def test_with_tidal_back_at_the_name_brought_back_only_a_row_untouched_follows(world, mia, older, typing):
    back(world, "copy", older)
    tidal(world, "Mia Warmup")
    exited(sync_pair())
    quiet(exited(drive(VERB)))
    if typing:
        typed(world, mia, "Mia Middle")
        typed(world, mia, typing)
        exited(sync_pair())
        assert name(world, mia) == typing
    renamed(world, "Mia Late")
    assert name(world, mia) == (typing or "Mia Late")
    assert held(world).name_state == ""


def test_the_name_the_last_sync_gave_typed_before_any_sync_follows(world, mia, older):
    """As typing a twin's Tidal name back does with no restore (U1238)."""
    back(world, "restore", older)
    typed(world, mia, "Mia Peak")
    exited(sync_pair())
    renamed(world, "Mia Late")
    assert name(world, mia) == "Mia Late" and held(world).own_name == ""


def test_the_later_database_put_back_after_the_older_one_follows_too(world, mia, older):
    """The wrong backup restored, a sync, then the right one, whose name the first had been given."""
    later = kept(world)
    back(world, "copy", older)
    renamed(world, "Mia Late")
    _put_back(world, later[0])
    pairs.PairStore(world.cfg).forget_rekordbox()
    assert name(world, mia) == "Mia Peak"
    envelope = exited(sync_pair())
    assert pair_rename.KEPT not in _codes(envelope) and pair_forget.FORGOTTEN in _codes(envelope)
    assert name(world, mia) == "Mia Late"


def test_a_rename_whose_command_failed_after_it_landed_keeps_the_name_before(world, mia, monkeypatch):
    found = kept(world)
    tidal(world, "Mia Peak")

    def full(*_args, **_kwargs):
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as patch:
        patch.setattr(pairs.PairStore, "named", full)
        assert sync_pair()[1]["outcome"] == "failed"
    exited(drive(VERB))
    assert held(world).name == "Mia Peak"
    back(world, "restore", found)
    assert pair_rename.KEPT not in _codes(exited(sync_pair()))
    assert name(world, mia) == "Mia Peak"


def test_a_row_with_no_number_or_no_time_tells_nothing(world, mia):
    for column in ("rb_local_usn", "updated_at"):
        (was,) = world.sql(f"SELECT {column} FROM djmdPlaylist WHERE ID = ?", mia)[0]
        world.write(f"UPDATE djmdPlaylist SET {column} = NULL WHERE ID = ?", mia)
        with world.opened() as db:
            assert playlist_pair.row_state(db, mia) == ("Mia Warmup", "")
        world.write(f"UPDATE djmdPlaylist SET {column} = ? WHERE ID = ?", was, mia)
    with world.opened() as db:
        assert playlist_pair.row_state(db, "no-such-row") == ("", "")
        assert playlist_pair.row_state(db, mia)[1]


def test_the_store_keeps_the_last_rows_given_and_reads_damage_as_none(cfg):
    store = pairs.PairStore(cfg)
    store.mark("a", "1", name="x", twin=True)
    assert "given" not in store.get("a").to_json()
    for number in range(pairs.GIVEN_KEPT + 3):
        store.naming("a", "", given=((f"n{number}", "s"),))
    store.named("a", name="x", given=(("n5", "s"), ("last", "s")))
    found = store.get("a").given
    assert len(found) == pairs.GIVEN_KEPT and found[0] == ("n4", "s") and found[-1] == ("last", "s")
    path = config.state_path("playlist_pairs", cfg)
    for damaged in ("x", [["n"]], [["n", 1]], {"n": "s"}):
        raw = json.loads(path.read_text())
        raw["pairs"]["a"]["given"] = damaged
        path.write_text(json.dumps(raw))
        assert store.get("a").given == ()


def test_a_name_typed_under_a_number_given_out_twice_stands(world, mia):
    """The copy gives the number of the later rename out again, to a person typing that very name."""
    found = kept(world)
    renamed(world, "Mia Peak")
    renamed(world, "Mia Late")
    peak = next(state for one, state in held(world).given if one == "Mia Peak")
    back(world, "copy", found)
    typed(world, mia, "Mia Peak")
    with world.opened() as db:
        now = playlist_pair.row_state(db, mia)[1]
    assert now.split(" ", 1)[0] == peak.split(" ", 1)[0] and now != peak
    assert pair_rename.KEPT in _codes(exited(sync_pair()))
    assert name(world, mia) == "Mia Peak" == held(world).own_name


def test_a_name_typed_as_the_write_begins_is_never_kept_as_cratekits(world, mia, monkeypatch):
    tidal(world, "Mia Peak")
    write = approved()
    typed(world, mia, "Mia Floor")
    monkeypatch.setattr(pair_rename, "moved", lambda _db, _one: "")
    assert drive(write)[1]["cause"]["reason"] == "decision-stale"
    assert held(world).given == () and name(world, mia) == "Mia Floor"
