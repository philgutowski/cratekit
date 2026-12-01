"""The write layer's My Tag scenarios: vocal tags written from a file's vocal reading (U302).

Never a content column; an unreadable calibration stops it with none written. ``--apply``
stops at its confirm gate and writes after a recorded ``apply`` (U1030).
"""

from __future__ import annotations

from cratekit.core.exit_codes import ExitCode
from cratekit.write.metadata_cli import CONFIRM_GATE
from tests.test_metadata_cli import _vocal_calibration
from tests.test_metadata_cli import ready as ready  # noqa: PLC0414
from tests.test_metadata_cli import silence as silence  # noqa: PLC0414

OK = int(ExitCode.OK)
VERB = ("metadata", "mytags-vocals")


def test_vocal_tags_planned_then_written_then_already_there(stage, ready):
    planned = stage.json(*VERB)
    assert planned.code == OK, planned.stdout
    assert [row["content_id"] for row in planned.envelope["data"]["items"]] == ["3"]
    stage.crate(*VERB)

    refused = stage.json(*VERB, "--apply")
    assert refused.code == int(ExitCode.DECISION_REQUIRED), refused.stdout
    run_id = refused.envelope["run_id"]
    assert stage.decide(run_id, CONFIRM_GATE, "apply").code == OK
    written = stage.json("--run", run_id, *VERB, "--apply")
    assert written.code == OK, written.stdout
    assert written.envelope["data"]["totals"]["written"] == 2
    # Apply again: both tags are on the row, so the approved apply writes nothing more.
    again = stage.json(*VERB, "--apply")
    assert stage.decide(again.envelope["run_id"], CONFIRM_GATE, "apply").code == OK
    already = stage.json("--run", again.envelope["run_id"], *VERB, "--apply")
    assert already.code == OK, already.stdout
    assert already.envelope["data"]["totals"]["written"] == 0
    assert already.envelope["data"]["totals"]["already"] == 2
    # A declined gate writes nothing either.
    declined = stage.json(*VERB, "--apply")
    assert stage.decide(declined.envelope["run_id"], CONFIRM_GATE, "abort").code == OK
    stage.crate("--run", declined.envelope["run_id"], *VERB, "--apply")


def test_an_unreadable_calibration_refuses_and_writes_nothing(stage, ready):
    cfg, _audio, _db_path = ready
    _vocal_calibration(cfg, '{"threshold": 37.')
    refused = stage.json(*VERB, "--apply")
    assert refused.code == int(ExitCode.PRECONDITION), refused.stdout
    assert refused.envelope["cause"]["reason"] == "vocal-calibration-unreadable"
