"""U1026: the record of each row's genre and vox as Cratekit last left or saw them.

The module alone, on its state file, the database's update count stood in for:
what it judges, how it refuses, and how a database that went backward reads.
The verbs that read and record it are driven in ``tests/test_tag_rows.py`` and
``tests/test_swipe_vocals.py``."""

from __future__ import annotations

import json

import pytest

from cratekit.core import config, convergence, state_files
from cratekit.core.cause import CratekitError
from cratekit.write import row_baseline
from tests.test_config import valid_data

GENRE = row_baseline.GENRE
VOCALS = row_baseline.VOCALS
Verdict = row_baseline.Verdict


@pytest.fixture
def cfg(tmp_path):
    return config.from_dict(valid_data(tmp_path / "library"))


@pytest.fixture
def usn(monkeypatch):
    """The database's local update count, set by the test."""
    held = {"usn": 10}

    def probe(db):
        del db
        return convergence.Fingerprint(schema_version=None, active_rows=1, local_usn=held["usn"])

    monkeypatch.setattr(row_baseline.convergence, "probe", probe)
    return held


def _write(cfg, payload) -> None:
    path = row_baseline.path_of(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload if isinstance(payload, str) else json.dumps(payload), encoding="utf-8")


def test_no_baseline_judges_no_row(cfg, usn):
    baseline = row_baseline.read(cfg, None)
    assert baseline.judge(GENRE, "1", "Deep House") is Verdict.UNJUDGED
    assert baseline.judge(VOCALS, "1", ("vox",)) is Verdict.UNJUDGED
    assert not row_baseline.path_of(cfg).exists()


def test_a_recorded_row_reads_the_same_until_it_changes(cfg, usn):
    row_baseline.record(cfg, None, GENRE, {"1": "Deep House"})
    row_baseline.record(cfg, None, VOCALS, {"1": ["vox", "male vox"], "2": []})
    baseline = row_baseline.read(cfg, None)
    assert baseline.judge(GENRE, "1", "Deep House") is Verdict.SAME
    assert baseline.judge(GENRE, "1", "Melodic House") is Verdict.HAND
    assert baseline.judge(GENRE, "1", "") is Verdict.HAND
    assert baseline.judge(VOCALS, "1", ("male vox", "vox")) is Verdict.SAME
    assert baseline.judge(VOCALS, "1", ("vox",)) is Verdict.HAND
    assert baseline.judge(VOCALS, "1", ()) is Verdict.HAND
    assert baseline.judge(VOCALS, "2", ()) is Verdict.SAME
    assert baseline.judge(VOCALS, "2", ("vox",)) is Verdict.HAND
    assert json.loads(row_baseline.path_of(cfg).read_text(encoding="utf-8"))[VOCALS] == {
        "1": ["male vox", "vox"], "2": []
    }
    assert baseline.judge(GENRE, "2", "Deep House") is Verdict.UNJUDGED


def test_a_later_record_keeps_every_other_row(cfg, usn):
    row_baseline.record(cfg, None, GENRE, {"1": "Deep House", "2": "Melodic House"})
    usn["usn"] = 12
    row_baseline.record(cfg, None, GENRE, {"2": "Progressive House"})
    recorded = row_baseline.read_recorded(cfg)
    assert dict(recorded.values[GENRE]) == {"1": "Deep House", "2": "Progressive House"}
    assert recorded.local_usn == 12


def test_a_database_that_went_backward_judges_no_row_and_its_next_record_starts_over(cfg, usn):
    row_baseline.record(cfg, None, GENRE, {"1": "Deep House", "2": "Melodic House"})
    usn["usn"] = 9
    baseline = row_baseline.read(cfg, None)
    assert baseline.went_backward
    assert baseline.judge(GENRE, "1", "Progressive House") is Verdict.UNJUDGED
    assert baseline.judge(GENRE, "1", "Deep House") is Verdict.UNJUDGED
    row_baseline.record(cfg, None, GENRE, {"2": "Melodic House"})
    recorded = row_baseline.read(cfg, None)
    assert not recorded.went_backward and recorded.local_usn == 9
    assert dict(recorded.values[GENRE]) == {"2": "Melodic House"}


def test_a_database_moved_forward_still_judges(cfg, usn):
    row_baseline.record(cfg, None, GENRE, {"1": "Deep House"})
    usn["usn"] = 40
    assert row_baseline.read(cfg, None).judge(GENRE, "1", "Melodic House") is Verdict.HAND


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param("{not json", id="not-json"),
        pytest.param([], id="a-list"),
        pytest.param({"schema_version": 2, "local_usn": 1}, id="another-version"),
        pytest.param({"local_usn": 1}, id="no-version"),
        pytest.param({"schema_version": 1, "local_usn": "1"}, id="a-text-count"),
        pytest.param({"schema_version": 1, "local_usn": True}, id="a-boolean-count"),
        pytest.param({"schema_version": 1, "genre": []}, id="genre-not-a-mapping"),
        pytest.param({"schema_version": 1, "genre": {"1": 3}}, id="a-genre-not-text"),
        pytest.param({"schema_version": 1, "vocals": {"1": "vox"}}, id="vocals-not-a-list"),
        pytest.param({"schema_version": 1, "vocals": {"1": [1]}}, id="vocals-not-text"),
        pytest.param({"schema_version": 1, "vocals": {"1": ["vox", "male vox"]}}, id="unsorted"),
        pytest.param({"schema_version": 1, "vocals": {"1": ["vox", "vox"]}}, id="repeated"),
    ],
)
def test_an_unreadable_baseline_refuses_and_is_never_read_as_empty(cfg, usn, payload):
    _write(cfg, payload)
    with pytest.raises(CratekitError) as raised:
        row_baseline.read(cfg, None)
    assert raised.value.cause.reason == row_baseline.UNREADABLE
    assert str(row_baseline.path_of(cfg)) in raised.value.cause.message
    with pytest.raises(CratekitError):
        row_baseline.record(cfg, None, GENRE, {"1": "Deep House"})


def test_a_field_it_does_not_keep_is_refused(cfg, usn):
    with pytest.raises(ValueError, match="not a baseline field"):
        row_baseline.record(cfg, None, "energy", {"1": 3})


def test_the_baseline_is_coupled_with_the_database_and_travels_with_a_fork():
    entry = state_files.state_file(row_baseline.STATE_KEY)
    assert entry.snapshot is state_files.SnapshotRole.COUPLED
    assert entry.rollback_effects == (state_files.RollbackEffect.NONE,)
    assert entry.fork is state_files.ForkAnswer.TRAVELS
    lock = state_files.state_file(row_baseline.LOCK_KEY)
    assert lock.snapshot is state_files.SnapshotRole.NEVER_RESTORED


def test_assert_readable_refuses_before_a_write_and_passes_a_missing_file(cfg, usn):
    row_baseline.assert_readable(cfg)
    _write(cfg, "{")
    with pytest.raises(CratekitError):
        row_baseline.assert_readable(cfg)
