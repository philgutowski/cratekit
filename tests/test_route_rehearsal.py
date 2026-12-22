"""``route inbox`` and ``route pending`` on the rehearsal rule, always rehearsed (U1194).

An apply no equal rehearsal covers is refused before it writes, for every
actor; ``--rehearse`` makes the same pass on a copy with the library state
redirected, the live database, routing ledger and session log left as they
were; and an apply after an equal rehearsal writes and proves the verb. What
writes nothing is never refused.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cratekit.cli.verbs import route_inbox, route_pending
from cratekit.core import config, rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal_rule
from cratekit.write import rebuild, routing_pass
from tests import _rehearse_witness as witness
from tests.test_resort_scope import BATCH, GENRE_SUB, _below, _drive, _exited
from tests.test_resort_scope import _platform_seams as _platform_seams  # noqa: PLC0414 - fixture
from tests.test_resort_scope import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_resort_scope import both_native as both_native  # noqa: PLC0414 - fixture
from tests.test_resort_scope import configured as configured  # noqa: PLC0414 - fixture
from tests.test_resort_scope import library as library  # noqa: PLC0414 - fixture
from tests.test_resort_scope import tagged as tagged  # noqa: PLC0414 - fixture
from tests.test_tree_write_intent import FILED, PENDING_SESSION
from tests.test_tree_write_intent import arrived as arrived  # noqa: PLC0414 - fixture
from tests.test_tree_write_intent import intended as intended  # noqa: PLC0414 - fixture

GATE = "route.inbox.apply"
INBOX = ["route", "inbox"]
PENDING = ["route", "pending", "--session", PENDING_SESSION]


def _other_write_code(monkeypatch) -> None:
    real = rehearsal_rule.fingerprint
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: real(sources) + "-changed")


def _unrehearsed(answer: tuple[int, dict], command: str) -> dict:
    """The refusal of an apply no equal rehearsal covers, its verdict and command read."""
    code, out = answer
    assert code != int(ExitCode.OK), out
    assert out["cause"]["reason"] == "rehearsal-required", out
    assert command in out["cause"]["message"], out["cause"]["message"]
    assert out["cause"]["detail"]["rehearse"] == command
    return out["cause"]["detail"]["rehearsal_verdict"]


def _answered(actor: str) -> tuple[int, dict]:
    code, refused = _drive(INBOX)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    digest = refused["cause"]["detail"]["shown"]["digest"]
    decided, said = _drive(["run", "decide", refused["run_id"], GATE, "apply", "--actor", actor,
                            "--expect-digest", digest])
    assert decided == int(ExitCode.OK), said
    return _drive(["--run", refused["run_id"], *INBOX])


def _facts(envelope: dict) -> dict:
    assert envelope["data"]["totals"]["reason"] == "rehearsed", envelope
    return envelope["data"]["totals"]["rehearsal"]


# ── route inbox ──


@pytest.mark.parametrize("actor", ["session", "app"])
def test_an_unrehearsed_inbox_is_refused_after_the_answer_and_files_nothing(arrived, actor):
    cfg = config.load()
    before = _below(cfg, arrived["genre"])
    found = _unrehearsed(_answered(actor), "crate route inbox --rehearse")
    assert found["verdict"] == "none"
    assert _below(cfg, arrived["genre"]) == before


@pytest.mark.rehearsal_unproven
def test_an_inbox_rehearsal_files_on_the_copy_alone_then_the_apply_files_and_proves(arrived):
    cfg = config.load()
    before = witness.live(cfg)
    rehearsed = _exited(_drive([*INBOX, "--rehearse"]))
    assert witness.live(cfg) == before, "the rehearsal wrote the live library"
    assert witness.areas_left(cfg) == []
    facts = _facts(rehearsed)
    assert facts["added"] == 2 and facts["skipped"] == 0 and facts["area removed"] is True, facts
    (said,) = [w for w in rehearsed["warnings"] if w["code"] == route_inbox.REHEARSED]
    assert "the database (" in said["message"]
    assert rehearsal_rule.last_proven(route_inbox.VERB.name) is None

    _code, asked = _drive(INBOX)
    shown = asked["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == "equal", shown
    assert shown["digest"] == facts["plan_digest"]
    _exited(_answered("session"))
    assert _below(cfg, arrived["genre"])[FILED] == {"2"}
    assert _below(cfg, arrived["intake"]) == {BATCH: {"1", "2"}}
    assert rehearsal_rule.last_proven(route_inbox.VERB.name)["rehearsal_run"] == facts["run"]


def test_an_inbox_rehearsed_over_other_files_or_by_other_write_code_is_refused(arrived, monkeypatch):
    cfg = config.load()
    _exited(_drive([*INBOX, "--rehearse"]))
    with monkeypatch.context() as patched:
        _other_write_code(patched)
        found = _unrehearsed(_answered("session"), "crate route inbox --rehearse")
        assert found["verdict"] == "differs-in-writes" and found["lines"]
    monkeypatch.setattr(
        rebuild, "read_truth",
        lambda path: rebuild.Truth(location=str(path), genre=GENRE_SUB, energy=9),
    )
    found = _unrehearsed(_answered("session"), "crate route inbox --rehearse")
    assert found["verdict"] == "differs-in-writes" and found["lines"]
    assert _below(cfg, arrived["genre"]) == {}


def test_an_empty_intake_folder_answers_as_it_did_and_rehearses_nothing(arrived, monkeypatch):
    for one in (Path(config.load().library.root) / "WIP").glob("*"):
        one.unlink()
    from cratekit.write import routing_cli

    monkeypatch.setattr(routing_cli, "_inbox_files", lambda folder: [])
    applied = _exited(_drive(["-d", f"{GATE}=apply", *INBOX]))
    assert applied["outcome"] == "no_op"
    assert applied["data"]["totals"]["reason"] == "inbox-empty"
    rehearsed = _exited(_drive([*INBOX, "--rehearse"]))
    assert rehearsed["outcome"] == "no_op"
    assert rehearsed["data"]["totals"]["reason"] == "inbox-empty"


# ── route pending ──


def _outstanding(cfg: config.Config) -> list[str]:
    return [one.location for one in routing_pass.read(cfg).outstanding(PENDING_SESSION)]


def test_an_unrehearsed_pending_pass_is_refused_before_it_writes(intended):
    cfg = config.load()
    before = witness.live(cfg)
    command = f"crate route pending --session {PENDING_SESSION} --rehearse"
    code, out = _drive(PENDING)
    found = _unrehearsed((code, out), command)
    assert found["verdict"] == "none"
    assert out["cause"]["message"].endswith(f"rehearse it with {command}, then run it again")
    assert witness.live(cfg) == before, "a refused pass wrote the live library"
    assert _below(cfg, intended["genre"]) == {} and len(_outstanding(cfg)) == 1


@pytest.mark.rehearsal_unproven
def test_a_pending_rehearsal_leaves_the_ledger_outstanding_then_the_pass_places_and_proves(intended):
    cfg = config.load()
    before = witness.live(cfg)
    rehearsed = _exited(_drive([*PENDING, "--rehearse"]))
    assert witness.live(cfg) == before, "the rehearsal wrote the live library or its ledger"
    assert witness.areas_left(cfg) == [] and len(_outstanding(cfg)) == 1
    facts = _facts(rehearsed)
    assert (facts["placed"], facts["runs"], facts["integrity"]) == (1, 1, "ok")
    (said,) = rehearsed["warnings"]
    assert said["code"] == route_pending.REHEARSED and "no run was closed" in said["message"]

    passed = _exited(_drive(PENDING))
    assert passed["data"]["totals"]["rehearsal_verdict"]["verdict"] == "equal"
    assert {"1"} in _below(cfg, intended["genre"]).values() and _outstanding(cfg) == []
    assert rehearsal_rule.last_proven(route_pending.VERB.name)["rehearsal_run"] == facts["run"]


def test_a_pending_pass_of_another_scope_or_other_write_code_is_refused(intended, monkeypatch):
    cfg = config.load()
    _exited(_drive([*PENDING, "--rehearse"]))
    # EVERY OPEN RUN is another scope than the one run rehearsed.
    found = _unrehearsed(_drive(["route", "pending"]), "crate route pending --rehearse")
    assert found["verdict"] == "none"
    _other_write_code(monkeypatch)
    found = _unrehearsed(_drive(PENDING), f"crate route pending --session {PENDING_SESSION} --rehearse")
    assert found["verdict"] == "differs-in-writes"
    assert _below(cfg, intended["genre"]) == {} and len(_outstanding(cfg)) == 1


def test_a_pass_that_places_nothing_is_never_refused(intended, monkeypatch):
    """No imported row to place: the pass runs unrehearsed, writes nothing and refuses nothing."""
    cfg = config.load()
    monkeypatch.setattr(routing_pass, "content_rows", lambda handle: [])
    opened = []
    real = rb_writer.commit_guarded
    monkeypatch.setattr(
        rb_writer, "commit_guarded", lambda *a, **k: opened.append(a) or real(*a, **k)
    )
    _exited(_drive(PENDING))
    assert opened == [] and len(_outstanding(cfg)) == 1
    rehearsed = _exited(_drive([*PENDING, "--rehearse"]))
    assert rehearsed["outcome"] == "no_op"
    assert rehearsed["data"]["totals"]["reason"] == "nothing-to-place"


def test_nothing_outstanding_is_a_no_op_rehearsed_or_not(both_native):
    for argv in (["route", "pending"], ["route", "pending", "--rehearse"]):
        answered = _exited(_drive(argv))
        assert answered["outcome"] == "no_op" and answered["data"]["items"] == []


def test_a_settled_run_still_closes_with_no_rehearsal(intended, monkeypatch):
    """A run whose every track is settled closes and writes no database row, so it is not refused."""
    from cratekit.write import routing_cli

    cfg = config.load()
    monkeypatch.setattr(
        routing_pass, "read", lambda cfg: routing_pass.Ledger(intents=())
    )
    closed = []
    monkeypatch.setattr(routing_cli, "_close_if_settled", lambda cfg, one: closed.append(one))
    _exited(_drive(PENDING))
    assert closed == [PENDING_SESSION]
    assert _below(cfg, intended["genre"]) == {}


def test_a_copy_that_plans_other_placements_refuses_the_rehearsal(intended, monkeypatch):
    """The copy is held to the live plan, so a rehearsal never records a pass it did not make."""
    from cratekit.write import routing_cli

    cfg = config.load()
    real = routing_cli.plan_pending
    monkeypatch.setattr(
        routing_cli, "plan_pending",
        lambda *a: routing_cli.PendingPlan([{**real(*a).items[0], "playlist": "Other/Place"}]),
    )
    code, out = _drive([*PENDING, "--rehearse"])
    assert code != int(ExitCode.OK)
    assert out["cause"]["reason"] == "rehearsal-copy-incomplete", out
    assert witness.areas_left(cfg) == [] and len(_outstanding(cfg)) == 1
