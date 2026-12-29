"""U1229: the unattended apply a batch asks for waits for the answers to stop.

The wait is the runner's alone. Its times are read off a clock the test moves,
so no test sleeps a minute; the applies are driven for real on U990's
disposable database, never the live library. D1 applies.
"""

from __future__ import annotations

import threading

import pytest

from cratekit.swipe import answers, auto_apply, serve_cli, status, store
from tests.test_genre_favorites import SOURCE
from tests.test_swipe_apply import _rows, _trashed
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_favourites import _live
from tests.test_swipe_approve import _approve, _shown, _status
from tests.test_swipe_auto_apply import _app, _history, _last, _pair, _ready, _send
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

QUIET, LIMIT = auto_apply.QUIET_SECONDS, auto_apply.LIMIT_SECONDS


@pytest.fixture(autouse=True)
def ended(monkeypatch):
    """Every runner a test makes is ended after it, so one that fails leaves no thread
    waiting on a clock nobody moves."""
    made = []
    begun = auto_apply.Runner.__post_init__
    monkeypatch.setattr(auto_apply.Runner, "__post_init__", lambda self: (begun(self), made.append(self))[0])
    yield
    for one in made:
        with one._lock:
            one.run, one._ending = (lambda _cfg: None), True
            one._lock.notify_all()


class _Waiting:
    """A runner whose clock the test moves, counting its runs."""

    def __init__(self, cfg, run=None) -> None:
        self.now = 1000.0
        self.ran = threading.Semaphore(0)
        self.runner = auto_apply.Runner(cfg, run or (lambda _cfg: self.ran.release()), clock=lambda: self.now)

    def later(self, seconds: float) -> None:
        with self.runner._lock:
            self.now += seconds
            self.runner._lock.notify_all()

    def starts(self) -> bool:
        return self.ran.acquire(timeout=10)

    def still(self) -> bool:
        """No run started, given time for one that would have."""
        return not self.ran.acquire(timeout=0.2)


@pytest.fixture
def waiting(cfg):
    return _Waiting(cfg)


def test_the_wait_is_a_minute_and_the_limit_five():
    assert (QUIET, LIMIT) == (60.0, 300.0)


def test_twenty_swipes_make_one_run_a_minute_after_the_last(waiting):
    for _ in range(20):
        waiting.runner.kick()
        waiting.later(5)
    # Five seconds of the minute have gone since the twentieth.
    waiting.later(QUIET - 6)
    assert waiting.still() and waiting.runner.waiting
    assert waiting.runner.starts_in() == 1
    waiting.later(1)
    assert waiting.starts()
    waiting.later(LIMIT)
    assert waiting.still() and waiting.runner.runs == 1
    assert waiting.runner.starts_in() is None


def test_swiping_that_never_pauses_runs_at_the_limit_and_waits_anew_after_it(waiting):
    swipes = int(LIMIT // 10)
    for number in range(swipes):
        waiting.runner.kick()
        waiting.later(10 if number < swipes - 1 else 9)
    assert waiting.still()
    waiting.later(1)
    assert waiting.starts()
    # The limit is counted from the first answer after the run, not the first ever.
    waiting.runner.kick()
    waiting.later(QUIET - 1)
    assert waiting.still()
    waiting.later(1)
    assert waiting.starts()


def test_a_batch_with_nothing_new_asks_for_a_run_and_puts_none_off(waiting):
    waiting.runner.kick()
    assert waiting.runner.starts_in() == QUIET
    waiting.later(QUIET - 10)
    waiting.runner.kick(new=False)
    waiting.later(10)
    assert waiting.starts()
    waiting.runner.kick(new=False)
    waiting.later(QUIET)
    assert waiting.starts()


def test_an_answer_that_comes_during_a_run_waits_its_own_minute_and_is_run_after(cfg):
    entered, release = threading.Semaphore(0), threading.Event()

    def run(_cfg):
        entered.release()
        assert release.wait(10)

    one = _Waiting(cfg, run)
    one.runner.kick()
    one.later(QUIET)
    assert entered.acquire(timeout=10)
    one.runner.kick()
    assert not one.runner.waiting and one.runner.busy
    release.set()
    assert not entered.acquire(timeout=0.2)
    assert one.runner.waiting
    one.later(QUIET)
    assert entered.acquire(timeout=10)
    one.runner.join(10)
    assert one.runner.runs == 2


def test_the_wait_holds_no_lock_and_a_stopping_service_ends_it(waiting):
    waiting.runner.kick()
    assert waiting.still()
    assert waiting.runner.guard.acquire(timeout=0)
    waiting.runner.guard.release()
    waiting.runner.join(10)
    assert waiting.starts() and not waiting.runner.busy
    # A request answered as the service stops: its run starts at once too.
    waiting.runner.kick()
    assert waiting.starts()


def test_only_a_batch_that_brings_an_answer_puts_the_run_off(tree, db, switched, tmp_path, offline):
    _ready(tree, db, switched)
    app = _app(switched)
    phone, token = _pair(app)
    asked = []
    app.runner.kick = lambda *, new=True: asked.append(new)
    _send(app, switched, phone, token, ("1", "like"))
    _send(app, switched, phone, token, ("1", "like"))
    _send(app, switched, phone, token, ("1", "like"), ("2", "like"))
    assert asked == [True, False, True]


# Driven through the service, for real


def test_every_answer_of_the_wait_is_in_the_one_run(tree, db, switched, tmp_path, offline):
    cfg = switched
    _ready(tree, db, cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    _send(app, cfg, phone, token, ("1", "dislike"))
    _send(app, cfg, phone, token, ("4", "favorite"), start=1)
    assert "1" in _rows(cfg) and _last(cfg) is None
    assert {why for _state, why in _history(app, token).values()} == {auto_apply.SOON}
    app.runner.join()
    assert app.runner.runs == 1
    assert "1" not in _rows(cfg) and "4" in _live(cfg, SOURCE)


def test_an_approve_in_the_wait_applies_at_once_and_the_run_after_applies_nothing_again(
        tree, db, switched, tmp_path, offline):
    cfg = switched
    _ready(tree, db, cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    _send(app, cfg, phone, token, ("1", "dislike"))
    reply = _approve(app, token, _shown(app, token)["digest"])
    assert reply.status == 200, reply.body
    # Applied while the run asked for still waits.
    assert app.runner.waiting and app.runner.runs == 0
    assert "1" not in _rows(cfg) and len(_trashed(tmp_path, cfg, "1")) == 1
    with store.open_store(cfg) as held:
        before = store.applied_by(held)
    assert {one.actor for one in before.values()} == {phone}
    app.runner.join()
    assert app.runner.runs == 1 and _last(cfg).outcome == auto_apply.NOTHING
    assert len(_trashed(tmp_path, cfg, "1")) == 1
    with store.open_store(cfg) as held:
        assert store.applied_by(held) == before


def test_a_service_that_dies_in_the_wait_loses_no_answer_and_applies_each_once(
        tree, db, switched, tmp_path, offline):
    cfg = switched
    _ready(tree, db, cfg)
    gone = _app(cfg)
    phone, token = _pair(gone)
    _send(gone, cfg, phone, token, ("1", "dislike"))
    # The process is killed: its run never comes.
    gone.runner.run = lambda _cfg: None
    gone.runner.join()
    app = _app(cfg)
    # Starting is no batch, so nothing runs; the answer still waits, and says so.
    assert not app.runner.busy
    assert _history(app, token)["1:dislike"] == (str(answers.State.WAITING), auto_apply.NEXT_SYNC)
    _send(app, cfg, phone, token, ("4", "favorite"), start=1)
    app.runner.join()
    assert app.runner.runs == 1
    assert "1" not in _rows(cfg) and len(_trashed(tmp_path, cfg, "1")) == 1 and "4" in _live(cfg, SOURCE)


def test_a_service_stopped_by_hand_in_the_wait_applies_before_it_ends(
        tree, db, switched, tmp_path, offline, monkeypatch):
    from types import SimpleNamespace

    from cratekit.cli import swipe_serve

    cfg = switched
    _ready(tree, db, cfg)

    def stopped(server):
        phone, token = _pair(server.app)
        _send(server.app, cfg, phone, token, ("1", "dislike"))

    monkeypatch.setattr(serve_cli, "run_until_stopped", stopped)
    serve_cli.serve(
        SimpleNamespace(args=SimpleNamespace(port=0), progress=None, envelope=lambda **data: data),
        wiring=swipe_serve.wiring())
    assert "1" not in _rows(cfg) and _last(cfg).outcome == auto_apply.APPLIED


@pytest.mark.parametrize(("last", "blocked"), [
    (auto_apply.PLAN, []), (auto_apply.REKORDBOX, []), (auto_apply.BACKUP, []),
    (None, [status.REKORDBOX_OPEN]), (auto_apply.REKORDBOX, [status.REKORDBOX_OPEN]),
])
def test_the_status_says_applying_in_the_wait_only_while_nothing_holds_the_answers(
        tree, db, switched, tmp_path, offline, monkeypatch, last, blocked):
    cfg = switched
    _ready(tree, db, cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    entered, release = threading.Event(), threading.Event()
    app.runner.run = lambda _cfg: (entered.set(), release.wait(10))
    _send(app, cfg, phone, token, ("1", "dislike"))
    free = _status(app, token)
    assert (free["reason"], free["blockers"], free["applying"]) == (status.NONE, [], True)
    if last is not None:
        with store.open_store(cfg) as held:
            store.record_run(held, store.UnattendedRun(outcome=auto_apply.WAITED, reason=last))
    monkeypatch.setattr(status, "blockers", lambda _cfg, **_: [{"code": one, "known": True} for one in blocked])
    # The phone says what holds the answers, and offers its Approve, only where this is false.
    held_back = _status(app, token)
    assert held_back["applying"] is False and 0 < held_back["starts_in"] <= QUIET
    stopping = threading.Thread(target=app.runner.join)
    stopping.start()
    assert entered.wait(10)
    under_way = _status(app, token)
    assert (under_way["applying"], under_way["starts_in"]) == (True, None)
    assert auto_apply.SOON not in {why for _state, why in _history(app, token).values()}
    release.set()
    stopping.join(10)
    assert _status(app, token)["applying"] is False
