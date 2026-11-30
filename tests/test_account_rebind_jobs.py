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


@pytest.mark.parametrize("ending", ["succeeded", "cancelled"])
def test_once_the_sweep_has_ended_the_rebind_goes_through_the_gate(saved, at_a_terminal, ending):
    bind(saved, MINE)
    job = queue(saved)
    with jobs.open_store(jobs.queue_path(saved)) as store:
        if ending == "cancelled":
            jobs.cancel(store, job.job_id)
        else:
            jobs.transition(store, job.job_id, jobs.JobState.SUCCEEDED)

    code, envelope = _rebind_through_the_gate("rebind")

    assert code == 0, envelope
    assert envelope["data"]["summary"]["released"]["account"] == MINE
    assert recorded(saved) is None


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


def test_a_queue_that_cannot_be_read_holds_the_binding(saved, at_a_terminal):
    bind(saved, MINE)
    path = jobs.queue_path(saved)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not a database, but not absent either")

    assert refused(saved)["detail"]["jobs"] == [account_verb.QUEUE_UNREADABLE]


# ── Which jobs are account work ─────────────────────────────────────────────


@pytest.mark.parametrize("state", ["running", "blocked"])
def test_every_open_state_is_account_work(cfg, state):
    job = queue(cfg)
    with jobs.open_store(jobs.queue_path(cfg)) as store:
        if state == "blocked":
            jobs.block(store, job.job_id, _throttled())
        else:
            jobs.transition(store, job.job_id, jobs.JobState(state))

    assert account_verb.account_jobs(cfg) == (f"job {job.job_id} ({SWEEP}, {state})",)


@pytest.mark.parametrize(
    "key", ["export.playlist", "acquire.download", "label.import", "sync.labels", "intake.playlist"]
)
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


def test_no_worker_that_may_open_the_account_is_declared_off_it():
    """Each worker importing an account, catalogue or download path counts (R-2140)."""
    opens = {
        "acquire.download", "acquire.fallback-fetch", "acquire.bandcamp-fetch", "export.playlist",
        "intake.playlist", "intake.set", "label.import", "label.judge", "sync.favorites",
        "sync.labels", "tag.folder",
    }
    assert not opens & account_verb.OFF_ACCOUNT_JOBS
    assert opens | account_verb.OFF_ACCOUNT_JOBS == set(handlers.HANDLERS)
