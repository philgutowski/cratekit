"""U994: a phone's sync applies its answers with nobody at the gate.

With ``swipe.auto_apply`` on, a batch recorded by ``crate swipe serve`` starts
one ``crate swipe apply --unattended`` run, which mints the backup
acknowledgment as ``app`` by the ages rule and answers the gate as ``app``
bound to the digest the run offered. Every refusal is a wait that writes
nothing and is said on the phone's History. Driven on U990's disposable
database with each row's file on disk and a Trash beside the library's own
home, never the live library. D1 applies.
"""

from __future__ import annotations

import ast
import dataclasses
import os
import sqlite3
import subprocess
import threading
from contextlib import closing
from datetime import timedelta
from pathlib import Path

import pytest

from cratekit.cli import gates, swipe_serve
from cratekit.core import backup_facts, config, preflight, rb_writer, session
from cratekit.core.cause import refuse
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.deletion import run as deletion_run
from cratekit.swipe import answers, apply_cli, auto_apply, service, store
from cratekit.swipe import apply as engine
from tests.cli_drive import drive
from tests.test_genre_favorites import DEEP, FAVORITES, SOURCE, _closed
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414
from tests.test_session_ack_by_session import _backed_up
from tests.test_swipe_apply import _database, _file, _rows, _sized, _states, _trashed
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_favourites import _live
from tests.test_swipe_plan import _kept_by
from tests.test_swipe_plan import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_swipe_plan import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_swipe_plan import cfg as cfg  # noqa: PLC0414
from tests.test_swipe_plan import db as db  # noqa: PLC0414
from tests.test_swipe_plan import gates_pass as gates_pass  # noqa: PLC0414
from tests.test_swipe_plan import library as library  # noqa: PLC0414
from tests.test_swipe_plan import offline as offline  # noqa: PLC0414
from tests.test_swipe_plan import titled as titled  # noqa: PLC0414
from tests.test_swipe_plan import tree as tree  # noqa: PLC0414

API = service.PREFIX
FOUR_DAYS = timedelta(days=4)
FIVE_DAYS = timedelta(days=5)


@pytest.fixture
def switched(on, gates_pass, monkeypatch):
    """The swipe and deletion modules on, ``swipe.auto_apply`` on, and both backups four days old."""
    turned = dataclasses.replace(on, swipe=dataclasses.replace(on.swipe, auto_apply=True))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: turned)
    _backed_up(turned, files=FOUR_DAYS, database=FOUR_DAYS)
    # The terminal's acknowledgment the fixture minted is gone: only the app's own
    # mint can let a run through.
    session.ack_path(turned).unlink()
    return turned


def _app(cfg) -> service.App:
    return service.App(cfg, wiring=swipe_serve.wiring())


def _once(cfg, **wired):
    return auto_apply.run_once(cfg, wiring=dataclasses.replace(swipe_serve.wiring(), **wired))


def _pair(app) -> tuple[str, str]:
    from cratekit.swipe import phones

    with store.open_store(app.cfg) as held:
        # U1003: a phone that may remove is paired capped remove; one with no cap only marks.
        code, _expires = phones.new_code(held, app._now(), cap="remove")
    reply = app.handle("POST", f"{API}/pair", {}, f'{{"code": "{code}", "name": "p"}}'.encode())
    assert reply.status == 200, reply.body
    found = reply.json()
    return found["phone"], found["token"]


def _send(app, cfg, phone: str, token: str, *rows: tuple, start: int = 0, folder: str = "Music"):
    import json

    made = [
        {
            "phone": phone, "id": f"a{start + index}", "content_id": row[0], "artist": "",
            "title": f"track {row[0]}",
            "location": f"{cfg.library.root}/{folder}/track {row[0]}.flac", "kind": row[1],
            **({"value": row[2]} if len(row) > 2 else {}),
            "phone_time": f"2026-12-01T10:00:{start + index:02d}Z",
        }
        for index, row in enumerate(rows)
    ]
    reply = app.handle(
        "POST", f"{API}/answers", {"Authorization": f"Bearer {token}"},
        json.dumps({"version": answers.BATCH_VERSION, "answers": made}).encode(),
    )
    assert reply.status == 200, reply.body
    return reply.json()


def _history(app, token: str) -> dict[str, tuple[str, str]]:
    reply = app.handle("GET", f"{API}/history", {"Authorization": f"Bearer {token}"})
    assert reply.status == 200, reply.body
    return {f"{one['content_id']}:{one['kind']}": (one["state"], one["reason"]) for one in reply.json()["answers"]}


def _ready(tree, db, cfg) -> None:
    """Rows 1 to 3 in Med, row 2 also in a playlist of yours, and row 3 already a
    favourite, so the favourites home is made."""
    tree.playlist(DEEP, "Med", "1", "2", "3", "4")
    tree.playlist(DEEP, FAVORITES.display, "3")
    tree.source("3")
    _kept_by(db, "Warmup", "2")
    _closed(db)
    _sized(cfg)


def _served(tree, db, cfg, *rows: tuple):
    """The service with the setting as ``cfg`` has it, a phone paired, the batch sent and run."""
    _ready(tree, db, cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    _send(app, cfg, phone, token, *rows)
    if app.runner is not None:
        app.runner.join()
    return app, token


def _last(cfg) -> store.UnattendedRun | None:
    with store.open_store(cfg) as held:
        return store.last_run(held)


def _untouched(cfg, before: bytes) -> None:
    assert _database(cfg) == before
    assert all(_file(cfg, row).exists() for row in ("1", "2"))
    assert {state for state, _ in _states(cfg).values()} == {str(answers.State.WAITING)}


# The setting


def test_the_setting_is_off_as_shipped_and_refused_unless_a_boolean():
    from cratekit.core import config_validate

    assert config.SwipeConfig().auto_apply is False
    assert config_validate._validate_swipe({"swipe": {"auto_apply": True}}) == []
    (problem,) = config_validate._validate_swipe({"swipe": {"auto_apply": "yes"}})
    assert "swipe.auto_apply" in problem


def test_with_the_setting_off_a_batch_records_and_nothing_is_applied(tree, db, on, tmp_path, offline):
    cfg = on
    _ready(tree, db, cfg)
    before = _database(cfg)
    app = _app(cfg)
    assert app.runner is None
    phone, token = _pair(app)
    _send(app, cfg, phone, token, ("1", "dislike"), ("2", "favorite"))
    _untouched(cfg, before)
    assert _last(cfg) is None
    assert {reason for _state, reason in _history(app, token).values()} == {auto_apply.BY_A_PERSON}


# Applied on its own


def test_with_it_on_a_batch_removes_and_favourites_and_the_history_reads_applied_by_the_app(
    tree, db, switched, tmp_path, offline
):
    cfg = switched
    app, token = _served(tree, db, cfg, ("1", "dislike"), ("4", "favorite"), ("2", "dislike"))
    assert "1" not in _rows(cfg) and not _file(cfg, "1").exists(), _last(cfg)
    assert len(_trashed(tmp_path, cfg, "1")) == 1
    assert "4" in _live(cfg, SOURCE)
    last = _last(cfg)
    assert (last.outcome, last.reason) == (auto_apply.APPLIED, ""), last
    shown = _history(app, token)
    for key in ("1:dislike", "4:favorite"):
        state, reason = shown[key]
        assert state == str(answers.State.APPLIED), shown
        assert reason.startswith(f"applied by app on run {last.run_id} at "), reason
    with store.open_store(cfg) as held:
        by = store.applied_by(held)
    assert {one.actor for one in by.values()} == {session.APP_ACTOR}
    # Only the answers applied: row 2, kept by a playlist of yours, has none.
    assert shown["2:dislike"][0] == str(answers.State.KEPT), shown
    with store.open_store(cfg) as held:
        applied = {one.arrival for one in store.history(held, state=answers.State.APPLIED)}
    assert set(by) == applied
    assert {one.run_id for one in by.values()} == {last.run_id}


def test_the_recorded_actor_reads_app_in_the_gate_the_acknowledgment_and_the_verdicts(
    tree, db, switched, tmp_path, offline
):
    cfg = switched
    _served(tree, db, cfg, ("1", "dislike"))
    last = _last(cfg)
    state = gates.load(last.run_id)
    assert state.decisions[auto_apply.GATE].actor == session.APP_ACTOR
    assert state.decisions[auto_apply.GATE].digest == state.offers[auto_apply.GATE]
    code, shown = drive(["run", "show", last.run_id])
    assert code == int(ExitCode.OK), shown
    assert any("recorded by app" in one["detail"] for one in shown["data"]["checks"]), shown
    kept = session.read_acknowledgment(cfg)
    assert (kept.rule, kept.decided_by) == (session.RULE_SESSION_AGES, session.APP_ACTOR)
    code, listed = drive(["swipe", "verdicts", "--state", "applied"])
    assert code == int(ExitCode.OK), listed
    (item,) = listed["data"]["items"]
    assert item["applied_by"] == {"run": last.run_id, "actor": "app", "at": item["applied_by"]["at"]}


def test_a_vocals_answer_and_a_genre_chosen_wait_for_a_person(tree, db, switched, tmp_path, offline):
    cfg = switched
    app, token = _served(tree, db, cfg, ("1", "dislike"), ("3", "vocals", "yes"))
    shown = _history(app, token)
    assert shown["1:dislike"][0] == str(answers.State.APPLIED)
    assert shown["3:vocals"] == (str(answers.State.WAITING), auto_apply.BY_A_PERSON)


def test_the_unattended_verb_leaves_vocals_waiting_and_the_plain_verb_still_plans_them(
    tree, db, on, tmp_path, offline
):
    import json

    cfg = on
    _ready(tree, db, cfg)
    batch = tmp_path / "vocals.json"
    batch.write_text(json.dumps({"version": answers.BATCH_VERSION, "answers": [
        {"phone": "phone-a", "id": "v0", "content_id": "3", "artist": "", "title": "track 3",
         "location": f"{cfg.library.root}/Music/track 3.flac", "kind": "vocals", "value": "yes",
         "phone_time": "2026-12-01T10:00:00Z"},
    ]}), encoding="utf-8")
    assert drive(["swipe", "record", str(batch)])[0] == int(ExitCode.OK)
    before = _database(cfg)
    code, out = drive(["swipe", "apply", "--unattended"])
    assert code == int(ExitCode.OK) and out["outcome"] == "no_op", out
    assert out["data"]["items"] == []
    assert _database(cfg) == before
    code, out = drive(["swipe", "apply"])
    assert code == int(ExitCode.DECISION_REQUIRED), out
    (vocal,) = out["cause"]["detail"]["shown"]["vocals"]
    assert "track 3" in vocal


# Each wait, alone


def _rekordbox(monkeypatch, cfg):
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)


def _agent(monkeypatch, cfg):
    monkeypatch.setattr(rb_writer, "rekordbox_agent_running", lambda: True)


def _five_days(monkeypatch, cfg):
    _backed_up(cfg, database=FIVE_DAYS)


def _unknown_age(monkeypatch, cfg):
    backup_facts.path_for(cfg).unlink()


def _volume_away(monkeypatch, cfg):
    monkeypatch.setattr(preflight, "default_identity_provider", lambda: (lambda _path: "another-volume"))


def _rehearsal_fails(monkeypatch, cfg):
    def failed(*_args, **_kwargs):
        raise refuse("snapshot-integrity-failed", "the copy failed its check")

    monkeypatch.setattr(engine, "_rehearse_in", failed)


def _rehearsal_differs(monkeypatch, cfg):
    real = engine.plan_apply
    calls = []

    def moved(*args, **kwargs):
        calls.append(1)
        found = real(*args, **kwargs)
        return dataclasses.replace(found, digest="moved") if len(calls) == 2 else found

    monkeypatch.setattr(engine, "plan_apply", moved)


def _plan_refuses(monkeypatch, cfg):
    def refused(*_args, **_kwargs):
        raise refuse("deletion-store-unreadable", "the deletion pass's store could not be read")

    monkeypatch.setattr(deletion_run, "assert_files_answerable", refused)


def _trash_sealed(monkeypatch, cfg):
    """U1036: the live case, a Trash the service's process cannot write."""
    from tests.test_swipe_trash_reach import seal_trash

    seal_trash(cfg)


WAITS = {
    "rekordbox": (_rekordbox, auto_apply.REKORDBOX),
    "agent": (_agent, auto_apply.REKORDBOX),
    "five days": (_five_days, auto_apply.BACKUP),
    "unknown age": (_unknown_age, auto_apply.BACKUP),
    "volume away": (_volume_away, auto_apply.VOLUME),
    "rehearsal fails": (_rehearsal_fails, auto_apply.REHEARSAL),
    "rehearsal differs": (_rehearsal_differs, auto_apply.REHEARSAL),
    "plan refuses": (_plan_refuses, auto_apply.PLAN),
    "trash sealed": (_trash_sealed, auto_apply.TRASH),
}


@pytest.mark.parametrize("name", sorted(WAITS))
def test_each_wait_alone_writes_nothing_and_is_said_on_the_history(
    tree, db, switched, tmp_path, offline, monkeypatch, name
):
    cfg = switched
    plant, reason = WAITS[name]
    _ready(tree, db, cfg)
    before = _database(cfg)
    plant(monkeypatch, cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    _send(app, cfg, phone, token, ("1", "dislike"), ("2", "favorite"))
    app.runner.join()
    assert _database(cfg) == before
    assert _file(cfg, "1").exists()
    assert {state for state, _ in _states(cfg).values()} == {str(answers.State.WAITING)}
    last = _last(cfg)
    assert (last.outcome, last.reason) == (auto_apply.WAITED, reason), last
    assert last.message
    assert {why for _state, why in _history(app, token).values()} == {auto_apply.SAID[reason]}


def test_a_wait_lifts_at_the_next_sync_that_finds_the_reason_gone(tree, db, switched, tmp_path, offline):
    cfg = switched
    _ready(tree, db, cfg)
    _backed_up(cfg, database=FIVE_DAYS)
    app = _app(cfg)
    phone, token = _pair(app)
    _send(app, cfg, phone, token, ("1", "dislike"))
    app.runner.join()
    assert _last(cfg).reason == auto_apply.BACKUP and "1" in _rows(cfg)
    _backed_up(cfg, database=FOUR_DAYS)
    _send(app, cfg, phone, token, ("2", "favorite"), start=5)
    app.runner.join()
    assert _last(cfg).outcome == auto_apply.APPLIED
    assert "1" not in _rows(cfg)
    assert {state for state, _ in _history(app, token).values()} == {str(answers.State.APPLIED)}


def test_a_four_day_old_backup_applies_and_a_five_day_old_one_waits_even_under_a_valid_acknowledgment(
    tree, db, switched, tmp_path, offline
):
    cfg = switched
    _ready(tree, db, cfg)
    before = _database(cfg)
    # A terminal's acknowledgment, valid for hours, checks no age: never reused.
    session.record_acknowledgment(cfg, terminal=lambda: True)
    _backed_up(cfg, files=FIVE_DAYS)
    from tests.test_swipe_apply import _record

    _record(tmp_path, cfg, ("1", "dislike"))
    found = _once(cfg)
    assert (found.outcome, found.reason) == (auto_apply.WAITED, auto_apply.BACKUP)
    assert _database(cfg) == before
    _backed_up(cfg, files=FOUR_DAYS)
    assert _once(cfg).outcome == auto_apply.APPLIED
    assert "1" not in _rows(cfg)


def test_ages_that_turn_five_days_between_the_mint_and_the_write_wait_at_the_write(
    tree, db, switched, tmp_path, offline
):
    """U1177: the mint passed over four days, the write itself reads five and refuses,
    kept as the backup wait the mint's own refusal is, and nothing is removed."""
    cfg = switched
    _ready(tree, db, cfg)
    from tests.test_swipe_apply import _record

    _record(tmp_path, cfg, ("1", "dislike"))
    before = _database(cfg)
    real = swipe_serve.wiring().dispatch
    answered = []

    def aged_before_the_answer(argv):
        if list(argv[:2]) == ["run", "decide"]:
            answered.append(list(argv))
            _backed_up(cfg, files=FIVE_DAYS + timedelta(hours=2), database=FIVE_DAYS + timedelta(hours=2))
        return real(argv)

    found = _once(cfg, dispatch=aged_before_the_answer)
    assert answered, "the run never reached its answer"
    assert (found.outcome, found.reason) == (auto_apply.WAITED, auto_apply.BACKUP), found
    assert "writes the live database over its backup acknowledgment" in found.message, found
    assert _database(cfg) == before and "1" in _rows(cfg)
    assert session.records(cfg) == ()
    assert session.read_acknowledgment(cfg).rule == session.RULE_SESSION_AGES


def test_a_gate_other_than_the_one_it_answers_is_a_wait_and_never_answered(
    tree, db, switched, tmp_path, offline, monkeypatch
):
    cfg = switched
    asked = []

    class Other:
        exit_code = ExitCode.DECISION_REQUIRED
        run_id = "r-other"
        cause = refuse("decision-required", "another gate", detail={"gate": "sync.cloud.unreadable"}).cause

    def run(argv):
        asked.append(list(argv))
        return Other()

    # Even with a confirm offer on the run, another gate is never answered.
    found = _once(cfg, dispatch=run, offered=lambda _run, _gate: "d")
    assert (found.outcome, found.reason) == (auto_apply.WAITED, auto_apply.PLAN)
    assert asked == [list(auto_apply.VERB)]
    assert (auto_apply.GATE, auto_apply.APPLY) == (apply_cli.CONFIRM_GATE, "apply")


def test_a_refusal_after_rows_left_is_kept_as_partly_applied_and_said_so(
    tree, db, switched, tmp_path, offline, monkeypatch
):
    cfg = switched
    _ready(tree, db, cfg)
    real = deletion_run.finish_removed

    def stopped(*args, **kwargs):
        raise refuse("rekordbox-running", "rekordbox opened while the files were finished")

    monkeypatch.setattr(deletion_run, "finish_removed", stopped)
    app = _app(cfg)
    phone, token = _pair(app)
    _send(app, cfg, phone, token, ("1", "dislike"))
    app.runner.join()
    last = _last(cfg)
    assert (last.outcome, last.reason) == (auto_apply.PARTLY, auto_apply.REKORDBOX), last
    assert "1" not in _rows(cfg)
    assert _history(app, token)["1:dislike"] == (str(answers.State.WAITING), auto_apply.PARTLY_SAID)
    # Again with a favourite: only finishing rows, the favourites placed are named.
    _send(app, cfg, phone, token, ("4", "favorite"), start=5)
    app.runner.join()
    last = _last(cfg)
    assert last.outcome == auto_apply.PARTLY and "favourite" in last.message, last
    monkeypatch.setattr(deletion_run, "finish_removed", real)
    _send(app, cfg, phone, token, ("3", "like"), start=9)
    app.runner.join()
    assert _history(app, token)["1:dislike"][0] == str(answers.State.APPLIED)


def test_a_like_a_skip_and_a_kept_dislike_carry_no_false_wait(tree, db, switched, tmp_path, offline):
    cfg = switched
    app, token = _served(tree, db, cfg, ("2", "dislike"), ("3", "like"), ("4", "skip"))
    assert _last(cfg).outcome == auto_apply.NOTHING
    shown = _history(app, token)
    assert shown["3:like"] == (str(answers.State.WAITING), "")
    assert shown["4:skip"] == (str(answers.State.WAITING), "")
    # Kept by a playlist of yours, the plan leaves it: nothing promised, and why is said (U1230).
    assert shown["2:dislike"] == (
        str(answers.State.WAITING), "waits: kept, in a playlist of yours: Warmup")


def test_with_the_setting_off_a_like_promises_no_person_will_apply_it(tree, db, on, tmp_path, offline):
    cfg = on
    _ready(tree, db, cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    _send(app, cfg, phone, token, ("1", "dislike"), ("3", "like"))
    shown = _history(app, token)
    assert shown["1:dislike"][1] == auto_apply.BY_A_PERSON
    assert shown["3:like"][1] == ""


def test_a_setting_turned_off_since_the_service_started_runs_nothing(
    tree, db, switched, on, tmp_path, offline, monkeypatch
):
    cfg = switched
    _ready(tree, db, cfg)
    before = _database(cfg)
    app = _app(cfg)
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: on)
    phone, token = _pair(app)
    _send(app, cfg, phone, token, ("1", "dislike"))
    app.runner.join()
    assert _database(cfg) == before and _last(cfg).outcome == auto_apply.OFF
    # No sync applies it now, so none is promised.
    assert _history(app, token)["1:dislike"] == (str(answers.State.WAITING), auto_apply.BY_A_PERSON)


def test_a_configuration_that_no_longer_reads_is_kept_as_off(switched, monkeypatch):
    cfg = switched

    def unreadable(*_args, **_kwargs):
        raise RuntimeError("the configuration no longer reads")

    monkeypatch.setattr(config, "load", unreadable)
    found = _once(cfg)
    assert (found.outcome, found.message) == (auto_apply.OFF, "RuntimeError: the configuration no longer reads")
    assert _last(cfg).outcome == auto_apply.OFF


# One at a time


def test_two_batches_at_once_make_one_run_and_then_another_never_two_together(cfg):
    entered, release = threading.Event(), threading.Event()
    inside, most, count = [0], [0], [0]
    lock = threading.Lock()

    def run(_cfg):
        with lock:
            inside[0] += 1
            count[0] += 1
            most[0] = max(most[0], inside[0])
        entered.set()
        release.wait(10)
        with lock:
            inside[0] -= 1

    # No wait for the answers to stop (U1229), which has its own tests.
    now = iter(range(0, 100_000, 1000))
    runner = auto_apply.Runner(cfg, run, clock=lambda: next(now))
    runner.kick()
    assert entered.wait(10)
    runner.kick()
    runner.kick()
    release.set()
    runner.join(10)
    assert (count[0], most[0]) == (2, 1)


def test_a_failed_run_never_stops_the_runner(cfg, capsys):
    calls = []

    def run(_cfg):
        calls.append(1)
        raise RuntimeError("boom")

    runner = auto_apply.Runner(cfg, run)
    runner.kick()
    runner.join(10)
    runner.kick()
    runner.join(10)
    assert len(calls) == 2


# Never rekordbox


def test_no_path_launches_rekordbox(tree, db, switched, tmp_path, offline, monkeypatch):
    launched = []

    def planted(name):
        def called(*args, **_kwargs):
            launched.append((name, args))
            raise AssertionError(f"{name} was called by an unattended apply: {args!r}")

        return called

    for name in ("Popen", "run", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, name, planted(f"subprocess.{name}"))
    for name in ("system", "execv", "execvp", "spawnv", "posix_spawn", "startfile"):
        if hasattr(os, name):
            monkeypatch.setattr(os, name, planted(f"os.{name}"))
    cfg = switched
    _served(tree, db, cfg, ("1", "dislike"))
    assert launched == []
    assert _last(cfg).outcome == auto_apply.APPLIED
    source = Path(auto_apply.__file__).read_text(encoding="utf-8")
    names = {
        node.id if isinstance(node, ast.Name) else node.attr
        for node in ast.walk(ast.parse(source))
        if isinstance(node, (ast.Name, ast.Attribute))
    }
    assert not names & {"subprocess", "Popen", "system", "launch", "open_rekordbox", "quit"}
    assert "rekordbox_running" not in source


def test_a_refusal_with_no_cause_is_kept_as_a_refused_plan(switched):
    class Bare:
        exit_code = ExitCode.PRECONDITION
        run_id = "r-bare"
        cause = None

    found = _once(switched, dispatch=lambda _argv: Bare())
    assert (found.outcome, found.reason) == (auto_apply.WAITED, auto_apply.PLAN)
    assert "without a reason it could read" in found.message


@pytest.mark.parametrize("kind", ["like", "skip", "dislike"])
def test_an_answer_the_service_applies_beside_a_rehearsal_is_never_said_to_be_its_write(
        tree, db, switched, monkeypatch, kind):
    """R-2961: the service's own mint beside the answer, driven through the real service."""
    from cratekit.core.cause import CratekitError
    from cratekit.intake import rehearsal
    from tests.test_rehearsal_scoped import _scoped

    _ready(tree, db, switched)
    app = _app(switched)
    phone, token = _pair(app)
    session.record_acknowledgment(switched, decided_by="app")
    opened = rehearsal.open_area
    sent = []

    def sending(*args, **kwargs):
        area = opened(*args, **kwargs)
        if not sent:
            sent.append(kind)
            # The service is another process: it acts outside the rehearsal's redirection.
            _send(app, switched, phone, token, ("1", kind))
            app.runner.join()
        return area

    monkeypatch.setattr(rehearsal, "open_area", sending)
    with pytest.raises(CratekitError) as refused:
        _scoped(switched, lambda: None)
    cause = refused.value.cause
    assert sent and cause.reason == "rehearsal-library-moved", cause.message
    assert "a rehearsal changed" not in cause.message


# Beside a rehearsal that watches the music folders (R-2971)


def _phone(tree, db, cfg):
    """The library ready and a phone paired: what sends one answer and waits for the service to apply it."""
    _ready(tree, db, cfg)
    app = _app(cfg)
    phone, token = _pair(app)
    session.record_acknowledgment(cfg, decided_by="app")
    sent = []

    def sending(*rows: tuple, folder: str = "Music") -> None:
        _send(app, cfg, phone, token, *rows, start=len(sent), folder=folder)
        sent.extend(rows)
        app.runner.join()

    return sending


def _watched(cfg):
    from cratekit.intake import rehearsal, rehearsal_ask

    return rehearsal.witness(cfg, rehearsal_ask.music_folders(cfg))


def _judged(before):
    """What the check says of the live library now: its cause, or None where it passes."""
    from cratekit.core.cause import CratekitError
    from cratekit.intake import rehearsal

    try:
        rehearsal.assert_untouched(before)
    except CratekitError as refused:
        return refused.cause
    return None


def _commit(cfg) -> None:
    """Another process writes the live database, and names no file."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET Title = 'a made up title' WHERE ID = '4'")
        conn.commit()


def _said_as_moved(cause, cfg, *folders: Path) -> None:
    assert cause.reason == "rehearsal-library-moved", cause.message
    assert cause.code is ExitCode.EXTERNAL_WRITER and cause.remediation.remedy is Remedy.PLAN_AGAIN
    named = [f"the live database {cfg.library.db_path}", *(f"the live folder {one}" for one in folders)]
    assert cause.detail["changed"] == named
    said = " and ".join(one for one in (", ".join(named[:-1]), named[-1]) if one)
    assert f"{said} moved while the rehearsal ran, so" in cause.message
    assert "plan again" in cause.message and "a rehearsal changed" not in cause.message


def _said_as_the_defect(cause, cfg, folder: Path, *, beside: bool = True) -> None:
    assert cause.reason == "internal-error", cause.message
    assert f"a rehearsal changed the live folder {folder}, which" in cause.message
    assert (f"; the live database {cfg.library.db_path}" in cause.message) is beside
    assert ("moved while the rehearsal ran too" in cause.message) is beside


def _numbers_out(cfg) -> None:
    """Row 1's genre playlist numbered with a gap, so ``repair numbers`` has a plan."""
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdSongPlaylist SET TrackNo = TrackNo + 5 WHERE ContentID = '4'")
        conn.commit()


@pytest.mark.parametrize("stray", [False, True], ids=["the service alone", "its own body too"])
def test_a_dislike_applied_beside_a_shipped_rehearsal_is_said_as_a_library_that_moved(
        tree, db, switched, tmp_path, offline, monkeypatch, stray):
    """R-2971, through ``crate repair numbers --rehearse``: a file its own body moved is still the defect."""
    from cratekit.intake import rehearsal
    from cratekit.write import numbers

    cfg, verb = switched, ["repair", "numbers", "--rehearse"]
    sending = _phone(tree, db, cfg)
    _numbers_out(cfg)
    opened, written, sent = rehearsal.open_area, numbers.apply, []

    def beside(*args, **kwargs):
        area = opened(*args, **kwargs)
        if not sent:
            sent.append(1)
            # The service is another process: it acts outside the rehearsal's redirection.
            sending(("1", "dislike"))
        return area

    def stepping_out(*args, **kwargs):
        if stray:
            _file(cfg, "3").rename(tmp_path / "taken.flac")
        return written(*args, **kwargs)

    monkeypatch.setattr(rehearsal, "open_area", beside)
    monkeypatch.setattr(numbers, "apply", stepping_out)
    code, out = drive(verb)
    assert _last(cfg).outcome == auto_apply.APPLIED and len(_trashed(tmp_path, cfg, "1")) == 1
    assert code != int(ExitCode.OK) and not list(rehearsal.local_root().glob("*.json"))
    message, music = out["cause"]["message"], _file(cfg, "1").parent
    if stray:
        assert out["cause"]["reason"] == "internal-error"
        assert f"a rehearsal changed the live folder {music}, which" in message
        return
    assert out["cause"]["reason"] == "rehearsal-library-moved" and code == int(ExitCode.EXTERNAL_WRITER)
    assert f"{cfg.library.db_path} and the live folder {music} moved while the rehearsal ran" in message
    assert "a rehearsal changed" not in message and "the rehearsal area is kept at" in message
    # Planned again, as it says, it rehearses.
    code, out = drive(verb)
    assert code == int(ExitCode.OK), out
    assert out["data"]["totals"]["rehearsal"]["verdict"] == "rehearsed"


@pytest.mark.parametrize("stray", ["none", "added", "gone", "rewritten"])
def test_only_the_files_a_dislike_took_out_are_said_as_moved(
        tree, db, switched, tmp_path, offline, stray):
    cfg = switched
    sending = _phone(tree, db, cfg)
    before, other = _watched(cfg), _file(cfg, "2")
    sending(("1", "dislike"))
    assert not _file(cfg, "1").exists()
    if stray == "added":
        other.with_name("new.flac").write_bytes(b"audio")
    elif stray == "gone":
        other.unlink()
    elif stray == "rewritten":
        os.utime(other, ns=(1, 1))
    if stray == "none":
        _said_as_moved(_judged(before), cfg, other.parent)
    else:
        _said_as_the_defect(_judged(before), cfg, other.parent)


def test_a_dislike_that_removed_no_file_leaves_a_folder_that_moved_the_defect(
        tree, db, switched, tmp_path, offline):
    cfg = switched
    sending = _phone(tree, db, cfg)
    before = _watched(cfg)
    sending(("4", "favorite"))
    _file(cfg, "2").unlink()
    _said_as_the_defect(_judged(before), cfg, _file(cfg, "2").parent)


@pytest.mark.parametrize("beside", ["another process", "another dislike"])
def test_a_dislike_applied_before_the_rehearsal_vouches_for_nothing_in_it(
        tree, db, switched, tmp_path, offline, beside):
    """Its record names the path, and the same name landed again is another file."""
    cfg = switched
    sending = _phone(tree, db, cfg)
    sending(("1", "dislike"))
    _file(cfg, "1").write_bytes(b"landed again")
    before = _watched(cfg)
    if beside == "another dislike":
        sending(("4", "dislike"))
        assert not _file(cfg, "4").exists(), _last(cfg)
    else:
        _commit(cfg)
    _file(cfg, "1").unlink()
    _said_as_the_defect(_judged(before), cfg, _file(cfg, "1").parent)


def test_a_file_gone_with_the_database_unmoved_is_the_defect_whatever_removal_the_log_names(
        tree, db, switched, tmp_path, offline, monkeypatch):
    """The removal's record alone, with no step noted on the file (R-2987)."""
    from cratekit.intake import file_steps

    cfg = switched
    monkeypatch.setattr(file_steps, "leaving", lambda *_args: None)
    sending = _phone(tree, db, cfg)
    before = _watched(cfg)
    sending(("1", "dislike"))
    now = dataclasses.replace(before, content=_watched(cfg).content)
    _said_as_the_defect(_judged(now), cfg, _file(cfg, "1").parent, beside=False)


@pytest.mark.parametrize("when", ["before", "after", "{", "[]", "null", '{"detail": 1}'])
def test_a_session_log_that_cannot_be_read_vouches_for_nothing(
        tree, db, switched, tmp_path, offline, when):
    cfg = switched
    sending = _phone(tree, db, cfg)
    log = session.log_dir(cfg)
    log.mkdir(parents=True, exist_ok=True)
    held = log.stat().st_mode
    try:
        if when == "before":
            log.chmod(0)
        before = _watched(cfg)
        log.chmod(held)
        sending(("1", "dislike"))
        if when == "after":
            log.chmod(0)
        elif when != "before":
            for one in log.glob("*.json"):
                one.write_text(when)
        cause = _judged(before)
    finally:
        log.chmod(held)
    _said_as_the_defect(cause, cfg, _file(cfg, "1").parent)


@pytest.mark.parametrize("stray", ["none", "in it", "remade", "gone"])
def test_a_file_in_a_subfolder_is_said_with_the_folder_above_it(
        tree, db, switched, tmp_path, offline, stray):
    """The folder above lists the subfolder's own time, which the file's leaving moves."""
    cfg = switched
    sending = _phone(tree, db, cfg)
    held = _file(cfg, "1").parent / "Made Up"
    held.mkdir()
    _file(cfg, "1").rename(held / "track 1.flac")
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = '1'", (str(held / "track 1.flac"),))
        conn.commit()
    os.utime(held, ns=(1, 1))
    before = _watched(cfg)
    sending(("1", "dislike"), folder="Music/Made Up")
    assert not (held / "track 1.flac").exists(), _last(cfg)
    if stray == "in it":
        (held / "new.flac").write_bytes(b"audio")
    elif stray == "remade":
        held.rename(tmp_path / "aside")
        held.mkdir()
    elif stray == "gone":
        held.rmdir()
    cause = _judged(before)
    if stray == "none":
        _said_as_moved(cause, cfg, held.parent, held)
    elif stray == "in it":
        # Both, since what was added moved the time the folder above lists too.
        assert f"changed the live folder {held.parent}, the live folder {held}, which" in cause.message
    elif stray == "remade":
        _said_as_the_defect(cause, cfg, held.parent)
    else:
        assert f"changed the live folder {held.parent}, the live folder {held}, which" in cause.message


@pytest.mark.parametrize("stray", ["none", "in it", "in another", "remade in it", "rewritten in it", "gone from it", "below it"])
def test_a_folder_nobody_watches_is_judged_by_what_left_it(
        tree, db, switched, tmp_path, offline, stray):
    """The folder above alone is watched, as a landing watches the year and never a batch in it."""
    from cratekit.intake import rehearsal

    cfg = switched
    sending = _phone(tree, db, cfg)
    music = _file(cfg, "1").parent
    held, another = music / "Made Up", music / "Made Up 2"
    at = held / "Deeper" if stray == "below it" else held
    for one in (at, another):
        one.mkdir(parents=True)
    (held / "kept.flac").write_bytes(b"kept")
    _file(cfg, "1").rename(at / "track 1.flac")
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = '1'", (str(at / "track 1.flac"),))
        conn.commit()
    for one in (held, another):
        os.utime(one, ns=(1, 1))
    before = rehearsal.witness(cfg, (music,))
    sending(("1", "dislike"), folder=str(at.relative_to(cfg.library.root)))
    assert not (at / "track 1.flac").exists(), _last(cfg)
    if stray in ("in it", "below it"):
        (held / "new.flac").write_bytes(b"audio")
    elif stray == "in another":
        (another / "new.flac").write_bytes(b"audio")
    elif stray == "remade in it":
        (held / "other.flac").write_bytes(b"kept")
        (held / "other.flac").replace(held / "kept.flac")
    elif stray == "rewritten in it":
        (held / "kept.flac").write_bytes(b"rewritten")
    elif stray == "gone from it":
        (held / "kept.flac").unlink()
    if stray == "none":
        _said_as_moved(_judged(before), cfg, music)
    else:
        _said_as_the_defect(_judged(before), cfg, music)


def test_a_folder_that_cannot_be_read_stops_no_rehearsal_and_vouches_for_nothing(
        tree, db, switched, tmp_path, offline):
    """A folder nobody asked to be watched, as a volume's own Trash is, at a shipped rehearsal."""
    cfg = switched
    sending = _phone(tree, db, cfg)
    _numbers_out(cfg)
    shut = _file(cfg, "1").parent / "shut"
    shut.mkdir()
    shut.chmod(0)
    try:
        with pytest.raises(PermissionError):
            list(shut.iterdir())
        code, out = drive(["repair", "numbers", "--rehearse"])
        assert code == int(ExitCode.OK), out
        before = _watched(cfg)
        sending(("1", "dislike"))
        _said_as_moved(_judged(before), cfg, shut.parent)
        os.utime(shut, ns=(1, 1))
        _said_as_the_defect(_judged(before), cfg, shut.parent)
    finally:
        shut.chmod(0o755)


def test_a_folder_that_cannot_be_read_hides_none_listed_after_it(
        tree, db, switched, tmp_path, offline):
    """Eight beside the one the file left, so whatever order the disk lists them in, one comes first."""
    from cratekit.intake import rehearsal

    cfg = switched
    sending = _phone(tree, db, cfg)
    music = _file(cfg, "1").parent
    shut, held = [music / f"shut {one}" for one in range(8)], music / "Made Up"
    for one in (*shut, held):
        one.mkdir()
    _file(cfg, "1").rename(held / "track 1.flac")
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = '1'", (str(held / "track 1.flac"),))
        conn.commit()
    try:
        for one in shut:
            one.chmod(0)
        before = rehearsal.witness(cfg, (music,))
        sending(("1", "dislike"), folder="Music/Made Up")
        assert not (held / "track 1.flac").exists(), _last(cfg)
        _said_as_moved(_judged(before), cfg, music)
    finally:
        for one in shut:
            one.chmod(0o755)


@pytest.mark.parametrize("watched", ["all", "the folder above"])
def test_a_dislike_that_lands_between_two_listings_of_the_witness_is_said_as_moved(
        tree, db, switched, tmp_path, offline, monkeypatch, watched):
    """The folder it left is listed before the folder above it, so what it held is known."""
    from cratekit.intake import rehearsal, rehearsal_ask

    cfg = switched
    sending = _phone(tree, db, cfg)
    music = _file(cfg, "1").parent
    held = music / "Made Up"
    held.mkdir()
    _file(cfg, "1").rename(held / "track 1.flac")
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = '1'", (str(held / "track 1.flac"),))
        conn.commit()
    os.utime(held, ns=(1, 1))
    listed, read = rehearsal._listed, []

    def between(folder):
        found = listed(folder)
        read.append(Path(folder))
        if len(read) == 1:
            sending(("1", "dislike"), folder="Music/Made Up")
        return found

    folders = rehearsal_ask.music_folders(cfg) if watched == "all" else (music,)
    monkeypatch.setattr(rehearsal, "_listed", between)
    before = rehearsal.witness(cfg, folders)
    assert not (held / "track 1.flac").exists() and read == [held, music]
    cause = _judged(before)
    assert cause.reason == "rehearsal-library-moved", cause.message


@pytest.mark.parametrize("stray", [False, True], ids=["the service alone", "its own apply too"])
def test_a_dislike_in_an_earlier_batch_beside_a_landing_rehearsal_is_said_as_moved(
        tree, db, switched, silence, offline, monkeypatch, stray):
    """``crate intake land --rehearse`` watches the year's folder, not the batches in it."""
    from cratekit.core import tree_registry
    from cratekit.intake import landing, rehearsal
    from tests import cutover_fixtures
    from tests import test_intake_land_native as land

    cfg = switched
    sending = _phone(tree, db, cfg)
    land._staging(cfg).mkdir(exist_ok=True)
    root = cutover_fixtures.add_folder(cfg, land.DECLARED.intake.display)
    tree_registry.write(cfg, tree.registry.with_record(tree_registry.TreeRecord(
        tree_id=land.INTAKE, mode=tree_registry.Mode.DATABASE, cutover_on=land.TODAY, root_id=root,
        source=tree_registry.DerivationSource.TAXONOMY)))
    land._seed_binding_rows(cfg)
    batch = land._music(cfg).parent / "01_02_26 older batch"
    batch.mkdir(parents=True)
    _file(cfg, "1").rename(batch / "track 1.flac")
    with closing(sqlite3.connect(cfg.library.db_path)) as conn:
        conn.execute("UPDATE djmdContent SET ContentLink = ?", (land.LIBRARY_LINK,))
        conn.execute("UPDATE djmdContent SET FolderPath = ? WHERE ID = '1'", (str(batch / "track 1.flac"),))
        conn.commit()
    land._stage(cfg, silence, "One.flac")
    opened, applied, sent = rehearsal.open_area, landing.apply_native, []

    def beside(*args, **kwargs):
        area = opened(*args, **kwargs)
        if not sent:
            sent.append(1)
            sending(("1", "dislike"), folder=str(batch.relative_to(cfg.library.root)))
        return area

    def stepping_out(*args, **kwargs):
        done = applied(*args, **kwargs)
        if stray:
            (batch / "stray.flac").write_bytes(b"audio")
        return done

    monkeypatch.setattr(rehearsal, "open_area", beside)
    monkeypatch.setattr(landing, "apply_native", stepping_out)
    _code, out = drive(land._land("--rehearse"))
    assert sent and not (batch / "track 1.flac").exists(), _last(cfg)
    message = out["cause"]["message"]
    if stray:
        assert (batch / "stray.flac").exists(), message
        assert out["cause"]["reason"] == "internal-error", message
        assert f"a rehearsal changed the live folder {batch.parent}, which" in message
    else:
        assert out["cause"]["reason"] == "rehearsal-library-moved", message
        assert f"and the live folder {batch.parent} moved while the rehearsal ran, so" in message


def test_a_name_a_disk_lists_decomposed_is_the_name_recorded():
    """macOS may list an accent as two characters where rekordbox records one."""
    from cratekit.intake import rehearsal

    listed = (("Caf\u0065\u0301.flac", 1, 1, 1, False),)
    named = "/made up/Caf\u00e9.flac"
    for swiped in (rehearsal._Swiped(frozenset({named})), rehearsal._Swiped(steps={named: {(1, 1, 1): None}})):
        assert rehearsal._by_a_swipe("/made up", listed, (), swiped, {}, {})


def test_a_record_renamed_away_as_the_log_is_read_hides_none_of_the_rest(cfg, monkeypatch):
    """The atomic writer's temporary file: an empty reading would let every old record vouch."""
    from cratekit.intake import rehearsal

    log = session.log_dir(cfg)
    log.mkdir(parents=True, exist_ok=True)
    for name in ("a.json", "b.json.tmp"):
        (log / name).write_text("{}")
    read = Path.lstat

    def vanishing(self):
        if self.name == "b.json.tmp":
            raise FileNotFoundError(self)
        return read(self)

    monkeypatch.setattr(Path, "lstat", vanishing)
    assert {one[0] for one in rehearsal._logged(cfg)} == {"a.json"}


def test_another_verbs_removal_vouches_for_nothing(tree, db, switched, tmp_path, offline, monkeypatch):
    """A rehearsal of ``sync removed`` that wrote the live library would leave such a record,
    and no step in it, which no rehearsal's body notes (R-3000)."""
    from cratekit.intake import file_steps

    cfg = switched
    monkeypatch.setattr(file_steps, "leaving", lambda *_args: None)
    sending = _phone(tree, db, cfg)
    before = _watched(cfg)
    sending(("1", "dislike"))
    for one in session.log_dir(cfg).glob("*.json"):
        one.write_text(one.read_text().replace(f'"workflow": "{engine.WORKFLOW}"', '"workflow": "sync-removed"'))
    _said_as_the_defect(_judged(before), cfg, _file(cfg, "1").parent)


def test_a_file_removed_is_named_as_this_machine_spells_it(cfg):
    """A path recorded on another volume is read through the prefix map, and an accent in one form."""
    root = Path(cfg.library.root)
    rule = config.PrefixMapping(from_prefix="/Old Volume", to_prefix=str(root))
    mapped = dataclasses.replace(
        cfg, library=dataclasses.replace(cfg.library, location_prefix_map=(rule,)))
    rows = [{"columns": {"FolderPath": path}}
            for path in ("/Old Volume/Music/Caf\u0065\u0301.flac", "/Nowhere/Music/two.flac", "")]
    record = session.SessionRecord(
        session_id="made-up", workflow=engine.WORKFLOW, started="", detail={engine.RECORDED_REMOVALS_KEY: {"rows": rows}})
    assert engine.files_removed(mapped, [record]) == {f"{root}/Music/Caf\u00e9.flac"}


def test_the_file_macos_keeps_beside_a_track_leaves_with_it(tree, db, switched, tmp_path, offline):
    cfg = switched
    sending = _phone(tree, db, cfg)
    mine, other = (_file(cfg, row).with_name(f"._track {row}.flac") for row in ("1", "2"))
    for one in (mine, other):
        one.write_bytes(b"attributes")
    before = _watched(cfg)
    sending(("1", "dislike"))
    mine.unlink()
    _said_as_moved(_judged(before), cfg, mine.parent)
    other.unlink()
    _said_as_the_defect(_judged(before), cfg, mine.parent)


def test_a_dislike_that_lands_as_the_check_reads_is_refused_as_moved(
        tree, db, switched, tmp_path, offline, monkeypatch):
    """Applied once the database was read and before the folders were: it is read again after them."""
    from cratekit.intake import rehearsal

    cfg = switched
    sending = _phone(tree, db, cfg)
    before, read, sent = _watched(cfg), rehearsal.committed_content, []

    def then_a_dislike(path):
        found = read(path)
        if not sent:
            sent.append(1)
            sending(("1", "dislike"))
        return found

    monkeypatch.setattr(rehearsal, "committed_content", then_a_dislike)
    _said_as_moved(_judged(before), cfg, _file(cfg, "1").parent)
    assert not _file(cfg, "1").exists()


def test_a_dislike_recorded_as_the_witness_reads_is_one_of_the_rehearsals_own_time(
        tree, db, switched, tmp_path, offline, monkeypatch):
    """Its row left after the database was read, its file after the folders were."""
    from cratekit.intake import rehearsal

    cfg = switched
    sending = _phone(tree, db, cfg)
    file, listed, sent = _file(cfg, "1"), rehearsal._listed, []
    audio = file.read_bytes()

    def after_a_dislike(folder):
        if not sent:
            sent.append(1)
            sending(("1", "dislike"))
            file.write_bytes(audio)
        return listed(folder)

    monkeypatch.setattr(rehearsal, "_listed", after_a_dislike)
    before = _watched(cfg)
    file.unlink()
    _said_as_moved(_judged(before), cfg, file.parent)
