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
from pathlib import Path

import pytest

from cratekit.cli import fork as fork_cli
from cratekit.cli import registry
from cratekit.cli import setup as setup_verb
from cratekit.core import config, library_identity, locations, preflight, restore_recovery, session
from cratekit.core.cause import CratekitError
from cratekit.modules.tools import backup
from cratekit.write import routing_pass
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
STAMP = "2026-08-01T000000Z"
#: A drive name rekordbox recorded the rows under, which is neither drive.
BASE_DRIVE = "/srv/original-drive"
#: The backup remote's name; its folders are local ones here.
REMOTE = "remote:"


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
        self.live = self.root / "db" / "master.db"
        self.live.write_bytes(b"the live database")
        self.take_snapshot()
        _fill_state(self.cfg)
        self.rclone = Rclone()

    def take_snapshot(self, *, stamp: str = STAMP, marker: str | None = SOURCE) -> Path:
        folder = self.snapshots / stamp
        (folder / "db").mkdir(parents=True, exist_ok=True)
        (folder / "db" / "master.db").write_bytes(b"the snapshot database")
        if marker is not None:
            (folder / f"{backup.IDENTITY_MARKER_PREFIX}{marker.lower()}").touch()
        taken = backup.stamp_time(STAMP).timestamp() - 3600
        os.utime(self.live, (taken, taken))
        return folder

    def identity(self, path) -> str:
        return SECOND if Path(path) == self.target else SOURCE

    def fork(self, **overrides) -> fork_cli.ForkReport:
        arguments = {
            "target": self.target, "runner": self.rclone, "identity_provider": self.identity,
            "mount_enumerator": lambda: (), "mount_probe": lambda _path: True,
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
        "bandcamp_fetched",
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
    assert set(fork_cli.REWRITTEN) <= {entry.key for entry in travelling}


def test_the_fork_is_a_landed_verb():
    entry = registry.entry("fork")
    assert entry.landed and entry.module == "cratekit.cli.fork"


# ---------------------------------------------------------------------------
# The fork, read back
# ---------------------------------------------------------------------------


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
    assert not any(name.startswith("staging/") for name in on_target)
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
    assert any("crate backup run" in step for step in cause.remediation.steps)


def test_a_snapshot_marked_for_another_library_is_refused(library):
    shutil.rmtree(library.snapshots)
    library.take_snapshot(marker="0000-AAAA")
    cause = _target_refused(library)
    assert cause.detail["refusal"] == str(backup.Refusal.SNAPSHOT_LIBRARY_MISMATCH)


def test_an_unmarked_snapshot_is_refused_even_when_named(library):
    shutil.rmtree(library.snapshots)
    library.take_snapshot(marker=None)
    cause = _target_refused(library, snapshot=STAMP)
    assert cause.detail["refusal"] == str(backup.Refusal.SNAPSHOT_IDENTITY_UNRECORDED)


def test_a_snapshot_older_than_the_last_database_write_is_refused(library):
    later = backup.stamp_time(STAMP).timestamp() + 60
    os.utime(library.live, (later, later))
    cause = _target_refused(library)
    assert "after the snapshot" in cause.message
    assert any("crate backup run" in step for step in cause.remediation.steps)


def test_a_write_to_a_sidecar_after_the_snapshot_is_refused_too(library):
    wal = library.live.with_name("master.db-wal")
    wal.write_bytes(b"a later transaction")
    later = backup.stamp_time(STAMP).timestamp() + 60
    os.utime(wal, (later, later))
    _target_refused(library)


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


def test_a_plain_copy_is_refused_by_setup(library, monkeypatch):
    copied = _copied_without_the_fork(library)
    monkeypatch.setattr(setup_verb, "_refuse_a_database_that_is_not_one", lambda _cfg: None)
    monkeypatch.setattr(config, "from_dict", lambda _document, **_k: copied)
    monkeypatch.setattr(config, "validate", lambda _document: ())
    monkeypatch.setattr(setup_verb, "_resolve_volume_id", lambda *_a, **_k: SECOND)
    monkeypatch.setattr(setup_verb, "_resolve_backup", lambda *_a, **_k: None)
    monkeypatch.setattr(setup_verb.prompt, "Prompter", lambda: _scripted([]))
    args = type("Args", (), {
        "library_root": str(library.root), "volume_id": SECOND, "db_path": str(library.live),
        "staging": str(library.root / "staging"), "processed_dir": None, "profile": "full",
        "taxonomy": None, "relink_discogs": False,
    })()
    context = type("Ctx", (), {"args": args})()
    with pytest.raises(CratekitError) as caught:
        setup_verb.setup(context)
    assert caught.value.cause.reason == "library-copied-without-fork"


def test_a_library_with_no_record_gains_one_at_its_next_gated_session(library):
    # A library as every library is before U975: real state, and no record.
    shutil.rmtree(config.library_state_dir(library.cfg))
    assert library_identity.recorded_volume(library.cfg) is None
    session.record_acknowledgment(library.cfg, terminal=lambda: True)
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
