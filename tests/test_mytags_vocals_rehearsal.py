"""``crate metadata mytags-vocals`` on the rehearsal rule (U1180).

Every tag it writes is new, so a plan goes to its gate ``skipped``; one unproven
or over the threshold is refused until ``--rehearse`` wrote it on a copy.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cratekit.core import rb_writer, session
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_verbs
from cratekit.vocals import mytags
from cratekit.write import metadata_cli, row_baseline
from tests import _rehearse_witness
from tests.cli_drive import drive
from tests.test_metadata_cli import APPLY, GATE, _carried
from tests.test_metadata_cli import ready as ready  # noqa: PLC0414
from tests.test_metadata_cli import silence as silence  # noqa: PLC0414

REHEARSE = ["metadata", "mytags-vocals", "--rehearse"]
COMMAND = " ".join(["crate", *REHEARSE])
TAGS = {"vox", "male vox"}


def _rehearsed(*flags: str) -> dict:
    code, done = drive([*REHEARSE, *flags])
    assert code == int(ExitCode.OK), done
    return done


def _applied() -> tuple[dict, dict]:
    code, acted, shown = _rehearse_witness.answered(APPLY, GATE)
    assert code == int(ExitCode.OK), acted
    return acted, shown


def _uncopied(monkeypatch) -> None:
    def copied(*_args, **_kwargs):
        raise AssertionError("a copy was made")

    monkeypatch.setattr(rehearsal, "open_area", copied)


def test_a_proven_plan_is_skipped_and_applied_with_no_copy(ready, monkeypatch):
    cfg, _audio, db_path = ready
    _uncopied(monkeypatch)
    said = _rehearsed("--if-required")["data"]["totals"]["rehearsal"]
    assert (said["verdict"], said["required"]) == (rehearsal_verbs.VERDICT_SKIPPED, False)
    acted, shown = _applied()
    # Two associations, the two My Tag rows and the category the library lacks.
    assert shown["plan writes"] == {"adds": 5, "changes": 0}
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_SKIPPED
    assert _carried(cfg, db_path) == TAGS and acted["data"]["totals"]["written"] == 2


@pytest.mark.rehearsal_unproven
def test_an_unproven_plan_is_refused_until_rehearsed_then_applied_and_proven(ready):
    cfg, _audio, db_path = ready
    _rehearse_witness.refused_unrehearsed(
        _rehearse_witness.answered(APPLY, GATE), COMMAND
    )
    assert _carried(cfg, db_path) == set()

    live, music = _rehearse_witness.live(cfg), _rehearse_witness.music(cfg)
    done = _rehearsed()
    assert _rehearse_witness.live(cfg) == live and _rehearse_witness.music(cfg) == music
    assert _rehearse_witness.areas_left(cfg) == []
    said = done["data"]["totals"]["rehearsal"]
    assert (said["verdict"], said["integrity"]) == ("rehearsed", "ok")
    assert (said["written"], said["already"]) == (2, 0)
    assert mytags.REHEARSED in [one["code"] for one in done["warnings"]]
    assert _carried(cfg, db_path) == set() and session.records(cfg) == ()

    _acted, shown = _applied()
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_EQUAL
    assert _carried(cfg, db_path) == TAGS
    proven = rehearsal_rule.last_proven("metadata mytags-vocals")
    assert proven is not None and proven["rehearsal_run"] == done["run_id"]


def test_a_plan_over_the_threshold_is_refused_until_rehearsed(ready, monkeypatch):
    cfg, _audio, db_path = ready
    monkeypatch.setattr(rehearsal_rule, "threshold", lambda _cfg: 3)
    _rehearse_witness.refused_unrehearsed(
        _rehearse_witness.answered(APPLY, GATE), COMMAND
    )
    assert _carried(cfg, db_path) == set()
    _rehearsed("--if-required")
    _applied()
    assert _carried(cfg, db_path) == TAGS


def test_the_modules_that_read_the_hand_answers_are_the_verbs_write_code():
    """A change to who is tagged by hand rehearses again, as a change to the write does."""
    assert set(rehearsal_verbs.WRITE_SOURCES) < set(mytags.VERB.sources)
    root = Path(mytags.__file__).parent.parent
    for source in ("vocals/mytags.py", "swipe/vocals.py", "swipe/answers.py", "swipe/plan.py"):
        assert source in mytags.VERB.sources and (root / source).is_file()


def test_a_rehearsal_records_no_hand_change_live(ready, monkeypatch):
    """THE BASELINE MOVES ON THE COPY ALONE; the plan and the apply still move it live."""
    cfg, _audio, _db_path = ready
    recorded: list[str] = []
    real = row_baseline.record

    def record(config_given, *args, **kwargs):
        recorded.append(str(config_given.library.db_path))
        return real(config_given, *args, **kwargs)

    monkeypatch.setattr(row_baseline, "record", record)
    _rehearsed()
    assert recorded and str(cfg.library.db_path) not in recorded
    code, planned = drive(["metadata", "mytags-vocals"])
    assert code == int(ExitCode.OK), planned
    assert str(cfg.library.db_path) in recorded


def test_values_already_carried_are_no_adds_and_a_plan_of_them_asks_as_before(ready, monkeypatch):
    cfg, _audio, db_path = ready
    _applied()
    monkeypatch.setattr(rehearsal_rule, "threshold", lambda _cfg: 0)
    _uncopied(monkeypatch)
    done = _rehearsed()
    assert done["outcome"] == "no_op"
    assert mytags.NOTHING in [one["code"] for one in done["warnings"]]
    acted, shown = _applied()
    assert "plan writes" not in shown
    assert (acted["data"]["totals"]["written"], acted["data"]["totals"]["already"]) == (0, 2)


def test_classify_counts_each_tag_row_the_write_makes(ready):
    """The category too when the library has none, and only the values it lacks under it."""
    cfg, _audio, db_path = ready
    plan = {"items": [
        {"content_id": "1", "values": ["vox"]}, {"content_id": "3", "values": ["vox", "male vox"]},
    ]}
    db = rb_writer.open_db(db_path, unlock=False, cfg=cfg)
    try:
        # Three associations, two values and the category.
        assert mytags.classify(db, plan).counts() == {"adds": 6, "changes": 0}
        rb_writer.ensure_my_tag_value(db, metadata_cli.CATEGORY, "vox")
        db.session.flush()
        assert mytags.classify(db, plan).counts() == {"adds": 4, "changes": 0}
        assert mytags.classify(db, {"items": []}).counts() == {"adds": 0, "changes": 0}
    finally:
        db.session.rollback()
        rb_writer.close_db(db)


def test_a_commit_that_rewrites_a_row_is_refused_and_rolled_back(ready, monkeypatch):
    cfg, _audio, db_path = ready
    real = metadata_cli.commit_vocal_tags

    def rewriting(cfg, db, *args, **kwargs):
        # A defect the classification cannot see: an existing row rewritten.
        db.get_content(ID="1").ColorID = "4"
        return real(cfg, db, *args, **kwargs)

    monkeypatch.setattr(metadata_cli, "commit_vocal_tags", rewriting)
    code, failed, _shown = _rehearse_witness.answered(APPLY, GATE)
    assert code != int(ExitCode.OK)
    assert failed["cause"]["reason"] == "adds-only-violated", failed
    assert _carried(cfg, db_path) == set()


def test_a_rehearsal_with_no_acknowledgment_refuses_before_a_copy(ready, monkeypatch):
    cfg, _audio, _db_path = ready
    _uncopied(monkeypatch)
    session.ack_path(cfg).unlink()
    code, refused = drive(REHEARSE)
    assert code == int(ExitCode.ACK_REQUIRED), refused


def test_apply_with_rehearse_only_rehearses(ready):
    cfg, _audio, db_path = ready
    code, done = drive([*APPLY, "--rehearse"])
    assert code == int(ExitCode.OK), done
    assert done["data"]["totals"]["rehearsal"]["verdict"] == "rehearsed"
    assert _carried(cfg, db_path) == set()
