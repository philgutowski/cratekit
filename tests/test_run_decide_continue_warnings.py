"""``crate run decide ... --continue`` reports each boundary line once (U1131).

The continued verb is dispatched inside the decide's own dispatch, in this
process, and both boundaries read the same process counts. The inner one says
the continued verb's provider spend, ISRC lookups, keychain lines and a call
ceiling stop; the outer one says only what happened outside the inner's span.
The continued verb's spend and lines are faked at the boundary, on the real
dispatcher around the fixture library of ``tests/test_session_cli.py``.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from cratekit import cli
from cratekit.acquire import account_binding, isrc_cache, provider_session
from cratekit.cli import tail
from cratekit.cli.verbs import runs
from cratekit.core import provider_gate, secrets, session
from cratekit.core.cause import Cause, Remediation
from cratekit.core.exit_codes import ExitCode, Remedy
from tests import test_session_cli as session_suite
from tests._sync_builders import exited
from tests.test_session_ack_by_session import _backed_up
from tests.test_session_cli import (  # noqa: F401
    ACK_GATE,
    _drive,
    _nothing_is_running,
    _release_process_locks,
    at_a_terminal,
    installed,
)

#: The configured, saved library fixture, as ``tests/test_session_cli.py`` assigns it.
cfg = session_suite.cfg

CONTINUED = "session.ack"
DECIDE = "run.decide"


def _asked() -> str:
    """A backup acknowledgment asked, its run waiting at the gate."""
    return exited(_drive(["session", "ack"]), ExitCode.DECISION_REQUIRED)["run_id"]


def _decide(run_id: str, *extra: str) -> tuple[int, dict]:
    return _drive(["run", "decide", run_id, ACK_GATE, "acknowledged", *extra])


@pytest.fixture
def unattended(installed, monkeypatch):  # noqa: F811
    """The library, both backups fresh, and no controlling terminal."""
    monkeypatch.setattr(session, "has_controlling_terminal", lambda: False)
    _backed_up(installed, files=timedelta(days=2), database=timedelta(days=2))
    return installed


@pytest.fixture
def counts(monkeypatch):
    """Each process count the boundary reads, started afresh for the test."""
    monkeypatch.setattr(provider_gate, "_PROCESS_CALLS", provider_gate._PROCESS_CALLS)
    monkeypatch.setattr(
        provider_gate, "_PROCESS_RATE_LIMITED", provider_gate._PROCESS_RATE_LIMITED
    )
    monkeypatch.setattr(isrc_cache, "_PROCESS_HITS", isrc_cache._PROCESS_HITS)
    monkeypatch.setattr(isrc_cache, "_PROCESS_ASKED", isrc_cache._PROCESS_ASKED)
    monkeypatch.setattr(isrc_cache, "_PROCESS_SKIPPED", [])
    monkeypatch.setattr(provider_session, "_UNSTORED", [])
    monkeypatch.setattr(secrets, "_ACCESS_NOT_KEPT", [])
    monkeypatch.setattr(account_binding, "_BOUND", [])


def _spend(calls: int, limited: int = 0) -> None:
    provider_gate._PROCESS_CALLS += calls
    provider_gate._PROCESS_RATE_LIMITED += limited


def _verbs_do(monkeypatch, **acts) -> list[str]:
    """Run ``acts[verb]`` as each named verb's handler starts, inside its boundary; the verbs dispatched, in order."""
    real = cli._dispatched_in_scope
    seen: list[str] = []

    def spy(args, argv, entry, *, progress):
        seen.append(entry.name)
        act, handler = acts.get(entry.name), args._handler
        if act is not None:

            def acting(ctx):
                act()
                return handler(ctx)

            args._handler = acting
        return real(args, argv, entry, progress=progress)

    monkeypatch.setattr(cli, "_dispatched_in_scope", spy)
    return seen


def _coded(envelope: dict, code: str) -> list[str]:
    return [w["message"] for w in envelope["warnings"] if w["code"] == code]


def _codes(envelope: dict) -> list[str]:
    return [w["code"] for w in envelope["warnings"]]


# ── The spend line ───────────────────────────────────────────────────────


def test_a_continue_whose_verb_spends_three_calls_shows_one_line_saying_three(
    unattended, counts, monkeypatch
):
    run_id = _asked()
    seen = _verbs_do(monkeypatch, **{CONTINUED: lambda: _spend(3)})
    envelope = exited(_decide(run_id, "--continue"))
    assert seen == [DECIDE, CONTINUED]
    assert _coded(envelope, cli.PROVIDER_SPEND) == [
        "3 calls to the streaming provider this run, none answered with a rate limit"
    ]


def test_a_continue_whose_verb_spends_none_shows_no_spend_line(unattended, counts, monkeypatch):
    run_id = _asked()
    seen = _verbs_do(monkeypatch)
    envelope = exited(_decide(run_id, "--continue"))
    assert seen == [DECIDE, CONTINUED]
    assert _coded(envelope, cli.PROVIDER_SPEND) == []


def test_a_call_the_decide_spends_itself_is_still_counted_on_its_own_line(
    unattended, counts, monkeypatch
):
    """Never a line dropped for reading like another: the outer's own call is said."""
    run_id = _asked()
    _verbs_do(monkeypatch, **{DECIDE: lambda: _spend(1), CONTINUED: lambda: _spend(3, 1)})
    envelope = exited(_decide(run_id, "--continue"))
    assert _coded(envelope, cli.PROVIDER_SPEND) == [
        "3 calls to the streaming provider this run, 1 answered with a rate limit",
        "1 call to the streaming provider this run, none answered with a rate limit",
    ]


def test_the_continued_verbs_spend_is_said_after_the_decision_and_its_own_lines(
    unattended, counts, monkeypatch
):
    run_id = _asked()
    _verbs_do(monkeypatch, **{CONTINUED: lambda: _spend(2)})
    envelope = exited(_decide(run_id, "--continue"))
    assert _codes(envelope)[0] == runs.DECISION_RECORDED
    assert _codes(envelope).count(runs.DECISION_RECORDED) == 1


# ── The other boundary lines ─────────────────────────────────────────────


def _held_save() -> None:
    provider_session._UNSTORED.append("KeychainSaveHeld")


def test_a_held_keychain_save_on_the_inner_run_is_named_once(unattended, counts, monkeypatch):
    run_id = _asked()
    _verbs_do(monkeypatch, **{CONTINUED: _held_save})
    envelope = exited(_decide(run_id, "--continue"))
    (said,) = _coded(envelope, provider_session.SESSION_NOT_STORED)
    assert "(KeychainSaveHeld)" in said


def test_a_held_save_on_each_side_is_named_once_by_each(unattended, counts, monkeypatch):
    """Two failures on two sides are two lines, each naming only its own."""
    run_id = _asked()

    def other() -> None:
        provider_session._UNSTORED.append("CredentialError")

    _verbs_do(monkeypatch, **{DECIDE: other, CONTINUED: _held_save})
    envelope = exited(_decide(run_id, "--continue"))
    said = _coded(envelope, provider_session.SESSION_NOT_STORED)
    assert len(said) == 2
    assert "(KeychainSaveHeld)" in said[0] and "CredentialError" not in said[0]
    assert "(CredentialError)" in said[1] and "KeychainSaveHeld" not in said[1]


@pytest.mark.parametrize(
    ("code", "act"),
    [
        (cli.ISRC_LOOKUPS, lambda: setattr(isrc_cache, "_PROCESS_ASKED", isrc_cache._PROCESS_ASKED + 2)),
        (cli.ISRC_LOOKUPS, lambda: isrc_cache.skipped("not-a-code")),
        (secrets.ACCESS_NOT_KEPT, lambda: secrets._ACCESS_NOT_KEPT.append("crate-test-item")),
        (account_binding.BOUND, lambda: account_binding._BOUND.append("a library bound for the test")),
    ],
    ids=["isrc-lookups", "isrc-skipped", "access-not-kept", "bound"],
)
def test_every_other_boundary_line_of_the_continued_verb_is_said_once(
    unattended, counts, monkeypatch, code, act
):
    run_id = _asked()
    _verbs_do(monkeypatch, **{CONTINUED: act})
    envelope = exited(_decide(run_id, "--continue"))
    assert len(_coded(envelope, code)) == 1


def test_a_call_ceiling_stop_in_the_continued_verb_is_said_once(unattended, counts, monkeypatch):
    """The nested scope is the outer's, so the stop the inner said is the outer's too."""
    run_id = _asked()

    _verbs_do(monkeypatch, **{CONTINUED: _stop_at_the_ceiling})
    envelope = exited(_decide(run_id, "--continue"))
    (said,) = _coded(envelope, provider_gate.CEILING)
    assert "--run" in said and "session ack" in said


# ── Unchanged without --continue ─────────────────────────────────────────


def test_the_decide_alone_is_unchanged(unattended, counts, monkeypatch):
    run_id = _asked()
    seen = _verbs_do(monkeypatch, **{DECIDE: lambda: _spend(1)})
    envelope = exited(_decide(run_id))
    assert seen == [DECIDE]
    assert envelope["verb"] == DECIDE
    assert _coded(envelope, cli.PROVIDER_SPEND) == [
        "1 call to the streaming provider this run, none answered with a rate limit"
    ]
    assert runs.DECISION_RECORDED not in _codes(envelope)


def test_a_verb_run_on_its_own_says_its_lines_as_before(unattended, counts, monkeypatch):
    seen = _verbs_do(monkeypatch, **{CONTINUED: lambda: (_spend(2), _held_save())})
    _, envelope = _drive(["session", "ack"])
    assert seen == [CONTINUED]
    assert _coded(envelope, cli.PROVIDER_SPEND) == [
        "2 calls to the streaming provider this run, none answered with a rate limit"
    ]
    assert len(_coded(envelope, provider_session.SESSION_NOT_STORED)) == 1


def test_a_line_an_earlier_command_said_is_not_said_again_by_the_continue(
    unattended, counts, monkeypatch
):
    """The asking run held a save and said so; the continue that follows met none."""
    held: list[bool] = []

    def once() -> None:
        if not held:
            held.append(True)
            _held_save()

    _verbs_do(monkeypatch, **{CONTINUED: once})
    run_id = _asked()
    assert held, "the asking run met the held save"
    envelope = exited(_decide(run_id, "--continue"))
    assert _coded(envelope, provider_session.SESSION_NOT_STORED) == []


# ── A verb run inside a verb, not continued, keeps its outer's totals ─────


def _runs_another_and_drops_it() -> None:
    """As a pass's pair step reads its verb: the inner answer is not the outer's."""
    tail.dispatch(["run", "show", "a-run-nobody-made"])


def _stop_at_the_ceiling() -> None:
    provider_gate._COMMAND.stopped = Cause(
        reason=provider_gate.CEILING,
        message="the command reached its call ceiling",
        remediation=Remediation(remedy=Remedy.RETRY_LATER),
        origin=("tests",),
    )


def test_a_verb_whose_inner_verb_spends_still_counts_it_when_not_a_continuation(
    unattended, counts, monkeypatch
):
    _verbs_do(
        monkeypatch,
        **{CONTINUED: _runs_another_and_drops_it, "run.show": lambda: (_spend(3), _held_save())},
    )
    _, envelope = _drive(["session", "ack"])
    assert _coded(envelope, cli.PROVIDER_SPEND) == [
        "3 calls to the streaming provider this run, none answered with a rate limit"
    ]
    assert len(_coded(envelope, provider_session.SESSION_NOT_STORED)) == 1


def test_a_verb_whose_inner_verb_stops_at_the_ceiling_still_says_the_stop(
    unattended, counts, monkeypatch
):
    _verbs_do(
        monkeypatch, **{CONTINUED: _runs_another_and_drops_it, "run.show": _stop_at_the_ceiling}
    )
    _, envelope = _drive(["session", "ack"])
    (said,) = _coded(envelope, provider_gate.CEILING)
    assert "session ack" in said
