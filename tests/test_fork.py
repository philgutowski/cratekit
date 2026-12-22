"""U975: ``crate fork`` makes a second person their own library on a new drive.

Every scenario runs over a built library in a temporary directory, a dated snapshot
in a local folder standing for the backup remote, and a stand in for rclone that
copies, checks and lists local folders the way rclone does, honouring an anchored
exclude. The live database is never opened; a test holds that by refusing any
open of its path.
"""

from __future__ import annotations

import builtins
import fnmatch
import hashlib
import io
import json
import os
import shutil
import sqlite3
from dataclasses import fields, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from cratekit import cli
from cratekit.cli import doctor, prompt, registry
from cratekit.cli import fork as fork_cli
from cratekit.core import config, library_identity, locations, preflight, restore_recovery, session
from cratekit.core.cause import CratekitError
from cratekit.modules.tools import backup
from cratekit.write import routing_pass
from tests import doctor_machines
from tests import test_restore as restore_suite
from tests.test_paths_resolved import (  # noqa: F401 - fixtures
    _note,
    _offer,
    _scripted,
    bench,
    opened,
    silence,
)

SOURCE = "F1E2-D3C4"
SECOND = "A9B8-C7D6"
#: A drive name rekordbox recorded the rows under, which is neither drive.
BASE_DRIVE = "/srv/original-drive"
#: The backup remote's name; its folders are local ones here.
REMOTE = "remote:"


@pytest.fixture
def earlier() -> str:
    """A snapshot stamp an hour before the test, before the live database the
    fixture builds; read at use, never at import (U1175)."""
    return backup.stamp_for(datetime.now(timezone.utc) - timedelta(hours=1))


@pytest.fixture(autouse=True)
def _nothing_is_running(monkeypatch):
    monkeypatch.setattr("cratekit.core.processes.running_process_names", lambda: ())


@pytest.fixture(autouse=True)
def _release_process_locks():
    yield
    session._HELD.clear()


# ---------------------------------------------------------------------------
# A stand in for rclone, over local folders
# ---------------------------------------------------------------------------


def _excluded(relative: str, patterns: list[str]) -> bool:
    """Whether rclone's ``--exclude`` patterns leave ``relative`` out."""
    for pattern in patterns:
        if pattern.startswith("/"):
            anchored = pattern[1:]
            if anchored.endswith("/**"):
                folder = anchored[:-3]
                if relative == folder or relative.startswith(folder + "/"):
                    return True
            elif fnmatch.fnmatchcase(relative, anchored):
                return True
        elif pattern.endswith("/**"):
            if f"/{relative}/".find(f"/{pattern[:-3]}/") >= 0:
                return True
        elif fnmatch.fnmatchcase(Path(relative).name, pattern):
            return True
    return False


class Rclone:
    """Copies, checks, lists and touches local folders as rclone would."""

    def __init__(self) -> None:
        self.commands: list[backup.Command] = []
        #: A label whose next run fails, once.
        self.fail_once: str | None = None
        #: Called between the copy and the check.
        self.after_copy = None

    def __call__(self, command: backup.Command) -> backup.CommandResult:
        self.commands.append(command)
        if self.fail_once is not None and command.label == self.fail_once:
            self.fail_once = None
            return backup.CommandResult(returncode=1, stderr="cut off")
        # The remote is a local folder here: ``remote:/path`` is ``/path``.
        argv = [word.removeprefix(REMOTE) for word in command.argv[1:]]
        verb, dry = argv[0], "--dry-run" in argv
        patterns = [argv[i + 1] for i, word in enumerate(argv) if word == "--exclude"]
        if verb == "lsf":
            folder = Path(argv[1].rstrip("/"))
            if not folder.is_dir():
                return backup.CommandResult(returncode=backup.RCLONE_DIRECTORY_NOT_FOUND)
            dirs = "--dirs-only" in argv
            names = sorted(
                p.name + ("/" if p.is_dir() else "")
                for p in folder.iterdir()
                if (p.is_dir() if dirs else p.is_file()) or not ({"--dirs-only", "--files-only"}
                                                                 & set(argv))
            )
            return backup.CommandResult(returncode=0, stdout="\n".join(names) + "\n")
        if verb == "copy":
            if dry:
                return backup.CommandResult(returncode=0)
            source, into = Path(argv[1]), Path(argv[2].rstrip("/"))
            if source.is_file():
                into.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, into / source.name)
            else:
                for path in sorted(source.rglob("*")):
                    relative = path.relative_to(source).as_posix()
                    if path.is_file() and not _excluded(relative, patterns):
                        landing = into / relative
                        landing.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(path, landing)
            if self.after_copy is not None and command.label == fork_cli.FORK_COPY:
                self.after_copy()
            return backup.CommandResult(returncode=0)
        if verb == "check":
            source, into = Path(argv[1]), Path(argv[2])
            for path in source.rglob("*"):
                relative = path.relative_to(source).as_posix()
                if not path.is_file() or _excluded(relative, patterns):
                    continue
                landed = into / relative
                if not landed.is_file() or landed.read_bytes() != path.read_bytes():
                    return backup.CommandResult(returncode=1, stderr=f"differs: {relative}")
            return backup.CommandResult(returncode=0)
        if verb == "touch":
            Path(argv[1]).touch()
            return backup.CommandResult(returncode=0)
        raise AssertionError(f"the stand in does not know {command.argv}")


# ---------------------------------------------------------------------------
# A built library
# ---------------------------------------------------------------------------


def _json(document) -> bytes:
    return (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _state_documents(root: Path) -> dict[str, bytes]:
    """Content for the entries whose records store a path, each naming the source."""
    music = root / "Music" / "Artist - Title.flac"
    location = locations.location_url(music)
    return {
        "routing_intents": _json({
            "schema_version": 1,
            "intents": [{
                "track": routing_pass.track_id(location), "session": "s1",
                "location": location, "tree": "routing", "bucket": "b", "sub": "s",
                "state": "outstanding",
            }],
        }),
        "declines": _json({
            "version": 1, "store": "declines",
            "decisions": [{
                "id": "d1", "kind": "decline",
                "identity": {"content_id": "7", "recorded": f"{BASE_DRIVE}/Music/x.flac"},
                "payload": {
                    "artist": "A", "title": "T", "recorded": f"{BASE_DRIVE}/Music/x.flac",
                    "resolved": str(root / "Music" / "x.flac"),
                },
            }],
        }),
        "tombstones": _json({
            "version": 1, "store": "tombstones",
            "decisions": [{
                "id": "t1", "kind": "tombstone",
                "payload": {
                    "recorded": f"{BASE_DRIVE}/Music/y.flac",
                    "trashed_to": str(root / ".Trashes" / "501" / "y.flac"),
                },
            }],
        }),
        "energy_calibration": _json(
            {"format": 1, "note": f"fitted over 9 of 9 under {root / 'Music'}"}
        ),
        "vocal_calibration": _json(
            {"threshold": 0.5, "note": f"fitted over 9 of 9 under {root / 'Music'}, 0 left out"}
        ),
    }


def _fill_state(cfg: config.Config) -> None:
    """Every library entry holds something, so each answer is read back."""
    root = Path(cfg.library.root)
    documents = _state_documents(root)
    for entry in config.STATE_FILES:
        if entry.root is not config.StateRoot.LIBRARY or entry.key in {
            "rekordbox_db", library_identity.VOLUME_RECORD_KEY, library_identity.FORK_RECORD_KEY,
        }:
            continue
        path = config.state_path(entry.key, cfg)
        if entry.medium is config.Medium.DIRECTORY:
            path.mkdir(parents=True, exist_ok=True)
            (path / "held.json").write_bytes(_json({"entry": entry.key}))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(documents.get(entry.key, _json({"entry": entry.key})))


class Library:
    """One library on a drive, its snapshot store, and the drive to fork onto."""

    def __init__(self, tmp_path: Path, monkeypatch) -> None:
        self.root = tmp_path / "library"
        self.target = tmp_path / "second"
        self.snapshots = tmp_path / "snapshots"
        (self.root / "Music").mkdir(parents=True)
        (self.root / "db").mkdir()
        self.target.mkdir()
        monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(self.root))
        program = tmp_path / "rclone"
        program.write_text("#!/bin/sh\nexit 0\n")
        program.chmod(0o755)
        monkeypatch.setenv("CRATEKIT_BIN_RCLONE", str(program))
        self.cfg = config.from_dict({
            "schema_version": config.CURRENT_SCHEMA_VERSION,
            "library": {
                "root": str(self.root), "volume_id": SOURCE,
                "db_path": str(self.root / "db" / "master.db"),
            },
            "paths": {"download_staging": str(self.root / "staging")},
            "profile": {"name": "full"},
            "backup": {
                "remote": "remote", "dest": f"{REMOTE}{tmp_path / 'mirror'}",
                "archive_root": f"{REMOTE}{tmp_path / 'archive'}",
                "db_dest_root": f"{REMOTE}{self.snapshots}",
            },
        })
        config.save(self.cfg)
        config.reset_cache()
        self.music = {
            "Music/Artist - Title.flac": b"audio one",
            "Music/Sets/set.flac": b"audio two",
            "PIONEER/USBANLZ/P01/0001/ANLZ0000.DAT": b"analysis",
            "PIONEER/Artwork/00001/a1.jpg": b"artwork",
        }
        for relative, data in self.music.items():
            landing = self.root / relative
            landing.parent.mkdir(parents=True, exist_ok=True)
            landing.write_bytes(data)
        (self.root / ".DS_Store").write_bytes(b"clutter")
        (self.root / "staging").mkdir()
        (self.root / "staging" / "fresh.flac").write_bytes(b"the first person's download")
        # A second copy a sync pass set aside beside the staging folder (U1198).
        (self.root / "staging-duplicates" / "a-pass").mkdir(parents=True)
        (self.root / "staging-duplicates" / "a-pass" / "1002.flac").write_bytes(b"a second copy")
        self.live = self.root / "db" / "master.db"
        self.live.write_bytes(b"the live database")
        # Taken after the live database was last written, as a backup is.
        self.stamp = backup.stamp_for(datetime.now(timezone.utc) + timedelta(seconds=2))
        self.take_snapshot()
        _fill_state(self.cfg)
        self.rclone = Rclone()

    def take_snapshot(self, *, stamp: str | None = None, marker: str | None = SOURCE) -> Path:
        folder = self.snapshots / (stamp or self.stamp)
        (folder / "db").mkdir(parents=True, exist_ok=True)
        (folder / "db" / "master.db").write_bytes(b"the snapshot database")
        if marker is not None:
            (folder / f"{backup.IDENTITY_MARKER_PREFIX}{marker.lower()}").touch()
        return folder

    def identity(self, path) -> str:
        return SECOND if Path(path) == self.target else SOURCE

    def fork(self, **overrides) -> fork_cli.ForkReport:
        arguments = {
            "target": self.target, "runner": self.rclone,
            "identity_provider": lambda path: self.identity(path),
            "mount_enumerator": lambda: (), "mount_probe": lambda _path: True,
            # U981: the drive keeps its name unless a scenario asks otherwise, and
            # its name is read off a stand in, never off diskutil on a Mac.
            "drive_name": "keep", "terminal": lambda: False,
            "volume_reader": lambda _path: fork_cli.VolumeFacts("Untitled", "apfs"),
        }
        arguments.update(overrides)
        return fork_cli.fork_library(self.cfg, **arguments)

    @property
    def forked(self) -> config.Config:
        return fork_cli.forked_config(self.cfg, self.target, SECOND)


@pytest.fixture
def library(tmp_path, monkeypatch) -> Library:
    return Library(tmp_path, monkeypatch)


def _tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*")) if path.is_file()
    }


def _refused(call, *arguments, **keywords):
    with pytest.raises(CratekitError) as caught:
        call(*arguments, **keywords)
    return caught.value.cause


# ---------------------------------------------------------------------------
# The inventory
# ---------------------------------------------------------------------------


def test_an_entry_with_no_fork_answer_fails_the_build():
    """The field has no default, as ``snapshot`` has none, so an entry added
    without deciding is a TypeError at import."""
    by_name = {field.name: field for field in fields(config.StateFile)}
    for name in ("fork", "fork_why"):
        assert by_name[name].default is by_name[name].default_factory  # both MISSING
    with pytest.raises(TypeError, match="fork"):
        config.StateFile(  # type: ignore[call-arg]
            key="new", root=config.StateRoot.LIBRARY, medium=config.Medium.FILE,
            relative="new.json", why="w", snapshot=config.SnapshotRole.COUPLED,
        )


def test_every_entry_answers_with_its_reason_and_no_installation_entry_travels():
    for entry in config.STATE_FILES:
        assert isinstance(entry.fork, config.ForkAnswer), entry.key
        assert entry.fork_why.strip(), entry.key
        if entry.root is config.StateRoot.INSTALLATION:
            assert entry.fork is config.ForkAnswer.LEFT_BEHIND, entry.key


@pytest.mark.parametrize(("answer", "keys"), [
    (config.ForkAnswer.TRAVELS, (
        "rekordbox_db", "taxonomy_active", "tree_registry", "routing_intents", "tombstones",
        "declines", "adoption_ledger", "energy_calibration", "vocal_calibration",
    )),
    (config.ForkAnswer.STARTS_EMPTY, (
        "playlist_pairs", "outbound_writes", "source_watermarks", "label_watermarks",
        "sync_mark_record", "sync_unavailable_record", "sync_artifacts", "favorites_state",
        "bandcamp_fetched", "provider_account", "swipe_answers",
    )),
    (config.ForkAnswer.LEFT_BEHIND, (
        "write_lock", "session_lock", "session_log", "snapshots", "rehearsal_areas",
        "mirror_plans", "backup_ack", "backup_facts", "active_run_sentinel",
    )),
], ids=["travels", "starts-empty", "left-behind"])
def test_the_briefs_plain_cases_carry_the_briefs_answers(answer, keys):
    for key in keys:
        assert config.state_file(key).fork is answer, key


def test_every_travelling_entry_is_a_file_and_says_whether_it_stores_a_path():
    """The state half copies files only, and an entry storing a path is moved by
    one of the rewrites; the others store none (swept for U975)."""
    travelling = fork_cli.travelling_entries()
    assert all(entry.medium is config.Medium.FILE for entry in travelling)
    # Read off each writer for U975: these store row ids, names and numbers.
    stores_no_path = {
        "taxonomy_active", "taxonomy_origin", "tree_registry", "tree_convergence",
        "deletion_watermark", "adoption_ledger", "genre_moves", "genre_gaps",
        "playlist_parole_ledger", "row_baseline",
    }
    keys = {entry.key for entry in travelling}
    assert set(fork_cli.REWRITTEN) | stores_no_path == keys
    assert not set(fork_cli.REWRITTEN) & stores_no_path


def test_a_record_read_off_a_root_is_where_the_configuration_puts_it(library):
    for key in (library_identity.FORK_RECORD_KEY, library_identity.VOLUME_RECORD_KEY):
        assert library_identity._at_root(
            library.root, library.cfg.library.state_dirname, key
        ) == config.state_path(key, library.cfg)


def test_the_fork_is_a_landed_verb():
    entry = registry.entry("fork")
    assert entry.landed and entry.module == "cratekit.cli.fork"


# ---------------------------------------------------------------------------
# The fork, read back
# ---------------------------------------------------------------------------


def test_a_fork_does_not_carry_the_account_binding(library):
    """U976: the record names the first person's account; the fork binds its own."""
    from cratekit.acquire import account_binding

    place = account_binding.where(library.cfg)
    place.record.parent.mkdir(parents=True, exist_ok=True)
    place.record.write_bytes(_json({
        "version": 1, "provider": "tidal", "account": "111",
        "bound_at": "2026-11-30T00:00:00+00:00", "adopted": [],
    }))

    library.fork()

    assert account_binding.read(account_binding.where(library.forked).record) is None
    assert account_binding.read(place.record).account == "111"


def test_each_answer_read_back_file_by_file(library):
    before = _tree(library.root)
    report = library.fork()
    forked = library.forked
    assert report.target == library.target and not report.dry_run
    for entry in config.STATE_FILES:
        if entry.root is not config.StateRoot.LIBRARY:
            continue
        landed = config.state_path(entry.key, forked)
        if entry.key == "rekordbox_db":
            assert landed.read_bytes() == b"the snapshot database"
        elif entry.key in {library_identity.VOLUME_RECORD_KEY, library_identity.FORK_RECORD_KEY}:
            assert landed.is_file(), entry.key
        elif entry.fork is config.ForkAnswer.TRAVELS:
            origin = config.state_path(entry.key, library.cfg)
            if entry.key not in fork_cli.REWRITTEN:
                assert landed.read_bytes() == origin.read_bytes(), entry.key
            else:
                assert landed.is_file(), entry.key
        else:
            assert not landed.exists(), (entry.key, entry.fork)
    # The music and rekordbox's own folder, by content; none of the clutter, the
    # staging or the state folder came with them.
    on_target = _tree(library.target)
    for relative, data in library.music.items():
        assert on_target[relative] == data
    assert ".DS_Store" not in on_target
    assert not any(name.startswith("staging") for name in on_target)
    assert library_identity.recorded_volume(forked) == SECOND
    assert library_identity.fork_state(forked) is library_identity.ForkState.FINISHED
    assert "source" not in library_identity.fork_record(forked)
    # The source is as it was, but for its session lock.
    after = _tree(library.root)
    locks = {
        config.state_path(key, library.cfg).relative_to(library.root).as_posix()
        for key in ("session_lock",)
    }
    assert {k: v for k, v in after.items() if k not in locks} == {
        k: v for k, v in before.items() if k not in locks
    }


def test_the_paths_each_travelling_entry_stores_are_moved_onto_the_fork(library):
    library.fork()
    forked, source, second = library.forked, str(library.root), str(library.target)

    def read(key):
        return json.loads(config.state_path(key, forked).read_text())

    intent = read("routing_intents")["intents"][0]
    moved = library.target / "Music" / "Artist - Title.flac"
    assert intent["location"] == locations.location_url(moved)
    assert intent["track"] == routing_pass.track_id(intent["location"])
    decline = read("declines")["decisions"][0]
    assert decline["payload"]["resolved"] == str(library.target / "Music" / "x.flac")
    # rekordbox's own FolderPath matches the database's row and maps by the rule.
    assert decline["payload"]["recorded"] == f"{BASE_DRIVE}/Music/x.flac"
    assert decline["identity"]["recorded"] == f"{BASE_DRIVE}/Music/x.flac"
    tombstone = read("tombstones")["decisions"][0]
    assert tombstone["payload"]["trashed_to"] == ""
    assert tombstone["payload"]["recorded"] == f"{BASE_DRIVE}/Music/y.flac"
    for key in ("energy_calibration", "vocal_calibration"):
        assert f"under {second}/Music" in read(key)["note"], key
    # No travelling entry holds a path that resolves under the source's.
    for entry in fork_cli.travelling_entries():
        landed = config.state_path(entry.key, forked)
        if landed.is_file():
            assert source.encode() not in landed.read_bytes(), entry.key
            assert locations.location_url(library.root).encode() not in landed.read_bytes()


def test_a_rehearsal_checks_every_gate_and_writes_nothing(library):
    target_before, source_before = _tree(library.target), _tree(library.root)
    report = library.fork(dry_run=True)
    assert report.dry_run and report.state
    assert _tree(library.target) == target_before
    locks = {config.state_path("session_lock", library.cfg).relative_to(library.root).as_posix()}
    assert {k: v for k, v in _tree(library.root).items() if k not in locks} == {
        k: v for k, v in source_before.items() if k not in locks
    }
    assert all("--dry-run" in command.argv for command in library.rclone.commands
               if command.argv[1] == "copy")


# ---------------------------------------------------------------------------
# The target
# ---------------------------------------------------------------------------


def _target_refused(library, **overrides) -> dict:
    before = _tree(library.target)
    cause = _refused(library.fork, **overrides)
    assert cause.reason == "fork-refused", cause
    assert _tree(library.target) == before, "a refused fork wrote onto the target"
    assert not any(command.argv[1] == "copy" for command in library.rclone.commands)
    return cause


def test_a_target_that_is_the_source_volume_is_refused(library):
    cause = _target_refused(library, identity_provider=lambda _path: SOURCE)
    assert "drive this library is on" in cause.message


def test_a_target_holding_a_database_where_this_ones_lands_is_refused(library):
    (library.target / "db").mkdir()
    (library.target / "db" / "master.db").write_bytes(b"someone's library")
    cause = _target_refused(library)
    assert "master.db" in cause.message


def test_a_target_holding_library_state_is_refused(library):
    (library.target / library.cfg.library.state_dirname).mkdir()
    cause = _target_refused(library)
    assert "library state" in cause.message


def test_a_target_that_is_not_mounted_is_refused(library):
    cause = _target_refused(library, mount_probe=lambda _path: False)
    assert "not a mounted volume" in cause.message


def test_a_target_whose_identity_cannot_be_read_is_refused(library):
    _target_refused(
        library,
        identity_provider=lambda path: None if Path(path) == library.target else SOURCE,
    )


def test_a_library_that_is_absent_is_refused_before_the_target_is_looked_at(library):
    cause = _refused(library.fork, identity_provider=lambda _path: "0000-0000")
    assert cause.reason == "library-volume-mismatch"
    assert _tree(library.target) == {}


# ---------------------------------------------------------------------------
# The snapshot
# ---------------------------------------------------------------------------


def test_no_snapshot_is_refused_naming_the_backup(library):
    shutil.rmtree(library.snapshots)
    library.snapshots.mkdir()
    cause = _target_refused(library)
    assert cause.detail["refusal"] == str(backup.Refusal.NO_SNAPSHOT_AVAILABLE)
    assert any("crate backup run --check" in step for step in cause.remediation.steps)


def test_a_snapshot_marked_for_another_library_is_refused(library):
    shutil.rmtree(library.snapshots)
    library.take_snapshot(marker="0000-AAAA")
    cause = _target_refused(library)
    assert cause.detail["refusal"] == str(backup.Refusal.SNAPSHOT_LIBRARY_MISMATCH)


def test_an_unmarked_snapshot_is_refused_even_when_named(library):
    shutil.rmtree(library.snapshots)
    library.take_snapshot(marker=None)
    cause = _target_refused(library, snapshot=library.stamp)
    assert cause.detail["refusal"] == str(backup.Refusal.SNAPSHOT_IDENTITY_UNRECORDED)


def test_a_snapshot_older_than_the_last_database_write_is_refused(library, earlier):
    shutil.rmtree(library.snapshots)
    library.take_snapshot(stamp=earlier)
    cause = _target_refused(library)
    assert "after the snapshot" in cause.message
    assert any("crate backup run --check" in step for step in cause.remediation.steps)


def test_a_rolled_back_database_is_not_read_as_unchanged_by_its_old_time(library, earlier):
    """A restore copies the capture's old modification time back with it; the
    change time it cannot set says the database changed after the snapshot."""
    shutil.rmtree(library.snapshots)
    library.take_snapshot(stamp=earlier)
    rolled_back = backup.stamp_time(earlier).timestamp() - 3600
    os.utime(library.live, (rolled_back, rolled_back))
    cause = _target_refused(library)
    assert "after the snapshot" in cause.message
    # A plain backup takes no snapshot of bytes that match the last one; the
    # check backup does, so that is what the refusal names (round two).
    assert any("crate backup run --check" in step for step in cause.remediation.steps)


def test_a_write_to_a_sidecar_after_the_snapshot_is_refused_too(library, monkeypatch):
    """The newest time over the whole fileset, the log included."""
    wal = library.live.with_name("master.db-wal")
    wal.write_bytes(b"a later transaction")
    taken = backup.stamp_time(library.stamp).timestamp()
    real_stat = Path.stat

    def stat(path, *args, **kwargs):
        facts = real_stat(path, *args, **kwargs)
        if path not in (library.live, wal):
            return facts
        when = taken + 60 if path == wal else taken - 60
        return SimpleNamespace(st_mtime=when, st_ctime=when, st_mode=facts.st_mode)

    monkeypatch.setattr(Path, "stat", stat)
    assert fork_cli.last_database_write(library.cfg) > backup.stamp_time(library.stamp)
    _target_refused(library)


def test_the_database_written_during_the_copy_leaves_the_fork_unfinished(library, monkeypatch):
    """Asked again before the fork is written finished."""
    def written_during_the_copy():
        later = datetime.now(timezone.utc) + timedelta(minutes=5)
        monkeypatch.setattr(fork_cli, "last_database_write", lambda _cfg: later)

    library.rclone.after_copy = written_during_the_copy
    cause = _refused(library.fork)
    assert "after the snapshot" in cause.message
    assert library_identity.fork_state(library.forked) is library_identity.ForkState.IN_PROGRESS


def test_the_live_database_is_never_opened(library, monkeypatch):
    live = str(library.live)
    real_open, real_io_open, real_connect = builtins.open, io.open, sqlite3.connect

    def guarded(opener):
        def refuse_the_live(file, *args, **kwargs):
            if str(file) == live:
                raise AssertionError(f"the live database was opened: {file}")
            return opener(file, *args, **kwargs)
        return refuse_the_live

    with monkeypatch.context() as scoped:
        scoped.setattr(builtins, "open", guarded(real_open))
        scoped.setattr(io, "open", guarded(real_io_open))
        scoped.setattr(sqlite3, "connect", guarded(real_connect))
        library.fork()
    assert (library.target / "db" / "master.db").read_bytes() == b"the snapshot database"


# ---------------------------------------------------------------------------
# Stopped part way, and resumed
# ---------------------------------------------------------------------------


def test_a_fork_stopped_after_the_music_half_resumes(library):
    library.rclone.fail_once = backup.RESTORE_DATABASE
    cause = _refused(library.fork)
    assert cause.reason == "fork-refused"
    forked = library.forked
    assert library_identity.fork_state(forked) is library_identity.ForkState.IN_PROGRESS
    assert (library.target / "Music" / "Artist - Title.flac").is_file()
    # Never a target that passes for finished: setup and the gates refuse it.
    with pytest.raises(CratekitError) as caught:
        library_identity.assert_library_belongs_here(forked, SECOND)
    assert caught.value.cause.reason == "library-fork-unfinished"
    report = library.fork()
    assert report.resumed
    assert library_identity.fork_state(forked) is library_identity.ForkState.FINISHED


def test_a_music_half_that_differs_by_content_is_left_unfinished(library):
    library.rclone.after_copy = lambda: (library.target / "Music" / "Sets" / "set.flac").write_bytes(
        b"damaged"
    )
    cause = _refused(library.fork)
    assert "by content" in cause.message
    assert library_identity.fork_state(library.forked) is library_identity.ForkState.IN_PROGRESS


def test_another_librarys_unfinished_fork_is_not_resumed(library):
    library_identity.record_fork_started(library.forked, "0000-0000")
    _target_refused(library)


def test_no_tempo_element_in_any_file_the_fork_writes(library):
    library.fork()
    for path in library.target.rglob("*"):
        if path.is_file():
            data = path.read_bytes().upper()
            for word in (b"<TEMPO", b"AVERAGEBPM", b"TBPM"):
                assert word not in data, (path, word)


# ---------------------------------------------------------------------------
# A copy made without the fork, and the volume record
# ---------------------------------------------------------------------------


def _copied_without_the_fork(library) -> config.Config:
    """The library's record says SOURCE; the copy is on SECOND."""
    library_identity.record_volume(library.cfg, SOURCE)
    return replace(library.cfg, library=replace(library.cfg.library, volume_id=SECOND))


def test_a_plain_copy_is_refused_by_a_writing_verb(library):
    copied = _copied_without_the_fork(library)
    with pytest.raises(CratekitError) as caught:
        with session.assert_gates(
            copied, workflow="test", identity_provider=lambda _path: SECOND,
            mount_enumerator=lambda: (),
        ):
            pass
    assert caught.value.cause.reason == "library-copied-without-fork"
    assert caught.value.cause.remediation.remedy is config.Remedy.FORK_LIBRARY


def _setup(argv: list[str]) -> tuple[int, dict]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", "setup", *argv], stdout=out, stderr=err)
    config.reset_cache()
    return code, json.loads(out.getvalue())


@pytest.fixture
def machine(library, monkeypatch):
    """This Mac: its identity seams answer for both drives, and the fork's runner
    is the stand in for rclone."""
    monkeypatch.setattr(preflight, "default_identity_provider", lambda: library.identity)
    monkeypatch.setattr(preflight, "is_mount_point", lambda _path: True)
    monkeypatch.setattr(preflight, "local_mount_points", lambda: ())
    # The second drive is mounted at the target, as a drive of its own is.
    real_containing = preflight.containing_mount

    def containing_mount(path):
        here = Path(path).resolve()
        if here == library.target.resolve() or library.target.resolve() in here.parents:
            return library.target
        return real_containing(path)

    monkeypatch.setattr(preflight, "containing_mount", containing_mount)
    monkeypatch.setattr(backup, "subprocess_runner", library.rclone)
    # The drives' names, never read off diskutil on a Mac (U981).
    monkeypatch.setattr(fork_cli, "default_volume_reader",
                        lambda _platform=None: lambda _path: fork_cli.VolumeFacts("Untitled", "apfs"))
    monkeypatch.setattr(
        doctor, "Probes", lambda: doctor_machines.green(identity_provider=library.identity)
    )
    return library


def test_setup_at_a_finished_fork_records_its_drive_though_the_configuration_names_another(
    machine, monkeypatch
):
    """The configuration was made against the shared drive; setup pointed at the
    fork reads the fork's drive, records it, and refuses nothing (round one)."""
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", "fork", "--target", str(machine.target),
                    "--drive-name", "keep"], stdout=out, stderr=err)
    assert code == 0, out.getvalue()
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(machine.target))
    _code, envelope = _setup([
        "--library-root", str(machine.target),
        "--db-path", str(machine.target / "db" / "master.db"),
    ])
    assert (envelope.get("cause") or {}).get("reason") != "library-copied-without-fork", envelope
    assert config.load().library.volume_id == SECOND
    assert library_identity.recorded_volume(machine.forked) == SECOND


def test_setup_at_a_plain_copy_is_refused_though_the_configuration_names_its_source(
    machine, monkeypatch
):
    """A copy of the state made without the fork, onto the second drive: the
    record names the first drive, the volume read there is the second."""
    library_identity.record_volume(machine.cfg, SOURCE)
    shutil.copytree(
        config.library_state_dir(machine.cfg),
        machine.target / machine.cfg.library.state_dirname,
    )
    before = config.config_path().read_bytes()
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(machine.target))
    code, envelope = _setup(["--library-root", str(machine.target)])
    assert code != 0
    assert envelope["cause"]["reason"] == "library-copied-without-fork", envelope
    assert config.config_path().read_bytes() == before


def test_setup_at_an_unfinished_fork_is_refused(machine, monkeypatch):
    machine.rclone.fail_once = backup.RESTORE_DATABASE
    _refused(machine.fork)
    before = config.config_path().read_bytes()
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(machine.target))
    code, envelope = _setup(["--library-root", str(machine.target)])
    assert envelope["cause"]["reason"] == "library-fork-unfinished", envelope
    assert config.config_path().read_bytes() == before


def test_setup_records_the_volume_of_a_library_that_records_none(machine):
    shutil.rmtree(config.library_state_dir(machine.cfg))
    _setup(["--library-root", str(machine.root)])
    assert library_identity.recorded_volume(machine.cfg) == SOURCE


def test_a_library_with_no_record_gains_one_at_its_next_gated_session(library):
    # A library as every library is before U975: real state, and no record.
    shutil.rmtree(config.library_state_dir(library.cfg))
    assert library_identity.recorded_volume(library.cfg) is None
    # The seams the gates are given below, since the mint asks the mount rule
    # too (R-2096) and on a Mac the real provider reads the temp disk.
    session.record_acknowledgment(
        library.cfg, terminal=lambda: True, identity_provider=lambda _path: SOURCE,
        mount_enumerator=lambda: (),
    )
    with session.assert_gates(
        library.cfg, workflow="test", identity_provider=lambda _path: SOURCE,
        mount_enumerator=lambda: (),
    ):
        pass
    assert library_identity.recorded_volume(library.cfg) == SOURCE


def test_a_finished_fork_passes_the_gates_on_its_own_drive(library):
    library.fork()
    forked = library.forked
    library_identity.assert_library_belongs_here(forked, SECOND)
    with pytest.raises(CratekitError):
        library_identity.assert_library_belongs_here(forked, SOURCE)


def test_a_recovered_library_carries_the_replacement_drives_identity(library, tmp_path):
    replacement = tmp_path / "replacement"
    state = replacement / library.cfg.library.state_dirname / "local"
    state.mkdir(parents=True)
    # The mirror brought back the lost drive's record.
    (state / "volume.json").write_bytes(_json({"format": 1, "identity": SOURCE}))
    restore_recovery.record_replacement_volume(
        library.cfg, replacement, identity_provider=lambda _path: "B0B0-C1C1"
    )
    rooted = replace(library.cfg, library=replace(library.cfg.library, root=replacement))
    assert library_identity.recorded_volume(rooted) == "B0B0-C1C1"
    restore_recovery.record_replacement_volume(
        library.cfg, replacement, identity_provider=lambda _p: None
    )
    assert library_identity.recorded_volume(rooted) is None


def test_an_unreadable_record_refuses_rather_than_reading_as_absent(library):
    path = library_identity.volume_record_path(library.cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json")
    with pytest.raises(CratekitError) as caught:
        library_identity.assert_library_belongs_here(library.cfg, SOURCE)
    assert caught.value.cause.reason == "library-identity-record-unusable"


# ---------------------------------------------------------------------------
# After the fork: setup's prefix rule, and doctor
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("opened_there", [False, True], ids=["before-rekordbox", "after"])
def test_setup_on_a_fork_offers_the_rule_onto_the_forks_own_root(
    bench, opened, silence, opened_there  # noqa: F811
):
    """``CurrentDBDrive`` names the first person's drive until rekordbox opens the
    database on the fork; the rule lands on the fork's root either way."""
    library_identity.record_fork_finished(bench.cfg)
    first = bench.root.parent / "Volumes" / "FIRST-PERSON"
    current = f"{bench.root}/" if opened_there else f"{first}/"
    bench.set_drives(f"{bench.old_drive}/", current)
    bench.add_rows(old=3, silence=silence)
    offered, document, _wizard = _offer(bench.cfg, _scripted(["yes"]))
    assert offered is True
    assert document["library"]["location_prefix_map"] == [
        {"from": str(bench.old_drive), "to": config.LIBRARY_ROOT_TOKEN}
    ]
    loaded = config.from_dict(document)
    rules = locations.prefix_rules(loaded.resolved_prefix_map())
    conn = sqlite3.connect(bench.db_path)
    rows = [
        row[0] for row in conn.execute("SELECT FolderPath FROM djmdContent")
        if row[0] is not None
    ]
    conn.close()
    assert rows
    for recorded in rows:
        resolved = locations.resolve_recorded_path(
            locations.location_to_path(recorded), root=bench.root, prefix_map=rules
        )
        assert resolved.path is not None and Path(resolved.path).is_file(), recorded
        assert Path(resolved.path).is_relative_to(bench.root)


def test_setup_on_a_library_that_is_not_a_fork_still_offers_the_current_drive(
    bench, opened, silence  # noqa: F811
):
    elsewhere = bench.root.parent / "Volumes" / "ELSEWHERE"
    bench.set_drives(f"{bench.old_drive}/", f"{elsewhere}/")
    offered, document, _wizard = _offer(bench.cfg, _scripted(["yes"]))
    assert offered is True
    assert document["library"]["location_prefix_map"][0]["to"] == str(elsewhere)


def test_a_finished_fork_holds_no_account_state_and_no_backup(library):
    """What doctor reads for pairs, marks, watermarks and the backup is absent on
    the fork, so it reports none of them and that no backup has run."""
    from cratekit.core import backup_facts

    library.fork()
    forked = library.forked
    for key in (
        "playlist_pairs", "outbound_writes", "sync_mark_record", "source_watermarks",
        "label_watermarks", "backup_facts", "backup_ack", "favorites_state",
    ):
        assert not config.state_path(key, forked).exists(), key
    assert all(
        age.state is backup_facts.AgeState.NEVER_RECORDED for age in backup_facts.ages(forked)
    )
    assert library_identity.fork_state(forked) is library_identity.ForkState.FINISHED


def test_the_fork_record_is_written_last(library, monkeypatch):
    order: list[str] = []
    real_write = config.atomic_write_bytes

    def spy(payload, path, **kwargs):
        order.append(Path(path).name)
        return real_write(payload, path, **kwargs)

    monkeypatch.setattr(config, "atomic_write_bytes", spy)
    library.fork()
    assert order[0] == "fork.json" and order[-1] == "fork.json"
    finished = json.loads(config.state_path("fork_record", library.forked).read_text())
    assert finished["state"] == "finished"


def test_digests_of_the_snapshot_set_are_unchanged_by_the_fork(library):
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in library.snapshots.rglob("*")
              if p.is_file()}
    config_before = config.config_path().read_bytes()
    library.fork()
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in library.snapshots.rglob("*")
             if p.is_file()}
    assert after == before
    assert config.config_path().read_bytes() == config_before
    assert preflight.same_identity(SOURCE, library.cfg.library.volume_id)


#: The restore suite's library and recovery target, for the bare metal session.
cfg = restore_suite.cfg
target = restore_suite.target


@pytest.mark.parametrize("records", [True, False], ids=["recovery", "rehearsal"])
def test_a_bare_metal_session_records_the_replacement_drive_only_for_a_recovery(
    cfg, target, records
):
    seams = restore_suite._volume_is_gone(cfg)
    with restore_suite._session_onto(cfg, target, seams, records_target_volume=records):
        pass
    rooted = replace(cfg, library=replace(cfg.library, root=target))
    if records:
        assert library_identity.recorded_volume(rooted) == seams["identity_provider"](target)
    else:
        assert not library_identity.volume_record_path(rooted).exists()


def test_a_fork_of_a_copy_made_without_the_fork_is_refused(library):
    library_identity.record_volume(library.cfg, "0000-0000")
    cause = _refused(library.fork)
    assert cause.reason == "library-copied-without-fork"
    assert _tree(library.target) == {}


def test_the_source_is_locked_while_the_fork_copies(library):
    seen = []
    lock = config.state_path("session_lock", library.cfg)
    library.rclone.after_copy = lambda: seen.append(
        restore_suite._lock_taken_in_another_process(lock)
    )
    library.fork()
    assert seen and seen[0] != 0, "another process took the source's lock during the copy"


def test_a_fork_stopped_after_the_database_landed_resumes_over_it(library, monkeypatch):
    real = fork_cli.write_state

    def stopped(_prepared):
        monkeypatch.setattr(fork_cli, "write_state", real)
        raise OSError("the drive was pulled")

    monkeypatch.setattr(fork_cli, "write_state", stopped)
    with pytest.raises(OSError):
        library.fork()
    assert (library.target / "db" / "master.db").is_file()
    assert library_identity.fork_state(library.forked) is library_identity.ForkState.IN_PROGRESS
    assert library.fork().resumed
    assert library_identity.fork_state(library.forked) is library_identity.ForkState.FINISHED


def test_a_finished_forks_drive_is_not_forked_onto_again(library):
    library.fork()
    library.rclone.commands.clear()
    before = _tree(library.target)
    cause = _refused(library.fork)
    assert cause.reason == "fork-refused" and "library state" in cause.message
    assert _tree(library.target) == before


def test_no_live_database_is_refused(library):
    library.live.unlink()
    cause = _target_refused(library)
    assert "no database" in cause.message


@pytest.mark.parametrize("dry_run", [False, True], ids=["real", "rehearsal"])
def test_state_the_fork_cannot_carry_refuses_before_the_first_write(library, dry_run):
    config.state_path("declines", library.cfg).write_bytes(b"not json")
    cause = _target_refused(library, dry_run=dry_run)
    assert "declines" in cause.message


def test_a_routing_intent_in_another_shape_refuses_rather_than_raising(library):
    config.state_path("routing_intents", library.cfg).write_bytes(b"[1, 2]")
    _target_refused(library)


def test_a_root_spelled_decomposed_still_moves_a_composed_location(tmp_path):
    composed = "M\u00fasica"
    decomposed = "Mu\u0301sica"
    source, target = tmp_path / decomposed, tmp_path / "second"
    location = locations.location_url(tmp_path / composed / "a.flac")
    moved = fork_cli._moved_location(location, source, target)
    assert locations.location_to_path(moved) == str(target / "a.flac")


def test_rekordbox_started_during_the_copy_leaves_the_fork_unfinished(library, monkeypatch):
    """Asked again before the database half, as the recovery asks."""
    library.rclone.after_copy = lambda: monkeypatch.setattr(
        "cratekit.core.processes.running_process_names", lambda: ("rekordbox",)
    )
    cause = _refused(library.fork)
    assert cause.reason == "rekordbox-running"
    assert not (library.target / "db" / "master.db").exists()
    assert library_identity.fork_state(library.forked) is library_identity.ForkState.IN_PROGRESS


# ---------------------------------------------------------------------------
# U981: what the fork's drive is called
# ---------------------------------------------------------------------------


class Drives:
    """The two drives' names on a Mac that is not here: a reader answering each
    drive's name and filesystem, and a renamer that moves the folder standing for
    the second drive's mount where macOS would mount it under its new name, beside
    the first drive (suffixed) when that one carries the name already."""

    def __init__(self, library: Library, *, source_name="DJ", target_name="Untitled",
                 filesystem="apfs", first_attached=True) -> None:
        self.library = library
        self.source_name = source_name
        self.target_name = target_name
        self.filesystem = filesystem
        self.first_attached = first_attached
        self.calls: list[tuple[Path, str]] = []
        self.result = fork_cli.RenameResult(returncode=0, said="")
        #: Called at the rename, before it moves anything.
        self.at_rename = None
        #: What the renamed drive reads back as, when not the name it was given.
        self.reads_back: str | None = None

    def read(self, path) -> fork_cli.VolumeFacts:
        if Path(path) == self.library.target:
            return fork_cli.VolumeFacts(self.target_name, self.filesystem)
        return fork_cli.VolumeFacts(self.source_name, "apfs")

    def rename(self, mount, name) -> fork_cli.RenameResult:
        self.calls.append((Path(mount), name))
        if self.at_rename is not None:
            self.at_rename(Path(mount))
        if self.result.returncode != 0:
            return self.result
        suffixed = self.first_attached and name == self.source_name
        moved = Path(mount).parent / (f"{name} 1" if suffixed else name)
        if moved.parent != Path(mount).parent or not name.strip():
            # A volume's name never moves its mount out of the mount folder, and
            # this stand in never writes outside the test's temporary folder.
            return fork_cli.RenameResult(returncode=1, said=f"{name!r} is not a volume name")
        Path(mount).rename(moved)
        self.library.target = moved
        self.target_name = self.reads_back or name
        return self.result

    def mounts(self):
        return (self.library.root, self.library.target)

    def arguments(self, **overrides) -> dict:
        arguments = {
            "volume_reader": self.read, "volume_renamer": self.rename,
            "mount_enumerator": self.mounts, "platform": "darwin",
        }
        arguments.update(overrides)
        return arguments


@pytest.fixture
def drives(library) -> Drives:
    return Drives(library)


def _drive_refused(library, drives, refusal: str, **overrides) -> dict:
    """A refusal over the drive's name: nothing on either drive, no transfer."""
    target, before = library.target, _tree(library.target)
    cause = _refused(library.fork, **drives.arguments(**overrides))
    assert cause.reason == "fork-refused", cause
    assert cause.detail["refusal"] == refusal, cause
    assert not any(command.argv[1] in {"copy", "check"} for command in library.rclone.commands)
    if library.target == target:
        assert _tree(library.target) == before, "a refused fork wrote onto the target"
    else:
        assert _tree(library.target) == {}, "a refused fork wrote onto the renamed target"
    assert all(mount != library.root for mount, _name in drives.calls)
    return cause


def _record(library) -> dict:
    document = library_identity.fork_record(library.forked)
    assert document is not None
    return dict(document)


def test_keep_leaves_the_drive_its_own_name_and_renames_nothing(library, drives):
    report = library.fork(**drives.arguments(drive_name="keep"))
    assert drives.calls == []
    assert report.drive == fork_cli.DriveName(
        answer=fork_cli.DriveAnswer.KEEP, before="Untitled", after="Untitled", rename=False
    )
    assert _record(library)["drive"] == {
        "answer": "keep", "before": "Untitled", "after": "Untitled", "renamed": False,
    }
    assert report.lasting.library.root == library.target


def test_new_renames_the_drive_before_the_first_byte_and_lands_under_its_new_mount(
    library, drives
):
    first = library.target

    def before_any_byte(mount):
        assert _tree(mount) == {}, "the rename came after a byte of the fork"

    drives.at_rename = before_any_byte
    report = library.fork(**drives.arguments(drive_name="new", new_drive_name="Bea Crates"))
    assert drives.calls == [(first, "Bea Crates")]
    assert library.target == first.parent / "Bea Crates" and not first.exists()
    assert report.target == library.target
    assert report.drive == fork_cli.DriveName(
        answer=fork_cli.DriveAnswer.NEW, before="Untitled", after="Bea Crates", rename=True
    )
    # Every byte of the fork is under the final mount: music, database, state, records.
    assert (library.target / "Music" / "Artist - Title.flac").is_file()
    assert backup.database_target_for(library.cfg, library.target).is_file()
    assert library_identity.fork_state(library.forked) is library_identity.ForkState.FINISHED
    assert library_identity.recorded_volume(library.forked) == SECOND
    assert _record(library)["drive"] == {
        "answer": "new", "before": "Untitled", "after": "Bea Crates", "renamed": True,
    }
    intent = json.loads(config.state_path("routing_intents", library.forked).read_text())
    assert intent["intents"][0]["location"] == locations.location_url(
        library.target / "Music" / "Artist - Title.flac"
    )


def test_source_beside_the_attached_first_drive_records_no_suffixed_path(library, drives):
    report = library.fork(**drives.arguments(drive_name="source"))
    suffixed = library.target
    assert suffixed.name == "DJ 1", "macOS mounts it beside the first drive, suffixed"
    assert drives.calls[0][1] == "DJ"
    assert report.target == suffixed
    assert report.drive.after == "DJ" and report.drive.rename
    lasting = suffixed.parent / "DJ"
    assert report.lasting.library.root == lasting
    assert Path(report.lasting.library.db_path).is_relative_to(lasting)
    assert report.lasting.library.volume_id == SECOND
    # The music landed under the mount found by identity; the paths the state
    # stores are under where the drive mounts once the first is not attached.
    assert (suffixed / "Music" / "Artist - Title.flac").is_file()
    forked = fork_cli.forked_config(library.cfg, suffixed, SECOND)
    intent = json.loads(config.state_path("routing_intents", forked).read_text())
    assert intent["intents"][0]["location"] == locations.location_url(
        lasting / "Music" / "Artist - Title.flac"
    )
    state = config.library_state_dir(forked)
    for path in state.rglob("*"):
        if path.is_file():
            assert b"DJ 1" not in path.read_bytes(), path
    payload = fork_cli._forked(report)
    assert payload["totals"]["library_root"] == str(lasting)
    assert "DJ 1" not in payload["totals"]["db_path"]


def test_source_with_the_first_drive_detached_mounts_under_the_plain_name(library, drives):
    drives.first_attached = False
    report = library.fork(**drives.arguments(drive_name="source"))
    assert library.target.name == "DJ"
    assert report.lasting.library.root == library.target


def test_a_rename_to_the_name_the_drive_has_runs_no_rename(library, drives):
    drives.target_name = "DJ"
    report = library.fork(**drives.arguments(drive_name="source"))
    assert drives.calls == []
    assert report.drive.before == report.drive.after == "DJ" and not report.drive.rename


def test_without_the_flag_and_without_a_terminal_it_refuses_naming_the_flag(library, drives):
    cause = _drive_refused(
        library, drives, "drive-name-unanswered", drive_name=None, terminal=lambda: False,
        prompter=lambda: pytest.fail("asked with nobody at a terminal"),
    )
    assert "--drive-name" in cause.message and cause.detail["flag"] == "--drive-name"
    assert "'DJ'" in " ".join(cause.remediation.steps)
    assert drives.calls == []


def test_new_without_a_name_and_without_a_terminal_names_the_name_flag(library, drives):
    cause = _drive_refused(library, drives, "drive-name-unanswered", drive_name="new",
                           terminal=lambda: False)
    assert cause.detail["flag"] == "--new-drive-name"


def _prompter(answers: list[str], said: list[str]):
    feed = iter(answers)
    return lambda: prompt.Prompter(read_line=lambda: next(feed), write=said.append)


def test_at_a_terminal_it_asks_showing_both_names(library, drives):
    said: list[str] = []
    report = library.fork(**drives.arguments(
        drive_name=None, terminal=lambda: True, prompter=_prompter(["new", "Bea"], said),
    ))
    assert "'DJ'" in said[0] and "'Untitled'" in said[0], said
    assert "(source, new, keep)" in said[0]
    assert report.drive.answer is fork_cli.DriveAnswer.NEW and report.drive.after == "Bea"
    assert drives.calls[0][1] == "Bea"


def test_an_empty_answer_at_a_terminal_keeps_the_drives_name(library, drives):
    report = library.fork(**drives.arguments(
        drive_name=None, terminal=lambda: True, prompter=_prompter([""], []),
    ))
    assert report.drive.answer is fork_cli.DriveAnswer.KEEP and drives.calls == []


def test_a_question_nobody_answers_refuses_naming_the_flag(library, drives):
    def closed():
        raise EOFError("closed")

    cause = _drive_refused(
        library, drives, "drive-name-unanswered", drive_name=None, terminal=lambda: True,
        prompter=lambda: prompt.Prompter(read_line=closed, write=lambda _text: None),
    )
    assert "--drive-name" in cause.message


def test_the_name_flag_with_another_answer_is_refused(library, drives):
    _drive_refused(library, drives, "drive-name-conflict", drive_name="keep",
                   new_drive_name="Bea")


def test_the_name_flag_alone_answers_new(library, drives):
    report = library.fork(**drives.arguments(drive_name=None, new_drive_name="Bea"))
    assert report.drive.answer is fork_cli.DriveAnswer.NEW and drives.calls[0][1] == "Bea"


def test_a_rehearsal_says_the_rename_and_renames_nothing(library, drives):
    before = library.target
    report = library.fork(**drives.arguments(
        drive_name="new", new_drive_name="Bea", dry_run=True,
    ))
    assert drives.calls == [] and library.target == before and _tree(before) == {}
    assert report.drive.rename and report.drive.after == "Bea"
    totals = fork_cli._forked(report)["totals"]
    assert totals["drive_rename"] is True and totals["drive_renamed"] is False
    assert totals["drive_name_before"] == "Untitled" and totals["drive_name_after"] == "Bea"
    assert totals["drive_answer"] == "new"


@pytest.mark.parametrize(
    ("name", "problem"),
    [("Bea:Crates", "colon"), ("Sets/2026", "slash"), ("/x", "slash"), ("", "empty"), ("   ", "empty"), ("x" * 256, "255"),
     (" Bea", "space"), ("Bea ", "space"), (".Bea", "dot"), ("Bea\tCrates", "control"),
     ("Bea\x7fCrates", "control")],
)
def test_a_typed_name_that_cannot_name_the_drive_is_refused(library, drives, name, problem):
    cause = _drive_refused(library, drives, "drive-name-invalid", drive_name="new",
                           new_drive_name=name)
    assert problem in cause.message
    assert drives.calls == []


@pytest.mark.parametrize(
    ("name", "filesystem", "problem"),
    [
        ("x" * 255, "apfs", None), ("é" * 128, "apfs", "256 bytes"),
        ("x" * 255, "hfs", None), ("x" * 256, "hfs", "255"),
        ("x" * 11, "exfat", None), ("x" * 12, "exfat", "11"), ("a*b", "exfat", "'*'"),
        ("é" * 11, "exfat", None),
        ("DJ CRATES", "msdos", None), ("DJ CRATES 12", "msdos", "11"),
        ("dj", "msdos", "capitals"), ("A.B", "msdos", "'.'"), ("DJÉ", "msdos", "ASCII"),
        ("DJ", "ntfs", "ntfs"), ("DJ", None, "unreadable"),
    ],
)
def test_the_name_rules_follow_the_drives_filesystem(name, filesystem, problem):
    said = fork_cli.name_problem(name, filesystem)
    if problem is None:
        assert said is None
    else:
        assert said is not None and problem in said, said


def test_the_first_drives_name_is_checked_against_the_second_drives_filesystem(
    library, drives
):
    drives.filesystem, drives.source_name = "exfat", "A Very Long Drive Name"
    _drive_refused(library, drives, "drive-name-invalid", drive_name="source")


@pytest.mark.parametrize("answer", ["source", "new"])
def test_another_platform_refuses_a_rename(library, drives, answer):
    cause = _drive_refused(
        library, drives, "drive-rename-unsupported", drive_name=answer,
        new_drive_name="Bea" if answer == "new" else None, platform="linux",
    )
    assert "macOS" in cause.message
    assert drives.calls == []


def test_another_platform_accepts_keep(library, drives):
    report = library.fork(**drives.arguments(drive_name="keep", platform="linux"))
    assert report.drive.answer is fork_cli.DriveAnswer.KEEP and drives.calls == []
    assert library_identity.fork_state(library.forked) is library_identity.ForkState.FINISHED


def test_the_default_reader_reads_nothing_on_another_platform():
    assert fork_cli.default_volume_reader("linux") is fork_cli.no_volume_facts
    assert fork_cli.default_volume_reader("darwin") is fork_cli.macos_volume_facts
    assert fork_cli.no_volume_facts(Path("/")) is None


def test_a_resumed_fork_does_not_ask_again(library, drives):
    library.rclone.fail_once = backup.RESTORE_DATABASE
    _refused(library.fork, **drives.arguments(drive_name="new", new_drive_name="Bea"))
    assert library_identity.fork_state(library.forked) is library_identity.ForkState.IN_PROGRESS
    assert _record(library)["drive"]["after"] == "Bea"
    report = library.fork(**drives.arguments(
        drive_name=None, terminal=lambda: True,
        prompter=lambda: pytest.fail("a resumed fork asked again"),
    ))
    assert report.resumed and len(drives.calls) == 1
    assert report.drive == fork_cli.DriveName(
        answer=fork_cli.DriveAnswer.NEW, before="Untitled", after="Bea", rename=True
    )
    assert _record(library)["drive"]["renamed"] is True


def test_a_resumed_fork_refuses_a_drive_renamed_since(library, drives):
    library.rclone.fail_once = backup.RESTORE_DATABASE
    _refused(library.fork, **drives.arguments(drive_name="new", new_drive_name="Bea"))
    drives.target_name = "Somebody Else"
    library.rclone.commands.clear()
    cause = _refused(library.fork, **drives.arguments(drive_name=None))
    assert cause.detail["refusal"] == "drive-renamed-since", cause
    assert cause.detail["expected"] == "Bea" and cause.detail["observed"] == "Somebody Else"
    assert not any(command.argv[1] == "copy" for command in library.rclone.commands)
    assert library_identity.fork_state(library.forked) is library_identity.ForkState.IN_PROGRESS


def test_a_resumed_fork_refuses_another_answer(library, drives):
    library.rclone.fail_once = backup.RESTORE_DATABASE
    _refused(library.fork, **drives.arguments(drive_name="new", new_drive_name="Bea"))
    cause = _refused(library.fork, **drives.arguments(drive_name="keep"))
    assert cause.detail["refusal"] == "drive-name-already-chosen", cause
    cause = _refused(library.fork, **drives.arguments(drive_name=None, new_drive_name="Cy"))
    assert cause.detail["refusal"] == "drive-name-already-chosen", cause


def test_a_fork_begun_before_the_question_resumes_as_keep(library, drives):
    library_identity.record_fork_started(library.forked, SOURCE)
    report = library.fork(**drives.arguments(drive_name=None))
    assert report.resumed and drives.calls == []
    assert report.drive.answer is fork_cli.DriveAnswer.KEEP
    assert report.drive.before == report.drive.after == "Untitled"


def test_a_fork_record_whose_drive_cannot_be_read_refuses(library, drives):
    library_identity.record_fork_started(library.forked, SOURCE, drive={"answer": "maybe"})
    cause = _refused(library.fork, **drives.arguments(drive_name=None))
    assert cause.detail["refusal"] == "drive-name-unreadable", cause


def test_diskutil_exiting_non_zero_refuses_and_transfers_nothing(library, drives):
    drives.result = fork_cli.RenameResult(returncode=1, said="Volume on disk4s1 failed")
    cause = _drive_refused(library, drives, "drive-rename-failed", drive_name="new",
                           new_drive_name="Bea")
    assert cause.detail["returncode"] == 1 and "disk4s1" in cause.detail["said"]
    assert library_identity.fork_record(library.forked) is None


def test_a_drive_not_found_again_by_identity_refuses_before_any_transfer(library, drives):
    cause = _drive_refused(library, drives, "drive-not-found-after-rename", drive_name="new",
                           new_drive_name="Bea", mount_enumerator=lambda: (library.root,))
    assert "nothing was transferred" in cause.message
    assert library_identity.fork_record(library.forked) is None


def test_a_drive_found_twice_by_identity_refuses(library, drives):
    def twice():
        return (library.root, library.target, library.target.parent / "elsewhere")

    real = library.identity
    library.identity = lambda path: (
        SECOND if Path(path).name == "elsewhere" else real(path)
    )
    _drive_refused(library, drives, "drive-not-found-after-rename", drive_name="new",
                   new_drive_name="Bea", mount_enumerator=twice,
                   identity_provider=lambda path: library.identity(path))


def test_a_drive_found_by_path_alone_is_not_found(library, drives):
    """The new mount path is listed, but the identity there is another's."""
    real = library.identity

    def after_rename(path):
        return "0000-1111" if drives.calls and Path(path) == library.target else real(path)

    _drive_refused(library, drives, "drive-not-found-after-rename", drive_name="new",
                   new_drive_name="Bea", identity_provider=after_rename)


def test_a_name_the_drive_does_not_keep_as_given_refuses(library, drives):
    drives.reads_back = "BEA"
    cause = _drive_refused(library, drives, "drive-name-not-taken", drive_name="new",
                           new_drive_name="Bea")
    assert cause.detail["expected"] == "Bea" and cause.detail["observed"] == "BEA"


def test_the_first_drive_is_never_passed_to_the_rename(library, drives):
    accepted = fork_cli.Target(path=library.root, identity=SECOND, resuming=False)
    drive = fork_cli.DriveName(fork_cli.DriveAnswer.NEW, "DJ", "Bea", True)
    cause = _refused(
        fork_cli.rename_target, accepted, drive, source_identity=SOURCE,
        identity_of=library.identity, mount_enumerator=drives.mounts,
        renamer=drives.rename, reader=drives.read,
    )
    assert cause.detail["refusal"] == "drive-rename-refused"
    assert drives.calls == []


def test_a_target_that_turns_out_to_be_the_source_is_not_renamed(library, drives):
    accepted = fork_cli.Target(path=library.target, identity=SOURCE, resuming=False)
    drive = fork_cli.DriveName(fork_cli.DriveAnswer.NEW, "Untitled", "Bea", True)
    cause = _refused(
        fork_cli.rename_target, accepted, drive, source_identity=SOURCE,
        identity_of=lambda _path: SOURCE, mount_enumerator=drives.mounts,
        renamer=drives.rename, reader=drives.read,
    )
    assert cause.detail["refusal"] == "drive-rename-refused" and drives.calls == []


def test_diskutil_rename_runs_with_no_shell_and_reads_its_exit(monkeypatch):
    seen = {}

    def run(argv, **keywords):
        seen["argv"], seen["keywords"] = argv, keywords
        return SimpleNamespace(returncode=1, stdout="", stderr="  not renamed \n")

    monkeypatch.setattr(fork_cli.subprocess, "run", run)
    result = fork_cli.diskutil_rename(Path("/Volumes/<name>"), "Bea; rm -rf /")
    assert seen["argv"] == ["/usr/sbin/diskutil", "rename", "/Volumes/<name>", "Bea; rm -rf /"]
    assert not seen["keywords"].get("shell") and seen["keywords"]["check"] is False
    assert result == fork_cli.RenameResult(returncode=1, said="not renamed")


def test_diskutil_rename_that_cannot_start_reads_as_failed(monkeypatch):
    def run(argv, **keywords):
        raise FileNotFoundError("no diskutil")

    monkeypatch.setattr(fork_cli.subprocess, "run", run)
    result = fork_cli.diskutil_rename(Path("/Volumes/<name>"), "Bea")
    assert result.returncode != 0 and "no diskutil" in result.said


def test_the_volume_read_parses_diskutils_plist(monkeypatch):
    import plistlib

    answers = []

    def run(argv, **keywords):
        assert argv == ["/usr/sbin/diskutil", "info", "-plist", "/Volumes/<name>"]
        assert not keywords.get("shell")
        return answers.pop(0)

    monkeypatch.setattr(fork_cli.subprocess, "run", run)
    answers.append(SimpleNamespace(returncode=0, stdout=plistlib.dumps(
        {"VolumeName": "DJ", "FilesystemType": "apfs"}
    )))
    assert fork_cli.macos_volume_facts(Path("/Volumes/<name>")) == fork_cli.VolumeFacts("DJ", "apfs")
    answers.append(SimpleNamespace(returncode=1, stdout=b""))
    assert fork_cli.macos_volume_facts(Path("/Volumes/<name>")) is None
    answers.append(SimpleNamespace(returncode=0, stdout=b"not a plist"))
    assert fork_cli.macos_volume_facts(Path("/Volumes/<name>")) is None
    # A drive with no label answers an empty name, which is a name.
    answers.append(SimpleNamespace(returncode=0, stdout=plistlib.dumps(
        {"VolumeName": "", "FilesystemType": "msdos"}
    )))
    assert fork_cli.macos_volume_facts(Path("/Volumes/<name>")) == fork_cli.VolumeFacts(
        "", "msdos"
    )
    answers.append(SimpleNamespace(returncode=0, stdout=plistlib.dumps({"Other": "DJ"})))
    assert fork_cli.macos_volume_facts(Path("/Volumes/<name>")) is None
    answers.append(SimpleNamespace(returncode=0, stdout=plistlib.dumps(["DJ"])))
    assert fork_cli.macos_volume_facts(Path("/Volumes/<name>")) is None
    answers.append(SimpleNamespace(returncode=0, stdout=plistlib.dumps({"VolumeName": "DJ"})))
    assert fork_cli.macos_volume_facts(Path("/Volumes/<name>")) == fork_cli.VolumeFacts("DJ", None)


@pytest.mark.parametrize(
    ("mount", "name", "platform", "lasting"),
    [
        ("/Volumes/<name> 1", "<name>", "darwin", "/Volumes/<name>"),
        ("/Volumes/<name> 12", "<name>", "darwin", "/Volumes/<name>"),
        ("/Volumes/<name>", "<name>", "darwin", "/Volumes/<name>"),
        ("/Volumes/<name> 1", "<name> 1", "darwin", "/Volumes/<name> 1"),
        ("/Volumes/<name> x", "<name>", "darwin", "/Volumes/<name> x"),
        ("/Volumes/<name> 1", "<name>", "linux", "/Volumes/<name> 1"),
        ("/Volumes/<name> 1", None, "darwin", "/Volumes/<name> 1"),
        ("/Volumes/<cafe\u0301> 1", "<caf\u00e9>", "darwin", "/Volumes/<caf\u00e9>"),
    ],
)
def test_only_a_suffixed_mount_is_read_back_to_the_plain_name(mount, name, platform, lasting):
    assert fork_cli.lasting_root(Path(mount), name, platform=platform) == Path(lasting)


def test_the_verb_refuses_without_the_flag_and_without_a_terminal(machine, monkeypatch):
    monkeypatch.setattr(fork_cli.session_ack, "has_controlling_terminal", lambda: False)
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", "fork", "--target", str(machine.target)],
                   stdout=out, stderr=err)
    envelope = json.loads(out.getvalue())
    assert code != 0
    assert envelope["cause"]["reason"] == "fork-refused"
    assert envelope["cause"]["detail"]["refusal"] == "drive-name-unanswered"
    assert not (machine.target / "Music").exists()


def test_the_verb_reports_the_drives_name(machine):
    out, err = io.StringIO(), io.StringIO()
    code = cli.run(["--output", "json", "fork", "--target", str(machine.target),
                    "--drive-name", "keep", "--dry-run"], stdout=out, stderr=err)
    assert code == 0, out.getvalue()
    totals = json.loads(out.getvalue())["data"]["totals"]
    assert totals["drive_answer"] == "keep" and totals["drive_rename"] is False
    assert totals["library_root"] == str(machine.target)


def test_the_fork_is_interactive_through_the_one_prompt_module():
    entry = next(entry for entry in registry.entries() if entry.name == "fork")
    assert entry.interactive
    source = Path(fork_cli.__file__).read_text()
    assert "sys.stdin" not in source and "input(" not in source


def test_a_rehearsal_states_the_lasting_root_the_real_fork_takes(library, drives):
    rehearsed = library.fork(**drives.arguments(
        drive_name="new", new_drive_name="Bea", dry_run=True,
    ))
    real = library.fork(**drives.arguments(drive_name="new", new_drive_name="Bea"))
    assert rehearsed.lasting.library.root == real.lasting.library.root == library.target
    assert rehearsed.lasting.library.db_path == real.lasting.library.db_path
    assert fork_cli._forked(rehearsed)["totals"]["library_root"] == str(library.target)


def test_a_rehearsal_of_source_beside_the_first_drive_states_the_plain_root(library, drives):
    rehearsed = library.fork(**drives.arguments(drive_name="source", dry_run=True))
    assert rehearsed.lasting.library.root == library.target.parent / "DJ"


def test_a_resumed_rehearsal_says_the_drive_was_renamed(library, drives):
    library.rclone.fail_once = backup.RESTORE_DATABASE
    _refused(library.fork, **drives.arguments(drive_name="new", new_drive_name="Bea"))
    report = library.fork(**drives.arguments(drive_name=None, dry_run=True))
    assert report.resumed
    assert fork_cli._forked(report)["totals"]["drive_renamed"] is True


def test_a_database_half_stopped_after_a_rename_names_where_the_drive_is_now(library, drives):
    library.rclone.fail_once = backup.RESTORE_DATABASE
    cause = _refused(library.fork, **drives.arguments(drive_name="new", new_drive_name="Bea"))
    assert str(library.target) in " ".join(cause.remediation.steps)
    assert library.target.name == "Bea"


def test_a_resumed_fork_whose_drive_name_cannot_be_read_says_so(library, drives):
    library.rclone.fail_once = backup.RESTORE_DATABASE
    _refused(library.fork, **drives.arguments(drive_name="new", new_drive_name="Bea"))
    cause = _refused(library.fork, **drives.arguments(drive_name=None, volume_reader=lambda _p: None))
    assert cause.detail["refusal"] == "drive-name-unreadable", cause
    assert "rename the drive back" not in " ".join(cause.remediation.steps)


def test_keep_on_a_mac_whose_drive_name_cannot_be_read_is_refused(library, drives):
    _drive_refused(library, drives, "drive-name-unreadable", drive_name="keep",
                   volume_reader=lambda _path: None)


def test_keep_beside_the_first_drive_under_its_name_stores_the_plain_root(library, drives):
    suffixed = library.target.parent / "DJ 1"
    library.target.rename(suffixed)
    library.target = suffixed
    drives.target_name = "DJ"
    report = library.fork(**drives.arguments(drive_name="keep"))
    assert drives.calls == []
    assert report.lasting.library.root == suffixed.parent / "DJ"
    forked = fork_cli.forked_config(library.cfg, suffixed, SECOND)
    intent = json.loads(config.state_path("routing_intents", forked).read_text())
    assert intent["intents"][0]["location"] == locations.location_url(
        suffixed.parent / "DJ" / "Music" / "Artist - Title.flac"
    )


def test_an_unreadable_second_drive_refuses_a_rename(library, drives):
    def read(path):
        return None if Path(path) == library.target else drives.read(path)

    cause = _drive_refused(library, drives, "drive-name-unreadable", drive_name="new",
                           new_drive_name="Bea", volume_reader=read)
    assert "could not be read" in cause.message


def test_an_unreadable_first_drive_refuses_source(library, drives):
    def read(path):
        return drives.read(path) if Path(path) == library.target else None

    cause = _drive_refused(library, drives, "drive-name-unreadable", drive_name="source",
                           volume_reader=read)
    assert "this library's drive" in cause.message


def test_a_name_read_back_decomposed_is_the_name_typed(library, drives):
    import unicodedata

    typed = unicodedata.normalize("NFC", "Café")
    drives.reads_back = unicodedata.normalize("NFD", typed)
    report = library.fork(**drives.arguments(drive_name="new", new_drive_name=typed))
    assert report.drive.after == typed and len(drives.calls) == 1


def test_a_drive_swapped_while_the_question_waited_is_refused(library, drives):
    real = library.identity

    def answer_and_swap():
        library.identity = lambda path: "0000-1111" if Path(path) == library.target else real(path)
        return prompt.Prompter(read_line=lambda: "keep", write=lambda _text: None)

    cause = _refused(library.fork, **drives.arguments(
        drive_name=None, terminal=lambda: True, prompter=answer_and_swap,
    ))
    assert cause.reason == "fork-refused" and "0000-1111" in cause.message, cause
    assert _tree(library.target) == {}
    assert not any(command.argv[1] == "copy" for command in library.rclone.commands)


def test_a_rename_landing_on_a_drive_that_already_holds_a_library_is_refused(library, drives):
    # The volume found again by identity holds library state, as no empty second
    # drive does: the checks are made again where it is mounted now.
    real_rename = drives.rename

    def rename(mount, name):
        result = real_rename(mount, name)
        state = config.library_state_dir(fork_cli.forked_config(
            library.cfg, library.target, SECOND))
        state.mkdir(parents=True)
        (state / "stray.json").write_text("{}")
        return result

    cause = _refused(library.fork, **drives.arguments(
        drive_name="new", new_drive_name="Bea", volume_renamer=rename,
    ))
    assert cause.reason == "fork-refused" and "already holds library state" in cause.message
    assert not any(command.argv[1] == "copy" for command in library.rclone.commands)
    assert library_identity.fork_record(library.forked) is None


def test_the_digest_names_the_drives_name(library):
    def report(after):
        drive = fork_cli.DriveName(fork_cli.DriveAnswer.NEW, "Untitled", after, True)
        cfg = library.forked
        return fork_cli.ForkReport(
            target=Path("/srv/second"), identity=SECOND, snapshot="s", music=(),
            database=(), state=(), dry_run=True, resumed=False, drive=drive, lasting=cfg,
        )

    assert (fork_cli._forked(report("Bea"))["digest"]
            != fork_cli._forked(report("Cy"))["digest"])


def test_a_resume_naming_the_same_name_decomposed_is_accepted(library, drives):
    import unicodedata

    typed = unicodedata.normalize("NFC", "Café")
    library.rclone.fail_once = backup.RESTORE_DATABASE
    _refused(library.fork, **drives.arguments(drive_name="new", new_drive_name=typed))
    report = library.fork(**drives.arguments(
        drive_name="new", new_drive_name=unicodedata.normalize("NFD", typed),
    ))
    assert report.resumed and len(drives.calls) == 1


def test_a_resume_reading_the_name_back_decomposed_is_not_renamed_since(library, drives):
    import unicodedata

    typed = unicodedata.normalize("NFC", "Café")
    library.rclone.fail_once = backup.RESTORE_DATABASE
    _refused(library.fork, **drives.arguments(drive_name="new", new_drive_name=typed))
    drives.target_name = unicodedata.normalize("NFD", typed)
    assert library.fork(**drives.arguments(drive_name=None)).resumed


def test_a_drive_already_carrying_the_name_decomposed_is_not_renamed(library, drives):
    import unicodedata

    drives.target_name = unicodedata.normalize("NFD", "Café")
    report = library.fork(**drives.arguments(
        drive_name="new", new_drive_name=unicodedata.normalize("NFC", "Café"),
    ))
    assert drives.calls == [] and not report.drive.rename


def test_a_drive_whose_identity_changes_at_the_rename_is_refused_after_it(library, drives):
    """The checks made again after the rename pass, and the identity found is not
    the accepted drive's: the guard after them refuses."""
    real_check = fork_cli.assert_fork_target
    calls = []

    def check(cfg, target, **keywords):
        accepted = real_check(cfg, target, **keywords)
        calls.append(target)
        if len(calls) == 3:
            return fork_cli.Target(path=accepted.path, identity="0000-1111", resuming=False)
        return accepted

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(fork_cli, "assert_fork_target", check)
        cause = _refused(library.fork, **drives.arguments(drive_name="new", new_drive_name="Bea"))
    assert cause.detail["refusal"] == "drive-not-found-after-rename", cause
    assert len(calls) == 3
    assert library_identity.fork_record(library.forked) is None
    assert not any(command.argv[1] == "copy" for command in library.rclone.commands)


def test_a_fork_begun_while_the_question_waited_is_said_as_begun(library, drives):
    def begin_and_answer():
        library_identity.record_fork_started(library.forked, SOURCE)
        return prompt.Prompter(read_line=lambda: "keep", write=lambda _text: None)

    cause = _refused(library.fork, **drives.arguments(
        drive_name=None, terminal=lambda: True, prompter=begin_and_answer,
    ))
    assert "was begun on the drive" in cause.message, cause
    assert not any(command.argv[1] == "copy" for command in library.rclone.commands)


def test_the_resume_step_quotes_a_mount_holding_a_space(library, drives):
    library.rclone.fail_once = backup.RESTORE_DATABASE
    cause = _refused(library.fork, **drives.arguments(drive_name="new", new_drive_name="Bea Crates"))
    assert f"'{library.target}'" in " ".join(cause.remediation.steps)


def test_a_drive_that_is_not_the_accepted_one_at_the_rename_is_not_renamed(library, drives):
    """The drive at the target answers another identity at the rename than the
    one the gates accepted: it is not renamed, whichever drive it is."""
    accepted = fork_cli.Target(path=library.target, identity=SECOND, resuming=False)
    drive = fork_cli.DriveName(fork_cli.DriveAnswer.NEW, "Untitled", "Bea", True)
    cause = _refused(
        fork_cli.rename_target, accepted, drive, source_identity=SOURCE,
        identity_of=lambda _path: "0000-1111", mount_enumerator=drives.mounts,
        renamer=drives.rename, reader=drives.read,
    )
    assert cause.detail["refusal"] == "drive-rename-refused" and drives.calls == []
