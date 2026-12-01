"""The verb that installs the shipped operator skills.

The lint suite asks whether the skills are correct; this asks whether a person
can get them. Nothing below names a real volume, person or machine (D1).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cratekit import __version__
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.skills import cli as skills_cli
from tests._sync_builders import exited
from tests.cli_drive import drive


def _install(into) -> tuple[int, dict]:
    """The REAL dispatcher installing into ``into``: the status and the validated envelope."""
    return drive(["skills", "install", "--into", str(into)])


@pytest.fixture
def installed(tmp_path):
    """One clean install: its status, its envelope and its target."""
    into = tmp_path / "agent"
    code, envelope = _install(into)
    return code, envelope, into


@pytest.fixture
def reinstalled(tmp_path):
    """A clean install of the tests' own, and the first shipped skill's name."""
    into = tmp_path / "agent"
    _install(into)
    return into, skills_cli.shipped_names()[0]


def test_a_clean_directory_gets_every_shipped_skill_with_a_stamp(installed):
    """The count is DERIVED, never pinned (P3)."""
    code, envelope, into = installed
    assert code == int(ExitCode.OK), envelope
    shipped = skills_cli.shipped_names()
    assert shipped, "the package ships no skills, so this proves nothing"
    assert envelope["data"]["summary"]["installed"] == len(shipped)
    for name in shipped:
        assert (into / name / "SKILL.md").is_file()
        assert skills_cli.installed_version(into / name) == __version__


def test_the_copies_are_copies_and_not_symlinks(installed):
    """A link into the installed package breaks when the package moves."""
    into = installed[2]
    for name in skills_cli.shipped_names():
        skill = into / name / "SKILL.md"
        assert not skill.is_symlink(), f"{name} was linked rather than copied"
        assert not (into / name).is_symlink()
        assert skill.read_bytes(), "the copy is empty"


def test_every_shipped_skill_is_installed_and_the_set_is_walked_not_listed(installed):
    """Compared against the packaged directory, so a skipped skill fails."""
    into = installed[2]
    packaged = {entry.name for entry in skills_cli.packaged_root().iterdir() if entry.is_dir()}
    written = {d.name for d in into.iterdir() if d.is_dir()}
    assert written == packaged


def test_running_it_twice_reports_current_and_not_installed(reinstalled):
    """Idempotent, and it says which of the three things happened."""
    into, _ = reinstalled
    envelope = exited(_install(into))
    summary = envelope["data"]["summary"]
    assert summary["current"] == len(skills_cli.shipped_names())
    assert summary["installed"] == 0
    assert summary["refreshed"] == 0
    assert all(check["status"] == "ok" for check in envelope["data"]["checks"])


def test_a_stale_stamp_warns_and_is_repaired_in_the_same_run(reinstalled):
    """Drift warns, as the one check that is not ``ok``, and is repaired."""
    into, name = reinstalled
    (into / name / skills_cli.STAMP_NAME).write_text('version = "0.0.0-from-an-older-build"\n')
    (into / name / "SKILL.md").write_text("what the older build said\n")

    envelope = exited(_install(into))
    assert envelope["data"]["summary"]["refreshed"] == 1
    drifted = [c for c in envelope["data"]["checks"] if c["key"] == f"skill.{name}"]
    assert drifted and drifted[0]["status"] == "info", drifted
    assert "different build" in drifted[0]["detail"]
    assert skills_cli.installed_version(into / name) == __version__
    assert (into / name / "SKILL.md").read_text() != "what the older build said\n"


def test_an_unstamped_copy_is_drift_rather_than_damage(tmp_path):
    """A hand made copy has no stamp, and overwriting it is what was asked."""
    into = tmp_path / "agent"
    name = skills_cli.shipped_names()[0]
    (into / name).mkdir(parents=True)
    (into / name / "SKILL.md").write_text("hand written\n")

    envelope = exited(_install(into))
    assert envelope["data"]["summary"]["refreshed"] == 1
    assert skills_cli.installed_version(into / name) == __version__


def test_a_file_a_previous_install_wrote_and_this_build_withdrew_disappears(reinstalled):
    """A file the PREVIOUS STAMP names, and this build no longer ships, goes."""
    into, name = reinstalled
    withdrawn = into / name / "WITHDRAWN.md"
    withdrawn.write_text("shipped by an older build\n")
    stamp = 'version = "0.0.0"\nskill = "x"\nfiles = ["SKILL.md", "WITHDRAWN.md"]\n'
    (into / name / skills_cli.STAMP_NAME).write_text(stamp)

    _install(into)

    assert not withdrawn.exists(), "a withdrawn file survived a refresh"
    assert (into / name / "SKILL.md").is_file()


def test_a_file_the_product_never_wrote_survives_a_refresh(reinstalled):
    """A person's own file beside a skill is not this verb's to delete."""
    into, name = reinstalled
    mine = into / name / "MY-NOTES.md"
    mine.write_text("notes I keep beside the skill\n")
    stamp = 'version = "0.0.0"\nskill = "x"\nfiles = ["SKILL.md"]\n'
    (into / name / skills_cli.STAMP_NAME).write_text(stamp)

    code, envelope = _install(into)

    assert envelope["data"]["summary"]["refreshed"] == 1, envelope
    assert mine.read_text() == "notes I keep beside the skill\n"


def test_an_up_to_date_install_writes_nothing_at_all(reinstalled):
    """Measured by modification time, since rewriting the same bytes is a write."""
    into, name = reinstalled
    mine = into / name / "MY-NOTES.md"
    mine.write_text("untouched\n")
    before = {path.name: path.stat().st_mtime_ns for path in (into / name).iterdir()}

    code, envelope = _install(into)

    assert envelope["data"]["summary"]["current"] == len(skills_cli.shipped_names())
    after = {path.name: path.stat().st_mtime_ns for path in (into / name).iterdir()}
    assert after == before, "an up to date install rewrote files it had no reason to"
    assert mine.exists()


def test_the_default_target_is_composed_from_home_and_is_not_a_literal(monkeypatch, tmp_path):
    """R1: moving home moves the answer, which a literal would not."""
    monkeypatch.setenv("HOME", str(tmp_path / "elsewhere"))
    assert skills_cli.default_target() == tmp_path / "elsewhere" / ".claude" / "skills"


def test_a_target_that_cannot_be_created_refuses_with_a_typed_cause(tmp_path):
    """A missing permission carries its own reason and a remedy."""
    blocked = tmp_path / "not-a-directory"
    blocked.write_text("this is a file, so nothing can be created inside it\n")

    code, envelope = _install(blocked / "agent")

    assert code != int(ExitCode.OK)
    assert code != int(ExitCode.USAGE)
    assert envelope["cause"]["reason"] == "path-permission-denied"
    assert envelope["cause"]["remediation"]["remedy"]


def test_install_one_reports_which_of_the_three_things_happened(tmp_path):
    """The engine underneath, driven directly for the three answers in sequence."""
    into = tmp_path / "agent"
    name = skills_cli.shipped_names()[0]

    assert skills_cli.install_one(name, into) == "installed"
    assert skills_cli.install_one(name, into) == "current"
    (into / name / skills_cli.STAMP_NAME).write_text('version = "0.0.0"\n')
    assert skills_cli.install_one(name, into) == "refreshed"


def test_the_packaged_root_resolves_through_the_package():
    """Through importlib.resources, so a wheel install finds them too."""
    root = skills_cli.packaged_root()
    assert root.is_dir()
    assert (root / skills_cli.shipped_names()[0] / "SKILL.md").is_file()


def test_a_skill_directory_with_no_stamp_reads_as_no_version(tmp_path):
    """The absent case answers None rather than raising or inventing a version."""
    assert skills_cli.installed_version(tmp_path / "nothing-here") is None
    (tmp_path / "empty").mkdir()
    assert skills_cli.installed_version(tmp_path / "empty") is None


def test_the_declared_flag_is_the_one_the_tests_drive():
    """``--into`` on the REAL assembled parser, so a rename shows up here."""
    from cratekit.cli import build_parser  # noqa: PLC0415

    with pytest.raises(SystemExit) as exit_code:
        build_parser().parse_args(["skills", "install", "--into", "/tmp/somewhere", "--help"])
    assert exit_code.value.code in (0, None), "--into is not accepted by crate skills install"


def test_a_refusal_leaves_no_half_written_target(tmp_path):
    """Nothing is written before the target is known to be usable."""
    blocked = tmp_path / "not-a-directory"
    blocked.write_text("a file\n")
    with pytest.raises(CratekitError):
        skills_cli.install_skills(
            type("Ctx", (), {"args": type("A", (), {"into": str(blocked / "agent")})()})()
        )
    assert blocked.is_file(), "the blocking file was replaced"


def test_each_stamp_names_the_skill_it_belongs_to(installed):
    """A stamp copied from one skill into another is told apart by the skill it names."""
    import tomllib  # noqa: PLC0415

    into = installed[2]
    for name in skills_cli.shipped_names():
        stamp = tomllib.loads((into / name / skills_cli.STAMP_NAME).read_text())
        assert stamp["skill"] == name
        assert stamp["version"] == __version__
        assert "SKILL.md" in stamp["files"]


def test_a_target_given_with_a_tilde_is_written_under_home_and_not_beside_it(
    monkeypatch, tmp_path
):
    """``--into ~/agent`` is expanded, so no directory named ``~`` is made where it ran."""
    home, ran = tmp_path / "home", tmp_path / "ran-here"
    home.mkdir()
    ran.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(ran)
    code, envelope = drive(["skills", "install", "--into", "~/agent"])
    assert code == int(ExitCode.OK), envelope
    name = skills_cli.shipped_names()[0]
    assert (home / "agent" / name / "SKILL.md").is_file()
    assert envelope["data"]["summary"]["target"] == str(home / "agent")
    assert list(ran.iterdir()) == []


def test_a_package_shipping_no_skill_installs_nothing_and_says_so(monkeypatch, tmp_path):
    """An empty package is not a successful install."""
    empty = tmp_path / "assets"
    empty.mkdir()
    monkeypatch.setattr(skills_cli, "packaged_root", lambda: empty)
    code, envelope = _install(tmp_path / "agent")
    assert code == int(ExitCode.OK), envelope
    assert envelope["outcome"] == "no_op"
    assert envelope["data"]["checks"] == []
    assert list((tmp_path / "agent").iterdir()) == []


def test_the_skills_are_found_when_the_package_is_imported_from_a_zip(tmp_path):
    """A wheel need not be unpacked on a filesystem: the package imported from a zip archive
    still finds and installs its skills, which arithmetic on ``__file__`` cannot."""
    import shutil  # noqa: PLC0415
    import subprocess  # noqa: PLC0415
    import sys  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    import cratekit  # noqa: PLC0415

    package = Path(cratekit.__file__).parent
    archive = shutil.make_archive(
        str(tmp_path / "zipped"), "zip", root_dir=package.parent, base_dir=package.name
    )
    into = tmp_path / "agent"
    probe = (
        "import sys\n"
        f"sys.path.insert(0, {archive!r})\n"
        "from pathlib import Path\n"
        "from cratekit.skills import cli\n"
        f"assert cli.__file__.startswith({archive!r}), cli.__file__\n"
        "names = cli.shipped_names()\n"
        "assert names, 'no skill was found in the archive'\n"
        f"print(cli.install_one(names[0], Path({str(into)!r})), names[0])\n"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", probe], capture_output=True, text=True, cwd=tmp_path
    )
    assert done.returncode == 0, done.stderr
    outcome, name = done.stdout.split()
    assert outcome == "installed"
    assert name in skills_cli.shipped_names()
    assert (into / name / "SKILL.md").read_bytes() == (
        skills_cli.packaged_root() / name / "SKILL.md"
    ).read_bytes()


def _volumes(tmp_path, monkeypatch, *mounted: str):
    """A temporary directory declared as the volumes directory; ``mounted`` names hold a drive."""
    from cratekit.core import preflight

    volumes = (tmp_path / "Volumes").resolve()
    volumes.mkdir()
    held = {volumes / name for name in mounted}
    for slot in held:
        slot.mkdir()
    monkeypatch.setattr(preflight, "volume_mount_locations", lambda: ((volumes, 1),))
    monkeypatch.setattr(preflight, "is_mount_point", lambda path: Path(path).resolve() in held)
    return volumes


def test_an_install_onto_a_drive_that_is_away_refuses_and_makes_nothing(tmp_path, monkeypatch):
    """Not ``path-permission-denied`` with Full Disk Access advice: the drive is away (R-2150)."""
    volumes = _volumes(tmp_path, monkeypatch)

    code, envelope = _install(volumes / "EXT" / "agent")

    assert code == int(ExitCode.LIBRARY_UNAVAILABLE), envelope
    assert envelope["cause"]["reason"] == "library-volume-not-mounted"
    assert list(volumes.iterdir()) == [], "a folder was made where the drive mounts"


def test_an_install_onto_a_mounted_drive_writes_as_before(tmp_path, monkeypatch):
    volumes = _volumes(tmp_path, monkeypatch, "EXT")
    into = volumes / "EXT" / "agent"

    code, envelope = _install(into)

    assert code == int(ExitCode.OK), envelope
    assert {d.name for d in into.iterdir() if d.is_dir()} == set(skills_cli.shipped_names())
