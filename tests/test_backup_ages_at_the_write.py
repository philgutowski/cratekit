"""U1177: a live write refuses once a backup has turned five days old since its acknowledgment.

An acknowledgment the ages rule minted (the session, the app or a phone) is
judged again at the write, by the rule the mint judged with, after the volume
gate and before the lock, so a refused write writes nothing, its session record
included (R-2544). A terminal acknowledgment keeps its twelve hour window alone,
the conservative reading of the open question on the card, and a recovery reads
no age at all. The session record names the rule it ran on (R-1006), and every
gate of a database writing verb shows the ages, display only (R-2645's engine
half). Driven on a fixture library through the real gates, never the live one.
D1 applies.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from cratekit import cli
from cratekit.cli import gates, registry
from cratekit.cli.registry import GateSpec
from cratekit.core import backup_facts, session, session_ack
from cratekit.core.cause import CratekitError
from tests.test_write_session import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_write_session import acknowledge, open_gates
from tests.test_write_session import cfg as cfg  # noqa: PLC0414

#: When the acknowledgment is minted, and the ages it is minted over.
MINTED = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)
FOUR_DAYS = timedelta(days=4)
FIVE_DAYS = timedelta(days=5)
#: Four days old at the mint, five days two hours at a write six hours later (R-2544).
AT_THE_MINT = FOUR_DAYS + timedelta(hours=20)
TOO_OLD = "backup-acknowledgment-backup-too-old"
#: A paired phone's id, as ``swipe.phones`` makes one (U1010).
PHONE = "phone-0123456789ab"
WORKFLOW = "a-destructive-workflow"


def _completed(cfg, at: datetime, **portions: datetime) -> None:
    """Record both portions completed at ``at``, or each named portion at its own instant."""
    for portion in backup_facts.Portion:
        done = portions.get(str(portion), at)
        backup_facts.record(cfg, portion, completed_at=done, destination="/backups/probe")


def _minted_by(cfg, actor: str) -> session.Acknowledgment:
    """An ages rule acknowledgment at :data:`MINTED`, over backups :data:`AT_THE_MINT` old."""
    _completed(cfg, MINTED - AT_THE_MINT)
    kept = session.record_acknowledgment(cfg, now=MINTED, decided_by=actor, **open_gates(cfg))
    assert (kept.rule, kept.decided_by) == (session.RULE_SESSION_AGES, actor)
    return kept


def _entered(cfg, at: datetime, **arguments):
    """Enter the real gates at ``at``; the cause they refused with, or None."""
    arguments = {"workflow": WORKFLOW, **open_gates(cfg), **arguments}
    try:
        with session.assert_gates(cfg, now=at, keep=session.Keep.RECORD, **arguments):
            return None
    except CratekitError as exc:
        return exc.cause


def _wrote_nothing(cfg) -> None:
    """A refused write took no lock and opened no record."""
    assert session.records(cfg) == ()
    assert not session._HELD
    assert session.read_lock_holder(session.lock_path(cfg)) is None


# R-2544: the ages read again at the write


@pytest.mark.parametrize("actor", [session.APP_ACTOR, PHONE, session.SESSION_ACTOR])
def test_backups_turned_five_days_since_the_mint_refuse_the_write(cfg, actor):
    _minted_by(cfg, actor)
    # Both backups five days two hours old at the write, inside the twelve hour window.
    later = MINTED + timedelta(hours=6)
    cause = _entered(cfg, later)
    assert cause is not None and cause.reason == TOO_OLD, cause
    assert cause.remediation.remedy == "run-backup"
    assert "5.1 days old" in cause.message, cause.message
    assert {entry["portion"] for entry in cause.detail["portions"]} == {"files", "database"}
    _wrote_nothing(cfg)


def test_the_refusal_names_who_minted_and_that_the_write_was_asked(cfg):
    _minted_by(cfg, PHONE)
    cause = _entered(cfg, MINTED + timedelta(hours=6))
    assert cause.message.startswith(
        "a phone writes the live database over its backup acknowledgment only while"
    ), cause.message


@pytest.mark.parametrize(
    ("after", "refused"),
    [(timedelta(hours=3), False), (timedelta(hours=4), True)],
    ids=["four-days-twenty-three-hours", "exactly-five-days"],
)
def test_the_bound_at_the_write_is_the_mints_strict_five_days(cfg, after, refused):
    _minted_by(cfg, session.APP_ACTOR)
    cause = _entered(cfg, MINTED + after)
    if refused:
        assert cause is not None and cause.reason == TOO_OLD, cause
        _wrote_nothing(cfg)
    else:
        assert cause is None, cause
        (record,) = session.records(cfg)
        assert record.terminal, record.state


def test_a_portion_never_recorded_by_the_write_is_refused(cfg):
    _minted_by(cfg, session.APP_ACTOR)
    backup_facts.path_for(cfg).unlink()
    cause = _entered(cfg, MINTED + timedelta(hours=1))
    assert cause is not None and cause.reason == TOO_OLD, cause
    assert "age is not known (never-recorded)" in cause.message, cause.message
    _wrote_nothing(cfg)


def test_a_portion_recorded_in_the_future_is_refused_at_the_write(cfg):
    _minted_by(cfg, session.SESSION_ACTOR)
    _completed(cfg, MINTED - FOUR_DAYS, database=MINTED + timedelta(days=3))
    cause = _entered(cfg, MINTED + timedelta(hours=1))
    assert cause is not None and cause.reason == TOO_OLD, cause
    assert "database portion's age is not known" in cause.message, cause.message
    _wrote_nothing(cfg)


def test_an_ejected_volume_refuses_at_the_volume_gate_before_any_age(cfg, monkeypatch):
    _minted_by(cfg, session.APP_ACTOR)

    def read(*_args, **_kwargs):
        raise AssertionError("an age was read before the volume gate refused")

    monkeypatch.setattr(session_ack, "_shown_ages", read)
    cause = _entered(cfg, MINTED + timedelta(hours=6), identity_provider=lambda _path: "another-volume")
    assert cause is not None and cause.reason.startswith("library-volume"), cause
    _wrote_nothing(cfg)


def test_the_recheck_asks_the_mount_rule_with_the_gates_own_seams(cfg, monkeypatch):
    """R-2096: through ``assert_backup_record_reachable``, as the mint asks it."""
    _minted_by(cfg, session.APP_ACTOR)
    seams = open_gates(cfg)
    asked = []
    real = session_ack.assert_backup_record_reachable
    monkeypatch.setattr(
        session, "assert_backup_record_reachable",
        lambda c, **given: asked.append(given) or real(c, **given),
    )
    assert _entered(cfg, MINTED + timedelta(hours=1), **seams) is None
    assert asked == [seams]


def test_an_unreachable_record_refuses_the_write_and_reads_no_age(cfg, monkeypatch):
    _minted_by(cfg, session.APP_ACTOR)

    def away(c, **_given):
        raise session_ack.refuse("library-volume-unmounted", "the volume went away")

    monkeypatch.setattr(session, "assert_backup_record_reachable", away)
    monkeypatch.setattr(
        session_ack, "_shown_ages", lambda *_a: pytest.fail("an age was read off an absent volume")
    )
    cause = _entered(cfg, MINTED + timedelta(hours=1))
    assert cause is not None and cause.reason == "library-volume-unmounted", cause
    _wrote_nothing(cfg)


def test_swipe_applys_own_consult_before_its_gate_rechecks_through_the_one_function(
    cfg, monkeypatch
):
    """A verb's consult before its gate, ``swipe apply``'s ``_preconditions`` here, is
    the same function, so its gate is never offered over ages its write refuses."""
    from cratekit.swipe import apply_cli

    real_volume, real_reachable = session.assert_volume_identity, session.assert_backup_record_reachable
    monkeypatch.setattr(session, "assert_volume_identity", lambda c, **_s: real_volume(c, **open_gates(cfg)))
    monkeypatch.setattr(
        session, "assert_backup_record_reachable", lambda c, **_s: real_reachable(c, **open_gates(cfg)))
    now = datetime.now(UTC)
    _completed(cfg, now - AT_THE_MINT)
    session.record_acknowledgment(cfg, decided_by=session.APP_ACTOR)
    apply_cli._preconditions(cfg)
    _completed(cfg, now - FIVE_DAYS - timedelta(hours=2))
    with pytest.raises(CratekitError) as refused:
        apply_cli._preconditions(cfg)
    assert refused.value.cause.reason == TOO_OLD, refused.value.cause


# The terminal acknowledgment and recovery, unchanged


def test_a_terminal_acknowledgment_over_backups_six_days_old_writes_as_before(cfg, monkeypatch):
    _completed(cfg, MINTED - timedelta(days=6))
    kept = acknowledge(cfg, now=MINTED)
    assert kept.rule == session_ack.RULE_TERMINAL
    monkeypatch.setattr(
        session_ack, "_shown_ages", lambda *_a: pytest.fail("the terminal rule read an age at the write")
    )
    assert _entered(cfg, MINTED + timedelta(hours=2)) is None


def test_a_recovery_over_backups_six_days_old_proceeds_and_reads_no_age(cfg, monkeypatch):
    """A restore and the rebuild's membership recovery both enter as ``Intent.RECOVERY``."""
    _minted_by(cfg, session.APP_ACTOR)
    _completed(cfg, MINTED - timedelta(days=6))
    monkeypatch.setattr(
        session_ack, "_shown_ages", lambda *_a: pytest.fail("a recovery read an age")
    )
    assert _entered(cfg, MINTED + timedelta(hours=2), intent=session.Intent.RECOVERY) is None
    assert session.Intent.RECOVERY == session_ack.RECOVERY_INTENT


def test_the_same_ages_refuse_a_write_and_let_a_recovery_through(cfg):
    _minted_by(cfg, session.APP_ACTOR)
    _completed(cfg, MINTED - timedelta(days=6))
    assert _entered(cfg, MINTED + timedelta(hours=2)).reason == TOO_OLD
    assert _entered(cfg, MINTED + timedelta(hours=2), intent=session.Intent.RECOVERY) is None


def test_the_recovery_callers_enter_as_recovery():
    """``crate backup``'s restore gates, the restore and the rebuild's membership recovery."""
    from pathlib import Path

    src = Path(session.__file__).resolve().parents[1]
    for relative in ("modules/tools/backup.py", "core/restore.py", "write/rebuild.py"):
        assert "intent=session.Intent.RECOVERY" in (src / relative).read_text(), relative


# The session record (R-1006)


def test_a_session_record_names_the_rule_and_who_decided_it(cfg):
    _minted_by(cfg, session.APP_ACTOR)
    assert _entered(cfg, MINTED + timedelta(hours=1)) is None
    (record,) = session.records(cfg)
    assert (record.acknowledgment_rule, record.acknowledgment_decided_by) == (
        session.RULE_SESSION_AGES, session.APP_ACTOR)
    written = json.loads(session.log_path(record.session_id, cfg).read_text())
    assert written["acknowledgment_rule"] == "session-ages"
    assert written["acknowledgment_decided_by"] == "app"


def test_a_terminal_sessions_record_names_the_terminal_rule(cfg):
    _completed(cfg, MINTED - FOUR_DAYS)
    acknowledge(cfg, now=MINTED)
    assert _entered(cfg, MINTED + timedelta(hours=1)) is None
    (record,) = session.records(cfg)
    assert (record.acknowledgment_rule, record.acknowledgment_decided_by) == ("terminal", None)


def test_a_record_written_before_the_rule_reads(cfg):
    _minted_by(cfg, session.APP_ACTOR)
    assert _entered(cfg, MINTED + timedelta(hours=1)) is None
    (record,) = session.records(cfg)
    data = record.to_json()
    del data["acknowledgment_rule"], data["acknowledgment_decided_by"]
    older = session.SessionRecord.from_json(data)
    assert (older.acknowledgment_rule, older.acknowledgment_decided_by) == (None, None)
    assert older.actor == record.actor and older.acknowledged_at == record.acknowledged_at


# The ages on the gate, display only


SPEC = GateSpec(
    name="probe.apply", options=("apply", "abort"), prompt="apply the probe plan?",
    digest_source="plan",
)
PLAN = {"digest": "sha256:" + "1" * 64, "items": [{"row": "1"}]}
AGES = {"portions": [{"portion": "files", "state": "known", "age_seconds": 86400.0}]}


def _stopped(backup_ages):
    """The refusal a fresh run's gate stops with, and the run."""
    state = gates.RunState(run_id="r", verb="probe", created="now")
    gate = gates.Gates(state=state, backup_ages=backup_ages)
    with pytest.raises(gates.DecisionRequired) as stopped:
        gate.require(SPEC, plan=PLAN, context={"area": "a"}, pinned={"library": "L"})
    return stopped.value, state


def test_the_ages_ride_on_the_gate_and_never_reach_its_digest_or_pins():
    plain, plain_state = _stopped(None)
    shown, shown_state = _stopped(lambda: AGES)
    assert plain.cause.detail["shown"] == gates.shown_plan(PLAN, {"area": "a"})
    assert shown.cause.detail["shown"] == {**gates.shown_plan(PLAN, {"area": "a"}), "backup_ages": AGES}
    assert shown_state.offers == plain_state.offers == {SPEC.name: PLAN["digest"]}
    assert shown_state.pins == plain_state.pins
    assert shown_state.screens[SPEC.name].shown["backup_ages"] == AGES
    assert shown_state.screens[SPEC.name].digest == plain_state.screens[SPEC.name].digest


def test_a_rehearsal_and_the_live_gate_a_minute_apart_compare_equal():
    """The ages differ by a minute and the offers, the one thing compared, do not."""
    first, first_state = _stopped(lambda: {"portions": [{"age_seconds": 86400.0}]})
    later, later_state = _stopped(lambda: {"portions": [{"age_seconds": 86460.0}]})
    assert first.cause.detail["shown"]["backup_ages"] != later.cause.detail["shown"]["backup_ages"]
    assert first_state.offers == later_state.offers


def test_a_gate_that_passes_reads_no_age():
    state = gates.RunState(run_id="r", verb="probe", created="now")
    state.decisions[SPEC.name] = gates.Decision(
        option="apply", actor="cli", recorded="2026-11-25T12:00:00+00:00", digest=PLAN["digest"])
    gate = gates.Gates(state=state, backup_ages=lambda: pytest.fail("a passing gate read the ages"))
    assert gate.require(SPEC, plan=PLAN) == "apply"


def test_a_verbs_own_fact_of_that_name_is_left_as_it_is():
    gate = gates.Gates(state=gates.RunState(run_id="r", verb="probe", created="now"), backup_ages=lambda: AGES)
    with pytest.raises(gates.DecisionRequired) as stopped:
        gate.require(SPEC, plan=PLAN, context={"backup_ages": "the verb's"})
    assert stopped.value.cause.detail["shown"]["backup_ages"] == "the verb's"


def test_only_a_database_writing_verb_reads_the_ages_at_its_gates():
    writing = [one for one in registry.landed_entries() if one.writes & registry.DB_WRITE_SURFACES]
    other = [one for one in registry.landed_entries() if not one.writes & registry.DB_WRITE_SURFACES]
    assert writing and other
    assert all(cli._backup_ages(one) is not None for one in writing)
    assert all(cli._backup_ages(one) is None for one in other)


def test_the_gate_ages_name_the_rule_and_when_the_ages_rule_refuses(cfg, monkeypatch):
    _minted_by(cfg, session.APP_ACTOR)
    _completed(cfg, MINTED - AT_THE_MINT, files=MINTED - timedelta(days=2))
    monkeypatch.setattr(
        session, "assert_backup_record_reachable",
        lambda c, **_given: session_ack.assert_backup_record_reachable(c, **open_gates(cfg)),
    )
    now = MINTED + timedelta(hours=1)
    shown = session_ack.gate_ages(cfg, now)
    assert [entry["portion"] for entry in shown["portions"]] == ["files", "database"]
    ack = shown["acknowledgment"]
    assert (ack["rule"], ack["decided_by"], ack["valid"]) == ("session-ages", "app", True)
    assert ack["expires_at"] == (MINTED + session_ack.DEFAULT_ACK_VALIDITY).isoformat()
    # The database portion is the oldest, so it turns five days first.
    assert ack["refuses_from"] == (MINTED - AT_THE_MINT + FIVE_DAYS).isoformat()


def test_the_gate_ages_of_a_terminal_record_say_terminal_and_no_refusal_time(cfg, monkeypatch):
    _completed(cfg, MINTED - timedelta(days=6))
    acknowledge(cfg, now=MINTED)
    monkeypatch.setattr(
        session, "assert_backup_record_reachable",
        lambda c, **_given: session_ack.assert_backup_record_reachable(c, **open_gates(cfg)),
    )
    shown = session_ack.gate_ages(cfg, MINTED + timedelta(hours=1))
    assert shown["acknowledgment"]["rule"] == "terminal"
    assert "refuses_from" not in shown["acknowledgment"]
    assert {entry["state"] for entry in shown["portions"]} == {"known"}


def test_the_gate_ages_say_what_they_could_not_read_and_never_raise(cfg, monkeypatch):
    def away(c, **_given):
        raise session_ack.refuse("library-volume-unmounted", "the volume went away")

    monkeypatch.setattr(session, "assert_backup_record_reachable", away)
    assert session_ack.gate_ages(cfg, MINTED) == {"unreadable": "the volume went away"}


@pytest.mark.parametrize("still_known", [(), (backup_facts.Portion.DATABASE,)], ids=["none-known", "one-known"])
def test_an_unknown_age_leaves_no_refusal_time(cfg, monkeypatch, still_known):
    """One portion's age unknown is enough: the other's known age gives no time."""
    _minted_by(cfg, session.APP_ACTOR)
    backup_facts.path_for(cfg).unlink()
    for portion in still_known:
        backup_facts.record(cfg, portion, completed_at=MINTED - timedelta(days=1), destination="/backups/probe")
    monkeypatch.setattr(
        session, "assert_backup_record_reachable",
        lambda c, **_given: session_ack.assert_backup_record_reachable(c, **open_gates(cfg)),
    )
    shown = session_ack.gate_ages(cfg, MINTED + timedelta(hours=1))
    assert shown["acknowledgment"]["refuses_from"] is None
