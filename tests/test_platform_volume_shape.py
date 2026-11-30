"""U980: a fixture that leans on Linux having no volume identity adapter fails here.

Attended sitting 109 found 25 tests green on Linux and red on the Mac: their
fixtures recorded the synthetic volume over a temp folder and drove a reader
with no injected provider, which Linux's null adapter let read and the Mac's
real one refused. The suite now gives every test on a platform with no adapter
the Mac's shape in its own process (``tests/conftest.py``; a child process a
test launches still has Linux's), and these tests witness it.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone

from cratekit.cli import status_glance
from cratekit.core import backup_facts, config, preflight
from tests import _mounts
from tests.doctor_machines import VOLUME
from tests.test_doctor import document_for, fresh_root


def _saved(tmp_path, monkeypatch) -> config.Config:
    root = fresh_root(tmp_path, monkeypatch, "library")
    config.save(config.from_dict(document_for(root)))
    config.reset_cache()
    return config.load()


def test_the_temp_folders_volume_has_an_identity_that_is_not_the_synthetic_one(tmp_path):
    """On a platform with no adapter the suite answers the Mac's shape, and on a Mac the real one."""
    observed = preflight.default_identity_provider()(preflight.containing_mount(tmp_path))
    assert observed is not None
    assert not preflight.same_identity(VOLUME, observed)
    if not (sys.platform == "darwin" or sys.platform.startswith("win")):
        assert observed == _mounts.FOREIGN_PLATFORM_VOLUME


def test_a_fixture_that_stands_nothing_in_is_refused_its_record(tmp_path, monkeypatch):
    """The shape of the 25: the synthetic volume recorded, no stand in, the glance's reader."""
    cfg = _saved(tmp_path, monkeypatch)
    found = status_glance.backup(cfg, datetime.now(timezone.utc))
    assert status_glance.is_unreadable(found), found
    assert "could not establish that the volume is there" in found[status_glance.UNREADABLE]


def test_the_same_fixture_standing_the_recorded_volume_in_reads_it(tmp_path, monkeypatch):
    cfg = _saved(tmp_path, monkeypatch)
    _mounts.recorded_volume(monkeypatch, cfg.library.root, VOLUME)
    found = status_glance.backup(cfg, datetime.now(timezone.utc))
    assert not status_glance.is_unreadable(found), found


def test_where_identity_cannot_be_asked_the_glance_reads_the_record_at_the_root(
    tmp_path, monkeypatch
):
    """Linux's own shape and no stand in, the read table's conditional row, as doctor's tests hold it."""
    _mounts.platform_adapter(monkeypatch, None)
    cfg = _saved(tmp_path, monkeypatch)
    now = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)
    for portion in backup_facts.Portion:
        backup_facts.record(
            cfg, portion, completed_at=now - timedelta(days=1), destination="/backups/x"
        )
    found = status_glance.backup(cfg, now)
    assert not status_glance.is_unreadable(found), found
    for portion in backup_facts.Portion:
        assert found[str(portion)]["age_seconds"] == 86400, found
