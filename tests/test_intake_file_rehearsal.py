"""``crate intake file`` on the adds only half of the rehearsal rule (U1194).

A file whose plan only adds goes straight to its gate once the verb is proven
by today's code, on a handle marked adds only; one whose plan moves what INBOX
holds, or an unproven verb, is refused until rehearsed. The xml bridge writes
no row and asks nothing new.
"""

from __future__ import annotations

import pytest

from cratekit.core import rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import file_cli, native, rehearsal_rule
from tests import _rehearse_witness as witness
from tests import test_intake_writers_native as suite
from tests.cli_drive import drive
from tests.test_intake_writers_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_writers_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_writers_native import bridge_library as bridge_library  # noqa: PLC0414
from tests.test_intake_writers_native import export as export  # noqa: PLC0414
from tests.test_intake_writers_native import machine as machine  # noqa: PLC0414
from tests.test_intake_writers_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_writers_native import silence as silence  # noqa: PLC0414

OK = int(ExitCode.OK)
GATE = suite.GATE


def _answered(verb: list[str], actor: str = "session") -> tuple[int, dict, dict]:
    code, asked = drive(verb)
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    digest = asked["cause"]["detail"]["shown"]["digest"]
    code, said = drive(["run", "decide", asked["run_id"], GATE, "apply", "--actor", actor,
                        "--expect-digest", digest])
    assert code == OK, said
    code, done = drive(["--run", asked["run_id"], *verb])
    return code, done, asked["cause"]["detail"]["shown"]


@pytest.fixture
def marked(monkeypatch) -> list[bool]:
    """Each value the live handle was marked adds only with."""
    found: list[bool] = []
    real = rb_writer.adds_only
    monkeypatch.setattr(
        rb_writer, "adds_only", lambda db, only=True: found.append(only) or real(db, only)
    )
    return found


def test_a_plan_that_only_adds_goes_straight_to_its_gate_on_a_marked_handle(
        native_library, silence, marked):
    cfg, _root = native_library
    path = suite._single(cfg, silence)
    code, done, shown = _answered(suite._file(path))
    assert code == OK, done
    assert shown["rehearsal_verdict"]["verdict"] == "skipped", shown
    assert shown["plan writes"]["changes"] == 0 and shown["plan writes"]["adds"] >= 1
    assert marked == [True]
    assert len(suite._rows(cfg)) == 1


def test_if_required_copies_nothing_when_the_plan_only_adds(native_library, silence, marked):
    cfg, _root = native_library
    path = suite._single(cfg, silence)
    code, done = drive(suite._file(path, "--if-required"))
    assert code == OK and done["data"]["totals"]["rehearsal"]["verdict"] == "skipped", done
    assert marked == [] and suite._rows(cfg) == []


@pytest.mark.rehearsal_unproven
@pytest.mark.parametrize("actor", ["session", "app"])
def test_an_unproven_file_is_refused_until_rehearsed_and_the_apply_proves_it(
        native_library, silence, actor):
    cfg, _root = native_library
    path = suite._single(cfg, silence)
    code, out, shown = _answered(suite._file(path), actor)
    assert code != OK and out["cause"]["reason"] == "rehearsal-required", out
    assert shown["rehearsal_verdict"]["verdict"] == "none"
    assert f"crate intake file {path} --rehearse" in out["cause"]["message"], out["cause"]["message"]
    assert suite._rows(cfg) == []

    before, held = witness.live(cfg), path.read_bytes()
    code, done = drive(suite._file(path, "--rehearse", "--if-required"))
    assert code == OK, done
    assert witness.live(cfg) == before and path.read_bytes() == held
    kept = done["data"]["totals"]["rehearsal"]
    assert kept["added"] == 1 and kept["plan_digest"] == done["data"]["digest"]
    assert file_cli.REHEARSED in {w["code"] for w in done["warnings"]}
    assert rehearsal_rule.last_proven(file_cli.VERB.name) is None

    code, out, shown = _answered(suite._file(path), actor)
    assert code == OK and shown["rehearsal_verdict"]["verdict"] == "equal", out
    assert len(suite._rows(cfg)) == 1
    assert rehearsal_rule.last_proven(file_cli.VERB.name) is not None


def test_a_file_whose_batch_moves_what_inbox_holds_is_refused_until_rehearsed(
        native_library, silence, monkeypatch, marked):
    """The plan's own count of the INBOX rows it moves, not a proven verb, asks for the rehearsal."""
    import dataclasses

    from cratekit.intake import land_native

    cfg, _root = native_library
    path = suite._single(cfg, silence)
    real = land_native.classify

    def moving(rows):
        return dataclasses.replace(
            real(rows), changes=1, changed=("moves a playlist INBOX already holds",)
        )

    monkeypatch.setattr(land_native, "classify", moving)
    code, out, shown = _answered(suite._file(path))
    assert code != OK and out["cause"]["reason"] == "rehearsal-required", out
    assert "to what the library already holds" in shown["rehearsal requirement"]
    code, done = drive(suite._file(path, "--rehearse"))
    assert code == OK, done
    marked.clear()
    code, out, shown = _answered(suite._file(path))
    assert code == OK, out
    assert marked == [False], "a plan with a change is never marked adds only"


def test_the_bridge_asks_nothing_new_and_has_nothing_to_rehearse(
        bridge_library, silence, export, tmp_path):
    path = suite._single(bridge_library, silence)
    code, done = drive(suite._file(path, "--rehearse"))
    assert code == OK and done["outcome"] == "no_op", done
    assert [w["code"] for w in done["warnings"]] == [file_cli.NOTHING_TO_REHEARSE]
    suite._assert_nothing_written(bridge_library, tmp_path)
    code, done = drive(suite._file(path, "--export", str(export)))
    assert code == int(ExitCode.PENDING_HUMAN), done
    assert native.ANALYZE not in str(done["warnings"] if "warnings" in done else "")
