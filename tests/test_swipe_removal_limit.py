"""U1235: a plan that removes more tracks than the limit waits for a person when nobody is at the gate.

``swipe.auto_apply_max_removals`` holds every way into the apply that no person started: a
phone's batch, the menu bar app's run when rekordbox quits, a phone's automatic Approve, and
any of them carried on. The count is the plan's, read at the gate over the digest the answer
would bind. A tapped Approve and an answer in the app's gate window have no limit. Driven on
U990's disposable database, never the live library. D1 applies.
"""

from __future__ import annotations

import dataclasses
import json
import sqlite3
from contextlib import closing

import pytest

from cratekit.cli import gates, swipe_serve
from cratekit.core import config, config_validate, session
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, approve, auto_apply, plan, service, status, store
from cratekit.swipe import apply as engine
from tests.cli_drive import drive
from tests.test_genre_favorites import SOURCE
from tests.test_swipe_apply import _database, _file, _rows, _states
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_favourites import _live
from tests.test_swipe_approve import _pair as _paired
from tests.test_swipe_auto_apply import API, _app, _history, _last, _once, _pair, _ready, _send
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


def _set(monkeypatch, cfg, **swipe):
    """The configuration as every reader loads it from now on, its swipe settings changed."""
    turned = dataclasses.replace(cfg, swipe=dataclasses.replace(cfg.swipe, **swipe))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: turned)
    return turned


@pytest.fixture
def limited(switched, monkeypatch):
    """Applying on its own, and at most one removal with nobody at the gate."""
    return _set(monkeypatch, switched, auto_apply_max_removals=1)


def _served(tree, db, cfg, *rows: tuple):
    _ready(tree, db, cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    _batch(app, cfg, phone, token, *rows)
    return app, phone, token


def _batch(app, cfg, phone, token, *rows: tuple, start: int = 0) -> None:
    _send(app, cfg, phone, token, *rows, start=start)
    if app.runner is not None:
        app.runner.join()


def _held(cfg, removals: int | None, limit: int) -> store.UnattendedRun:
    """The last run, checked as one left over the limit."""
    last = _last(cfg)
    assert (last.outcome, last.reason) == (auto_apply.WAITED, auto_apply.OVER_LIMIT), last
    with store.open_store(cfg) as held:
        kept = held.conn.execute("SELECT removals, allowed FROM unattended_removals ORDER BY number DESC").fetchone()
    assert tuple(kept) == (removals, limit), last
    return last


def _at_gate() -> list[str]:
    return [one["run_id"] for one in swipe_serve.landings()[0] if one["gate"] == auto_apply.GATE]


def _untouched(cfg, before: bytes) -> None:
    assert _database(cfg) == before
    assert all(_file(cfg, row).exists() for row in ("1", "3"))
    assert {state for state, _reason in _states(cfg).values()} == {WAITING}


def _get(app, token: str, route: str) -> dict:
    reply = app.handle("GET", f"{API}/{route}", {"Authorization": f"Bearer {token}"})
    assert reply.status == 200, reply.body
    return reply.json()


def _approve(app, token: str, **said) -> service.Response:
    """An Approve of the plan the phone is shown now, ``by_hand`` only when given."""
    body = {"digest": _get(app, token, "approval")["digest"], **said}
    return app.handle("POST", f"{API}/approve", {"Authorization": f"Bearer {token}"}, json.dumps(body).encode())


def _more_rows(cfg, count: int) -> list[str]:
    """``count`` made up rows more in the library, each with its file on disk."""
    ids = [str(100 + number) for number in range(count)]
    for row in ids:
        _file(cfg, row).write_bytes(b"audio " + row.encode())
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.executemany(
            "INSERT INTO djmdContent (ID, Title, FolderPath, FileSize, rb_local_deleted, created_at, "
            "updated_at) VALUES (?, ?, ?, ?, 0, '2026-01-01', '2026-01-01')",
            [(row, f"track {row}", str(_file(cfg, row)), _file(cfg, row).stat().st_size) for row in ids],
        )
        conn.commit()
    return ids


# The setting


def test_the_limit_is_fifty_as_shipped_and_refused_unless_a_whole_number_from_zero():
    assert config.SwipeConfig().auto_apply_max_removals == 50
    for good in (0, 1, 50, 5000):
        assert config_validate._validate_swipe({"swipe": {"auto_apply_max_removals": good}}) == []
    for bad in (-1, 1.5, True, "50"):
        (problem,) = config_validate._validate_swipe({"swipe": {"auto_apply_max_removals": bad}})
        assert problem == f"swipe.auto_apply_max_removals must be a whole number, 0 or more, found {bad!r}."


# The count and the comparison


@pytest.mark.parametrize("count", [50, 51])
def test_fifty_removals_go_through_and_fifty_one_wait(tree, db, switched, tmp_path, offline, count):
    cfg = switched
    _ready(tree, db, cfg)
    rows = _more_rows(cfg, count)
    app = _app(cfg)
    phone, token = _pair(app)
    before = _database(cfg)
    _batch(app, cfg, phone, token, *((row, "dislike") for row in rows))
    if count == 50:
        assert _last(cfg).outcome == auto_apply.APPLIED, _last(cfg)
        assert not set(rows) & _rows(cfg)
        return
    last = _held(cfg, 51, 50)
    assert "would remove 51 tracks, over the limit of 50" in last.message
    _untouched(cfg, before)
    assert _at_gate() == [last.run_id]


def test_favourites_are_not_removals_so_one_removal_with_them_goes_through(tree, db, limited, tmp_path, offline):
    cfg = limited
    # Row 2 is disliked too and kept by a playlist of yours, so it is no removal either.
    _served(tree, db, cfg, ("1", "dislike"), ("2", "dislike"), ("4", "favorite"), ("5", "favorite"))
    assert _last(cfg).outcome == auto_apply.APPLIED, _last(cfg)
    assert "1" not in _rows(cfg) and {"2", "4", "5"} <= _rows(cfg)


def test_at_zero_every_removal_waits_and_favourites_alone_still_go_through(
    tree, db, switched, tmp_path, offline, monkeypatch
):
    cfg = _set(monkeypatch, switched, auto_apply_max_removals=0)
    app, phone, token = _served(tree, db, cfg, ("4", "favorite"))
    assert _last(cfg).outcome == auto_apply.APPLIED, _last(cfg)
    _batch(app, cfg, phone, token, ("1", "dislike"), start=5)
    _held(cfg, 1, 0)
    assert "1" in _rows(cfg) and _file(cfg, "1").exists()


def _asked(items, *, digest: str = "d", count: int | None = None, shown: object = None):
    class Asked:
        exit_code = ExitCode.DECISION_REQUIRED
        run_id = "r-asked"
        cause = refuse("decision-required", "a gate", detail={
            "gate": auto_apply.GATE,
            "shown": shown or {"digest": digest, "count": len(items) if count is None else count, "items": items},
        }).cause

    return Asked()


ONE = {"action": plan.OFFERED}
UNCOUNTED = {
    "another plan's digest": _asked([ONE], digest="another"),
    "a list cut short": _asked([ONE], count=2),
    "no list": _asked([], shown={"digest": "d", "count": 0}),
    "an item with no action": _asked([ONE, {}]),
    "an item that is no item": _asked([ONE, "track 1"]),
    "no plan shown": _asked([], shown="cut"),
}


@pytest.mark.parametrize("name", sorted(UNCOUNTED))
def test_a_count_that_cannot_be_read_waits_whatever_the_limit(switched, monkeypatch, name):
    cfg = _set(monkeypatch, switched, auto_apply_max_removals=5000)
    ran = []

    def run(argv):
        ran.append(list(argv))
        return UNCOUNTED[name]

    _once(cfg, dispatch=run, offered=lambda *_: "d")
    last = _held(cfg, None, 5000)
    assert "could not be read" in last.message
    assert ran == [list(auto_apply.VERB)], "the gate is never answered"


def test_a_row_a_stopped_pass_left_to_finish_counts_as_the_phone_counts_it(limited):
    asked = _asked([ONE, {"action": engine.FINISH}, {"action": plan.KEPT}, {"action": "favourite"}])
    _once(limited, dispatch=lambda _argv: asked, offered=lambda *_: "d")
    _held(limited, 2, 1)
    assert auto_apply.REMOVING == {plan.OFFERED, engine.FINISH}


# Each way in with nobody at the gate


def _by_a_batch(app, cfg, token):
    """The service's own run already ran on the batch."""


def _by_the_app_when_rekordbox_quits(app, cfg, token):
    code, out = drive(["swipe", "serve", "--apply-waiting"])
    assert code == int(ExitCode.OK), out
    assert out["data"]["summary"]["reason"] == auto_apply.OVER_LIMIT, out


def _by_an_automatic_approve(app, cfg, token):
    reply = _approve(app, token)
    assert (reply.status, reply.json()["error"]["code"]) == (409, "approval-over-limit"), reply.body
    message = reply.json()["error"]["message"]
    assert "would remove 2 tracks, over the limit of 1" in message and message.endswith(approve.TAPPED)


def _by_an_approve_that_says_it_was_not_tapped(app, cfg, token):
    for said in (False, "true", 1, None):
        reply = _approve(app, token, by_hand=said)
        assert (reply.status, reply.json()["error"]["code"]) == (409, "approval-over-limit"), reply.body


def _by_the_run_carried_on(app, cfg, token):
    (run_id,) = _at_gate()
    assert _once(cfg).run_id == run_id
    assert _at_gate() == [run_id], "one run waits, never one for each batch"


WAYS = {
    "a phone's batch": _by_a_batch,
    "the menu bar app": _by_the_app_when_rekordbox_quits,
    "an automatic Approve": _by_an_automatic_approve,
    "an Approve that is not a tap": _by_an_approve_that_says_it_was_not_tapped,
    "the waiting run carried on": _by_the_run_carried_on,
}


@pytest.mark.parametrize("name", sorted(WAYS))
def test_no_way_in_without_a_person_goes_over_the_limit(tree, db, limited, tmp_path, offline, name):
    cfg = limited
    _ready(tree, db, cfg)
    before = _database(cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    _batch(app, cfg, phone, token, ("1", "dislike"), ("3", "dislike"), ("4", "favorite"))
    WAYS[name](app, cfg, token)
    _held(cfg, 2, 1)
    _untouched(cfg, before)
    assert "4" not in _live(cfg, SOURCE), "the favourites of a waiting plan wait with it"
    assert session.records(cfg) == ()


def test_with_applying_on_its_own_off_an_automatic_approve_is_held_and_starts_no_run(
    tree, db, limited, tmp_path, offline, monkeypatch
):
    cfg = _set(monkeypatch, limited, auto_apply=False)
    app, _phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    before = _database(cfg)
    assert _approve(app, token).status == 409
    _held(cfg, 2, 1)
    _untouched(cfg, before)
    assert _at_gate() == [] and session.read_acknowledgment(cfg) is None
    assert _get(app, token, "status")["over_limit"] == {"remove": 2, "limit": 1}


def test_a_dislike_that_arrives_after_the_count_is_never_removed_under_that_answer(
    tree, db, limited, tmp_path, offline
):
    cfg = limited
    real = swipe_serve.dispatch
    app, phone, token = _served(tree, db, _off(cfg), ("1", "dislike"))
    before = _database(cfg)

    def one_more_before_the_answer(argv):
        if list(argv[:2]) == ["run", "decide"]:
            _send(app, cfg, phone, token, ("3", "dislike"), start=5)
        return real(argv)

    found = _once(cfg, dispatch=one_more_before_the_answer)
    assert found.outcome == auto_apply.WAITED, found
    _untouched(cfg, before)
    # The next run counts both.
    assert _once(cfg).reason == auto_apply.OVER_LIMIT
    _untouched(cfg, before)


def _off(cfg):
    """The settings a service that starts no run of its own is given."""
    return dataclasses.replace(cfg, swipe=dataclasses.replace(cfg.swipe, auto_apply=False))


# A person


def test_a_tapped_approve_has_no_limit_and_closes_the_run_that_waited(tree, db, limited, tmp_path, offline):
    cfg = limited
    app, phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    (waited,) = _at_gate()
    reply = _approve(app, token, by_hand=True)
    assert (reply.status, reply.json()["outcome"]) == (200, auto_apply.APPLIED), reply.body
    assert not {"1", "3"} & _rows(cfg)
    assert _last(cfg).outcome == auto_apply.APPLIED
    # The run left over the limit offers nothing more, answered no by the same phone.
    assert _at_gate() == []
    answered = gates.load(waited).decisions[auto_apply.GATE]
    assert (answered.option, answered.actor) == ("abort", phone)


def test_a_run_that_cannot_be_closed_never_turns_an_applied_approve_into_a_failure(
    tree, db, limited, tmp_path, offline, monkeypatch, capsys
):
    cfg = limited
    app, _phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))

    def unread(*_args, **_kwargs):
        raise OSError("the run records could not be read")

    monkeypatch.setattr(auto_apply, "_held", unread)
    reply = _approve(app, token, by_hand=True)
    assert (reply.status, reply.json()["outcome"]) == (200, auto_apply.APPLIED), reply.body
    assert not {"1", "3"} & _rows(cfg)
    assert "a waiting run was not closed" in capsys.readouterr().err


def test_a_person_answers_the_waiting_run_in_the_apps_gate_window(tree, db, limited, tmp_path, offline):
    cfg = limited
    app, _phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    (run_id,) = _at_gate()
    code, out = drive(["run", "decide", run_id, auto_apply.GATE, "apply", "--actor", session.APP_ACTOR,
                       "--expect-digest", gates.load(run_id).offers[auto_apply.GATE], "--continue"])
    assert code == int(ExitCode.OK), out
    assert not {"1", "3"} & _rows(cfg)
    # What the last run waited on is past, though an answer of another kind still waits.
    _send(app, cfg, _phone, token, ("5", "vocals", "yes"), start=7)
    app.runner.join()
    assert status.read(cfg)["over_limit"] is None


def test_a_held_run_and_a_run_waiting_for_the_swiping_to_stop_never_hide_each_other(
        tree, db, limited, tmp_path, offline):
    cfg = limited
    _app_before, phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    held = _held(cfg, 2, 1)
    app = _app(cfg)
    try:
        # Held, and one more swipe's run waits its minute (U1229): the hold is what is said.
        _send(app, cfg, phone, token, ("5", "vocals", "yes"), start=5)
        assert app.runner.waiting
        said = _get(app, token, "status")
        assert (said["reason"], said["over_limit"], said["applying"]) == (
            status.NEEDS_PERSON, {"remove": 2, "limit": 1}, False)
        assert said["starts_in"], "the phone reads again when the waiting run starts"
        told = [why for state, why in _history(app, token).values() if state == WAITING]
        assert any("more than the limit" in why or "over the limit" in why for why in told), told
        assert auto_apply.SOON not in told
        assert _last(cfg) == held and _at_gate() == [held.run_id]
        # A person's Approve waits for neither, and lifts the hold.
        assert _approve(app, token, by_hand=True).status == 200
        # What is swiped next waits its minute and no more: the hold that is past says nothing.
        _send(app, cfg, phone, token, ("6", "favorite"), start=6)
        assert app.runner.waiting
        said = _get(app, token, "status")
        assert (said["reason"], said["over_limit"], said["applying"]) == (status.NONE, None, True)
        assert (WAITING, auto_apply.SOON) in _history(app, token).values()
    finally:
        app.runner.join()
    assert _last(cfg).outcome == auto_apply.APPLIED


def test_an_apply_recorded_since_lifts_what_is_said_of_the_last_run(tree, db, limited, tmp_path, offline):
    cfg = limited
    _app_then, _phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    assert status.read(cfg)["over_limit"] == {"remove": 2, "limit": 1}
    with store.open_store(cfg) as held, held.immediate() as conn:
        conn.execute("INSERT INTO applied_by (arrival, run_id, actor, applied_at) "
                     "VALUES (1, 'r', 'app', '2999-01-01T00:00:00+00:00')")
    # Applied at a terminal, which keeps no unattended run: the reason goes with the count.
    said = status.read(cfg)
    assert (said["over_limit"], said["reason"]) == (None, status.NONE)
    assert {why for _state, why in _history(_app(cfg), token).values()} == {auto_apply.NEXT_SYNC}


@pytest.mark.parametrize("said", [{}, {"by_hand": True}])
def test_a_phone_paired_as_never_removes_still_approves_no_removal(tree, db, limited, tmp_path, offline, said):
    cfg = limited
    app, _phone, _token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    before = _database(cfg)
    _marker, token = _paired(app, cap="mark")
    reply = _approve(app, token, **said)
    assert (reply.status, reply.json()["error"]["code"]) == (403, "approval-not-allowed"), reply.body
    _untouched(cfg, before)


# While one waits


def test_more_swipes_keep_the_one_run_waiting_and_an_undo_within_the_limit_applies_it(
    tree, db, limited, tmp_path, offline
):
    cfg = limited
    app, phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    first = _held(cfg, 2, 1).run_id
    _batch(app, cfg, phone, token, ("4", "favorite"), start=5)
    assert _held(cfg, 2, 1).run_id == first and _at_gate() == [first]
    assert "4" not in _live(cfg, SOURCE)
    _batch(app, cfg, phone, token, ("3", "undo"), start=6)
    last = _last(cfg)
    assert (last.outcome, last.run_id) == (auto_apply.APPLIED, first), last
    assert "1" not in _rows(cfg) and "3" in _rows(cfg) and _file(cfg, "3").exists()
    assert "4" in _live(cfg, SOURCE)
    assert _at_gate() == [] and status.read(cfg)["over_limit"] is None


@pytest.mark.parametrize("more", [(), (("2", "dislike"),)], ids=["no answer waits", "one the plan leaves"])
def test_a_waiting_run_with_nothing_left_to_do_waits_no_more(tree, db, limited, tmp_path, offline, more):
    cfg = limited
    app, phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    before = _database(cfg)
    assert len(_at_gate()) == 1
    _batch(app, cfg, phone, token, ("1", "undo"), ("3", "undo"), *more, start=5)
    assert _last(cfg).outcome == auto_apply.NOTHING
    assert _at_gate() == [] and _database(cfg) == before


def test_a_waiting_run_a_person_answered_is_not_carried_on(tree, db, limited, tmp_path, offline):
    """An answer there that no longer fits the plan would refuse every batch after it."""
    cfg = limited
    app, phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    (first,) = _at_gate()
    digest = gates.load(first).offers[auto_apply.GATE]
    _send(app, _off(cfg), phone, token, ("4", "favorite"), start=5)
    app.runner.join()
    state = gates.load(first)
    state.decisions[auto_apply.GATE] = gates.Decision(
        option="apply", actor=session.APP_ACTOR, recorded="2026-12-01T10:00:00+00:00", digest=digest)
    gates.save(state)
    assert first in _at_gate(), "it waits on its moved plan"
    found = _once(cfg)
    assert found.run_id != first and found.reason == auto_apply.OVER_LIMIT, found


@pytest.mark.parametrize("limit,applies", [(2, True), (0, False)])
def test_the_limit_changed_while_one_waits_is_the_one_the_next_run_reads(
    tree, db, limited, tmp_path, offline, monkeypatch, limit, applies
):
    cfg = limited
    app, _phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    first = _last(cfg).run_id
    changed = _set(monkeypatch, cfg, auto_apply_max_removals=limit)
    # The counts a phone reads follow the setting at once, though the service started before it.
    assert _get(app, token, "approval")["over_limit"] == (None if applies else {"remove": 2, "limit": 0})
    found = _once(cfg)
    assert found.run_id == first
    if applies:
        assert found.outcome == auto_apply.APPLIED and not {"1", "3"} & _rows(cfg)
    else:
        _held(changed, 2, 0)


def test_an_automatic_approve_within_the_limit_applies_as_before(
    tree, db, limited, tmp_path, offline, monkeypatch
):
    cfg = _set(monkeypatch, limited, auto_apply=False, auto_apply_max_removals=2)
    app, _phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    reply = _approve(app, token)
    assert (reply.status, reply.json()["outcome"]) == (200, auto_apply.APPLIED), reply.body


# What is said


def test_the_phone_the_glance_and_crate_status_say_how_many_and_the_limit(tree, db, limited, tmp_path, offline):
    cfg = limited
    app, _phone, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "dislike"))
    over = {"remove": 2, "limit": 1}
    shown = _get(app, token, "status")
    assert (shown["reason"], shown["over_limit"]) == (status.NEEDS_PERSON, over)
    assert _get(app, token, "approval")["over_limit"] == over
    state, why = _history(app, token)["1:dislike"]
    assert state == WAITING and why.startswith("waits: this would remove 2 tracks, over the limit of 1 with nobody")
    code, out = drive(["status"])
    assert code == int(ExitCode.OK), out
    glance = out["data"]["summary"]["glance"]["swipe"]
    assert (glance["reason"], glance["over_limit"]) == (status.NEEDS_PERSON, over)
    (line,) = [one for one in out["data"]["checks"] if one["key"] == "swipe.over-limit"]
    assert "they would remove 2 tracks, over the limit of 1 with nobody at the gate" in line["detail"]


def test_a_run_that_could_not_count_is_said_so_everywhere(tree, db, limited, tmp_path, offline):
    from cratekit.cli import status as status_verb

    cfg = limited
    app, _phone, token = _served(tree, db, _off(cfg), ("1", "dislike"))
    _once(cfg, dispatch=lambda _argv: UNCOUNTED["no list"], offered=lambda *_: "d")
    over = {"remove": None, "limit": 1}
    assert _get(app, token, "status")["over_limit"] == over
    (line,) = status_verb._swipe_findings({"swipe": {"over_limit": over}})
    assert "how many tracks they would remove could not be read" in line.detail


def test_a_store_kept_before_the_limit_is_still_read(tree, db, limited, tmp_path, offline):
    cfg = limited
    _served(tree, db, _off(cfg), ("1", "dislike"))
    with store.open_store(cfg) as held:
        store.record_run(held, store.UnattendedRun(outcome=auto_apply.WAITED, reason=auto_apply.REKORDBOX))
        with held.immediate() as conn:
            conn.execute("DROP TABLE unattended_removals")
    found = status.read(cfg)
    assert (found["reason"], found["over_limit"]) == (status.REKORDBOX_OPEN, None)


def test_the_names_kept_twice_are_one():
    assert status.RUN_OVER_LIMIT == auto_apply.OVER_LIMIT
    assert approve.HTTP[approve.OVER_LIMIT] == (409, "approval-over-limit")
