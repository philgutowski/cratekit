"""A sync pass on a native library rehearses its landing for real and stops at the gate, equal (U964).

Only the tail stands in; the download, the rehearsal and the landing's gate are
real on the disposable native database, and the live library is witnessed
untouched by the rehearsal.
"""

# ruff: noqa: F811, the fixtures below are imported by name
from __future__ import annotations

import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from cratekit import acquire
from cratekit.acquire import cli as acquire_cli
from cratekit.cli import sync_land, sync_night
from cratekit.cli import tail as tail_chain
from cratekit.core import config, preflight
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal as rehearsals
from tests import test_intake_land_native as land
from tests._sync_builders import exited
from tests.acquire_fakes import FAKE_ADAPTER, FAKE_DECLARATION, FakeAdapter, Script
from tests.cli_drive import drive
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_rehearse import _areas
from tests.test_sync_land import Tail, _ready, _summary
from tests.test_sync_night import NIGHT_AT


@pytest.fixture
def pass_machine(native_library, monkeypatch) -> tuple[config.Config, Script]:
    """The native library with the fake downloader configured, as a pass's machine."""
    cfg, _root = native_library
    data = land._config_data(Path(cfg.library.root))
    data["acquisition"] = {"adapter": FAKE_ADAPTER, "pacing_delay_s": 0.0}
    built = config.from_dict(data)
    config.save(built)
    config.reset_cache()
    script = Script()
    monkeypatch.setitem(acquire.ADAPTERS, FAKE_ADAPTER, FAKE_DECLARATION)
    monkeypatch.setattr(FakeAdapter, "script", script)
    monkeypatch.setattr(acquire_cli, "_SLEEP", lambda _seconds: None)
    return built, script


@pytest.fixture
def chain(monkeypatch) -> Tail:
    stand_in = Tail()
    stand_in.landing = stand_in.real
    monkeypatch.setattr(tail_chain, "dispatch", stand_in)
    return stand_in


def _hashed(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.rehearsal_unproven
def test_a_native_pass_rehearses_for_real_and_its_gate_reads_equal(
    pass_machine, monkeypatch, chain
):
    cfg, _script = _ready(pass_machine, monkeypatch, "101")
    database = _hashed(Path(cfg.library.db_path))
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    summary = _summary(envelope)
    assert summary["stopped_at"] == sync_land.LAND_GATE, summary
    rehearsal = summary["rehearsal"]
    assert rehearsal["verdict"] == "equal", rehearsal
    assert rehearsal["rehearsal_digest"] == rehearsal["plan_digest"]
    assert rehearsal["rehearsal_run"] and rehearsal["rehearsal_run"] != summary["gate_run"]
    # The rehearsal wrote nothing live and left no area behind.
    assert _hashed(Path(cfg.library.db_path)) == database
    assert _areas(cfg) == []
    assert land._landed_rows(cfg) == []
    assert any(path.is_file() for path in Path(summary["staging"]).iterdir())


def test_an_adds_only_native_pass_skips_its_rehearsal_and_stops_at_the_gate(
    pass_machine, monkeypatch, chain
):
    """Proven and only adding, the pass copies nothing and its gate reads skipped (U1092)."""
    cfg, _script = _ready(pass_machine, monkeypatch, "101")
    database = _hashed(Path(cfg.library.db_path))
    envelope = exited(drive(["sync", "land"]), ExitCode.PENDING_HUMAN)
    summary = _summary(envelope)
    assert summary["stopped_at"] == sync_land.LAND_GATE, summary
    rehearsal = summary["rehearsal"]
    assert rehearsal["verdict"] == "skipped", rehearsal
    assert rehearsal["reason"].startswith("adds only, not rehearsed"), rehearsal
    assert rehearsal["rehearsal_run"] is None
    assert _hashed(Path(cfg.library.db_path)) == database
    assert _areas(cfg) == []


@pytest.mark.rehearsal_unproven
def test_a_night_whose_rehearsal_met_a_live_write_stops_and_says_so(
    pass_machine, monkeypatch, chain
):
    """No gate was reached, so the night's record names none, and says why it ended (U1209)."""
    cfg, _script = _ready(pass_machine, monkeypatch, "101")
    monkeypatch.setattr(sync_night, "_clock", lambda: NIGHT_AT)
    monkeypatch.setattr(preflight, "on_battery", lambda: None)
    opened = rehearsals.open_area

    def written_beside(*args, **kwargs):
        area = opened(*args, **kwargs)
        with closing(sqlite3.connect(cfg.library.db_path)) as writer:
            writer.execute("CREATE TABLE made_up (n)")
        return area

    monkeypatch.setattr(rehearsals, "open_area", written_beside)
    drive(["sync", "night"])
    record = sync_night.read_status()
    assert record is not None
    assert record["outcome"] == "stopped" and record["gate"] is None, record
    assert record["reason"] == "rehearsal-library-moved"
    assert "moved while the rehearsal ran" in record["line"] and "plan again" in record["line"]
    assert "crate run show" not in str(record["next"]), record["next"]
    assert f"crate sync land --pass-run {record['pass_run']}" in str(record["next"]), record["next"]
