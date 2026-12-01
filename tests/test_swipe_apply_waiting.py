"""U1012: ``crate swipe serve --apply-waiting``, the menu bar app's apply when rekordbox quits.

One unattended run under U994's rule, exactly as a phone's sync starts one:
the backup acknowledgment minted as ``app`` by the ages rule, ``swipe apply
--unattended`` driven to its gate, rehearsed on a copy and answered as ``app``
bound to the digest the run offered, and the run kept in the answers store, so
the glance's ``swipe.reason`` says what the app's run found. With
``swipe.auto_apply`` off it runs nothing. Also the counts the app's gate view
leads with, held to a phone's over a real plan. Driven on U990's disposable
database with each row's file on disk, never the live library. D1 applies.
"""

from __future__ import annotations

import re
from pathlib import Path

from cratekit.core import session
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, apply_cli, approve, auto_apply, status, store
from tests.cli_drive import drive
from tests.test_session_ack_by_session import _backed_up
from tests.test_swipe_apply import _database, _file, _record, _rows, _states
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_approve import _waiting
from tests.test_swipe_approve import fresh as fresh  # noqa: PLC0414
from tests.test_swipe_auto_apply import FIVE_DAYS, _last, _ready
from tests.test_swipe_auto_apply import switched as switched  # noqa: PLC0414
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

VERB = ["swipe", "serve", "--apply-waiting"]

#: The app's declaration of the counts its gate view leads with.
GATE_SCREEN = Path(__file__).resolve().parents[1] / "app" / "Sources" / "CrateEngine" / "GateScreen.swift"


def _applied(cfg) -> dict:
    code, out = drive(VERB)
    assert code == int(ExitCode.OK), out
    return out["data"]["summary"]


def test_it_applies_the_waiting_answers_as_the_app_and_keeps_the_run(tree, db, switched, tmp_path, offline):
    cfg = switched
    _ready(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "dislike"))
    assert status.read(cfg)["waiting"]
    summary = _applied(cfg)
    last = _last(cfg)
    assert (summary["outcome"], summary["run_id"]) == (auto_apply.APPLIED, last.run_id), summary
    assert last.outcome == auto_apply.APPLIED
    assert "1" not in _rows(cfg) and not _file(cfg, "1").exists()
    with store.open_store(cfg) as held:
        assert {one.actor for one in store.applied_by(held).values()} == {session.APP_ACTOR}
    after = status.read(cfg)
    assert (after["waiting"], after["reason"]) == ({}, status.NONE), after


def test_a_stale_backup_waits_writes_nothing_and_the_glance_says_backup_stale(
    tree, db, switched, tmp_path, offline
):
    cfg = switched
    _ready(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "dislike"))
    before = _database(cfg)
    _backed_up(cfg, database=FIVE_DAYS)
    summary = _applied(cfg)
    assert (summary["outcome"], summary["reason"]) == (auto_apply.WAITED, auto_apply.BACKUP), summary
    assert summary["message"]
    assert _database(cfg) == before and _file(cfg, "1").exists()
    assert {state for state, _ in _states(cfg).values()} == {str(answers.State.WAITING)}
    assert status.read(cfg)["reason"] == status.BACKUP_STALE


def test_with_the_setting_off_it_runs_nothing(tree, db, on, tmp_path, offline):
    cfg = on
    assert cfg.swipe.auto_apply is False
    _ready(tree, db, cfg)
    _record(tmp_path, cfg, ("1", "dislike"))
    before = _database(cfg)
    summary = _applied(cfg)
    assert summary["outcome"] == auto_apply.OFF, summary
    assert _database(cfg) == before and "1" in _rows(cfg)
    assert status.read(cfg)["reason"] == status.NEEDS_PERSON


def _counted() -> dict[str, list[str]]:
    """The app's ``swipeCountLists``: each count and the gate's lists it adds up."""
    text = GATE_SCREEN.read_text(encoding="utf-8")
    block = text[text.index("swipeCountLists"):]
    block = block[: block.index("]\n")] + "]"
    found = {
        name: re.findall(r'"([^"]+)"', lists)
        for name, lists in re.findall(r'\(name: "([^"]+)", lists: \[([^\]]*)\]\)', block)
    }
    assert found, "GateScreen.swift declares no swipeCountLists"
    return found


def test_the_apps_counts_are_the_phones_over_a_real_gate(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    _waiting(tree, db, cfg, ("1", "dislike"), ("4", "favorite"), ("3", "vocals", "yes"))
    counts = approve.counts(apply_cli.waiting_plan(cfg))
    # The gate is asked after the acknowledgment, so one is minted by the ages rule.
    session.record_acknowledgment(cfg, decided_by=session.APP_ACTOR)
    code, refused = drive(["swipe", "apply"])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["detail"]["gate"] == "swipe.apply.confirm", refused
    shown = refused["cause"]["detail"]["shown"]
    counted = _counted()
    assert set(counted) == set(approve.COUNTS)
    made = {name: sum(len(shown[one]) for one in lists) for name, lists in counted.items()}
    assert made == counts, (made, counts)
    assert counts["remove"] and counts["favourite"] and counts["vocals"], counts
