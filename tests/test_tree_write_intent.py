"""R-2132: the tree writes of route and rebuild are judged at their open, as every other write is.

Driven through the verbs on the resort suite's disposable library, both trees
cut over. Under an installed rekordbox off the pin with no baseline the write
refuses ``app-version-pin-drift``; with a baseline and a schema an update
changed it refuses ``app-version-probe-refused``; either way nothing is
written. Under the pin each writes as before and records the baseline at its
first commit. Expected values come from the fixture's database and the brief.
"""

from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path

import pytest

from cratekit.core import config, rb_versions, rb_writer, routing, taxonomy
from cratekit.core.exit_codes import ExitCode
from cratekit.write import rebuild, routing_pass
from tests.cli_drive import approve_and_queue
from tests.test_rb_writer_db import RECORDED_APP_VERSION
from tests.test_resort_scope import (
    BATCH,
    BUCKET_FOLDER,
    FIRST,
    GENRE_SUB,
    _below,
    _drive,
    _exited,
)
from tests.test_resort_scope import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_resort_scope import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_resort_scope import both_native as both_native  # noqa: PLC0414
from tests.test_resort_scope import configured as configured  # noqa: PLC0414
from tests.test_resort_scope import library as library  # noqa: PLC0414
from tests.test_resort_scope import tagged as tagged  # noqa: PLC0414

#: A rekordbox point release after the recorded pin.
UPDATED = "9.9.9.0002"
FILED = f"{BUCKET_FOLDER} / {GENRE_SUB}"
PENDING_SESSION = "s-0001"


def _installed(monkeypatch, version: str) -> None:
    monkeypatch.setattr(rb_writer, "read_installed_app_version", lambda **_: version)


def _db(cfg: config.Config) -> Path:
    return Path(cfg.library.db_path)


def _record_a_baseline(cfg: config.Config) -> None:
    """The pinned version's baseline, read off the library as it stands, as a first write records it."""
    handle = rb_writer.open_db(_db(cfg), unlock=False, cfg=cfg)
    try:
        shape = rb_versions.schema_shape(handle)
    finally:
        rb_writer.close_db(handle)
    record = rb_versions.load_record()
    record.baseline = rb_versions.baseline_entry(RECORDED_APP_VERSION, shape, "first write")
    rb_versions.save_record(record)


def _migrate(cfg: config.Config) -> None:
    """What an update that migrated the schema leaves: a column the baseline does not hold."""
    with contextlib.closing(sqlite3.connect(_db(cfg))) as conn:
        conn.execute("ALTER TABLE djmdContent ADD COLUMN Added TEXT")
        conn.commit()


def _resort_job() -> tuple[str, str]:
    """The gate shown and approved, the job queued: both read opens, so both still run."""
    return approve_and_queue(["route", "resort"], "route.resort.apply", rehearse=True)


def _run_resort(run_id: str, job_id: str) -> tuple[int, dict]:
    return _drive(["--run", run_id, "route", "resort", "--job", job_id])


def _refused(result: tuple[int, dict], reason: str) -> None:
    """Refused by the version check: a verb's own cause, or a job item's, under its job's."""
    code, envelope = result
    cause = envelope["cause"]["inner"] or envelope["cause"]
    assert code != int(ExitCode.OK), envelope
    assert cause["code"] == int(ExitCode.VERSION_PIN), envelope
    assert cause["reason"] == reason, envelope


# ── route resort ─────────────────────────────────────────────────────────────


def test_a_resort_under_the_pin_writes_and_records_the_baseline(both_native):
    cfg = config.load()
    assert rb_versions.load_record().baseline is None
    _exited(_run_resort(*_resort_job()))
    assert _below(cfg, both_native["genre"])[FILED] == {"1", "2"}
    baseline = rb_versions.load_record().baseline
    assert baseline is not None, "the resort's commit recorded no baseline"
    assert baseline["app_version"] == RECORDED_APP_VERSION
    assert baseline["source"] == "first write"


def test_a_resort_off_the_pin_with_no_baseline_refuses_and_writes_nothing(
    both_native, monkeypatch
):
    cfg = config.load()
    before = _below(cfg, both_native["genre"])
    job = _resort_job()
    _installed(monkeypatch, UPDATED)
    _refused(_run_resort(*job), "app-version-pin-drift")
    assert _below(cfg, both_native["genre"]) == before
    assert FILED not in before


def test_a_resort_over_a_migrated_schema_refuses_by_the_probe_and_writes_nothing(
    both_native, monkeypatch
):
    cfg = config.load()
    _record_a_baseline(cfg)
    before = _below(cfg, both_native["genre"])
    job = _resort_job()
    _migrate(cfg)
    _installed(monkeypatch, UPDATED)
    _refused(_run_resort(*job), rb_versions.PROBE_REFUSED)
    assert _below(cfg, both_native["genre"]) == before
    assert rb_versions.load_record().refused[UPDATED]["failed_check"] == "fingerprint"


def test_the_resort_gate_is_still_shown_with_rekordbox_open(both_native, monkeypatch):
    """The preview reads, so the gate comes up while rekordbox runs; only the write refuses."""
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    refused = _exited(_drive(["route", "resort"]), ExitCode.DECISION_REQUIRED)
    assert refused["cause"]["detail"]["shown"]["adds"] == 4


def test_a_resort_with_rekordbox_open_refuses_at_the_open(both_native, monkeypatch):
    cfg = config.load()
    job = _resort_job()
    opened: list[bool] = []
    real = rb_writer.open_db

    def recording(*args, **kwargs):
        opened.append(bool(kwargs.get("require_closed")))
        return real(*args, **kwargs)

    monkeypatch.setattr(rb_writer, "open_db", recording)
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    code, envelope = _run_resort(*job)
    cause = envelope["cause"]["inner"] or envelope["cause"]
    assert code != int(ExitCode.OK) and cause["code"] == int(ExitCode.REKORDBOX_OPEN), envelope
    assert opened and all(opened), "the resort's write opened without write intent"
    assert FILED not in _below(cfg, both_native["genre"])


# ── rebuild ──────────────────────────────────────────────────────────────────


def _rebuild_job() -> str:
    queued = _exited(_drive(["rebuild", "--actor", "a-person"]))
    return queued["data"]["job_id"]


def _run_rebuild(job_id: str) -> tuple[int, dict]:
    return _drive(["rebuild", "--actor", "a-person", "--job", job_id])


def test_a_rebuild_under_the_pin_writes_and_records_the_baseline(both_native):
    cfg = config.load()
    _exited(_run_rebuild(_rebuild_job()))
    assert _below(cfg, both_native["genre"])[FILED] == {"1", "2"}
    assert rb_versions.load_record().baseline["app_version"] == RECORDED_APP_VERSION


def test_a_rebuild_off_the_pin_with_no_baseline_refuses_and_writes_nothing(
    both_native, monkeypatch
):
    cfg = config.load()
    before = _below(cfg, both_native["genre"])
    job = _rebuild_job()
    _installed(monkeypatch, UPDATED)
    _refused(_run_rebuild(job), "app-version-pin-drift")
    assert _below(cfg, both_native["genre"]) == before


def test_a_rebuild_over_a_migrated_schema_refuses_by_the_probe_and_writes_nothing(
    both_native, monkeypatch
):
    cfg = config.load()
    _record_a_baseline(cfg)
    before = _below(cfg, both_native["genre"])
    job = _rebuild_job()
    _migrate(cfg)
    _installed(monkeypatch, UPDATED)
    _refused(_run_rebuild(job), rb_versions.PROBE_REFUSED)
    assert _below(cfg, both_native["genre"]) == before


# ── route inbox ──────────────────────────────────────────────────────────────


@pytest.fixture
def arrived(both_native, monkeypatch) -> dict[str, str]:
    """One file in the intake folder, its row pointing at it, read as the genre sub."""
    cfg = config.load()
    intake = Path(cfg.library.root) / taxonomy.default_taxonomy().intake.display
    intake.mkdir(parents=True, exist_ok=True)
    landed = intake / "Puls Three.flac"
    landed.write_bytes(b"")
    with contextlib.closing(sqlite3.connect(_db(cfg))) as conn:
        conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = '2'", (str(landed),))
        conn.commit()
    monkeypatch.setattr(
        rebuild,
        "read_truth",
        lambda path: rebuild.Truth(location=str(path), genre=GENRE_SUB, energy=5),
    )
    return both_native


def test_route_inbox_under_the_pin_files_and_records_the_baseline(arrived):
    cfg = config.load()
    _exited(_drive(["route", "inbox", "--rehearse"]))
    _exited(_drive(["-d", "route.inbox.apply=apply", "route", "inbox"]))
    assert _below(cfg, arrived["genre"])[FILED] == {"2"}
    assert _below(cfg, arrived["intake"]) == {BATCH: {"1", "2"}}
    assert rb_versions.load_record().baseline["app_version"] == RECORDED_APP_VERSION


def test_route_inbox_off_the_pin_refuses_and_files_nothing(arrived, monkeypatch):
    cfg = config.load()
    before = _below(cfg, arrived["genre"])
    _exited(_drive(["route", "inbox", "--rehearse"]))
    _installed(monkeypatch, UPDATED)
    _refused(_drive(["-d", "route.inbox.apply=apply", "route", "inbox"]), "app-version-pin-drift")
    assert _below(cfg, arrived["genre"]) == before


# ── route pending ────────────────────────────────────────────────────────────


@pytest.fixture
def intended(both_native) -> dict[str, str]:
    """The first file's routing decided before the pass, as a landing records it."""
    cfg = config.load()
    declared = taxonomy.default_taxonomy()
    bucket = declared.buckets[0]
    sub = routing.energy_sub(declared, bucket.id, declared.energy.scale_max)
    location = str(Path(cfg.library.root) / "Music" / FIRST)
    routing_pass.record_intents(
        cfg,
        [
            routing_pass.RoutingIntent(
                track=routing_pass.track_id(location),
                session_id=PENDING_SESSION,
                location=location,
                tree=declared.tree.id,
                bucket=bucket.id,
                sub=sub.id,
                decided="2026-08-02T00:00:00+00:00",
            )
        ],
    )
    return both_native


def _route_pending(*more: str) -> tuple[int, dict]:
    return _drive(["route", "pending", "--session", PENDING_SESSION, *more])


def test_route_pending_under_the_pin_places_and_records_the_baseline(intended):
    cfg = config.load()
    assert _below(cfg, intended["genre"]) == {}
    _exited(_route_pending("--rehearse"))
    _exited(_route_pending())
    assert {"1"} in _below(cfg, intended["genre"]).values()
    assert rb_versions.load_record().baseline["app_version"] == RECORDED_APP_VERSION


def test_route_pending_off_the_pin_refuses_and_places_nothing(intended, monkeypatch):
    cfg = config.load()
    _exited(_route_pending("--rehearse"))
    _installed(monkeypatch, UPDATED)
    _refused(_route_pending(), "app-version-pin-drift")
    assert _below(cfg, intended["genre"]) == {}
