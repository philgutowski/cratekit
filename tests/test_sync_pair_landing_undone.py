"""R-3304: after a restore undid a landing, the track is named with the command that lands it again.

Driven through the verbs themselves on a disposable library: the landing, the restore to its
session, the sync, and the command as each of them words it, run as it stands. The landed file
stays in the library, so the track is never downloaded beside it. D1 applies.
"""

from __future__ import annotations

import shlex
import time
from pathlib import Path

import pytest

from cratekit.core import config, jobs, rb_writer, session, tags
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import native, undone
from cratekit.modules.outbound import source as outbound_source
from cratekit.session import restore_cli
from cratekit.sync import pair_model
from tests import test_intake_land_native as land
from tests import test_intake_writers_native as files
from tests._sync_builders import exited
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414
from tests.test_restore_cli import _two_acts as restoring
from tests.test_sync_pair import _acquired, _codes, sync
from tests.test_sync_pair_discover import World, _said, isrc

CODE = "USZZZ2600040"
OTHER = "USZZZ2600041"


class Pair(World):
    """One pair of rows 1 and 2, on a library whose landings are the real verb's."""

    def __init__(self, cfg, monkeypatch, silence) -> None:
        for one in files.BASELINE:
            land._execute(
                cfg, "UPDATE djmdContent SET FolderPath = ?, ISRC = ? WHERE ID = ?",
                f"{cfg.library.root}/Music/{one}.flac", isrc(one), one,
            )
        super().__init__(cfg, monkeypatch)
        self.silence = silence
        self.opener = self.in_gig_ready("Opener", "1", "2")
        exited(sync())
        self.made = self.titled("GIG READY Opener")

    def lists(self, remote_id: str = "t40", code: str = CODE) -> None:
        """The account playlist lists a track the library lacks."""
        self.codes[remote_id] = code
        self.account.playlists[self.made].append(remote_id)

    def stages(self, name: str = "Forty.flac", code: str = CODE) -> Path:
        path = land._stage(self.cfg, self.silence, name)
        assert tags.write_tags(path, {"isrc": code})
        return path

    def lands(self, name: str = "Forty.flac", code: str = CODE) -> tuple[str, Path]:
        """The staged file landed by ``crate intake land``: the landing's session and the file."""
        self.stages(name, code)
        land._landed_ok()
        return self.landings()[-1]

    def landings(self) -> list[tuple[str, Path]]:
        return [
            (record.session_id, Path(entry["columns"]["FolderPath"]))
            for record in sorted(session.records(self.cfg), key=lambda one: one.started)
            for entry in (record.detail.get(native.LANDED_ROWS_KEY) or {}).get("rows") or ()
        ]

    def restored(self, session_id: str, *more: str) -> dict:
        """``crate restore run`` to just before ``session_id``, every later one discarded."""
        records = {record.session_id: record for record in session.records(self.cfg)}
        later = [
            word for one in records.values() if one.started > records[session_id].started
            for word in ("--discard", one.session_id)
        ]
        code, _asked, envelope = restoring(["restore", "run", session_id, *later, *more])
        assert code == int(ExitCode.OK), envelope
        session.record_acknowledgment(self.cfg, terminal=lambda: True)
        return envelope

    def runs(self, command: str) -> None:
        """The command as a verb worded it, through its gate."""
        crate, *verb = shlex.split(command)
        assert crate == "crate"
        code, acted, _asked = files._two_acts(verb)
        assert code == int(ExitCode.OK), acted

    def rows_on(self, path: Path) -> list[str]:
        found = self.sql("SELECT ID FROM djmdContent WHERE FolderPath = ? AND rb_local_deleted = 0", str(path))
        return [str(one) for (one,) in found]


@pytest.fixture
def pair(native_library, silence, monkeypatch) -> Pair:
    outbound_source.forget_libraries()
    yield Pair(native_library[0], monkeypatch, silence)
    outbound_source.forget_libraries()


def _files(restored) -> list[dict]:
    return restored["data"]["totals"]["landings_undone"]["files"]


def _jobs() -> int:
    with jobs.open_store() as store:
        return len(jobs.list_jobs(store))


def _named(envelope) -> list[str]:
    """The command beside each track a sync says a landing was undone of, held in its words too."""
    found = [
        item["reason"] for item in envelope["data"]["items"]
        if item["action"] == pair_model.LANDING_UNDONE_ACTION
    ]
    assert envelope["data"]["totals"]["landing_undone"] == len(found)
    assert (pair_model.LANDING_UNDONE in _codes(envelope)) == bool(found)
    assert all(one in _said(envelope, pair_model.LANDING_UNDONE) for one in found)
    return found


def test_a_queued_track_is_named_by_the_restore_and_each_sync_and_the_command_lands_it(pair):
    pair.lists()
    assert _acquired(exited(sync())) == ["t40"]
    landing, file = pair.lands()
    exited(sync())
    assert len(pair.held(pair.opener)) == 3

    restored = pair.restored(landing)
    command = f"crate intake file {shlex.quote(str(file))}"
    assert pair.held(pair.opener) == ["1", "2"] and pair.rows_on(file) == [] and file.is_file()
    (said,) = _files(restored)
    assert said["file"] == str(file) and said["command"] == command
    assert command in _said(restored, restore_cli.LANDINGS_UNDONE)

    first, second = exited(sync()), exited(sync())
    assert _named(first) == _named(second) == [command]
    assert _said(first, pair_model.LANDING_UNDONE) == _said(second, pair_model.LANDING_UNDONE)
    assert pair_model.AWAITING not in _codes(first) and _jobs() == 1

    pair.runs(command)
    after = exited(sync())
    (row,) = pair.rows_on(file)
    assert pair.held(pair.opener) == ["1", "2", row]
    assert pair.account.playlists[pair.made] == ["t1", "t2", "t40"]
    assert _named(after) == [] and _jobs() == 1
    assert [one.name for one in Path(pair.cfg.library.root).rglob("Forty*.flac")] == ["Forty.flac"]
    assert exited(sync())["outcome"] == "no_op"


def test_a_track_no_sync_queued_is_not_downloaded_beside_its_file_before_or_after_the_command(pair):
    landing, file = pair.lands()
    pair.restored(landing)
    pair.lists()
    (command,) = _named(exited(sync()))
    assert _jobs() == 0
    pair.runs(command)
    for _ in range(2):
        assert _named(exited(sync())) == [] and _jobs() == 0
    assert pair.held(pair.opener) == ["1", "2", *pair.rows_on(file)]


def test_a_track_two_pairs_list_is_said_once(pair):
    landing, _file = pair.lands()
    pair.restored(landing)
    pair.playlist("Closer", "1", under=pair.folder("ARCHIVED SETS"))
    pair.lists()
    exited(sync())
    other = next(one for one in pair.account.playlists if one != pair.made)
    pair.account.playlists[other].append("t40")
    envelope = exited(sync())
    first, second = _named(envelope)
    assert first == second and _jobs() == 0
    said = _said(envelope, pair_model.LANDING_UNDONE)
    assert said.startswith("1 account track(s)") and said.count(first) == 1


def test_a_track_downloaded_and_waiting_to_land_is_not_named_and_not_queued_again(pair):
    earlier, _file = pair.lands("Early.flac", OTHER)
    pair.lists()
    exited(sync())
    staged = pair.stages()
    restored = pair.restored(earlier)
    assert [one["file"] for one in _files(restored)] == [str(_file)]
    for _ in range(2):
        envelope = exited(sync())
        assert _named(envelope) == [] and pair_model.AWAITING in _codes(envelope)
    assert _jobs() == 1 and staged.is_file()


def test_a_track_landed_before_the_copy_is_said_nothing_of(pair):
    pair.lists()
    exited(sync())
    pair.lands()
    exited(sync())
    later, _file = pair.lands("Late.flac", OTHER)
    held = pair.held(pair.opener)
    restored = pair.restored(later)
    assert len(_files(restored)) == 1
    assert "Forty" not in _said(restored, restore_cli.LANDINGS_UNDONE)
    envelope = exited(sync())
    assert _named(envelope) == [] and pair_model.AWAITING not in _codes(envelope)
    assert pair.held(pair.opener) == held and len(held) == 3


@pytest.mark.parametrize("beside", (True, False), ids=("beside-one-still-there", "alone"))
def test_a_file_moved_since_is_counted_and_the_same_command_lands_it_where_it_is(pair, beside):
    pair.lists()
    exited(sync())
    landing, file = pair.lands()
    still = [str(pair.lands("Beside.flac", OTHER)[1])] if beside else []
    moved = file.rename(file.with_name("Forty again.flac"))
    restored = pair.restored(landing)
    said = _said(restored, restore_cli.LANDINGS_UNDONE)
    assert [one["file"] for one in _files(restored)] == still and str(file) not in said
    assert "1 landed file(s) with no row in this rekordbox database were not found" in said
    assert restored["data"]["totals"]["landings_undone"]["moved"] == 1
    envelope = exited(sync())
    assert _named(envelope) == [] and pair_model.AWAITING in _codes(envelope) and _jobs() == 1
    pair.runs(shlex.join(["crate", "intake", "file", str(moved)]))
    exited(sync())
    assert pair.held(pair.opener) == ["1", "2", *pair.rows_on(moved)] and _jobs() == 1


def test_of_two_files_with_one_code_the_one_a_row_holds_again_is_the_track(pair):
    """Imported again by hand, so no landing names its row. Naming the later file makes a second one."""
    pair.lists()
    landing, first = pair.lands()
    pair.lands("Forty too.flac")
    pair.restored(landing)
    land._hold(pair.cfg, "3", str(first))
    envelope = exited(sync())
    assert _named(envelope) == [] and _jobs() == 0
    assert pair.held(pair.opener) == ["1", "2", "3"]


def test_a_file_recorded_on_a_path_no_rule_maps_is_counted(pair, tmp_path):
    base = str(tmp_path.parent / "old-drive")
    pair.sql("UPDATE djmdProperty SET BaseDBDrive = ?, CurrentDBDrive = ?", base + "/", f"{tmp_path}/")
    landing, recorded = pair.lands()
    assert str(recorded).startswith(base)
    restored = pair.restored(landing)
    assert restored["data"]["totals"]["landings_undone"] == {"files": [], "moved": 1}
    assert "1 landed file(s)" in _said(restored, restore_cli.LANDINGS_UNDONE)


@pytest.mark.parametrize("when", ("before", "after"))
def test_a_track_another_landed_row_holds_is_that_row_and_names_no_second(pair, when):
    """A second file of one recording whose own landing stands, landed before the copy or since."""
    if when == "before":
        _first, stands = pair.lands("Forty first.flac")
        landing, file = pair.lands()
        pair.restored(landing)
    else:
        landing, file = pair.lands()
        pair.restored(landing)
        pair.stages("Forty first.flac")
        land._lands("--name", "Second batch")
        stands = pair.landings()[-1][1]
    assert pair.rows_on(file) == [] and stands != file
    pair.lists()
    envelope = exited(sync())
    assert _named(envelope) == [] and _jobs() == 0
    assert pair.held(pair.opener) == ["1", "2", *pair.rows_on(stands)]


def test_a_file_landed_again_whose_later_row_was_taken_out_is_none(pair):
    landing, file = pair.lands()
    pair.restored(landing)
    assert _undone(pair) == [file]
    time.sleep(1.1)  # The session log is in order by whole seconds.
    pair.runs(f"crate intake file {shlex.quote(str(file))}")
    pair.sql("DELETE FROM djmdContent WHERE FolderPath = ?", str(file))
    assert pair.rows_on(file) == [] and _undone(pair) == []


def test_a_file_landed_again_is_named_by_no_later_restore(pair):
    landing, file = pair.lands()
    pair.restored(landing)
    pair.runs(f"crate intake file {shlex.quote(str(file))}")
    later, late = pair.lands("Late.flac", OTHER)
    restored = pair.restored(later)
    assert [one["file"] for one in _files(restored)] == [str(late)]


def _undone(pair) -> list[Path]:
    details = [record.detail for record in session.records(pair.cfg)]
    with rb_writer.read_only_copy(pair.cfg.library.db_path, cfg=pair.cfg) as copy:
        return [one.path for one in undone.undone(
            pair.cfg, copy, details, rows_on=native.content_ids_for
        )]


@pytest.mark.parametrize("beside", (True, False), ids=("another-row-stands", "its-playlist-stands"))
def test_a_row_removed_by_hand_from_a_landing_that_stands_is_none(pair, beside):
    if beside:
        pair.stages("Beside.flac", OTHER)
    _landing, file = pair.lands()
    pair.sql("DELETE FROM djmdContent WHERE FolderPath = ?", str(file))
    if beside:
        pair.sql("DELETE FROM djmdPlaylist WHERE Name = ?", land.BATCH)
    assert pair.rows_on(file) == [] and _undone(pair) == []


def test_a_row_a_recorded_removal_took_is_none_after_a_restore(pair):
    landing, file = pair.lands()
    record = session.read_record(landing, pair.cfg)
    taken = {**record.detail[native.LANDED_ROWS_KEY], "playlists": []}
    assert _undone(pair) == []
    pair.restored(landing)
    assert _undone(pair) == [file]
    session.write_record(
        session.SessionRecord(
            session_id="z-removal", workflow="sync-removed", started=record.started,
            state=session.SessionState.CLOSED, detail={"collection_removed": taken},
        ),
        pair.cfg,
    )
    assert _undone(pair) == []


def test_a_dry_run_names_no_landing(pair):
    landing, _file = pair.lands()
    envelope = pair.restored(landing, "--dry-run")
    assert "landings_undone" not in envelope["data"]["totals"]
    assert restore_cli.LANDINGS_UNDONE not in _codes(envelope)


@pytest.mark.parametrize("how", ("failed", "torn"))
def test_landings_that_cannot_be_read_are_said_and_the_restore_still_lands(pair, monkeypatch, how):
    landing, file = pair.lands()
    if how == "failed":
        def failing(*_args, **_named):
            raise RuntimeError("no such table")

        monkeypatch.setattr(undone, "undone", failing)
    else:
        (config.state_path("session_log", pair.cfg) / "2020-01-01T00_00_00Z-torn.json").write_text("{")
    envelope = pair.restored(landing)
    assert pair.rows_on(file) == []
    said = _said(envelope, restore_cli.LANDINGS_UNREAD)
    assert ("no such table" if how == "failed" else "cannot read") in said
    assert len(_files(envelope)) == (0 if how == "failed" else 1)
