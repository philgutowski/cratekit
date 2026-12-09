"""The gate view's landing fixtures, ``crate run show`` on a landing at each verdict (U968).

The menu bar app's gate view reads ``run show``'s ``data.summary.gate``, and
for ``intake.land.native`` its rehearsal verdict first (U964). Each fixture is
a real native landing on the disposable database, driven to its gate after a
rehearsal that is equal, differs only in paths, differs in what is written, or
was never made, then ``run show`` on its run, put in fixed form and compared
with the committed file as ``tests/test_app_fixtures.py`` compares the rest.
Separate from that file only because the native landing's fixtures share its
fixture names. Regenerate with ``REGEN=1`` and read the diff.
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable

import pytest

from cratekit.cli import output
from cratekit.core import rehearsal_rule
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import drift
from tests import test_intake_land_dyn_native as dyn_suite
from tests import test_intake_land_native as land
from tests import test_intake_land_vox_native as vox_suite
from tests.cli_drive import drive
from tests.test_app_fixtures import FIXTURES, check, gate_fixed, text_of
from tests.test_app_fixtures import places as places  # noqa: PLC0414
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414


@pytest.fixture
def staged(native_library, silence):
    """The native library with One.flac staged, as the verdict suite stages it."""
    cfg, _root = native_library
    land._stage(cfg, silence, "One.flac")
    return cfg, silence


def _rehearse(*verb: str) -> None:
    code, rehearsed = drive([*(verb or land._land()), "--rehearse"])
    assert code == int(ExitCode.OK), rehearsed


def equal(cfg, silence, tmp_path) -> list[str]:
    _rehearse()
    return land._land()


def paths(cfg, silence, tmp_path) -> list[str]:
    _rehearse()
    spelled = tmp_path / "staging-spelled"
    spelled.symlink_to(land._staging(cfg), target_is_directory=True)
    return ["intake", "land", str(spelled), "--name", land.BATCH]


def writes(cfg, silence, tmp_path) -> list[str]:
    _rehearse()
    land._stage(cfg, silence, "Two.flac")
    return land._land()


def none(cfg, silence, tmp_path) -> list[str]:
    return land._land()


def tagged(cfg, silence, tmp_path) -> list[str]:
    """Two more adds, one scored for the vocal tag and one whose tempo moves (U1064)."""
    vox_suite._calibrate(cfg)
    vox_suite._seed_vocals(cfg)
    vox_suite._add_rows(cfg, vox_suite._my_tag(dyn_suite.MOOD_ID, "Mood", "root", "mood"))
    vox_suite._scored(cfg, silence, "Midnight.flac", 60)
    dyn_suite._read(cfg, silence, "Drift.flac", "4.4", drift.VARIABLE)
    _rehearse()
    return land._land()


#: Each landing fixture, how its landing is brought to the gate, and its verdict.
LANDINGS: dict[str, tuple[Callable[..., list[str]], str]] = {
    "run_show_landing_equal": (equal, "equal"),
    "run_show_landing_paths": (paths, "differs-in-paths"),
    "run_show_landing_writes": (writes, "differs-in-writes"),
    "run_show_landing_none": (none, "none"),
    "run_show_landing_skipped": (none, "skipped"),
    "run_show_landing_tags": (tagged, "equal"),
}


def landing_shown(name: str, staged, tmp_path) -> dict[str, Any]:
    """``run show`` on the landing ``name`` names, waiting at its gate."""
    cfg, silence = staged
    prepare, verdict = LANDINGS[name]
    with pytest.MonkeyPatch.context() as patch:
        if verdict == "none":
            # NEVER REHEARSED NOR PROVEN, so the rule requires one (U1090).
            patch.setattr(rehearsal_rule, "last_proven", lambda _verb: None)
        asked = land._asked(prepare(cfg, silence, tmp_path))
    code, document = drive(["run", "show", asked["run_id"]])
    assert code == int(ExitCode.OK), document
    assert output.envelope_problems(document) == [], document
    gate = document["data"]["summary"]["gate"]
    assert gate["name"] == land.GATE and gate["writes_database"] is True, gate
    assert gate["shown"]["rehearsal_verdict"]["verdict"] == verdict, gate["shown"]
    return document


@pytest.mark.parametrize("name", sorted(LANDINGS))
def test_each_landing_fixture_is_what_run_show_emits(name, staged, tmp_path, places):
    text = text_of(gate_fixed(landing_shown(name, staged, tmp_path), places))
    if os.environ.get("REGEN") == "1":
        (FIXTURES / f"{name}.json").write_text(text, encoding="utf-8")
    check(name, text, FIXTURES)


def test_a_landing_fixture_holds_no_value_that_differs_per_run(staged, tmp_path, places):
    """The digests, the run ids and the instants are in fixed form, so two landings read alike."""
    first = text_of(gate_fixed(landing_shown("run_show_landing_writes", staged, tmp_path), places))
    for path in places:
        assert str(path) not in first and str(path.resolve()) not in first, path
    assert json.loads(first)["run_id"] == "run-fixture"
