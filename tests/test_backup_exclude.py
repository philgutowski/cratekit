"""U1124: the files backup leaves out the folders ``backup.exclude`` names.

Each folder is anchored at the library root and joins the one pattern list the
mirror, the quick run's walk, the record comparison and the settled record all
read, so a file under it is never sent and never counted as a change. Nothing
here passes ``--delete-excluded``, so the mirror keeps what it already holds of
a folder left out. The fork's music half and the restore mirror keep the
library's own excludes: a backup exclude changes what a backup sends, never
what a fork copies or a restore brings back. Driven over the stand in rclone,
since the container has no real one; the folder names are made up.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from cratekit.cli import doctor, fork
from cratekit.core import backup_facts, config
from cratekit.modules.tools import backup, backup_record
from tests.test_backup_cli import MOMENT
from tests.test_backup_cli import _nothing_is_running as _nothing_is_running  # noqa: PLC0414
from tests.test_backup_cli import cfg as cfg  # noqa: PLC0414
from tests.test_backup_cli import rclone as rclone  # noqa: PLC0414

FILES = backup_facts.Portion.FILES
KEY = config.BACKUP_EXCLUDE_KEY
#: A made up folder name with spaces, a comma and a middle dot.
ODD = "Late Night, Side A \u00b7 Take 2"
SETS = "Recorded Things"
OLD = MOMENT - timedelta(days=30)

#: Today's excludes for the fixture library, written out, so a change to the
#: list with no key set is a change this file sees.
TODAYS = (
    *backup.VOLUME_EXCLUDES,
    backup.DESTINATION_MARKER_EXCLUDE,
    "/db/master.db",
    "/db/master.db-wal",
    "/db/master.db-shm",
    "/.cratekit/local/rehearsals/**",
    # U1127: the write snapshot store, which the dated database snapshots stand in for.
    "/.cratekit/history/snapshots/**",
    # U1231: the library's own stores, each sent as a whole copy instead.
    "/.cratekit/coupled/review/queue.db",
    "/.cratekit/local/swipe/answers.db",
    "/.cratekit/coupled/review/queue.db-wal",
    "/.cratekit/coupled/review/queue.db-shm",
    "/.cratekit/local/swipe/answers.db-wal",
    "/.cratekit/local/swipe/answers.db-shm",
)


def _write(path: Path, content: bytes, *, at=OLD) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    os.utime(path, (at.timestamp(), at.timestamp()))


def _leaving_out(cfg: config.Config, *folders: str) -> config.Config:
    """The fixture's config with ``backup.exclude`` set, SAVED, so the
    validator reads it on the way."""
    built = replace(cfg, backup=replace(cfg.backup, exclude=tuple(folders)))
    config.save(built)
    return built


def _data(cfg: config.Config, value: object) -> dict:
    data = cfg.to_toml_dict()
    data["backup"]["exclude"] = value
    return data


def _plan(cfg, *, at, full=False):
    return backup.plan_backup(cfg, now=at, only=FILES, full=full, settings_dirs=())


def _run(cfg, *, at, full=False):
    plan = _plan(cfg, at=at, full=full)
    return plan, backup.run_backup(cfg, plan, runner=backup.subprocess_runner, now=at)


def _argvs(plan) -> list[tuple[str, ...]]:
    return [command.argv for entry in plan.portions for command in entry.commands]


def _mirror(plan) -> tuple[str, ...]:
    (argv,) = [
        command.argv for entry in plan.portions for command in entry.commands
        if command.label == backup.MIRROR
    ]
    return argv


def _excluded(argv: tuple[str, ...]) -> list[str]:
    return [argv[i + 1] for i, arg in enumerate(argv) if arg == "--exclude"]


# The key absent or empty is today's behaviour.


def test_no_key_leaves_the_excludes_and_the_mirror_as_they_were(cfg, rclone):
    assert cfg.backup.exclude is None
    assert backup.mirror_excludes(cfg) == TODAYS
    assert "exclude" not in tomllib.loads(cfg.to_toml_bytes().decode())["backup"]
    plan = _plan(cfg, at=MOMENT, full=True)
    assert tuple(_excluded(_mirror(plan))) == TODAYS


def test_an_empty_list_is_the_same_as_no_key(cfg, rclone):
    empty = _leaving_out(cfg)
    assert backup.mirror_excludes(empty) == TODAYS
    assert _mirror(_plan(empty, at=MOMENT, full=True)) == _mirror(_plan(cfg, at=MOMENT, full=True))


# A folder named is anchored at the root and passed whole.


def test_a_named_folder_is_one_anchored_exclude_on_the_full_mirror(cfg, rclone):
    left = _leaving_out(cfg, SETS, ODD)
    assert backup.mirror_excludes(left) == (*TODAYS, f"/{SETS}/**", f"/{ODD}/**")
    excluded = _excluded(_mirror(_plan(left, at=MOMENT, full=True)))
    assert f"/{SETS}/**" in excluded
    assert f"/{ODD}/**" in excluded, "a name with spaces, a comma and a middle dot is one argument"


def test_a_nested_folder_is_left_out_under_the_root_and_nowhere_else(cfg):
    left = _leaving_out(cfg, "Music/Scratch")
    root = left.library.root
    for rel in (
        "Music/Scratch/take.wav", "Music/Scratch/deep/take.wav",
        "Other/Music/Scratch/kept.wav", "Music/Scratch.wav", "Music/Scratchpad/kept.wav",
    ):
        _write(root / rel, b"x")
    walked = set(backup_record.walk(root, backup.mirror_excludes(left)).entries)
    assert "Music/Scratch/take.wav" not in walked
    assert "Music/Scratch/deep/take.wav" not in walked
    assert {"Other/Music/Scratch/kept.wav", "Music/Scratch.wav", "Music/Scratchpad/kept.wav"} <= walked


# A file left out is never a change.


def test_a_quick_run_whose_only_new_files_are_left_out_is_a_skip(cfg, rclone):
    left = _leaving_out(cfg, SETS, ODD)
    _write(left.library.root / SETS / "first.wav", b"an old night")
    _run(left, at=MOMENT, full=True)

    _write(left.library.root / SETS / "second.wav", b"a new night")
    _write(left.library.root / ODD / "third.wav", b"another new night")
    later = MOMENT + timedelta(hours=1)
    assert _plan(left, at=later).portion(FILES).kind == backup_facts.KIND_SKIPPED

    _write(left.library.root / "Music" / "new.flac", b"a new track")
    plan = _plan(left, at=later)
    entry = plan.portion(FILES)
    assert entry.kind == backup_facts.KIND_QUICK
    (send,) = [c for c in entry.commands if c.label == backup.QUICK_SEND]
    sent = backup_record.paths_from(send.feed)
    assert "Music/new.flac" in sent
    assert not [p for p in sent if p.startswith((f"{SETS}/", f"{ODD}/"))], sent


def test_a_file_left_out_and_then_removed_is_never_archived(cfg, rclone):
    left = _leaving_out(cfg, SETS)
    _write(left.library.root / SETS / "first.wav", b"an old night")
    _run(left, at=MOMENT, full=True)
    (left.library.root / SETS / "first.wav").unlink()
    assert _plan(left, at=MOMENT + timedelta(hours=1)).portion(FILES).kind == backup_facts.KIND_SKIPPED


def test_setting_the_key_makes_the_next_run_full_and_the_one_after_a_skip(cfg, rclone):
    _write(cfg.library.root / SETS / "first.wav", b"an old night")
    _run(cfg, at=MOMENT, full=True)
    left = _leaving_out(cfg, SETS)
    later = MOMENT + timedelta(hours=1)
    entry = _plan(left, at=later).portion(FILES)
    assert entry.kind == backup_facts.KIND_FULL
    assert "exclude set" in entry.why, entry.why
    _run(left, at=later)
    _write(left.library.root / SETS / "second.wav", b"a new night")
    assert _plan(left, at=later + timedelta(hours=1)).portion(FILES).kind == backup_facts.KIND_SKIPPED


# The proof that the root is the library counts as today's walk counts.


def _bulk(cfg, folder: str, count: int) -> None:
    for n in range(count):
        _write(cfg.library.root / folder / f"take-{n:02}.wav", f"take {n}".encode())


def test_leaving_out_most_of_the_library_is_not_read_as_a_lost_volume(cfg, rclone):
    """Round one's B3: a census counted before a big folder was left out is no
    floor for the walk after it."""
    _bulk(cfg, SETS, 30)
    _run(cfg, at=MOMENT, full=True)
    assert backup_record.read_census(cfg) == backup_record.Census(files=31)
    left = _leaving_out(cfg, SETS)
    entry = _plan(left, at=MOMENT + timedelta(hours=1)).portion(FILES)
    assert entry.refusal is None, entry.detail
    assert entry.kind == backup_facts.KIND_FULL

    backup_record.manifest_path().unlink()
    entry = _plan(left, at=MOMENT + timedelta(hours=1)).portion(FILES)
    assert entry.refusal is None, entry.detail


def test_the_floor_still_holds_under_the_same_folders_left_out(cfg, rclone):
    left = _leaving_out(cfg, SETS)
    _bulk(left, "Music", 30)
    _bulk(left, SETS, 5)
    _run(left, at=MOMENT, full=True)
    assert backup_record.read_census(left) == backup_record.Census(files=31, left_out=(SETS,))
    for n in range(30):
        (left.library.root / "Music" / f"take-{n:02}.wav").unlink()
    backup_record.manifest_path().unlink()
    entry = _plan(left, at=MOMENT + timedelta(hours=1)).portion(FILES)
    assert entry.refusal is backup.Refusal.LIBRARY_ROOT_UNPROVEN, entry.detail
    assert "under a tenth of the 31" in entry.detail, entry.detail


def test_the_same_folders_listed_in_another_order_keep_the_floor(cfg, rclone):
    """Round two: the census compares the folders as a set, not as a list."""
    left = _leaving_out(cfg, SETS, ODD)
    _bulk(left, "Music", 30)
    _run(left, at=MOMENT, full=True)
    for n in range(30):
        (left.library.root / "Music" / f"take-{n:02}.wav").unlink()
    backup_record.manifest_path().unlink()
    reordered = _leaving_out(cfg, ODD, SETS)
    entry = _plan(reordered, at=MOMENT + timedelta(hours=1)).portion(FILES)
    assert entry.refusal is backup.Refusal.LIBRARY_ROOT_UNPROVEN, entry.detail


def test_a_census_with_nothing_left_out_is_written_as_before(cfg, rclone):
    _run(cfg, at=MOMENT, full=True)
    assert "left_out" not in backup_record.census_path().read_text()


# What the mirror holds of a folder left out stays there.


def test_no_planned_command_ever_deletes_what_an_exclude_leaves(cfg, rclone):
    left = _leaving_out(cfg, SETS)
    _write(left.library.root / SETS / "first.wav", b"an old night")
    plans = [_plan(left, at=MOMENT, full=True), _plan(left, at=MOMENT)]
    _run(left, at=MOMENT, full=True)
    _write(left.library.root / "Music" / "new.flac", b"a new track")
    plans.append(_plan(left, at=MOMENT + timedelta(hours=1)))
    argvs = [argv for plan in plans for argv in _argvs(plan)]
    assert argvs
    assert not [a for a in argvs if any(arg.startswith("--delete-excluded") for arg in a)]


def test_no_source_file_spells_the_option_that_deletes_excluded_files():
    source = Path(backup.__file__).parents[2]
    spelled = [
        path for path in source.rglob("*.py")
        if "delete-excluded" in path.read_text(encoding="utf-8")
    ]
    assert spelled == []


# The validator.


@pytest.mark.parametrize(
    ("entry", "reason"),
    [
        ("/Recorded", "absolute"),
        ("../Elsewhere", "climbs out"),
        ("Music/../../Elsewhere", "climbs out"),
        ("", "the library root itself"),
        (".", "the library root itself"),
        ("./", "the library root itself"),
        ("Music//Scratch", "written plainly"),
        ("Music/", "written plainly"),
        ("./Music", "written plainly"),
        ("Sets*", "pattern"),
        ("Sets[1]", "pattern"),
        ("Sets\\One", "pattern"),
        ("Two\nLines", "control character"),
        ("db", "database"),
        ("DB", "database"),
        ("db/master.db", "database"),
        ("db/master.db-wal", "database"),
        ("db/share", "analysis share"),
        ("db/Share/PIONEER", "analysis share"),
        (".cratekit", "state folder"),
        (".Cratekit/rehearsals", "state folder"),
    ],
)
def test_the_validator_refuses_what_could_leave_out_the_library_itself(cfg, entry, reason):
    problems = config.validate(_data(cfg, [SETS, entry]))
    assert len(problems) == 1, problems
    assert KEY in problems[0] and repr(entry) in problems[0], problems[0]
    assert reason in problems[0], problems[0]


def test_a_name_in_another_unicode_form_is_refused_as_the_same_folder(cfg):
    """A Mac volume names a folder in one Unicode form whatever form is typed."""
    data = _data(cfg, ["Cafe\u0301 Gear"])
    data["library"]["db_path"] = str(cfg.library.root / "Caf\u00e9 Gear" / "master.db")
    (problem,) = config.validate(data)
    assert "database" in problem, problem


@pytest.mark.parametrize("value", ["Recorded", [1], {"a": "b"}, [SETS, None]])
def test_the_validator_refuses_anything_but_a_list_of_names(cfg, value):
    problems = config.validate(_data(cfg, value))
    assert len(problems) == 1 and KEY in problems[0], problems


def test_the_validator_takes_plain_names_and_the_loader_holds_a_tuple(cfg):
    data = _data(cfg, [SETS, ODD, "Music/Scratch", "db-notes", ".cratekit-old"])
    assert config.validate(data) == []
    assert config.from_dict(data).backup.exclude == (
        SETS, ODD, "Music/Scratch", "db-notes", ".cratekit-old",
    )


def test_a_refused_key_never_reaches_the_file(cfg):
    with pytest.raises(config.ConfigInvalid):
        _leaving_out(cfg, "/Recorded")


# Doctor, the fork and the restore.


def test_doctor_names_the_folders_the_files_backup_leaves_out(cfg):
    from tests import doctor_machines

    left = _leaving_out(cfg, SETS, ODD)
    for chosen, named in ((left, True), (cfg, False)):
        inputs = doctor._Inputs(chosen, None, doctor_machines.green(now=MOMENT))  # noqa: SLF001
        files = doctor._check_backup_portion("backup.age.files", inputs)  # noqa: SLF001
        database = doctor._check_backup_portion("backup.age.database", inputs)  # noqa: SLF001
        assert (repr(SETS) in files.detail and repr(ODD) in files.detail) is named, files.detail
        assert KEY not in database.detail, database.detail


def test_a_fork_still_copies_a_folder_the_backup_leaves_out(cfg):
    """Decided in U1124: a backup exclude changes what a backup sends, never what
    a fork copies for a second person."""
    left = _leaving_out(cfg, SETS)
    assert fork.fork_excludes(left) == fork.fork_excludes(cfg)
    assert not [p for p in fork.fork_excludes(left) if SETS in p]
