"""U977: a files backup destination belongs to one library, and says which.

Two libraries can share one cloud drive only with a mirror and an archive root
each. Each carries a marker naming its library by volume identity, written as
the first act of the first backup to it, and ``backup run`` refuses the files portion on
another library's marker, on files no marker or record accounts for, and on a
listing that failed. The remote here is :class:`LocalRemote`, which keeps the
rclone local backend's semantics for every command the backup issues (a listing
of the top folder, ``touch``, ``sync`` with anchored excludes and a backup
directory, ``purge``), so what a run leaves is read back from disk.
"""

from __future__ import annotations

import fnmatch
import shutil
import stat
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from cratekit.cli import setup as setup_cli
from cratekit.cli.doctor_backup import _check_backup_destinations
from cratekit.cli.doctor_model import Probes, Status, _Inputs
from cratekit.core import backup_facts, config
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.modules.tools import backup, backup_owner
from tests.modules.test_tools import open_gates
from tests.test_backup_comparison import MOMENT, _configured

FILES = backup_facts.Portion.FILES
OURS = "F1E2-D3C4"
OTHER = "A1B2-C3D4"
OUR_MARKER = backup.identity_marker(OURS)
OTHER_MARKER = backup.identity_marker(OTHER)


class LocalRemote:
    """A runner that performs the backup's rclone commands on a local folder.

    ``name:path`` resolves under ``base / name``. A listing of a folder that is
    not there exits 3, as rclone's does; ``failing`` labels exit 1 and change
    nothing. An excluded path is neither sent nor deleted at the destination.
    """

    def __init__(self, base: Path, *, failing=()) -> None:
        self.base = base
        self.failing = frozenset(failing)
        self.ran: list[backup.Command] = []

    def labels(self) -> list[str]:
        return [command.label for command in self.ran]

    def place(self, location: str) -> Path:
        if ":" not in location or location.startswith("/"):
            return Path(location)
        name, path = location.split(":", 1)
        return self.base / name / path.strip("/")

    def __call__(self, command: backup.Command) -> backup.CommandResult:
        self.ran.append(command)
        if command.label in self.failing:
            return backup.CommandResult(returncode=1, stderr="the remote went away")
        verb, args = command.argv[1], list(command.argv[2:])
        if "--dry-run" in args:
            return backup.CommandResult(returncode=0)
        if verb == "lsf":
            folder = self.place(args[0])
            if not folder.is_dir():
                return backup.CommandResult(returncode=backup.RCLONE_DIRECTORY_NOT_FOUND)
            dirs_only = "--dirs-only" in args
            names = sorted(
                f"{p.name}/" if p.is_dir() else p.name
                for p in folder.iterdir()
                if p.is_dir() or not dirs_only
            )
            return backup.CommandResult(returncode=0, stdout="".join(f"{n}\n" for n in names))
        if verb == "touch":
            target = self.place(args[0])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.touch()
            return backup.CommandResult(returncode=0)
        if verb == "purge":
            shutil.rmtree(self.place(args[0]), ignore_errors=True)
            return backup.CommandResult(returncode=0)
        if verb == "sync":
            return self._sync(args)
        if verb in ("copy", "move") and command.feed is not None:
            return self._fed(verb, args, command.feed)
        raise AssertionError(f"this remote does not perform {command.argv}")

    def _fed(self, verb: str, args: list[str], feed: str) -> backup.CommandResult:
        """The listed paths that are there, copied or moved (U1231)."""
        source, dest = self.place(args[0]), self.place(args[1])
        for rel in feed.splitlines():
            if (source / rel).is_file():
                (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                (shutil.copy2 if verb == "copy" else shutil.move)(source / rel, dest / rel)
        return backup.CommandResult(returncode=0, stderr="")

    def _sync(self, args: list[str]) -> backup.CommandResult:
        source, dest = self.place(args[0]), self.place(args[1])
        excludes = [args[i + 1] for i, word in enumerate(args) if word == "--exclude"]
        archive = self.place(args[args.index("--backup-dir") + 1])

        def excluded(rel: str) -> bool:
            for pattern in excludes:
                if pattern.startswith("/"):
                    if fnmatch.fnmatchcase(rel, pattern[1:].replace("/**", "/*")) or (
                        pattern.endswith("/**") and rel.startswith(pattern[1:-2])
                    ):
                        return True
                elif fnmatch.fnmatchcase(rel.rsplit("/", 1)[-1], pattern) or (
                    pattern.endswith("/**") and f"/{pattern[:-3]}/" in f"/{rel}"
                ):
                    return True
            return False

        def files(root: Path) -> dict[str, Path]:
            if not root.is_dir():
                return {}
            return {
                p.relative_to(root).as_posix(): p
                for p in root.rglob("*")
                if p.is_file() and not excluded(p.relative_to(root).as_posix())
            }

        sent, held = files(source), files(dest)
        for rel, path in held.items():
            if rel not in sent or sent[rel].read_bytes() != path.read_bytes():
                moved = archive / rel
                moved.parent.mkdir(parents=True, exist_ok=True)
                path.replace(moved)
        for rel, path in sent.items():
            target = dest / rel
            if not target.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
        dest.mkdir(parents=True, exist_ok=True)
        return backup.CommandResult(returncode=0, stderr="")


def _library(tmp_path: Path, monkeypatch, name: str, identity: str) -> config.Config:
    """One library with a track, both destinations on the shared remote."""
    root = tmp_path / name
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    config.reset_cache()
    built = _configured(root, "remote", tmp_path, folders=("Music", "db"))
    built = replace(built, library=replace(built.library, volume_id=identity))
    track = root / "Music" / f"{name}.flac"
    track.write_bytes(f"{name}'s music".encode())
    return built


@pytest.fixture
def stub_rclone(tmp_path, monkeypatch):
    fake = tmp_path / "bin" / "rclone"
    fake.parent.mkdir(parents=True, exist_ok=True)
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("CRATEKIT_BIN_RCLONE", str(fake))
    return fake


@pytest.fixture
def remote(tmp_path, stub_rclone):
    return LocalRemote(tmp_path / "remotes")


def _as(cfg, monkeypatch):
    """Make ``cfg`` the library the state paths resolve against."""
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(cfg.library.root))
    config.reset_cache()
    return cfg


def _backup(cfg, remote, *, at=MOMENT, dry_run=False):
    plan = backup.plan_backup(cfg, now=at, check=True, only=FILES, runner=remote)
    outcome = backup.run_backup(cfg, plan, runner=remote, now=at, dry_run=dry_run)
    return plan.portion(FILES), outcome.portions[0]


def _held(folder: Path) -> dict[str, bytes]:
    if not folder.is_dir():
        return {}
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


def _state(remote, cfg) -> dict[str, dict[str, bytes]]:
    return {
        "mirror": _held(remote.place(cfg.backup.dest)),
        "archive": _held(remote.place(cfg.backup.archive_root)),
    }


@pytest.fixture
def ours(tmp_path, monkeypatch):
    return _as(_library(tmp_path, monkeypatch, "ours", OURS), monkeypatch)


def _first(cfg, remote):
    planned, done = _backup(cfg, remote)
    assert planned.refusal is None and done.ran, planned.detail
    return planned, done


# A first backup claims an empty destination, and the marker survives the sync


def test_a_first_backup_to_an_empty_destination_writes_both_markers(ours, remote):
    planned, _ = _first(ours, remote)

    assert {d["verdict"] for d in planned.destinations} == {"claimable"}
    state = _state(remote, ours)
    assert state["mirror"][OUR_MARKER] == b"" and state["archive"] == {OUR_MARKER: b""}
    assert state["mirror"]["Music/ours.flac"] == b"ours's music"
    claims = [c for c in remote.ran if c.label == backup.CLAIM_DESTINATION]
    assert [c.argv[-1] for c in claims] == [
        f"{ours.backup.dest}/{OUR_MARKER}", f"{ours.backup.archive_root}/{OUR_MARKER}",
    ]


def test_a_second_run_passes_and_the_marker_survives_the_sync(ours, remote):
    _first(ours, remote)
    (ours.library.root / "Music" / "ours.flac").unlink()
    (ours.library.root / "Music" / "next.flac").write_bytes(b"next")

    later = MOMENT + timedelta(hours=1)
    planned, done = _backup(ours, remote, at=later)

    assert done.ran and {d["verdict"] for d in planned.destinations} == {"ours"}
    assert backup.CLAIM_DESTINATION not in remote.labels()[-3:], "a marked destination re-marked"
    state = _state(remote, ours)
    assert OUR_MARKER in state["mirror"], "the sync deleted the mirror's own marker"
    assert "Music/ours.flac" not in state["mirror"] and "Music/next.flac" in state["mirror"]
    stamp = backup.stamp_for(later)
    assert state["archive"] == {
        OUR_MARKER: b"", f"{stamp}/Music/ours.flac": b"ours's music",
    }, "the marker was moved into the archive or the deletion was not archived"


def test_the_mirror_excludes_the_marker_by_an_anchored_pattern(ours, remote):
    """The sync keeps the marker only while the exclude is in its argv."""
    planned, _ = _backup(ours, remote)
    (mirror,) = [c for c in planned.commands if c.label == backup.MIRROR]
    words = list(mirror.argv)
    assert words[words.index(backup.DESTINATION_MARKER_EXCLUDE) - 1] == "--exclude"
    assert backup.DESTINATION_MARKER_EXCLUDE == "/" + backup.IDENTITY_MARKER_PREFIX + "*"


# Another library is refused, with nothing sent and the archive untouched


def test_a_library_of_another_identity_is_refused_and_nothing_moves(
    ours, remote, tmp_path, monkeypatch
):
    _first(ours, remote)
    before = _state(remote, ours)
    other = _as(_library(tmp_path, monkeypatch, "other", OTHER), monkeypatch)
    remote.ran.clear()

    planned, done = _backup(other, remote)

    assert planned.refusal is backup.Refusal.DESTINATION_FOREIGN
    assert done.refusal is backup.Refusal.DESTINATION_FOREIGN and not done.ran
    assert "backup.dest" in planned.detail and "its own destination" in planned.detail
    assert remote.labels() == [backup.LIST_DESTINATION, backup.LIST_DESTINATION]
    assert _state(remote, ours) == before, "another library's run changed the remote"


def test_a_rehearsal_reports_the_refusal_the_run_would(ours, remote, tmp_path, monkeypatch):
    _first(ours, remote)
    other = _as(_library(tmp_path, monkeypatch, "other", OTHER), monkeypatch)
    rehearsed, run = _backup(other, remote, dry_run=True), _backup(other, remote)
    assert rehearsed[1].refusal is run[1].refusal is backup.Refusal.DESTINATION_FOREIGN
    assert rehearsed[1].detail == run[1].detail


def test_the_archive_root_alone_marked_for_another_refuses(ours, remote, tmp_path, monkeypatch):
    other = _as(_library(tmp_path, monkeypatch, "other", OTHER), monkeypatch)
    other = replace(other, backup=replace(other.backup, dest="remote:other-mirror"))
    _as(ours, monkeypatch)
    _first(ours, remote)
    _as(other, monkeypatch)

    planned, _ = _backup(other, remote)

    assert planned.refusal is backup.Refusal.DESTINATION_FOREIGN
    assert "backup.archive_root" in planned.detail
    assert not remote.place("remote:other-mirror").exists(), "the mirror was sent to"


# An unmarked destination with files: the record decides


def _unmark(remote, cfg) -> None:
    for key in ("dest", "archive_root"):
        (remote.place(getattr(cfg.backup, key)) / OUR_MARKER).unlink(missing_ok=True)


def test_an_unmarked_mirror_is_claimed_by_the_library_whose_record_names_it(ours, remote):
    _first(ours, remote)
    _unmark(remote, ours)
    assert OUR_MARKER not in _state(remote, ours)["mirror"]

    planned, done = _backup(ours, remote, at=MOMENT + timedelta(hours=1))

    # The archive holds nothing but the marker taken away, so it is empty.
    assert done.ran and [d["verdict"] for d in planned.destinations] == ["recorded", "claimable"]
    assert OUR_MARKER in _state(remote, ours)["mirror"], "the claim wrote no marker"


def test_an_unmarked_mirror_is_refused_for_a_library_with_no_record_of_it(
    ours, remote, tmp_path, monkeypatch
):
    _first(ours, remote)
    _unmark(remote, ours)
    before = _state(remote, ours)
    other = _as(_library(tmp_path, monkeypatch, "other", OTHER), monkeypatch)

    planned, done = _backup(other, remote)

    assert planned.refusal is backup.Refusal.DESTINATION_FOREIGN and not done.ran
    assert "an empty folder" in planned.detail
    assert _state(remote, ours) == before


def test_a_record_naming_another_mirror_does_not_claim_this_one(ours, remote, monkeypatch):
    _first(ours, remote)
    _unmark(remote, ours)
    moved = replace(ours, backup=replace(ours.backup, dest="remote:mirror-two"))
    shutil.copytree(remote.place(ours.backup.dest), remote.place(moved.backup.dest))

    planned, _ = _backup(moved, remote)

    assert planned.refusal is backup.Refusal.DESTINATION_FOREIGN


# An outage is never a pass


def test_a_destination_that_cannot_be_listed_refuses_as_an_outage(ours, remote):
    remote.failing = frozenset({backup.LIST_DESTINATION})

    planned, done = _backup(ours, remote)

    assert planned.refusal is backup.Refusal.DESTINATION_UNREADABLE and not done.ran
    assert "could not be listed" in planned.detail
    assert not planned.commands and _state(remote, ours) == {"mirror": {}, "archive": {}}


def test_each_destination_is_listed_once_per_run(ours, remote):
    _first(ours, remote)
    assert remote.labels().count(backup.LIST_DESTINATION) == 2


# A rehearsal writes no marker; a failed marker write is said


def test_a_rehearsal_claims_nothing(ours, remote):
    planned, done = _backup(ours, remote, dry_run=True)
    assert planned.claims and done.ran
    assert backup.CLAIM_DESTINATION not in remote.labels()
    assert _state(remote, ours) == {"mirror": {}, "archive": {}}


def test_a_marker_that_cannot_be_written_stops_the_portion_before_it_sends(ours, remote):
    remote.failing = frozenset({backup.CLAIM_DESTINATION})
    _, done = _backup(ours, remote)
    assert not done.ran and done.refusal is None
    assert "failed before sending anything" in done.detail and "could not be written" in done.detail
    assert backup.MIRROR not in remote.labels()
    assert _state(remote, ours) == {"mirror": {}, "archive": {}}


def test_the_markers_go_before_anything_is_sent(ours, remote):
    _first(ours, remote)
    labels = remote.labels()
    assert labels.index(backup.CLAIM_DESTINATION) < labels.index(backup.MIRROR)


def test_an_interrupted_first_backup_is_retried_as_this_librarys(ours, remote):
    """A first sync cut off part way leaves files and the marker, never files alone."""
    remote.failing = frozenset({backup.MIRROR})
    _, failed = _backup(ours, remote)
    assert not failed.ran and failed.refusal is None
    assert OUR_MARKER in _state(remote, ours)["mirror"]
    (remote.place(ours.backup.dest) / "Music").mkdir(parents=True)
    (remote.place(ours.backup.dest) / "Music" / "partial.flac").write_bytes(b"part")

    remote.failing = frozenset()
    planned, done = _backup(ours, remote, at=MOMENT + timedelta(hours=1))
    assert done.ran, planned.detail
    assert [d["verdict"] for d in planned.destinations] == ["ours", "ours"]


# A marker whose identity is not plainly a name never reaches a path


@pytest.mark.parametrize("identity", ["../../escape", "a/b", "two words", None])
def test_an_identity_that_is_not_plainly_a_name_writes_no_marker(
    identity, tmp_path, monkeypatch, remote
):
    cfg = _as(_library(tmp_path, monkeypatch, "plain", "x"), monkeypatch)
    cfg = replace(cfg, library=replace(cfg.library, volume_id=identity))
    planned, done = _backup(cfg, remote)
    assert done.ran and not planned.claims
    assert backup.CLAIM_DESTINATION not in remote.labels()
    codes = [w["code"] for w in done.warnings]
    assert codes.count(backup.DESTINATION_MARKER_NOT_WRITTEN) == 1, codes
    assert all(".." not in str(p) for p in (tmp_path / "remotes").rglob("*"))


def test_the_rule_reads_a_listing_alone():
    """The pure rule, every verdict from one listing."""
    listed = backup.CommandResult

    def decide(result, identity=OURS, vouched=False):
        return backup_owner.decide("backup.dest", "r:m", result, identity=identity,
                                   vouched=vouched).verdict

    V = backup_owner.Verdict
    assert decide(listed(0, f"{OUR_MARKER}\nMusic/\n")) is V.OURS
    assert decide(listed(0, f"{backup.IDENTITY_MARKER_PREFIX}{OURS}\n")) is V.OURS
    assert decide(listed(0, f"{OUR_MARKER}\n{OTHER_MARKER}\n")) is V.FOREIGN
    assert decide(listed(0, f"{OTHER_MARKER}\n")) is V.FOREIGN
    assert decide(listed(0, f"{OUR_MARKER}\n"), identity=None) is V.FOREIGN
    assert decide(listed(0, f"{OUR_MARKER}/\n")) is V.UNMARKED, "a folder is not a marker"
    assert decide(listed(0, "")) is V.CLAIMABLE
    assert decide(listed(backup.RCLONE_DIRECTORY_NOT_FOUND)) is V.CLAIMABLE
    assert decide(listed(0, "Music/\n"), vouched=True) is V.CLAIMED_BY_RECORD
    assert decide(listed(0, "Music/\n")) is V.UNMARKED
    assert decide(listed(1)) is V.UNREADABLE
    assert decide(listed(4, OUR_MARKER)) is V.UNREADABLE


# Restore and recovery refuse another library's mirror unless it is named


class _RestoreRemote(LocalRemote):
    """The shared remote, answering the snapshot listings for one identity."""

    def __init__(self, base, *, snapshot_identity):
        super().__init__(base)
        self.snapshot_identity = snapshot_identity

    def __call__(self, command):
        if command.label == backup.LIST_SNAPSHOTS:
            self.ran.append(command)
            return backup.CommandResult(0, "2026-01-31T235959Z/\n")
        if command.label == backup.LIST_SNAPSHOT_IDENTITY:
            self.ran.append(command)
            return backup.CommandResult(0, f"{backup.identity_marker(self.snapshot_identity)}\n")
        if command.label == backup.LIST_SNAPSHOT_CONTENTS:
            self.ran.append(command)
            return backup.CommandResult(0, "master.db\n")
        return super().__call__(command)


def _restore(cfg, remote, target, **kwargs):
    return backup.plan_restore(
        cfg, target=target, confirmed=True, include_mirror=True, runner=remote,
        process_lister=lambda: (), gates=open_gates, **kwargs,
    )


def test_a_restore_of_another_librarys_mirror_refuses_unless_named(
    ours, tmp_path, monkeypatch, stub_rclone
):
    other = _as(_library(tmp_path, monkeypatch, "other", OTHER), monkeypatch)
    _first(other, LocalRemote(tmp_path / "remotes"))
    _as(ours, monkeypatch)
    target = tmp_path / "target"
    target.mkdir()

    remote = _RestoreRemote(tmp_path / "remotes", snapshot_identity=OURS)
    with pytest.raises(backup.BackupRefused) as refused:
        _restore(ours, remote, target)
    assert refused.value.refusal is backup.Refusal.DESTINATION_FOREIGN
    assert f"--snapshot-volume {OTHER.lower()}" in refused.value.detail
    assert backup.RESTORE_MIRROR not in remote.labels()

    named = _restore(
        ours, _RestoreRemote(tmp_path / "remotes", snapshot_identity=OTHER), target,
        snapshot_volume=OTHER,
    )
    assert backup.RESTORE_MIRROR in [c.label for c in named.commands]


def test_a_restore_of_an_unmarked_or_own_mirror_passes(ours, tmp_path, stub_rclone):
    target = tmp_path / "target"
    target.mkdir()
    remote = _RestoreRemote(tmp_path / "remotes", snapshot_identity=OURS)
    unmarked = _restore(ours, remote, target)
    assert backup.RESTORE_MIRROR in [c.label for c in unmarked.commands]
    _first(ours, LocalRemote(tmp_path / "remotes"))
    own = _restore(ours, _RestoreRemote(tmp_path / "remotes", snapshot_identity=OURS), target)
    assert backup.RESTORE_MIRROR in [c.label for c in own.commands]


def test_a_restore_refuses_a_mirror_that_cannot_be_listed(ours, tmp_path, stub_rclone):
    target = tmp_path / "target"
    target.mkdir()
    remote = _RestoreRemote(tmp_path / "remotes", snapshot_identity=OURS)
    remote.failing = frozenset({backup.LIST_DESTINATION})
    with pytest.raises(backup.BackupRefused) as refused:
        _restore(ours, remote, target)
    assert refused.value.refusal is backup.Refusal.DESTINATION_UNREADABLE


# Setup and doctor read the same rule


def _probes(remote, rclone) -> Probes:
    return Probes(find_binary=lambda name: str(rclone) if name == "rclone" else None,
                  backup_runner=remote)


def test_setup_refuses_another_librarys_destination(
    ours, remote, tmp_path, monkeypatch, stub_rclone
):
    _first(ours, remote)
    other = _as(_library(tmp_path, monkeypatch, "other", OTHER), monkeypatch)
    with pytest.raises(CratekitError) as refused:
        setup_cli._refuse_another_librarys_destination(other, _probes(remote, stub_rclone))
    assert refused.value.cause.reason == str(backup.Refusal.DESTINATION_FOREIGN)
    assert "backup.dest" in refused.value.cause.message


def test_setup_passes_its_own_and_an_unreadable_destination(ours, remote, stub_rclone):
    assert setup_cli._refuse_another_librarys_destination(ours, _probes(remote, stub_rclone))
    remote.failing = frozenset({backup.LIST_DESTINATION})
    said = setup_cli._refuse_another_librarys_destination(ours, _probes(remote, stub_rclone))
    assert "could not be listed" in said


def _doctor(cfg, remote, rclone):
    inputs = _Inputs(cfg, None, _probes(remote, rclone))
    return _check_backup_destinations(inputs)


def test_doctor_says_whose_each_destination_is(ours, remote, tmp_path, monkeypatch, stub_rclone):
    _first(ours, remote)
    found = _doctor(ours, remote, stub_rclone)
    assert found.status is Status.OK
    assert f"backup.dest ({ours.backup.dest}) is this library's" in found.detail
    assert "backup.archive_root" in found.detail

    other = _as(_library(tmp_path, monkeypatch, "other", OTHER), monkeypatch)
    foreign = _doctor(other, remote, stub_rclone)
    assert foreign.status is Status.FAIL and OURS.lower() in foreign.detail

    remote.failing = frozenset({backup.LIST_DESTINATION})
    assert _doctor(ours, remote, stub_rclone).status is Status.INFO


def test_the_record_vouches_for_each_destination_by_what_it_names():
    fact = backup_facts.BackupFact(
        portion=FILES, completed_at=MOMENT, destination="r:m/",
        summary={backup_owner.ARCHIVE_RECORDED: "r:a"},
    )
    vouched = backup_owner._vouched  # noqa: SLF001
    assert vouched(fact, backup_owner.MIRROR_KEY, "r:m", mirror="r:m")
    assert not vouched(fact, backup_owner.MIRROR_KEY, "r:other", mirror="r:other")
    assert vouched(fact, backup_owner.ARCHIVE_KEY, "r:a/", mirror="r:m")
    assert not vouched(fact, backup_owner.ARCHIVE_KEY, "r:b", mirror="r:m")
    older = replace(fact, summary={"seconds": 1.0})
    assert vouched(older, backup_owner.ARCHIVE_KEY, "r:b", mirror="r:m"), (
        "a fact from before U977 names no archive root, and its mirror vouches"
    )
    assert not vouched(older, backup_owner.ARCHIVE_KEY, "r:b", mirror="r:other")
    assert not vouched(None, backup_owner.MIRROR_KEY, "r:m", mirror="r:m")


def test_the_files_fact_records_the_archive_root(ours, remote):
    _first(ours, remote)
    fact = backup_facts.read_facts(ours)[FILES]
    assert fact.summary[backup_owner.ARCHIVE_RECORDED] == ours.backup.archive_root


def test_an_archive_root_the_record_does_not_name_is_refused(ours, remote, tmp_path, monkeypatch):
    """Review round one: B's record of its own mirror never vouches for A's archive."""
    _first(ours, remote)
    _unmark(remote, ours)
    (remote.place(ours.backup.archive_root) / "2026-01-01T000000Z").mkdir()
    other = _as(_library(tmp_path, monkeypatch, "other", OTHER), monkeypatch)
    other = replace(other, backup=replace(
        other.backup, dest="remote:b-mirror", archive_root="remote:b-archive"
    ))
    _first(other, remote)
    moved = replace(other, backup=replace(other.backup, archive_root=ours.backup.archive_root))
    before = _state(remote, ours)

    planned, done = _backup(moved, remote, at=MOMENT + timedelta(hours=1))

    assert planned.refusal is backup.Refusal.DESTINATION_FOREIGN and not done.ran
    assert "backup.archive_root" in planned.detail
    assert _state(remote, ours) == before


def test_a_skip_claims_its_unmarked_mirror(ours, remote):
    _first(ours, remote)
    _unmark(remote, ours)
    later = MOMENT + timedelta(hours=1)
    plan = backup.plan_backup(ours, now=later, only=FILES, runner=remote)
    entry = plan.portion(FILES)
    assert entry.kind == backup_facts.KIND_SKIPPED and entry.claims, entry
    outcome = backup.run_backup(ours, plan, runner=remote, now=later)
    assert outcome.portions[0].ran
    assert OUR_MARKER in _state(remote, ours)["mirror"]


def test_an_unreadable_record_vouches_for_nothing(ours, remote):
    _first(ours, remote)
    _unmark(remote, ours)
    backup_facts.path_for(ours).write_text("{not json")

    planned, _ = _backup(ours, remote, at=MOMENT + timedelta(hours=1))

    assert planned.refusal is backup.Refusal.DESTINATION_FOREIGN
    assert "could not be read" in planned.detail


def test_a_replacement_drive_is_told_how_to_carry_its_markers(
    ours, remote, tmp_path, monkeypatch
):
    """Review round one: a library re-recorded on a new drive keeps its record, and
    the refusal names the marker to delete; once it is gone the record claims."""
    _first(ours, remote)
    replaced = replace(ours, library=replace(ours.library, volume_id="9Z9Z-0001"))

    planned, _ = _backup(replaced, remote, at=MOMENT + timedelta(hours=1))
    assert planned.refusal is backup.Refusal.DESTINATION_FOREIGN
    assert f"delete the file {OUR_MARKER}" in planned.detail

    _unmark(remote, ours)
    planned, done = _backup(replaced, remote, at=MOMENT + timedelta(hours=2))
    assert done.ran, planned.detail
    assert [d["verdict"] for d in planned.destinations] == ["recorded", "claimable"]
    assert backup.identity_marker("9Z9Z-0001") in _state(remote, ours)["mirror"]


def test_setup_and_doctor_refuse_an_unmarked_destination_with_no_record(
    ours, remote, tmp_path, monkeypatch, stub_rclone
):
    _first(ours, remote)
    _unmark(remote, ours)
    other = _as(_library(tmp_path, monkeypatch, "other", OTHER), monkeypatch)
    with pytest.raises(CratekitError) as refused:
        setup_cli._refuse_another_librarys_destination(other, _probes(remote, stub_rclone))
    assert "holds files and no marker" in refused.value.cause.message
    assert _doctor(other, remote, stub_rclone).status is Status.FAIL


def test_the_setup_verb_refuses_another_librarys_mirror_and_saves_nothing(
    ours, remote, tmp_path, monkeypatch, stub_rclone
):
    """The verb, not the helper: setup lists the destinations it was given."""
    from cratekit.cli import doctor
    from tests.test_config_update import drive
    from tests.test_doctor import probes

    _first(ours, remote)
    root = tmp_path / "second"
    (root / "Music").mkdir(parents=True)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    monkeypatch.setenv(config.ENV_CONFIG_DIR, str(tmp_path / "second-config"))
    config.reset_cache()
    monkeypatch.setattr(
        doctor, "Probes",
        lambda: probes(
            find_binary=lambda name: str(stub_rclone) if name == "rclone" else None,
            backup_runner=remote,
        ),
    )

    code, _out, err = drive([
        "--output", "json", "setup", "--library-root", str(root), "--db-path",
        str(root / "db" / "master.db"), "--volume-id", OTHER, "--staging",
        str(tmp_path / "staging"), "--profile", "full", "--taxonomy", "default",
        "--backup-dest", ours.backup.dest, "--backup-archive-root", "remote:b-archive",
        "--backup-db-dest-root", "remote:database",
    ])

    assert code == int(ExitCode.PRECONDITION), err
    assert str(backup.Refusal.DESTINATION_FOREIGN) in _out
    assert not config.config_path().exists(), "a refused setup saved its answers"


def test_no_marker_is_written_ahead_of_a_record_that_cannot_be_struck(ours, remote):
    """Round two: a fact file that cannot be read stops the run before any write."""
    backup_facts.path_for(ours).parent.mkdir(parents=True, exist_ok=True)
    backup_facts.path_for(ours).write_text("{not json")
    plan = backup.plan_backup(ours, now=MOMENT, check=True, only=FILES, runner=remote)
    assert plan.portion(FILES).claims
    with pytest.raises(backup_facts.BackupFactsUnreadable):
        backup.run_backup(ours, plan, runner=remote, now=MOMENT)
    assert backup.CLAIM_DESTINATION not in remote.labels()
    assert _state(remote, ours) == {"mirror": {}, "archive": {}}
