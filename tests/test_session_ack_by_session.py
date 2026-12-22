"""The session mints the backup acknowledgment on the five day rule, with no terminal (U138).

An answer under the actor ``session`` mints when every backup portion is under
five days old and is refused by name otherwise; a person's answer keeps the
terminal check, and the record says which rule minted. D1 applies.
"""

from __future__ import annotations

import dataclasses
import errno
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from cratekit.core import backup_facts, config, preflight, session
from cratekit.core.cause import CratekitError, Scope
from cratekit.core.exit_codes import ExitCode
from tests import test_session_cli as session_suite
from tests._mounts import stand_in
from tests._sync_builders import exited
from tests.test_session_cli import (  # noqa: F401
    ACK_GATE,
    _drive,
    _nothing_is_running,
    _release_process_locks,
    at_a_terminal,
    installed,
)

#: The configured, saved library fixture, assigned for the reason
#: ``tests/test_session_cli.py`` gives.
cfg = session_suite.cfg

#: The actor a session answers under, spelled as the author's rule spells it.
SESSION = "session"
#: The bound, spelled as the rule spells it rather than read off the engine.
FIVE_DAYS = timedelta(days=5)


@pytest.fixture
def nobody_at_a_terminal(installed, monkeypatch):  # noqa: F811
    """The library, and no controlling terminal: a session running unattended."""
    monkeypatch.setattr(session, "has_controlling_terminal", lambda: False)
    return installed


def _backed_up(cfg, **ages: timedelta) -> None:
    """Record each named portion as completed that long ago, through the fact writer."""
    now = datetime.now(UTC)
    for portion, age in ages.items():
        part, done, where = backup_facts.Portion(portion), now - age, "/backups/probe"
        backup_facts.record(cfg, part, completed_at=done, destination=where)


def on_the_volume(cfg) -> dict:
    """The platform seams answering that the root is on the recorded volume, which
    no disk here carries, for a test that mints over ``cfg`` directly (R-2096)."""
    return {"identity_provider": lambda _path: cfg.library.volume_id, "mount_enumerator": lambda: ()}


def _answered_by(actor: str) -> tuple[int, dict]:
    """Ask, answer as ``actor`` with run decide, and drive the mint."""
    refused = exited(_drive(["session", "ack"]), ExitCode.DECISION_REQUIRED)
    run_id = refused["run_id"]
    exited(_drive(["run", "decide", run_id, ACK_GATE, "acknowledged", "--actor", actor]))
    return _drive(["--run", run_id, "session", "ack"])


def _minted_by_the_session(cfg, summary: dict):
    """The record and the summary both say the session minted it by the age rule: the record."""
    assert summary["recorded"] is True
    assert (summary["rule"], summary["decided_by"]) == ("session-ages", SESSION)
    kept = session.read_acknowledgment(cfg)
    assert kept is not None and kept.valid_at(datetime.now(UTC))
    assert (kept.rule, kept.decided_by) == ("session-ages", SESSION)
    # The record's own actor is the process's account, never the answer's.
    assert kept.actor == session.derive_actor() != SESSION
    assert {entry.portion for entry in kept.shown} == {"files", "database"}
    return kept


def _refused_too_old(cfg, envelope: dict, named: str) -> None:
    cause = envelope["cause"]
    assert cause["reason"] == "backup-acknowledgment-backup-too-old", cause
    assert named in cause["message"], cause["message"]
    assert cause["remediation"]["remedy"] == "run-backup", cause
    assert session.read_acknowledgment(cfg) is None


def test_the_session_mints_with_no_terminal_when_both_ages_are_under_five_days(
    nobody_at_a_terminal,
):
    cfg = nobody_at_a_terminal
    _backed_up(cfg, files=timedelta(days=2), database=timedelta(days=4, hours=23))

    _minted_by_the_session(cfg, exited(_answered_by(SESSION))["data"]["summary"])


@pytest.mark.parametrize(
    ("ages", "named"),
    [
        ({"files": timedelta(days=6), "database": timedelta(days=1)}, "files portion is 6.0 days old"),
        ({"files": timedelta(days=1), "database": FIVE_DAYS}, "database portion is 5.0 days old"),
        ({"files": timedelta(days=1)}, "database portion's age is not known (never-recorded)"),
        (
            {"files": timedelta(days=1), "database": -timedelta(days=2)},
            "database portion's age is not known (recorded-in-the-future)",
        ),
    ],
    ids=[
        "files-six-days",
        "database-exactly-five",
        "database-never-recorded",
        "database-recorded-in-the-future",
    ],
)
def test_the_session_is_refused_naming_the_portion_over_five_days_or_unknown(
    nobody_at_a_terminal, ages, named
):
    cfg = nobody_at_a_terminal
    _backed_up(cfg, **ages)

    envelope = exited(_answered_by(SESSION), ExitCode.ACK_REQUIRED)
    _refused_too_old(cfg, envelope, named)
    assert "run a backup first" in envelope["cause"]["message"]


def test_a_session_with_a_terminal_is_still_held_to_the_ages(installed):  # noqa: F811
    """The age rule is the session's whatever the terminal says."""
    _backed_up(installed, files=timedelta(days=9), database=timedelta(days=1))

    envelope = exited(_answered_by(SESSION), ExitCode.ACK_REQUIRED)
    assert envelope["cause"]["reason"] == "backup-acknowledgment-backup-too-old", envelope
    assert session.read_acknowledgment(installed) is None


def test_a_person_without_a_terminal_is_still_refused_over_fresh_backups(nobody_at_a_terminal):
    """The age rule widens the session's answer and nobody else's."""
    _backed_up(nobody_at_a_terminal, files=timedelta(days=1), database=timedelta(days=1))

    envelope = exited(_answered_by("a-person"), ExitCode.ACK_REQUIRED)
    assert envelope["cause"]["reason"] == "backup-acknowledgment-no-terminal", envelope
    assert session.read_acknowledgment(nobody_at_a_terminal) is None


def test_a_person_at_a_terminal_mints_by_the_terminal_rule_and_the_record_says_so(
    installed,  # noqa: F811
):
    """Old backups do not stop a person: their path shows the ages without judging them."""
    _backed_up(installed, files=timedelta(days=30), database=timedelta(days=30))

    exited(_answered_by("a-person"))
    kept = session.read_acknowledgment(installed)
    assert (kept.rule, kept.decided_by) == ("terminal", "a-person")


def test_a_record_written_before_u138_reads_as_the_terminal_rule():
    """A record with neither key reads as the terminal rule, as every older one was."""
    now = datetime(2026, 10, 1, 12, 0, tzinfo=UTC)
    older = {
        "schema_version": session.ACK_SCHEMA_VERSION,
        "actor": "someone@somewhere",
        "recorded_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=12)).isoformat(),
        "shown": [],
    }
    read = session.Acknowledgment.from_json(older)
    assert (read.rule, read.decided_by) == ("terminal", None)
    assert session.Acknowledgment.from_json(read.to_json()) == read


@pytest.mark.parametrize(
    ("age", "mints"),
    [(FIVE_DAYS - timedelta(seconds=1), True), (FIVE_DAYS, False)],
    ids=["a-second-under-five-days", "exactly-five-days"],
)
def test_the_bound_is_strict_at_exactly_five_days(cfg, age, mints):
    """On one clock, so "exactly" means exactly; the dispatcher's clock moves after the write."""
    now = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)
    for portion in backup_facts.Portion:
        backup_facts.record(cfg, portion, completed_at=now - age, destination="/backups/probe")
    if mints:
        kept = session.record_acknowledgment(
            cfg, now=now, decided_by=SESSION, **on_the_volume(cfg)
        )
        assert (kept.rule, kept.decided_by) == ("session-ages", SESSION)
    else:
        with pytest.raises(CratekitError) as refused:
            session.record_acknowledgment(cfg, now=now, decided_by=SESSION, **on_the_volume(cfg))
        assert refused.value.cause.reason == "backup-acknowledgment-backup-too-old"
        assert session.read_acknowledgment(cfg) is None


def test_the_bound_is_five_days_as_the_author_set_it():
    assert session.SESSION_MAX_BACKUP_AGE == FIVE_DAYS


# U184: ``crate session ack --as session``, one command guarded by the age rule alone.

#: The one command, spelled as a session types it.
ONE_COMMAND = ["session", "ack", "--as", SESSION]


def _waiting_runs() -> list[str]:
    """Every recorded run still waiting on a gate or a person, by identifier."""
    from cratekit.cli import gates

    directory = gates.run_dir()
    if not directory.is_dir():
        return []
    waiting = []
    for path in sorted(directory.glob("*.json")):
        state = gates.load(path.stem)
        if state.open_gate is not None or state.pending is not None:
            waiting.append(state.run_id)
    return waiting


def test_one_command_mints_as_the_session_when_both_ages_are_four_days(
    nobody_at_a_terminal,
):
    cfg = nobody_at_a_terminal
    _backed_up(cfg, files=timedelta(days=4), database=timedelta(days=4))

    summary = exited(_drive(ONE_COMMAND))["data"]["summary"]
    assert (summary["recorded"], summary["already_valid"]) == (True, False)
    kept = _minted_by_the_session(cfg, summary)
    assert summary["expires_at"] == kept.expires_at.isoformat()
    assert _waiting_runs() == []


def test_one_command_prints_the_expiry_a_person_reads(nobody_at_a_terminal):
    """The default renderer prints check rows and not the summary."""
    _backed_up(nobody_at_a_terminal, files=timedelta(days=1), database=timedelta(days=1))

    text = exited(session_suite._human(ONE_COMMAND))
    kept = session.read_acknowledgment(nobody_at_a_terminal)
    assert "backup.acknowledgment: recorded now, by the session-ages rule" in text, text
    assert f"valid until {kept.expires_at.isoformat()}" in text, text
    assert "backup.age.files" in text and "backup.age.database" in text, text


@pytest.mark.parametrize(
    ("ages", "named"),
    [
        ({"files": FIVE_DAYS, "database": timedelta(days=4)}, "files portion is 5.0 days old"),
        ({"files": timedelta(days=4), "database": FIVE_DAYS}, "database portion is 5.0 days old"),
        ({"files": timedelta(days=4)}, "database portion's age is not known (never-recorded)"),
        ({}, "files portion's age is not known (never-recorded)"),
    ],
    ids=["files-five-days", "database-five-days", "database-unknown", "both-unknown"],
)
def test_one_command_refuses_naming_the_portion_and_records_nothing(
    nobody_at_a_terminal, ages, named
):
    cfg = nobody_at_a_terminal
    _backed_up(cfg, **ages)

    _refused_too_old(cfg, exited(_drive(ONE_COMMAND), ExitCode.ACK_REQUIRED), named)
    assert _waiting_runs() == []


def test_one_command_reports_a_valid_acknowledgment_and_does_not_mint_again(
    nobody_at_a_terminal,
):
    cfg = nobody_at_a_terminal
    _backed_up(cfg, files=timedelta(days=1), database=timedelta(days=1))
    first = exited(_drive(ONE_COMMAND))
    written = session.ack_path(cfg).read_bytes()

    second = exited(_drive(ONE_COMMAND))
    assert second["outcome"] == "no_op", second
    summary = second["data"]["summary"]
    assert (summary["recorded"], summary["already_valid"]) == (False, True)
    assert summary["expires_at"] == first["data"]["summary"]["expires_at"]
    assert session.ack_path(cfg).read_bytes() == written
    rows = second["data"]["checks"]
    assert [row["key"] for row in rows] == ["backup.acknowledgment"], rows
    assert "already on record, not minted again" in rows[0]["detail"], rows
    assert _waiting_runs() == []


def test_a_valid_acknowledgment_a_person_minted_is_refused_over_old_backups_and_kept(installed):  # noqa: F811
    """U1177: the session answers only by the ages, so a valid terminal record over
    backups thirty days old is refused as the mint refuses, and left as it was."""
    _backed_up(installed, files=timedelta(days=30), database=timedelta(days=30))
    exited(_answered_by("a-person"))
    written = session.ack_path(installed).read_bytes()

    envelope = exited(_drive(ONE_COMMAND), ExitCode.ACK_REQUIRED)
    assert envelope["cause"]["reason"] == "backup-acknowledgment-backup-too-old", envelope
    assert envelope["cause"]["remediation"]["remedy"] == "run-backup", envelope
    assert "files portion is 30.0 days old" in envelope["cause"]["message"], envelope
    assert session.ack_path(installed).read_bytes() == written


def test_a_valid_acknowledgment_a_person_minted_is_reported_over_young_backups(installed):  # noqa: F811
    _backed_up(installed, files=timedelta(days=4), database=timedelta(days=4))
    exited(_answered_by("a-person"))
    written = session.ack_path(installed).read_bytes()

    envelope = exited(_drive(ONE_COMMAND))
    assert envelope["data"]["summary"]["rule"] == "terminal", envelope
    assert envelope["data"]["summary"]["already_valid"] is True, envelope
    assert session.ack_path(installed).read_bytes() == written


def test_an_expired_acknowledgment_is_replaced_by_one_command(nobody_at_a_terminal):
    cfg = nobody_at_a_terminal
    _backed_up(cfg, files=timedelta(days=1), database=timedelta(days=1))
    earlier = datetime.now(UTC) - timedelta(hours=13)
    lapsed = session.record_acknowledgment(cfg, now=earlier, decided_by=SESSION)
    assert not lapsed.valid_at(datetime.now(UTC))

    envelope = exited(_drive(ONE_COMMAND))
    assert envelope["data"]["summary"]["recorded"] is True, envelope
    kept = session.read_acknowledgment(cfg)
    assert kept.recorded_at > lapsed.recorded_at and kept.valid_at(datetime.now(UTC))


def test_an_unreadable_acknowledgment_is_replaced_by_one_command(nobody_at_a_terminal):
    cfg = nobody_at_a_terminal
    _backed_up(cfg, files=timedelta(days=1), database=timedelta(days=1))
    path = session.ack_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{ not json")

    exited(_drive(ONE_COMMAND))
    assert session.read_acknowledgment(cfg).rule == "session-ages"


def test_without_the_flag_the_gate_still_appears(nobody_at_a_terminal):
    """Without the flag, the explicit gate appears and a run waits on it."""
    _backed_up(nobody_at_a_terminal, files=timedelta(days=1), database=timedelta(days=1))

    envelope = exited(_drive(["session", "ack"]), ExitCode.DECISION_REQUIRED)
    assert _waiting_runs() == [envelope["run_id"]]
    assert session.read_acknowledgment(nobody_at_a_terminal) is None


@pytest.mark.parametrize("named", ["a-person", "cli", "Session"])
def test_the_flag_names_no_actor_but_the_session(nobody_at_a_terminal, named, capsys):
    """The one value it takes is a rule selector, so no caller can name a person."""
    _backed_up(nobody_at_a_terminal, files=timedelta(days=1), database=timedelta(days=1))

    exited(session_suite._human(["session", "ack", "--as", named]), ExitCode.USAGE)
    assert f"invalid choice: '{named}'" in capsys.readouterr().err
    assert session.read_acknowledgment(nobody_at_a_terminal) is None


# R-2096: off a library volume this run could not establish, no rule reads the
# ages and nothing is written under the configured root.

#: The identity of every disk that is not the library volume, in a test that
#: says which disk the root is on rather than inheriting this machine's.
ANOTHER_DISK = "0000-0000"


def _eject(cfg) -> None:
    """Rename the library root away, as an ejected volume leaves the configured path."""
    root = cfg.library.root
    root.rename(root.with_name(f"{root.name}-ejected"))
    assert not root.exists()


def _remount(cfg) -> None:
    root = cfg.library.root
    root.with_name(f"{root.name}-ejected").rename(root)


def _refused_off_the_volume(cfg, envelope: dict, reason: str = "library-volume-unmounted") -> None:
    """The refusal names the volume and its remedy, never the ages it did not read."""
    cause = envelope["cause"]
    assert cause["reason"] == reason, cause
    assert cause["remediation"]["remedy"] == "mount-library-volume", cause
    message = cause["message"]
    assert "library volume" in message and str(cfg.library.root) in message, message
    for false in ("never recorded", "never-recorded", "not known", "run a backup", "days old"):
        assert false not in message, message


def _recorded_a_day_ago(cfg) -> None:
    """Both portions a day old, read back through the fact reader before the eject."""
    _backed_up(cfg, files=timedelta(days=1), database=timedelta(days=1))
    states = {str(entry.state) for entry in backup_facts.ages(cfg)}
    assert states == {"known"}, states


def test_one_command_refuses_off_an_ejected_volume_naming_it_and_writes_nothing(
    nobody_at_a_terminal,
):
    """The brief's scenario: the record says a day, the volume is gone."""
    cfg = nobody_at_a_terminal
    _recorded_a_day_ago(cfg)
    _eject(cfg)

    envelope = exited(_drive(ONE_COMMAND), ExitCode.LIBRARY_UNAVAILABLE)
    _refused_off_the_volume(cfg, envelope)
    assert not cfg.library.root.exists()
    assert _waiting_runs() == []

    # The volume present again mints as it always did, over the same record.
    _remount(cfg)
    _minted_by_the_session(cfg, exited(_drive(ONE_COMMAND))["data"]["summary"])


@pytest.mark.parametrize("decided_by", [None, "a-person", SESSION, "app"])
def test_no_rule_reads_the_ages_or_writes_off_an_ejected_volume(
    installed, monkeypatch, decided_by  # noqa: F811
):
    """The ledger's own drive: the terminal seam answering yes, and still nothing written."""
    _recorded_a_day_ago(installed)
    _eject(installed)

    def unread(*args, **kwargs):
        raise AssertionError("the backup ages were read off an ejected volume")

    monkeypatch.setattr(backup_facts, "ages", unread)
    with pytest.raises(CratekitError) as refused:
        session.record_acknowledgment(installed, terminal=lambda: True, decided_by=decided_by)
    assert refused.value.cause.reason == "library-volume-unmounted"
    assert refused.value.cause.detail["state"] == "library_path_missing"
    assert not installed.library.root.exists()


def _unrecorded(cfg):
    """The same library with no volume identity recorded for it."""
    return dataclasses.replace(cfg, library=dataclasses.replace(cfg.library, volume_id=None))


def _not_mounted(cfg, mp, tmp):
    stand_in(mp, {}, otherwise=ANOTHER_DISK)
    _eject(cfg)
    return cfg


def _path_missing(cfg, mp, tmp):
    stand_in(mp, {}, otherwise=cfg.library.volume_id)
    _eject(cfg)
    return cfg


def _no_identity_and_no_root(cfg, mp, tmp):
    stand_in(mp, {}, otherwise=None)
    _eject(cfg)
    return cfg


def _no_identity_left_behind(cfg, mp, tmp):
    """The reviewer's drive: the volume unmounted, its mount folder left behind, on a
    platform that reads no identity. Only the write rule can see this one."""
    stand_in(mp, {}, otherwise=None, slots_under=cfg.library.root.parent)
    assert cfg.library.root.is_dir()
    return cfg


def _unrecorded_and_no_root(cfg, mp, tmp):
    stand_in(mp, {}, otherwise=cfg.library.volume_id)
    _eject(cfg)
    return _unrecorded(cfg)


def _unrecorded_left_behind(cfg, mp, tmp):
    stand_in(mp, {}, otherwise=cfg.library.volume_id, slots_under=cfg.library.root.parent)
    return _unrecorded(cfg)


def _elsewhere(cfg, mp, tmp):
    """The library volume mounted somewhere other than the configured root."""
    away = tmp / "mounted-elsewhere"
    away.mkdir()
    stand_in(mp, {away: cfg.library.volume_id}, otherwise=ANOTHER_DISK)
    return cfg


def _another_volume_at_the_root(cfg, mp, tmp):
    stand_in(mp, {}, otherwise=ANOTHER_DISK, enumerated=())
    return cfg


#: Each way a rule refuses, set up on the real state machine: the disk the root
#: sits on, whether the root is there, and whether it sits in an empty mount
#: slot. Each row: its setup, the state, the reason, the rule that refused, and
#: a phrase the refusal must say about what was found.
VERDICTS = {
    "not-mounted": (
        _not_mounted, "not_mounted", "library-volume-unmounted", "read",
        "the library volume is not mounted",
    ),
    "path-missing": (
        _path_missing, "library_path_missing", "library-volume-unmounted", "read",
        "is not a folder on it",
    ),
    "no-identity-and-no-root": (
        _no_identity_and_no_root, "identity_unavailable", "library-volume-unmounted", "read",
        "no volume identity could be read",
    ),
    "no-identity-and-a-folder-left-behind": (
        _no_identity_left_behind, "identity_unavailable", "library-volume-unmounted", "write",
        "what an ejected volume leaves behind",
    ),
    "unrecorded-and-no-root": (
        _unrecorded_and_no_root, "identity_not_recorded", "library-volume-unmounted", "read",
        "no volume identity is recorded",
    ),
    "unrecorded-and-a-folder-left-behind": (
        _unrecorded_left_behind, "identity_not_recorded", "library-volume-unmounted", "write",
        "what an ejected volume leaves behind",
    ),
    "mounted-elsewhere": (
        _elsewhere, "mounted_elsewhere", "library-volume-mismatch", "read",
        "mounted-elsewhere, not at the configured",
    ),
    "another-volume-at-the-root": (
        _another_volume_at_the_root, "foreign_volume", "library-volume-mismatch", "read",
        f"whose identity is {ANOTHER_DISK}",
    ),
}


def test_the_verdicts_driven_are_every_mount_state_but_ok():
    """Derived from the enum, so a state added to it is driven here or this fails."""
    driven = {state for _setup, state, *_rest in VERDICTS.values()}
    assert driven == {member.value for member in preflight.MountState} - {"ok"}


@pytest.mark.parametrize("verdict", sorted(VERDICTS))
@pytest.mark.parametrize("decided_by", [None, SESSION])
def test_every_verdict_a_rule_refuses_refuses_the_mint_unread_and_unwritten(
    cfg, monkeypatch, tmp_path, verdict, decided_by
):
    """The real state machine, only the disk under the root stood in, for both rules."""
    setup, state, reason, refused_by, found = VERDICTS[verdict]
    _recorded_a_day_ago(cfg)
    cfg = setup(cfg, monkeypatch, tmp_path)
    before = sorted(cfg.library.root.rglob("*")) if cfg.library.root.exists() else None

    def unread(*args, **kwargs):
        raise AssertionError("the backup ages were read off a volume nobody established")

    monkeypatch.setattr(backup_facts, "ages", unread)
    with pytest.raises(CratekitError) as refused:
        session.record_acknowledgment(cfg, terminal=lambda: True, decided_by=decided_by)
    cause = refused.value.cause
    assert (cause.reason, cause.detail["state"]) == (reason, state), cause
    assert cause.detail["refused_by"] == refused_by, cause.detail
    assert cause.remediation.remedy == "mount-library-volume", cause
    assert cause.scope is Scope.RUN, cause
    assert found in cause.message and str(cfg.library.root) in cause.message, cause.message
    assert "never" not in cause.message and "not known" not in cause.message, cause.message
    after = sorted(cfg.library.root.rglob("*")) if cfg.library.root.exists() else None
    assert after == before


@pytest.mark.parametrize(
    "disk",
    ["the-recorded-volume", "no-identity-readable", "no-identity-recorded"],
)
def test_a_root_both_rules_accept_mints_as_before(cfg, monkeypatch, disk):
    """The recorded volume at the root, a platform with no identity to ask, and a
    library with none recorded, each on ordinary storage outside a mount slot."""
    stand_in(
        monkeypatch, {}, otherwise=None if disk == "no-identity-readable" else cfg.library.volume_id
    )
    _recorded_a_day_ago(cfg)
    if disk == "no-identity-recorded":
        cfg = _unrecorded(cfg)

    kept = session.record_acknowledgment(cfg, decided_by=SESSION)
    assert {entry.state for entry in kept.shown} == {"known"}
    assert session.read_acknowledgment(cfg) == kept


def test_one_command_reports_no_acknowledgment_found_on_another_volume_at_the_root(
    nobody_at_a_terminal, monkeypatch
):
    """A valid record on a disk that is not this library's is not this library's record."""
    cfg = nobody_at_a_terminal
    _recorded_a_day_ago(cfg)
    exited(_drive(ONE_COMMAND))
    written = session.ack_path(cfg).read_bytes()
    stand_in(monkeypatch, {}, otherwise=ANOTHER_DISK, enumerated=())

    envelope = exited(_drive(ONE_COMMAND), ExitCode.LIBRARY_UNAVAILABLE)
    _refused_off_the_volume(cfg, envelope, reason="library-volume-mismatch")
    assert "already on record" not in json.dumps(envelope)
    assert session.ack_path(cfg).read_bytes() == written


def test_the_seams_the_mint_takes_reach_the_mount_rule(cfg, tmp_path):
    """Seams saying another disk holds the root and the volume is mounted elsewhere
    refuse where this platform's provider could not tell, so neither seam is ever
    silently ignored, and the refusal carries where the volume was found."""
    _recorded_a_day_ago(cfg)
    away = tmp_path / "mounted-elsewhere"
    recorded = cfg.library.volume_id
    elsewhere = {
        "identity_provider": lambda path: recorded if path == away else ANOTHER_DISK,
        "mount_enumerator": lambda: (away,),
    }

    with pytest.raises(CratekitError) as refused:
        session.record_acknowledgment(cfg, terminal=lambda: True, **elsewhere)
    cause = refused.value.cause
    assert cause.reason == "library-volume-mismatch"
    assert cause.detail["state"] == "mounted_elsewhere", cause.detail
    assert cause.detail["found_at"] == str(away), cause.detail
    assert cause.detail["recorded_identity"] == recorded, cause.detail
    assert cause.detail["observed_identity"] == ANOTHER_DISK, cause.detail
    assert f"mounted at {away}" in cause.message, cause.message
    assert session.read_acknowledgment(cfg) is None

    kept = session.record_acknowledgment(cfg, terminal=lambda: True, **on_the_volume(cfg))
    assert kept.rule == "terminal"


def test_the_engine_asks_the_gate_through_the_session_at_call_time(cfg, monkeypatch):
    """A patch on the session bites in the engine too, as every seam there is read (U300)."""
    _recorded_a_day_ago(cfg)
    asked = []
    monkeypatch.setattr(
        session, "assert_backup_record_reachable", lambda cfg, **seams: asked.append(seams)
    )
    foreign = {"identity_provider": lambda _path: ANOTHER_DISK, "mount_enumerator": lambda: ()}

    session.record_acknowledgment(cfg, terminal=lambda: True, **foreign)
    assert asked == [foreign]


def test_a_root_this_account_cannot_examine_refuses_as_the_record_unreadable(cfg):
    """A permission refusal from the probe is the record unreadable, with access as its
    remedy, as it was before the gate, never a bare exception out of the engine."""
    _recorded_a_day_ago(cfg)

    def refused_access(_path):
        raise PermissionError(13, "Permission denied", str(cfg.library.root))

    with pytest.raises(CratekitError) as refused:
        session.record_acknowledgment(
            cfg, terminal=lambda: True, identity_provider=refused_access, mount_enumerator=tuple
        )
    cause = refused.value.cause
    assert cause.reason == "backup-facts-unreadable", cause
    assert cause.remediation.remedy == "grant-path-access", cause
    assert "could not be examined" in cause.message, cause.message
    assert "never" not in cause.message, cause.message
    assert session.read_acknowledgment(cfg) is None


def test_a_permission_the_write_rule_meets_refuses_the_same_way(cfg, monkeypatch):
    """The slot question the write rule asks can be refused too: inside the same guard,
    so it never escapes the engine bare."""
    _recorded_a_day_ago(cfg)
    stand_in(monkeypatch, {}, otherwise=None, slots_under=cfg.library.root.parent)

    def untraversable(path):
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(preflight, "is_mount_point", untraversable)
    with pytest.raises(CratekitError) as refused:
        session.record_acknowledgment(cfg, terminal=lambda: True)
    cause = refused.value.cause
    assert (cause.reason, cause.remediation.remedy) == ("backup-facts-unreadable", "grant-path-access")
    assert cause.scope is Scope.RUN, cause
    assert cause.detail["library"] == str(cfg.library.root), cause.detail
    assert session.read_acknowledgment(cfg) is None


def test_a_volume_that_went_away_unejected_refuses_as_the_volume(cfg):
    """A mount whose filesystem has gone (ENOTCONN, a FUSE daemon that exited) is the
    volume to mount again, never a defect to report nor a permission to grant."""
    _recorded_a_day_ago(cfg)

    def gone(_path):
        raise OSError(errno.ENOTCONN, "Transport endpoint is not connected")

    with pytest.raises(CratekitError) as refused:
        session.record_acknowledgment(
            cfg, terminal=lambda: True, identity_provider=gone, mount_enumerator=tuple
        )
    cause = refused.value.cause
    assert (cause.reason, cause.remediation.remedy) == (
        "library-volume-unmounted", "mount-library-volume"
    ), cause
    assert "could not be examined" in cause.message and "went away" in cause.message
    assert "never" not in cause.message and "permission" not in cause.message.lower()
    assert cause.detail["errno"] == errno.ENOTCONN, cause.detail
    assert session.read_acknowledgment(cfg) is None


def _rooted(cfg, root: Path, monkeypatch):
    """The same library, its root moved to ``root``, saved as the fixture saves it."""
    library = dataclasses.replace(cfg.library, root=root, db_path=root / "db" / "master.db")
    moved = dataclasses.replace(cfg, library=library)
    monkeypatch.setenv(config.ENV_LIBRARY_ROOT, str(root))
    config.save(moved)
    config.reset_cache()
    return moved


def _at_the_mount_folder(cfg, mp, tmp):
    """A volume mounted at the folder volumes mount in, the root a folder on it."""
    media = tmp / "media"
    stand_in(mp, {media: None}, otherwise=None, slots_under=media)
    return media / "music"


def _deeper_than_a_slot(cfg, mp, tmp):
    """A volume mounted two levels below a slot, the root at its mount point."""
    media = tmp / "media"
    stand_in(mp, {media / "user" / "nas" / "music": None}, otherwise=None, slots_under=media)
    return media / "user" / "nas" / "music"


def _shallower_than_the_table(cfg, mp, tmp):
    """A volume mounted one level in where the table declares slots two levels in."""
    media = tmp / "run-media"
    stand_in(mp, {media / "LABEL": None}, otherwise=None)
    mp.setattr(preflight, "volume_mount_locations", lambda: ((media.resolve(), 2),))
    return media / "LABEL" / "music"


MOUNTED = {
    "at-the-mount-folder": _at_the_mount_folder,
    "deeper-than-a-slot": _deeper_than_a_slot,
    "shallower-than-the-table": _shallower_than_the_table,
}


@pytest.mark.parametrize("layout", sorted(MOUNTED))
@pytest.mark.parametrize("decided_by", [None, SESSION])
def test_a_volume_mounted_beside_its_empty_slot_mints_as_before(
    cfg, monkeypatch, tmp_path, layout, decided_by
):
    """Round two's drive: on a platform that reads no identity, the slot is empty while
    the library's volume is mounted, so the write rule alone would refuse the library."""
    root = MOUNTED[layout](cfg, monkeypatch, tmp_path)
    root.mkdir(parents=True, exist_ok=True)
    cfg = _rooted(cfg, root, monkeypatch)
    assert not preflight.library_state_may_be_written(
        preflight.resolve_mount_state(root, cfg.library.volume_id)
    ), "the layout no longer leaves its slot empty, so this tests nothing"
    _recorded_a_day_ago(cfg)

    kept = session.record_acknowledgment(cfg, terminal=lambda: True, decided_by=decided_by)
    assert {entry.state for entry in kept.shown} == {"known"}
    assert session.read_acknowledgment(cfg) == kept


def test_one_command_mints_on_a_volume_at_the_mount_folder(nobody_at_a_terminal, monkeypatch, tmp_path):
    """The same through the real dispatcher, as setup saves such a library."""
    root = _at_the_mount_folder(nobody_at_a_terminal, monkeypatch, tmp_path)
    root.mkdir(parents=True)
    cfg = _rooted(nobody_at_a_terminal, root, monkeypatch)
    _recorded_a_day_ago(cfg)

    _minted_by_the_session(cfg, exited(_drive(ONE_COMMAND))["data"]["summary"])
