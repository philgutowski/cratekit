"""R-2140: a rebind refuses while the library has account work still open.

A job approved against the bound account, a favourites sweep queued and not yet
driven, would bind the next login's account and run on it, so ``crate account
rebind`` names it before its question and keeps the record until the job is
finished or cancelled. Driven through the dispatcher, against the real job
queue under the isolated state root.
"""

from __future__ import annotations

import json

import pytest

from cratekit.acquire import account_binding
from cratekit.cli import handlers
from cratekit.cli.verbs import account as account_verb
from cratekit.core import jobs
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import Remedy
from tests.test_account_binding import (
    MINE,
    _drive,
    _rebind_through_the_gate,
    bind,
    recorded,
)
from tests.test_account_binding import cfg as cfg  # noqa: F401  (a fixture)
from tests.test_account_binding import saved as saved  # noqa: F401  (a fixture)
from tests.test_jobs import _throttled

SWEEP = "sync.favorites"


def queue(cfg, handler_key: str = SWEEP, *, library: str | None = None) -> jobs.Job:
    """Queue one job for ``cfg``'s library, or name another library's volume on it."""
    with jobs.open_store(jobs.queue_path(cfg)) as store:
        job = jobs.enqueue(store, handler_key=handler_key, payload={}, cfg=cfg, item_ids=("a",))
        if library is not None:
            with store.immediate() as conn:
                conn.execute("UPDATE jobs SET library_id = ? WHERE job_id = ?", (library, job.job_id))
        return jobs.get(store, job.job_id)


@pytest.fixture
def at_a_terminal(monkeypatch):
    from cratekit.core import session

    monkeypatch.setattr(session, "has_controlling_terminal", lambda: True)


def refused(saved) -> dict:
    code, envelope = _drive(["account", "rebind"])
    assert code != 0, envelope
    assert envelope["cause"]["reason"] == "provider-account-rebind-held"
    assert recorded(saved)["account"] == MINE
    return envelope["cause"]


# ── Through the verb ────────────────────────────────────────────────────────


def test_a_queued_hearts_sweep_refuses_the_rebind_and_names_it(saved, at_a_terminal):
    bind(saved, MINE)
    job = queue(saved)

    cause = refused(saved)

    assert cause["detail"]["jobs"] == [f"job {job.job_id} ({SWEEP}, queued)"]
    assert job.job_id in cause["message"]
    assert any("crate job cancel" in step for step in cause["remediation"]["steps"])


def test_the_refusal_comes_before_the_question(saved, monkeypatch):
    from cratekit.core import session

    monkeypatch.setattr(session, "has_controlling_terminal", lambda: False)
    bind(saved, MINE)
    queue(saved)

    refused(saved)


def end(cfg, job: jobs.Job, ending: str) -> None:
    with jobs.open_store(jobs.queue_path(cfg)) as store:
        if ending == "cancelled":
            jobs.cancel(store, job.job_id)
        elif ending == "failed, retryably":
            jobs.transition(store, job.job_id, jobs.JobState.FAILED, cause=_throttled())
        elif ending == "failed, for good":
            jobs.transition(store, job.job_id, jobs.JobState.FAILED, cause=_for_good())
        else:
            jobs.transition(store, job.job_id, jobs.JobState(ending))


def _for_good():
    return refuse("internal-error", "gone for good", remedy=Remedy.REPORT_DEFECT).cause


def cause_of(cfg, job: jobs.Job):
    with jobs.open_store(jobs.queue_path(cfg)) as store:
        return jobs.get(store, job.job_id).cause


@pytest.mark.parametrize("ending", ["succeeded", "cancelled", "failed, retryably"])
def test_once_the_sweep_has_ended_the_rebind_goes_through_the_gate(saved, at_a_terminal, ending):
    bind(saved, MINE)
    job = queue(saved)
    end(saved, job, ending)

    code, envelope = _rebind_through_the_gate("rebind")

    assert code == 0, envelope
    assert envelope["data"]["summary"]["released"]["account"] == MINE
    assert recorded(saved) is None


@pytest.mark.parametrize("ending", ["cancelled", "failed, retryably"])
def test_the_rebind_retires_closed_account_work_so_no_resume_runs_it_on_the_next_account(
    saved, at_a_terminal, ending
):
    bind(saved, MINE)
    job = queue(saved)
    end(saved, job, ending)

    code, envelope = _rebind_through_the_gate("rebind")
    assert code == 0, envelope

    cause = cause_of(saved, job)
    assert cause.reason == account_verb.RETIRED and not cause.retryable
    assert MINE in cause.message
    code, resumed = _drive(["job", "resume", job.job_id])
    assert code != 0
    assert resumed["cause"]["reason"] == "job-not-retryable"
    with jobs.open_store(jobs.queue_path(saved)) as store:
        assert not jobs.get(store, job.job_id).is_open()


@pytest.mark.parametrize("bound", [True, False])
def test_the_answer_reports_what_it_retired(saved, at_a_terminal, bound):
    if bound:
        bind(saved, MINE)
    job = queue(saved)
    end(saved, job, "cancelled")
    named = f"job {job.job_id} ({SWEEP}, cancelled)"

    code, envelope = _rebind_through_the_gate("rebind")

    assert code == 0, envelope
    assert envelope["data"]["summary"]["retired"] == [named]
    assert envelope["outcome"] == "ok"
    (check,) = [one for one in envelope["data"]["checks"] if one["key"] == "account.work"]
    assert named in check["detail"]
    assert cause_of(saved, job).reason == account_verb.RETIRED


def test_an_unbound_library_with_nothing_to_retire_is_still_a_no_op(saved, at_a_terminal):
    code, envelope = _rebind_through_the_gate("rebind")

    assert code == 0, envelope
    assert envelope["outcome"] == "no_op"
    assert envelope["data"]["summary"]["retired"] == []


def test_the_question_shows_the_work_it_retires(saved, at_a_terminal):
    bind(saved, MINE)
    job = queue(saved)
    end(saved, job, "cancelled")

    code, asked = _drive(["account", "rebind"])

    assert asked["cause"]["detail"]["shown"]["retiring"] == [
        f"job {job.job_id} ({SWEEP}, cancelled)"
    ]


def test_an_abort_retires_nothing(saved, at_a_terminal):
    bind(saved, MINE)
    job = queue(saved)
    end(saved, job, "cancelled")

    before = cause_of(saved, job)

    _rebind_through_the_gate("abort")

    assert cause_of(saved, job) == before and before.retryable


@pytest.mark.parametrize("what", ["off the account", "another library", "failed, for good"])
def test_only_this_librarys_resumable_account_work_is_retired(saved, at_a_terminal, what):
    bind(saved, MINE)
    if what == "off the account":
        job = queue(saved, "analyze.run")
        end(saved, job, "cancelled")
    elif what == "another library":
        job = queue(saved, library="ANOTHER-VOLUME")
        end(saved, job, "cancelled")
    else:
        job = queue(saved)
        end(saved, job, "failed, for good")
    before = cause_of(saved, job)

    code, envelope = _rebind_through_the_gate("rebind")

    assert code == 0, envelope
    assert cause_of(saved, job) == before


def test_work_queued_while_the_question_waited_refuses_the_answer(saved, at_a_terminal):
    bind(saved, MINE)
    code, asked = _drive(["account", "rebind"])
    run = asked["run_id"]
    answered, _ = _drive(
        ["run", "decide", run, "account.rebind.confirm", "rebind", "--actor", "a-person"]
    )
    assert answered == 0
    queue(saved)

    code, envelope = _drive(["--run", run, "account", "rebind"])

    assert code != 0, envelope
    assert envelope["cause"]["reason"] == "provider-account-rebind-held"
    assert recorded(saved)["account"] == MINE


def test_queued_work_holds_even_an_adopted_binding(saved, at_a_terminal):
    place = account_binding.where(saved)
    place.record.parent.mkdir(parents=True, exist_ok=True)
    place.record.write_text(json.dumps({
        "version": 1, "provider": "tidal", "account": MINE,
        "bound_at": "2026-11-30T00:00:00+00:00", "adopted": ["playlist_pairs"],
    }))
    assert account_binding.read(place.record).adopted
    queue(saved)

    assert refused(saved)["detail"]["jobs"]


@pytest.mark.parametrize("how", ["not a database", "a file where its folder belongs"])
def test_a_queue_that_cannot_be_read_holds_the_binding(saved, at_a_terminal, how):
    bind(saved, MINE)
    path = jobs.queue_path(saved)
    if how == "not a database":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"not a database, but not absent either")
    else:
        path.parent.parent.mkdir(parents=True, exist_ok=True)
        path.parent.write_bytes(b"a file, not the queue's folder")

    cause = refused(saved)

    assert cause["detail"]["jobs"] == [account_verb.QUEUE_UNREADABLE]
    assert not any("crate job" in step for step in cause["remediation"]["steps"])


def test_an_unbound_library_is_not_told_its_work_was_approved_for_a_binding(saved, at_a_terminal):
    queue(saved)

    code, envelope = _drive(["account", "rebind"])

    assert envelope["cause"]["reason"] == "provider-account-rebind-held"
    assert "the account it was used with" in envelope["cause"]["message"]
    assert "bound to" not in envelope["cause"]["message"]


# ── Which jobs are account work ─────────────────────────────────────────────


OPEN_STATES = sorted(str(one) for one in set(jobs.JobState) - jobs.TERMINAL_STATES)

#: Every bound worker that may open the account: its module imports an account,
#: catalogue or download path, checked by hand when the declaration was written.
ACCOUNT_WORKERS = {
    "acquire.download", "acquire.fallback-fetch", "acquire.bandcamp-fetch", "export.playlist",
    "intake.playlist", "intake.set", "label.import", "label.judge", "sync.favorites",
    "sync.labels", "tag.folder",
}


@pytest.mark.parametrize("state", OPEN_STATES)
def test_every_open_state_is_account_work(cfg, state):
    job = queue(cfg)
    with jobs.open_store(jobs.queue_path(cfg)) as store:
        if state == "blocked":
            jobs.block(store, job.job_id, _throttled())
        elif state != "queued":
            jobs.transition(store, job.job_id, jobs.JobState(state))

    assert account_verb.account_jobs(cfg) == (f"job {job.job_id} ({SWEEP}, {state})",)


@pytest.mark.parametrize("key", sorted(ACCOUNT_WORKERS))
def test_each_account_worker_is_account_work(cfg, key):
    job = queue(cfg, key)

    assert account_verb.account_jobs(cfg) == (f"job {job.job_id} ({key}, queued)",)


def test_a_kind_this_build_does_not_know_is_counted_as_account_work(cfg):
    queue(cfg, "sync.something-later")

    assert len(account_verb.account_jobs(cfg)) == 1


def test_a_job_that_never_opens_the_account_is_not_account_work(cfg):
    queue(cfg, "analyze.run")

    assert account_verb.account_jobs(cfg) == ()


def test_another_librarys_open_job_is_not_this_librarys_work(cfg):
    queue(cfg, library="ANOTHER-VOLUME")

    assert account_verb.account_jobs(cfg) == ()


def test_a_queue_that_was_never_made_is_no_work_and_is_not_made(cfg):
    assert account_verb.account_jobs(cfg) == ()
    assert not jobs.queue_path(cfg).exists()


def test_every_kind_declared_off_the_account_is_a_bound_worker():
    assert account_verb.OFF_ACCOUNT_JOBS <= set(handlers.HANDLERS)


def test_every_bound_worker_is_declared_one_way_or_the_other():
    """A new worker fails here until it is declared on or off the account (R-2140)."""
    assert not ACCOUNT_WORKERS & account_verb.OFF_ACCOUNT_JOBS
    assert ACCOUNT_WORKERS | account_verb.OFF_ACCOUNT_JOBS == set(handlers.HANDLERS)
