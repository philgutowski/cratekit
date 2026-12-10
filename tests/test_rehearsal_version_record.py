"""U1099: a rehearsal area carries the rekordbox version record, so it answers as live does.

On a Mac whose installed rekordbox is off the pin and accepted by the version
record (U978), a rehearsal read no record inside its area and refused every
write ``VERSION_PIN``. The area now carries a copy of the record: an accepted
version rehearses to its digest, a version the record does not accept refuses
as the live write open does, and nothing the rehearsal writes to its copy
reaches the live record. The landing is driven here; ``playlist redate`` and
``sync pair`` in their own suites, through :func:`accept_off_pin`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cratekit.core import config, rb_versions, rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal
from tests import test_intake_land_native as land
from tests.cli_drive import drive
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414
from tests.test_rb_writer_db import RECORDED_APP_VERSION

#: The installed rekordbox, a point release past the pin, as on the Mac at sitting 125.
UPDATED = "9.9.9.0002"


def accept_off_pin(monkeypatch, cfg: config.Config, *, accepted: bool = True) -> bytes:
    """Install ``UPDATED`` off the pin, the live record accepting it or not: the record's bytes.

    Accepted: a baseline read off the live database and ``UPDATED`` accepted
    against it, unconfirmed, as the probe leaves it. Not accepted: no record,
    so no fingerprint to judge the update by, as at sitting 125 inside an area.
    """
    monkeypatch.setattr(rb_writer, "read_installed_app_version", lambda **_: UPDATED)
    if not accepted:
        assert not rb_versions.record_path().exists()
        return b""
    baseline = live_baseline(cfg)
    acceptance = {
        "accepted_on": "2026-12-08",
        "against": RECORDED_APP_VERSION,
        "fingerprint": baseline["fingerprint"],
        "checks": dict.fromkeys(rb_versions.CHECKS, rb_versions.OK),
        "confirmed_on": None,
        "by": "probe",
    }
    rb_versions.save_record(rb_versions.Record(baseline=baseline, accepted={UPDATED: acceptance}))
    return rb_versions.record_path().read_bytes()


def live_baseline(cfg: config.Config) -> dict:
    """A baseline read off the live database under the pin, as its first committed write records."""
    db = rb_writer.open_db(rb_writer.live_db_path(cfg), cfg=cfg)
    try:
        shape = rb_versions.schema_shape(db)
    finally:
        rb_writer.close_db(db)
    return rb_versions.baseline_entry(RECORDED_APP_VERSION, shape, "first write")


def live_refusal(cfg: config.Config) -> str:
    """The reason a live write intent open refuses under the installed version."""
    with pytest.raises(rb_writer.RekordboxUnavailable) as refused:
        rb_writer.close_db(
            rb_writer.open_db(rb_writer.live_db_path(cfg), require_closed=True, cfg=cfg)
        )
    return refused.value.cause.reason


def assert_refused_as_live(code: int, envelope: dict, cfg: config.Config) -> None:
    """A rehearsal refused ``VERSION_PIN`` for the reason the live write open gives."""
    assert code == int(ExitCode.VERSION_PIN), envelope
    assert envelope["cause"]["reason"] == live_refusal(cfg) == "app-version-pin-drift", envelope


def _area_record(area: rehearsal.Area) -> Path:
    with rehearsal.redirected(area):
        return rb_versions.record_path()


# The area


def test_the_area_carries_the_live_record_byte_for_byte_in_its_own_state(
    native_library, monkeypatch
):
    cfg, _root = native_library
    live = accept_off_pin(monkeypatch, cfg)
    area = rehearsal.open_area(cfg, "2026-12-10T01:00:00Z-aaaa")
    try:
        carried = _area_record(area)
        assert carried != rb_versions.record_path()
        assert carried.is_relative_to(area.local), "the copy is the area's own"
        assert carried.read_bytes() == live
        with rehearsal.redirected(area):
            assert rb_versions.load_record().accepted_against_baseline(UPDATED) is not None
            # What the rehearsal writes to its copy stays in the area.
            rb_versions.save_record(rb_versions.Record())
        assert rb_versions.record_path().read_bytes() == live, "written back to the live record"
    finally:
        rehearsal.remove(area)
    assert rb_versions.record_path().read_bytes() == live


def test_no_live_record_puts_none_in_the_area(native_library, monkeypatch):
    cfg, _root = native_library
    accept_off_pin(monkeypatch, cfg, accepted=False)
    area = rehearsal.open_area(cfg, "2026-12-10T01:00:00Z-bbbb")
    try:
        assert not _area_record(area).exists()
        with rehearsal.redirected(area):
            assert rb_versions.load_record() == rb_versions.Record()
    finally:
        rehearsal.remove(area)
    assert not rb_versions.record_path().exists(), "the area made a live record"


def test_an_unreadable_live_record_is_carried_unreadable(native_library):
    cfg, _root = native_library
    config.atomic_write_bytes(b"not a record", rb_versions.record_path())
    area = rehearsal.open_area(cfg, "2026-12-10T01:00:00Z-cccc")
    try:
        with rehearsal.redirected(area):
            assert rb_versions.load_record().unreadable is not None
    finally:
        rehearsal.remove(area)


def test_the_record_is_still_left_behind_by_a_fork():
    entry = config.state_file(rb_versions.STATE_KEY)
    assert entry.root is config.StateRoot.INSTALLATION
    assert entry.fork is config.ForkAnswer.LEFT_BEHIND
    assert rb_versions.STATE_KEY in rehearsal.INSTALLATION_CARRIED


def test_a_record_that_cannot_be_read_is_not_carried_and_the_area_opens(native_library, caplog):
    """Under the pin live only warns of it after a commit, so the area must not refuse."""
    cfg, _root = native_library
    rb_versions.record_path().mkdir(parents=True)
    area = rehearsal.open_area(cfg, "2026-12-10T01:00:00Z-dddd")
    try:
        assert not _area_record(area).exists()
    finally:
        rehearsal.remove(area)
    assert "carries none" in caplog.text
    assert rb_versions.record_path().is_dir(), "the area touched the live record"


def test_under_the_pin_a_record_that_cannot_be_read_still_lets_a_landing_rehearse(staged):
    rb_versions.record_path().mkdir(parents=True)
    code, rehearsed = drive(land._land("--rehearse"))
    assert code == int(ExitCode.OK), rehearsed


def test_off_the_pin_a_record_that_cannot_be_read_refuses_the_landing_rehearsal(
    staged, monkeypatch
):
    rb_versions.record_path().mkdir(parents=True)
    monkeypatch.setattr(rb_writer, "read_installed_app_version", lambda **_: UPDATED)
    code, refused = drive(land._land("--rehearse"))
    assert code == int(ExitCode.VERSION_PIN), refused
    assert refused["cause"]["reason"] == live_refusal(staged) == "app-version-pin-drift"


# An intake landing, rehearsed


@pytest.fixture
def staged(native_library, silence) -> config.Config:
    cfg, _root = native_library
    land._stage(cfg, silence, "One.flac")
    return cfg


def test_an_accepted_version_off_the_pin_rehearses_a_landing_to_the_live_digest(
    staged, monkeypatch
):
    live = accept_off_pin(monkeypatch, staged)
    code, rehearsed = drive(land._land("--rehearse"))
    assert code == int(ExitCode.OK), rehearsed
    assert rehearsed["data"]["totals"]["rehearsal"]["integrity"] == "ok"
    shown = land._shown(land._land())
    assert shown["digest"] == rehearsed["data"]["digest"]
    assert "equal to this plan's" in shown["rehearsal"], shown["rehearsal"]
    # The rehearsal's commit confirmed the version on its copy, never on the live record.
    assert rb_versions.record_path().read_bytes() == live
    assert rb_versions.load_record().accepted[UPDATED]["confirmed_on"] is None


def test_a_version_the_record_does_not_accept_refuses_the_landing_rehearsal_as_live(
    staged, monkeypatch
):
    accept_off_pin(monkeypatch, staged, accepted=False)
    code, refused = drive(land._land("--rehearse"))
    assert_refused_as_live(code, refused, staged)
    assert not rb_versions.record_path().exists()


def test_a_landing_rehearsal_probes_on_its_area_and_records_nothing_live(staged, monkeypatch):
    """A version not yet probed is probed on the area, its acceptance kept there, as live would."""
    rb_versions.save_record(rb_versions.Record(baseline=live_baseline(staged)))
    live = rb_versions.record_path().read_bytes()
    monkeypatch.setattr(rb_writer, "read_installed_app_version", lambda **_: UPDATED)
    code, rehearsed = drive(land._land("--rehearse"))
    assert code == int(ExitCode.OK), rehearsed
    assert rb_versions.record_path().read_bytes() == live, "the area's probe wrote the live record"
    assert rb_versions.load_record().accepted == {}
