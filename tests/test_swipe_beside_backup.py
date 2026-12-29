"""U1237: a phone's answers wait out a backup of the database, and are neither lost nor applied twice.

Driven on the swipe's disposable database, with the lock a backup holds held here.
D1 applies.
"""

from __future__ import annotations

import contextlib
import json
import threading

import pytest

from cratekit import cli
from cratekit.cli import swipe_serve
from cratekit.core import config, session
from cratekit.core.backup_lock import RUNNING, STATE_KEY
from cratekit.core.cause import CratekitError
from cratekit.modules.tools import backup_alone
from cratekit.swipe import answers, approve, auto_apply, service, status, store
from tests.test_genre_favorites import SOURCE
from tests.test_swipe_apply import _database, _rows, _states, _trashed
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_favourites import _live
from tests.test_swipe_apply_wait import _Waiting
from tests.test_swipe_apply_wait import ended as ended  # noqa: PLC0414
from tests.test_swipe_auto_apply import (
    _app,
    _history,
    _last,
    _once,
    _pair,
    _ready,
    _send,
)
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

WAITING = str(answers.State.WAITING)
HELD_OFF = store.UnattendedRun(outcome=auto_apply.WAITED, reason=auto_apply.BACKING_UP)


@contextlib.contextmanager
def _backup(cfg):
    with backup_alone.held(cfg, job_id="job-9"):
        yield


def _approve(app, token: str) -> service.Response:
    head = {"Authorization": f"Bearer {token}"}
    shown = app.handle("GET", f"{service.PREFIX}/approval", head).json()
    return app.handle("POST", f"{service.PREFIX}/approve", head,
                      json.dumps({"digest": shown["digest"], "by_hand": True}).encode())


def test_answers_sent_during_a_backup_wait_and_the_run_after_it_applies_each_once(
        tree, db, switched, tmp_path, offline):
    cfg = switched
    _ready(tree, db, cfg)
    before = _database(cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    with _backup(cfg):
        _send(app, cfg, phone, token, ("1", "dislike"), ("4", "favorite"))
        app.runner.join()
        last = _last(cfg)
        assert (last.outcome, last.reason, last.run_id) == (
            auto_apply.WAITED, auto_apply.BACKING_UP, ""), last
        assert "job-9" in last.message
        assert _database(cfg) == before
        assert {state for state, _ in _states(cfg).values()} == {WAITING}
        assert set(_history(app, token).values()) == {
            (WAITING, auto_apply.SAID[auto_apply.BACKING_UP])}
        # Said as waiting on the Mac, never as applying while the run asked for again waits.
        head = {"Authorization": f"Bearer {token}"}
        assert app.handle("GET", f"{service.PREFIX}/status", head).json()["reason"] == status.NEEDS_PERSON
    assert _once(cfg).outcome == auto_apply.APPLIED
    assert "1" not in _rows(cfg) and len(_trashed(tmp_path, cfg, "1")) == 1
    assert "4" in _live(cfg, SOURCE)
    after = _database(cfg)
    assert _once(cfg).outcome == auto_apply.NOTHING
    assert _database(cfg) == after


def test_a_backup_that_starts_after_the_rehearsal_is_met_at_the_write_and_loses_no_answer(
        tree, db, switched, tmp_path, offline, monkeypatch):
    cfg = switched
    _ready(tree, db, cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    app.runner.run = lambda _cfg: None
    _send(app, cfg, phone, token, ("1", "dislike"))
    app.runner.join()
    before = _database(cfg)
    held = contextlib.ExitStack()
    real = auto_apply._removals

    def begins(asked, digest):
        # The run is at its gate, planned and rehearsed; its answer comes next.
        held.enter_context(_backup(cfg))
        return real(asked, digest)

    monkeypatch.setattr(auto_apply, "_removals", begins)
    with held:
        found = _once(cfg)
        assert (found.outcome, found.reason) == (auto_apply.WAITED, auto_apply.BACKING_UP), found
        assert _database(cfg) == before
    monkeypatch.setattr(auto_apply, "_removals", real)
    assert _once(cfg).outcome == auto_apply.APPLIED
    assert "1" not in _rows(cfg) and len(_trashed(tmp_path, cfg, "1")) == 1


# The service asks again


def _held_off(cfg, times: int):
    """A runner whose run a backup holds off ``times`` times, then applies."""
    left = [times]

    def run(_cfg):
        found.ran.release()
        left[0] -= 1
        return HELD_OFF if left[0] >= 0 else store.UnattendedRun(outcome=auto_apply.APPLIED)

    found = _Waiting(cfg, run)
    return found


def _settled(found) -> None:
    """The run just counted has ended, so what it asked for is asked."""
    for _ in range(500):
        with found.runner._lock:
            if not found.runner._running:
                return
        threading.Event().wait(0.01)
    pytest.fail("the run never ended")


def test_a_run_a_backup_held_off_is_asked_for_again_a_minute_later_until_it_applies(cfg):
    found = _held_off(cfg, 2)
    found.runner.kick()
    for _ in range(3):
        assert found.still()
        found.later(auto_apply.QUIET_SECONDS)
        assert found.starts()
        _settled(found)
    found.later(auto_apply.LIMIT_SECONDS)
    assert found.still() and found.runner.runs == 3 and not found.runner.busy


def test_the_runs_asked_for_again_are_bounded_and_the_next_batch_starts_the_count_anew(cfg, monkeypatch):
    monkeypatch.setattr(auto_apply, "BACKUP_TRIES", 2)
    found = _held_off(cfg, 100)
    for _ in range(2):
        found.runner.kick()
        for _ in range(3):
            found.later(auto_apply.QUIET_SECONDS)
            assert found.starts()
            _settled(found)
        found.later(auto_apply.LIMIT_SECONDS)
        assert found.still() and not found.runner.busy


@pytest.mark.parametrize("reason", [auto_apply.REKORDBOX, auto_apply.PLAN, auto_apply.OVER_LIMIT])
def test_no_other_wait_is_asked_for_again(cfg, reason):
    found = _Waiting(cfg, lambda _cfg: (
        found.ran.release(), store.UnattendedRun(outcome=auto_apply.WAITED, reason=reason))[1])
    found.runner.kick()
    found.later(auto_apply.QUIET_SECONDS)
    assert found.starts()
    _settled(found)
    found.later(auto_apply.LIMIT_SECONDS)
    assert found.still() and not found.runner.busy


def test_a_service_told_to_stop_asks_for_no_more(cfg):
    found = _held_off(cfg, 100)
    found.runner.kick()
    found.runner.join()
    assert found.runner.runs == 1 and not found.runner.busy


# A person's Approve


def test_an_approve_during_a_backup_writes_nothing_and_the_same_one_applies_after(
        tree, db, switched, tmp_path, offline):
    cfg = switched
    _ready(tree, db, cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    app.runner.run = lambda _cfg: None
    _send(app, cfg, phone, token, ("1", "dislike"))
    app.runner.join()
    app.runner._ending = False
    before = _database(cfg)
    with _backup(cfg):
        reply = _approve(app, token)
        assert reply.status == 409 and reply.json()["error"]["code"] == approve.WAITS
        assert "job-9" in reply.json()["error"]["message"]
        assert reply.json()["reason"] == status.NEEDS_PERSON
        assert _database(cfg) == before
        # What the service may apply with nobody at the gate is asked for on its own.
        assert app.runner.busy
        # Nothing is applying, and the phone still offers its Approve.
        read = app.handle("GET", f"{service.PREFIX}/status", {"Authorization": f"Bearer {token}"}).json()
        assert (read["applying"], read["reason"]) == (False, status.NEEDS_PERSON)
    assert _approve(app, token).status == 200
    assert "1" not in _rows(cfg) and len(_trashed(tmp_path, cfg, "1")) == 1


@pytest.mark.parametrize("ends", ["refused", "raised"])
def test_a_backup_runs_after_an_answer_whose_write_was_refused_or_failed(cfg, monkeypatch, ends):
    def driven(_line, **_):
        assert not _free(cfg), "a backup could start under the write"
        if ends == "raised":
            raise RuntimeError("the write failed")
        return "refused"

    monkeypatch.setattr(cli, "dispatch", driven)
    with contextlib.suppress(RuntimeError):
        swipe_serve.dispatch(["run", "decide", "r", "g", "apply"])
    assert _free(cfg)


def _free(cfg) -> bool:
    handle, had = config.lock_now(config.state_path(STATE_KEY, cfg))
    handle.close()
    return had


def test_an_answer_of_no_is_recorded_during_a_backup(cfg, monkeypatch):
    monkeypatch.setattr(cli, "dispatch", lambda line, **_: line)
    with _backup(cfg):
        no = ["run", "decide", "r", "g", "abort"]
        assert swipe_serve.dispatch(no) == no
        for line in (["swipe", "apply"], ["run", "decide", "r", "g", "apply"]):
            with pytest.raises(CratekitError) as refused:
                swipe_serve.dispatch(line)
            assert refused.value.cause.reason == RUNNING


def test_the_refusal_is_read_as_the_wait_it_is():
    assert auto_apply.classify(session.refuse(RUNNING, "held").cause) == auto_apply.BACKING_UP
