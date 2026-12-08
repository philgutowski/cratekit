"""U1080: every blocker holding waiting answers, read live by the apply gate's own checks.

Each scenario of the brief, driven through the real checks over a disposable
library: rekordbox's process scan, the volume rule every acknowledgment asks
first, and the ages rule the app mints by, which ``record_acknowledgment``
is driven over beside it so the status and a run never disagree about the
rule. A check that cannot read its facts names its blocker unknown, never clear.
"""

from __future__ import annotations

import dataclasses
import functools
from datetime import UTC, datetime, timedelta

import pytest

from cratekit.core import processes, session, session_ack
from cratekit.core.cause import Cause, CratekitError, Remediation
from cratekit.core.exit_codes import Remedy
from cratekit.swipe import auto_apply, status, store
from tests.test_session_ack_by_session import _backed_up, on_the_volume
from tests.test_swipe_deck import library  # noqa: F401 - the disposable library
from tests.test_swipe_status import answer

DAY = timedelta(days=1)
#: The run's destructive identity rule, as ``apply_cli._preconditions`` asks it.
IDENTITY = session.assert_volume_identity
REKORDBOX = {"code": "rekordbox_open", "known": True}
STALE = {"code": "backup_stale", "known": True}


@pytest.fixture
def mac(library, monkeypatch):  # noqa: F811
    """The library on its recorded volume, rekordbox closed, both backups a day old."""
    real = session_ack.assert_backup_record_reachable
    monkeypatch.setattr(
        session, "assert_backup_record_reachable", functools.partial(real, **on_the_volume(library)))
    monkeypatch.setattr(
        session, "assert_volume_identity", functools.partial(IDENTITY, **on_the_volume(library)))
    monkeypatch.setattr(processes, "running_process_names", lambda: ("Finder",))
    _backed_up(library, files=DAY, database=DAY)
    return library


def _rekordbox_open(monkeypatch) -> None:
    monkeypatch.setattr(processes, "running_process_names", lambda: ("Finder", "rekordbox"))


def test_rekordbox_open_and_a_five_day_backup_are_both_named(mac, monkeypatch):
    _rekordbox_open(monkeypatch)
    _backed_up(mac, database=timedelta(days=5))
    assert status.blockers(mac) == [REKORDBOX, STALE]


def test_only_the_backup_stale_is_one_blocker(mac):
    _backed_up(mac, files=timedelta(days=6))
    assert status.blockers(mac) == [STALE]


def test_nothing_in_the_way_is_an_empty_list(mac):
    assert status.blockers(mac) == []


def test_ages_that_cannot_be_read_are_unknown_never_clear(mac, monkeypatch):
    def unreadable(cfg, now):
        raise CratekitError(Cause(reason="backup-facts-unreadable", message="no",
                                  remediation=Remediation(remedy=Remedy.REPORT_DEFECT)))

    monkeypatch.setattr(session_ack, "_shown_ages", unreadable)
    assert status.blockers(mac) == [{"code": "backup_stale", "known": False}]


def test_a_process_scan_that_cannot_tell_is_unknown(mac, monkeypatch):
    def unread():
        raise processes._unconfirmed([(None, "the process table could not be read")])

    monkeypatch.setattr(processes, "running_process_names", unread)
    assert status.blockers(mac) == [{"code": "rekordbox_open", "known": False}]


def test_the_volume_away_is_named_and_its_backup_ages_unknown(library, monkeypatch, tmp_path):  # noqa: F811
    """The volume ejected: nothing at the root and no identity to say where it went."""
    monkeypatch.setattr(processes, "running_process_names", lambda: ())
    away = dataclasses.replace(library, library=dataclasses.replace(library.library, root=tmp_path / "ejected"))
    real = session_ack.assert_backup_record_reachable
    unread = functools.partial(real, identity_provider=lambda _path: None, mount_enumerator=lambda: ())
    with pytest.raises(CratekitError) as refused:
        unread(away)
    assert auto_apply.classify(refused.value.cause) == auto_apply.VOLUME
    monkeypatch.setattr(session, "assert_backup_record_reachable", unread)
    assert status.blockers(away) == [
        {"code": "backup_stale", "known": False}, {"code": "volume_away", "known": True}]


def test_a_root_that_could_not_be_examined_is_the_volume_unknown(mac, monkeypatch):
    """Round two's drive: the read rule's own refusal for a root it could not examine
    is the volume unknown, never said as away."""
    from cratekit.core import preflight

    def broken(*_args, **_kwargs):
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(preflight, "resolve_mount_state", broken)
    monkeypatch.setattr(session, "assert_backup_record_reachable", session_ack.assert_backup_record_reachable)
    with pytest.raises(CratekitError) as refused:
        session_ack.assert_backup_record_reachable(mac)
    assert refused.value.cause.reason == "library-volume-unmounted"
    assert status.blockers(mac) == [
        {"code": "backup_stale", "known": False}, {"code": "volume_away", "known": False}]


def test_a_root_this_account_cannot_open_is_the_volume_unknown(mac, monkeypatch):
    """The read rule's permission refusal is ``backup-facts-unreadable``, no volume
    refusal and no state: the volume unknown, never away."""
    from cratekit.core import preflight

    def denied(*_args, **_kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(preflight, "resolve_mount_state", denied)
    monkeypatch.setattr(session, "assert_backup_record_reachable", session_ack.assert_backup_record_reachable)
    with pytest.raises(CratekitError) as refused:
        session_ack.assert_backup_record_reachable(mac)
    assert refused.value.cause.reason == "backup-facts-unreadable"
    assert status.blockers(mac) == [
        {"code": "backup_stale", "known": False}, {"code": "volume_away", "known": False}]


def test_a_volume_check_that_raises_anything_else_is_unknown(mac, monkeypatch):
    def broken(cfg):
        raise OSError("the volume went away mid read")

    monkeypatch.setattr(session, "assert_backup_record_reachable", broken)
    assert status.blockers(mac) == [
        {"code": "backup_stale", "known": False}, {"code": "volume_away", "known": False}]


def test_an_identity_the_run_refuses_unread_is_unknown_and_the_ages_still_read(mac, monkeypatch):
    """The review's drive: the read rule lets an unread identity by with the root there,
    the run's destructive rule refuses it, so the status names the volume unknown."""
    unread = functools.partial(IDENTITY, identity_provider=lambda _path: None, mount_enumerator=lambda: ())
    with pytest.raises(CratekitError) as refused:
        unread(mac)
    assert auto_apply.classify(refused.value.cause) == auto_apply.VOLUME
    monkeypatch.setattr(session, "assert_volume_identity", unread)
    _backed_up(mac, files=timedelta(days=6))
    assert status.blockers(mac) == [STALE, {"code": "volume_away", "known": False}]


def test_another_volume_at_the_root_is_the_volume_away(mac, monkeypatch):
    other = functools.partial(IDENTITY, identity_provider=lambda _path: "ANOTHER-DISK", mount_enumerator=lambda: ())
    monkeypatch.setattr(session, "assert_volume_identity", other)
    assert status.blockers(mac) == [{"code": "volume_away", "known": True}]


def test_the_identity_states_read_as_unread_are_preflights():
    from cratekit.core import preflight

    assert status._IDENTITY_UNREAD == {
        preflight.MountState.IDENTITY_UNAVAILABLE.value, preflight.MountState.IDENTITY_NOT_RECORDED.value}


@pytest.mark.parametrize("age", [timedelta(days=4, hours=23), timedelta(days=5), timedelta(days=9)])
def test_the_ages_rule_is_the_acknowledgments(mac, age):
    """The status's verdict and the app's mint agree on one set of ages."""
    _backed_up(mac, database=age)
    named = session_ack.stale_portions(mac, datetime.now(UTC))
    try:
        session_ack.record_acknowledgment(mac, decided_by=session_ack.APP_ACTOR, **on_the_volume(mac))
    except CratekitError as exc:
        assert exc.cause.reason == "backup-acknowledgment-backup-too-old"
        assert named and all(one in exc.cause.message for one in named)
    else:
        assert named == []


def test_the_volume_refusals_named_away_are_the_gates():
    """Every refusal the volume rule raises for a volume not there is one ``auto_apply`` waits on as the volume."""
    assert status._VOLUME_REFUSALS == set(session_ack._REFUSED_AS.values())
    for reason in status._VOLUME_REFUSALS:
        cause = Cause(reason=reason, message="m", remediation=Remediation(remedy=Remedy.MOUNT_LIBRARY_VOLUME))
        assert auto_apply.classify(cause) == auto_apply.VOLUME
    assert (status.REKORDBOX_OPEN, status.BACKUP_STALE) == (
        status._BY_RUN_REASON[auto_apply.REKORDBOX], status._BY_RUN_REASON[auto_apply.BACKUP])


def test_the_blockers_are_read_only_while_answers_wait(mac, monkeypatch):
    asked = []
    monkeypatch.setattr(status, "blockers", lambda cfg, **_: asked.append(cfg) or [REKORDBOX])
    assert status.read(mac)["blockers"] == []
    with store.open_store(mac) as held:
        answer(held, "phone-1", "dislike")
    assert status.read(mac)["blockers"] == [REKORDBOX]
    assert asked == [mac]
