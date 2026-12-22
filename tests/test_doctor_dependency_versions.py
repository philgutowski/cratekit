"""U1174: doctor names a SQLAlchemy or rapidfuzz the batteries did not measure, never failing.

The ranges are the installed Cratekit's own Requires-Dist, so ``pyproject.toml``
stays the one copy; a stand in metadata reader describes another venv.
"""

from __future__ import annotations

import tomllib
from importlib import metadata as importlib_metadata

from cratekit.cli import doctor, doctor_model
from tests.doctor_machines import PROVEN_RANGES
from tests.test_doctor import REPO_ROOT, checked, finding_on

KEY = "install.dependency_versions"
INFO, OK = doctor.Status.INFO, doctor.Status.OK


def _on(versions: dict[str, str | None], ranges=PROVEN_RANGES, kind: str = "vcs"):
    return finding_on(
        None,
        KEY,
        dependency_ranges=lambda: None if ranges is None else dict(ranges),
        installed_version=versions.get,
        install_origin=lambda: doctor_model.InstallOrigin(kind=kind),
    )


def test_the_proven_versions_read_ok_and_name_both():
    finding = checked(_on({"SQLAlchemy": "2.1.10", "rapidfuzz": "4.0.1"}), OK)
    assert "SQLAlchemy 2.1.10, inside" in finding.detail
    assert "rapidfuzz 4.0.1, inside" in finding.detail
    assert "warn" not in finding.detail


def test_sqlalchemy_2_0_is_a_warn_naming_both_versions_and_the_reinstall():
    finding = checked(_on({"SQLAlchemy": "2.0.51", "rapidfuzz": "4.0.1"}), INFO)
    assert finding.detail.startswith("warn: "), finding.detail
    assert "SQLAlchemy 2.0.51, outside <2.2,>=2.1.10" in finding.detail
    assert "rapidfuzz 4.0.1, inside <5,>=4.0.1" in finding.detail
    assert "`pipx reinstall cratekit`" in finding.detail
    assert finding.remedy is None


def test_rapidfuzz_3_is_a_warn_and_a_checkout_names_its_own_reinstall():
    finding = checked(_on({"SQLAlchemy": "2.1.10", "rapidfuzz": "3.14.3"}, kind="editable"), INFO)
    assert finding.detail.startswith("warn: "), finding.detail
    assert "rapidfuzz 3.14.3, outside <5,>=4.0.1" in finding.detail
    assert "SQLAlchemy 2.1.10, inside" in finding.detail
    assert "pip install -e '.[dev]'" in finding.detail


def test_a_minor_past_the_bound_and_a_missing_one_are_warns():
    past = checked(_on({"SQLAlchemy": "2.2.0", "rapidfuzz": "4.0.1"}), INFO)
    assert "SQLAlchemy 2.2.0, outside" in past.detail and past.detail.startswith("warn: ")
    gone = checked(_on({"rapidfuzz": "4.0.1"}), INFO)
    assert "SQLAlchemy not installed, outside" in gone.detail and gone.detail.startswith("warn: ")


def test_a_venv_built_before_the_bound_declares_no_range_and_is_a_warn():
    """An editable install's metadata is its install's, so a venv from before U1174 lacks the range."""
    older = {"rapidfuzz": ">=3.0"}
    finding = checked(_on({"SQLAlchemy": "2.0.51", "rapidfuzz": "3.14.3"}, ranges=older), INFO)
    assert finding.detail.startswith("warn: "), finding.detail
    assert "SQLAlchemy 2.0.51, for which this install declares no range" in finding.detail
    assert "rapidfuzz 3.14.3, inside >=3.0" in finding.detail


def test_cratekit_not_installed_says_the_range_could_not_be_read_and_never_passes():
    finding = checked(_on({"SQLAlchemy": "2.1.10", "rapidfuzz": "4.0.1"}, ranges=None), INFO)
    assert "could not be read" in finding.detail and "nothing was asserted" in finding.detail


def test_a_version_this_check_cannot_read_is_a_note_never_ok():
    finding = checked(_on({"SQLAlchemy": "dev", "rapidfuzz": "4.0.1"}), INFO)
    assert "in a shape this check cannot read" in finding.detail
    assert not finding.detail.startswith("warn: ")


def test_a_post_release_reads_by_its_release_numbers():
    checked(_on({"SQLAlchemy": "2.1.10.post1", "rapidfuzz": "4.0.1"}), OK)


def test_the_row_is_never_a_failure_whatever_is_installed():
    for versions in (
        {}, {"SQLAlchemy": "1.4.0", "rapidfuzz": "2.0"}, {"SQLAlchemy": "9", "rapidfuzz": "9"},
    ):
        assert _on(versions).status is not doctor.Status.FAIL


def test_the_ranges_are_read_from_the_installed_metadata_and_match_pyproject():
    """One copy: the reader returns what the installed Cratekit declares, extras left out."""
    declared = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["project"]["dependencies"]
    ranges = doctor_model._declared_dependency_ranges()
    assert ranges is not None
    for name in doctor_model.PROVEN_DEPENDENCIES:
        wanted = next(spec for spec in declared if spec.lower().startswith(name.lower()))
        bounds = set(wanted[len(name):].split(","))
        assert set(ranges[doctor_model._canonical(name)].split(",")) == bounds, (name, ranges)
    assert "pytest" not in ranges, "a dev extra is not a core range"


def test_the_reader_leaves_out_extras_and_reads_bracketed_names(monkeypatch):
    monkeypatch.setattr(
        importlib_metadata,
        "requires",
        lambda _name: [
            "SQLAlchemy<2.2,>=2.1.10", "rapidfuzz (<5,>=4.0.1)", "pkg[extra]>=1",
            'pytest>=8; extra == "dev"', 'tzdata; sys_platform == "win32"',
        ],
    )
    assert doctor_model._declared_dependency_ranges() == {
        "sqlalchemy": "<2.2,>=2.1.10", "rapidfuzz": "<5,>=4.0.1", "pkg": ">=1", "tzdata": "",
    }


def test_the_reader_is_none_without_the_distribution(monkeypatch):
    monkeypatch.setattr(doctor_model.registry, "DISTRIBUTION", "cratekit-no-such-distribution")
    assert doctor_model._declared_dependency_ranges() is None
    assert doctor_model._installed_version("cratekit-no-such-distribution") is None


def test_a_local_build_reads_by_its_release_and_a_pre_release_is_never_ok():
    """Round one: a pre or dev release sorts below its bound, a local one is its release."""
    checked(_on({"SQLAlchemy": "2.1.10+local", "rapidfuzz": "4.0.1"}), OK)
    for early in ("2.1.10.dev0", "2.1.10rc1", "2.1.10.0a1"):
        finding = _on({"SQLAlchemy": early, "rapidfuzz": "4.0.1"})
        assert finding.status is INFO, (early, finding.detail)
