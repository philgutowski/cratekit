"""``crate adopt move`` on the rehearsal rule, always rehearsed (U1178).

In ``adopt apply``'s shape (U1096): the gate shows the rule's three facts; an
apply with no equal rehearsal is refused before a job is queued, and again by
the worker on a job this verb queued, which carries the rule's key;
``--rehearse`` runs the approved moves on a copy through the worker's own
handles; a worker's apply that read back proves the verb; and a job queued
before the rule, with no key, is left as it was.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from cratekit.adopt import move_cli
from cratekit.core import config, jobs
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_scoped, rehearsal_verbs
from cratekit.write import trees
from tests.cli_drive import approve_and_queue, drive
from tests.test_adopt_move import (
    _MOVED,
    GATE,
    VERB,
    _no_jobs,
    _plan_of,
    _refused,
    _rows,
    _worker,
)
from tests.test_adopt_move import moved as moved  # noqa: PLC0414
from tests.test_adopt_workers import (  # noqa: F401
    _platform_seams,
    _reader_cache,
    _release_process_locks,
    _resume,
    library,
    machine,
    silence,
)

OK = int(ExitCode.OK)


def _live(cfg: config.Config) -> tuple:
    """The live database's bytes, the live library state folder, and the music folder."""
    music = Path(cfg.library.root) / "Music"
    listing = tuple(
        (one.name, one.stat().st_size, one.stat().st_mtime_ns) for one in sorted(music.iterdir())
    )
    digest = hashlib.sha256(Path(cfg.library.db_path).read_bytes()).hexdigest()
    return digest, rehearsal_scoped.state_listing(cfg), listing


def _answered(actor: str) -> tuple[int, dict]:
    code, refused = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    run_id = refused["run_id"]
    digest = refused["cause"]["detail"]["shown"]["digest"]
    decided, said = drive(
        ["run", "decide", run_id, GATE, "approve", "--actor", actor, "--expect-digest", digest]
    )
    assert decided == OK, said
    return drive(["--run", run_id, *VERB])


def test_the_gate_shows_what_the_plan_writes_the_requirement_and_the_verdict(moved):
    code, refused = drive(VERB)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    shown = refused["cause"]["detail"]["shown"]

    assert shown["plan writes"] == {"adds": 0, "changes": len(shown["items"])}
    assert "to what the library already holds" in shown["rehearsal requirement"]
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_NONE


def test_an_unrehearsed_apply_is_refused_before_a_job_is_queued_for_every_actor(moved):
    for actor in ("session", "app", "a-phone-id"):
        before = _rows(moved)
        code, out = _answered(actor)
        assert code != OK, out
        assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED
        assert out["cause"]["detail"]["actor"] == actor
        assert "crate adopt move --rehearse" in out["cause"]["message"]
        assert _no_jobs() and _rows(moved) == before


@pytest.mark.rehearsal_unproven
def test_a_rehearsal_moves_on_the_copy_and_nothing_live_then_the_job_runs_and_proves(moved):
    before, live = _rows(moved), _live(moved)

    code, out = drive([*VERB, "--rehearse"])

    assert code == OK, out
    facts = out["data"]["progress"]["rehearsal"]
    assert facts["verdict"] == "rehearsed" and facts["moved"] == len(_MOVED)
    assert facts["area removed"] is True
    assert facts["folders witnessed"] == 1 and facts["folders not found"] == []
    assert [one["code"] for one in out["warnings"]] == [move_cli.REHEARSED]
    assert _rows(moved) == before and _live(moved) == live
    assert not list(rehearsal.volume_root(moved).glob("*"))

    run_id, job_id = approve_and_queue(VERB, GATE)
    assert _plan_of(job_id)["digest"] == facts["plan_digest"]
    with jobs.open_store() as store:
        assert jobs.get(store, job_id).payload[move_cli.RULE_KEY] is True
    code, resumed = drive(_resume(job_id))
    assert code == OK, resumed
    assert _rows(moved) != before
    proven = rehearsal_rule.last_proven(move_cli.VERB.name)
    assert proven is not None and proven["run_id"] == run_id


def test_a_job_with_the_rules_key_and_no_equal_rehearsal_is_refused_by_the_worker(moved, monkeypatch):
    _run_id, job_id = approve_and_queue(VERB, GATE, rehearse=True)
    real = rehearsal_rule.fingerprint
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: real(sources) + "-changed")
    before = _rows(moved)
    handler, job, item = _worker(job_id)

    cause = _refused(lambda: handler(job, item, jobs.frozen_config(job)), "rehearsal-required")

    assert cause.detail["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_WRITES
    assert _rows(moved) == before


def _without_the_key(job_id: str):
    """The same job as a queue from before the rule holds it: no rule key at all."""
    import json

    with jobs.open_store() as store:
        job = jobs.get(store, job_id)
        payload = {key: value for key, value in job.payload.items() if key != move_cli.RULE_KEY}
        with store.immediate() as conn:
            conn.execute(
                "UPDATE jobs SET payload = ? WHERE job_id = ?", (json.dumps(payload), job_id)
            )
    return _worker(job_id)


@pytest.mark.rehearsal_unproven
def test_a_job_queued_before_the_rule_with_no_key_is_left_as_it_was(moved, monkeypatch):
    _run_id, job_id = approve_and_queue(VERB, GATE, rehearse=True)
    # Other write code, so a job holding the key would be refused.
    real = rehearsal_rule.fingerprint
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: real(sources) + "-changed")
    handler, job, item = _without_the_key(job_id)
    assert move_cli.RULE_KEY not in job.payload
    before = _rows(moved)

    handler(job, item, jobs.frozen_config(job))

    assert _rows(moved) != before
    assert rehearsal_rule.last_proven(move_cli.VERB.name) is None


def test_a_rehearsal_that_fails_keeps_and_names_its_area_and_the_gate_stays_refused(
    moved, monkeypatch
):
    live = _live(moved)

    def broken(*_args, **_kwargs):
        raise RuntimeError("a move that broke on the copy")

    real = move_cli._write
    monkeypatch.setattr(move_cli, "_write", broken)
    code, out = drive([*VERB, "--rehearse"])
    monkeypatch.setattr(move_cli, "_write", real)

    assert code != OK, out
    kept = out["cause"]["detail"]["rehearsal_area"]
    assert kept and all(Path(one).exists() for one in kept)
    assert "kept at" in out["cause"]["message"]
    assert _live(moved) == live
    code, again = _answered("session")
    assert again["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED and _no_jobs()


def test_every_move_is_a_change_in_words():
    rows = [
        {"content_id": "c1", "bucket": "house", "remove": ["low"], "target": "high"},
        {
            "content_id": "c2", "bucket": "house", "remove": ["mid", "low"], "target": "peak",
            "target_bucket": "techno",
        },
    ]
    classified = move_cli.classify(rows)
    assert (classified.adds, classified.changes) == (0, 2)
    assert classified.changed == (
        "moves c1 from house low to house high",
        "moves c2 from house mid, low to techno peak",
    )


def _rehearsal_that_also(monkeypatch, stray) -> dict:
    """A rehearsal whose moves on the copy also do ``stray`` to something live."""
    real = move_cli._write

    def stepping_out(*args, **kwargs):
        stray()
        return real(*args, **kwargs)

    monkeypatch.setattr(move_cli, "_write", stepping_out)
    code, out = drive([*VERB, "--rehearse"])
    monkeypatch.setattr(move_cli, "_write", real)
    assert code != OK, out
    return out


def test_a_rehearsal_that_writes_the_live_library_state_is_refused_as_a_defect(moved, monkeypatch):
    stray = config.library_state_dir(moved) / "stray.json"

    out = _rehearsal_that_also(monkeypatch, lambda: stray.write_text("{}"))

    assert out["cause"]["reason"] == "internal-error"
    assert "live library state" in out["cause"]["message"] and "stray.json" in out["cause"]["message"]


def test_a_rehearsal_that_touches_a_moved_tracks_music_file_is_refused_as_a_defect(
    moved, monkeypatch
):
    music = Path(moved.library.root) / "Music" / "m-med-reads-high.flac"
    assert music.is_file()

    out = _rehearsal_that_also(monkeypatch, lambda: os.utime(music, ns=(1, 1)))

    assert out["cause"]["reason"] == "internal-error"
    assert f"the live folder {music.parent}" in out["cause"]["message"]


def test_moves_that_do_not_finish_on_the_copy_refuse_the_rehearsal_and_record_none(
    moved, monkeypatch
):
    def nothing(cfg, tree_id, moves):
        return trees.MoveReport(tree_id=tree_id, root_id="")

    monkeypatch.setattr(move_cli, "_write", nothing)
    code, out = drive([*VERB, "--rehearse"])

    assert code != OK and out["cause"]["reason"] == "adopt-entries-failed", out
    assert "did not finish on the copy" in out["cause"]["message"]
    assert not list(rehearsal.local_root().glob("*.json"))


@pytest.mark.rehearsal_unproven
def test_a_job_whose_moves_did_not_all_finish_proves_nothing(moved, monkeypatch):
    _run_id, job_id = approve_and_queue(VERB, GATE, rehearse=True)
    real = move_cli.read_back

    def one_left(*args, **kwargs):
        found = real(*args, **kwargs)
        first = found["moved"][0]
        return {**found, "moved": found["moved"][1:], "untouched": [*found["untouched"], first]}

    monkeypatch.setattr(move_cli, "read_back", one_left)
    handler, job, item = _worker(job_id)

    _refused(lambda: handler(job, item, jobs.frozen_config(job)), "adopt-entries-failed")

    assert rehearsal_rule.last_proven(move_cli.VERB.name) is None


def test_a_keyed_job_resumed_under_a_new_run_shows_the_rules_facts_on_its_gate(moved):
    _run, job_id = approve_and_queue(VERB, GATE, rehearse=True)
    argv = _resume(job_id)
    fresh = argv[argv.index("--run") + 2 :] if "--run" in argv else argv

    code, refused = drive(fresh)

    assert code == int(ExitCode.DECISION_REQUIRED), refused
    shown = refused["cause"]["detail"]["shown"]
    assert shown["plan writes"]["changes"] >= 1
    assert "rehearsal requirement" in shown
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_EQUAL


def test_a_rehearsal_with_no_backup_acknowledgment_is_refused_before_any_copy(moved):
    from cratekit.core import session

    session.ack_path(moved).unlink()
    root = rehearsal.local_root()
    before = sorted(root.glob("*")) if root.exists() else []

    code, out = drive([*VERB, "--rehearse"])

    assert code != OK, out
    assert out["cause"]["reason"] == "backup-acknowledgment-missing", out
    assert (sorted(root.glob("*")) if root.exists() else []) == before
