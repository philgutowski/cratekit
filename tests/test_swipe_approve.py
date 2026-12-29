"""U1010: any paired phone approves its waiting swipes, seeing the counts, under the Mac's rules.

``GET /api/v1/approval`` gives the counts of what the plan does and the digest
they were read from; ``POST /api/v1/approve`` names that digest and the Mac
applies it as the phone, minting the backup acknowledgment by the ages rule and
answering ``swipe.apply.confirm`` bound to the digest, under the one lock every
apply holds. Driven on U990's disposable database with each row's file on disk
and a Trash beside the library's own home, never the live library. D1 applies.
"""

from __future__ import annotations

import dataclasses
import json
import threading

import pytest

from cratekit.cli import gates, swipe_serve
from cratekit.core import config, session
from cratekit.core.exit_codes import ExitCode
from cratekit.swipe import answers, approve, auto_apply, phones, plan, service, status, store
from tests.cli_drive import drive
from tests.test_genre_favorites import SOURCE
from tests.test_session_ack_by_session import _backed_up
from tests.test_swipe_apply import _database, _file, _rows, _states
from tests.test_swipe_apply import on as on  # noqa: PLC0414
from tests.test_swipe_apply_favourites import _live
from tests.test_swipe_auto_apply import FIVE_DAYS, FOUR_DAYS, WAITS, _ready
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


@pytest.fixture
def fresh(on, gates_pass, monkeypatch):
    """The swipe and deletion modules on, ``swipe.auto_apply`` off as shipped, both backups
    four days old, and no acknowledgment: only the phone's own mint lets an apply through."""
    turned = dataclasses.replace(on, swipe=dataclasses.replace(on.swipe, auto_apply=False))
    monkeypatch.setattr(config, "load", lambda *args, **kwargs: turned)
    _backed_up(turned, files=FOUR_DAYS, database=FOUR_DAYS)
    session.ack_path(turned).unlink()
    return turned


def _app(cfg) -> service.App:
    return service.App(cfg, wiring=swipe_serve.wiring())


def _pair(app, cap: str = "remove") -> tuple[str, str]:
    with store.open_store(app.cfg) as held:
        code, _expires = phones.new_code(held, app._now(), cap=cap)
    reply = app.handle("POST", f"{API}/pair", {}, json.dumps({"code": code, "name": "p"}).encode())
    assert reply.status == 200, reply.body
    found = reply.json()
    return found["phone"], found["token"]


def _send(app, cfg, phone: str, token: str, *rows: tuple, start: int = 0) -> None:
    made = [
        {
            "phone": phone, "id": f"{phone}-{start + index}", "content_id": row[0], "artist": "",
            "title": f"track {row[0]}",
            "location": f"{cfg.library.root}/Music/track {row[0]}.flac", "kind": row[1],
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


def _shown(app, token: str) -> dict:
    reply = app.handle("GET", f"{API}/approval", {"Authorization": f"Bearer {token}"})
    assert reply.status == 200, reply.body
    return reply.json()


def _approve(app, token: str, digest) -> service.Response:
    return app.handle("POST", f"{API}/approve", {"Authorization": f"Bearer {token}"},
                      json.dumps({"digest": digest}).encode())


def _status(app, token: str) -> dict:
    reply = app.handle("GET", f"{API}/status", {"Authorization": f"Bearer {token}"})
    assert reply.status == 200, reply.body
    return reply.json()


def _waiting(tree, db, cfg, *rows: tuple):
    """The service, one phone paired that may remove, and its batch recorded, nothing applied."""
    _ready(tree, db, cfg)
    app = _app(cfg)
    assert app.runner is None
    phone, token = _pair(app)
    _send(app, cfg, phone, token, *rows)
    return app, phone, token


def _untouched(cfg, before: bytes) -> None:
    assert _database(cfg) == before
    assert _file(cfg, "1").exists()
    assert {state for state, _ in _states(cfg).values()} == {str(answers.State.WAITING)}


def _last(cfg) -> store.UnattendedRun | None:
    with store.open_store(cfg) as held:
        return store.last_run(held)


# The counts


def test_the_phone_is_shown_the_counts_and_their_digest_and_nothing_else(
    tree, db, fresh, tmp_path, offline
):
    app, _phone, token = _waiting(tree, db, fresh, ("1", "dislike"), ("4", "favorite"), ("2", "dislike"))
    shown = _shown(app, token)
    # Nothing else of the plan; beside it only whether this phone may approve a removal (U1053).
    assert set(shown) == {"version", "waiting", "digest", "counts", "may_remove", "over_limit"}
    assert shown["over_limit"] is None
    assert shown["may_remove"] is True
    # Row 2 is kept by a playlist of yours, so the plan removes one.
    assert shown["counts"] == {"remove": 1, "favourite": 1, "genres": 0, "vocals": 0, "energy": 0}
    assert shown["waiting"] is True and shown["digest"]


def test_with_nothing_waiting_the_phone_is_shown_nothing_to_approve(tree, db, fresh, tmp_path, offline):
    app, _phone, token = _waiting(tree, db, fresh)
    assert _shown(app, token) == {
        "version": 1, "waiting": False, "digest": None,
        "counts": {"remove": 0, "favourite": 0, "genres": 0, "vocals": 0, "energy": 0},
        "may_remove": True, "over_limit": None,
    }
    reply = _approve(app, token, "anything")
    assert (reply.status, reply.json()["error"]["code"]) == (409, "approval-nothing-waits")


def test_the_counts_are_read_without_writing(tree, db, fresh, tmp_path, offline):
    app, _phone, token = _waiting(tree, db, fresh, ("1", "dislike"))
    before = _database(fresh)
    _shown(app, token)
    _untouched(fresh, before)
    assert not session.ack_path(fresh).exists()
    assert _last(fresh) is None


# Approve


def test_approve_with_the_current_digest_applies_as_the_phone(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    app, phone, token = _waiting(tree, db, cfg, ("1", "dislike"), ("4", "favorite"), ("3", "vocals", "yes"))
    shown = _shown(app, token)
    assert shown["counts"]["vocals"] == 1
    reply = _approve(app, token, shown["digest"])
    assert reply.status == 200, reply.body
    assert reply.json()["outcome"] == auto_apply.APPLIED
    assert "1" not in _rows(cfg) and not _file(cfg, "1").exists()
    assert "4" in _live(cfg, SOURCE)
    states = _states(cfg)
    assert {state for state, _ in states.values()} == {str(answers.State.APPLIED)}, states
    last = _last(cfg)
    assert (last.outcome, last.run_id) == (auto_apply.APPLIED, reply.json()["run_id"])
    # The gate and its offer: the phone's answer is the digest it was shown.
    state = gates.load(last.run_id)
    decided = state.decisions[auto_apply.GATE]
    assert decided.actor == phone
    assert decided.digest == state.offers[auto_apply.GATE] == shown["digest"]
    # A plain run, not the unattended one: vocals and Liked and Disliked are its.
    assert state.argv is not None and "--unattended" not in state.argv
    assert _shown(app, token)["waiting"] is False


def test_the_audit_names_the_phone_in_the_gate_the_acknowledgment_and_the_history(
    tree, db, fresh, tmp_path, offline
):
    cfg = fresh
    app, phone, token = _waiting(tree, db, cfg, ("1", "dislike"))
    assert session.is_phone_actor(phone)
    reply = _approve(app, token, _shown(app, token)["digest"])
    assert reply.status == 200, reply.body
    run_id = reply.json()["run_id"]
    code, shown = drive(["run", "show", run_id])
    assert code == int(ExitCode.OK), shown
    assert any(f"recorded by {phone}" in one["detail"] for one in shown["data"]["checks"]), shown
    kept = session.read_acknowledgment(cfg)
    assert (kept.rule, kept.decided_by) == (session.RULE_SESSION_AGES, phone)
    with store.open_store(cfg) as held:
        by = store.applied_by(held)
    assert {one.actor for one in by.values()} == {phone}
    history = app.handle("GET", f"{API}/history", {"Authorization": f"Bearer {token}"}).json()
    (row,) = history["answers"]
    assert row["reason"].startswith(f"applied by {phone} on run {run_id} at "), row
    assert _status(app, token)["last_apply"]["actor"] == phone


def test_a_stale_digest_refuses_and_writes_and_mints_nothing(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    app, phone, token = _waiting(tree, db, cfg, ("1", "dislike"))
    old = _shown(app, token)["digest"]
    # A new answer since the counts were read changes the plan.
    _send(app, cfg, phone, token, ("4", "favorite"), start=5)
    before = _database(cfg)
    for digest in (old, "not a digest", "", None, 7):
        reply = _approve(app, token, digest)
        assert (reply.status, reply.json()["error"]["code"]) == (409, "approval-stale"), (digest, reply.body)
    _untouched(cfg, before)
    assert not session.ack_path(cfg).exists()
    assert _last(cfg) is None
    assert "4" not in _live(cfg, SOURCE)
    # The phone reads the new counts and approves those.
    fresh_digest = _shown(app, token)["digest"]
    assert fresh_digest != old
    assert _approve(app, token, fresh_digest).status == 200


def test_a_body_that_is_not_an_approval_is_refused(tree, db, fresh, tmp_path, offline):
    app, _phone, token = _waiting(tree, db, fresh, ("1", "dislike"))
    for body in (b"[]", b"nope", b'"digest"'):
        reply = app.handle("POST", f"{API}/approve", {"Authorization": f"Bearer {token}"}, body)
        assert reply.status == 400, body
    assert app.handle("GET", f"{API}/approve", {"Authorization": f"Bearer {token}"}).status == 405
    assert app.handle("POST", f"{API}/approval", {"Authorization": f"Bearer {token}"}).status == 405


@pytest.mark.parametrize("name", sorted(WAITS))
def test_each_mac_rule_refuses_writes_nothing_and_the_reply_says_why(
    tree, db, fresh, tmp_path, offline, monkeypatch, name
):
    cfg = fresh
    plant, reason = WAITS[name]
    app, _phone, token = _waiting(tree, db, cfg, ("1", "dislike"), ("2", "favorite"))
    digest = _shown(app, token)["digest"]
    before = _database(cfg)
    plant(monkeypatch, cfg)
    reply = _approve(app, token, digest)
    assert (reply.status, reply.json()["error"]["code"]) == (409, approve.WAITS), reply.body
    assert reply.json()["error"]["message"]
    _untouched(cfg, before)
    last = _last(cfg)
    assert (last.outcome, last.reason) == (auto_apply.WAITED, reason), last
    said = {auto_apply.REKORDBOX: status.REKORDBOX_OPEN, auto_apply.BACKUP: status.BACKUP_STALE}
    # The reply names the status line's code, which the phone shows until its next
    # status read; the Mac's own status, with the setting off, keeps U1009's reading,
    # since nothing here would lift a wait it said (the review's round one).
    assert reply.json()["reason"] == said.get(reason, status.NEEDS_PERSON)
    assert _status(app, token)["reason"] == status.NEEDS_PERSON


@pytest.mark.parametrize("name", ["five days", "unknown age"])
def test_a_stale_backup_mints_nothing_even_at_a_terminal(
    tree, db, fresh, tmp_path, offline, monkeypatch, name
):
    cfg = fresh
    app, _phone, token = _waiting(tree, db, cfg, ("1", "dislike"))
    digest = _shown(app, token)["digest"]
    WAITS[name][0](monkeypatch, cfg)
    # A terminal is here: the terminal rule, which checks no age, is still never used.
    monkeypatch.setattr(session, "has_controlling_terminal", lambda: True)
    reply = _approve(app, token, digest)
    assert reply.status == 409, reply.body
    assert not session.ack_path(cfg).exists()


def test_the_terminal_rule_is_never_used_for_a_phone(tree, db, fresh, tmp_path, offline, monkeypatch):
    cfg = fresh
    monkeypatch.setattr(session, "has_controlling_terminal", lambda: True)
    app, phone, token = _waiting(tree, db, cfg, ("1", "dislike"))
    assert _approve(app, token, _shown(app, token)["digest"]).status == 200
    kept = session.read_acknowledgment(cfg)
    assert (kept.rule, kept.decided_by) == (session.RULE_SESSION_AGES, phone)


def test_only_a_paired_phones_id_is_a_phone_actor():
    assert session.is_phone_actor("phone-0123456789ab")
    for other in ("phone-0123456789AB", "phone-0123456789a", "phone-0123456789abc", "phone-",
                  " phone-0123456789ab", "phone-0123456789ab\n", "cli", "session", "app", None, 1):
        assert not session.is_phone_actor(other), other
    assert all(session.by_ages(one) for one in ("session", "app", "phone-0123456789ab"))
    assert not any(session.by_ages(one) for one in ("cli", "", None, "phone-x"))


def test_a_paired_phones_id_reads_as_a_phone_actor(tmp_path, fresh):
    with store.open_store(fresh) as held:
        code, _expires = phones.new_code(held, phones.datetime.now(phones.timezone.utc))
        phone, _token = phones.exchange(held, code, "p", phones.datetime.now(phones.timezone.utc))
    assert session.is_phone_actor(phone)


def test_a_phones_answer_must_name_the_digest_it_was_shown(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    _app_, phone, _token = _waiting(tree, db, cfg, ("1", "dislike"))
    session.record_acknowledgment(cfg, decided_by=session.SESSION_ACTOR)
    code, asked = drive(["swipe", "apply"])
    assert code == int(ExitCode.DECISION_REQUIRED), asked
    before = _database(cfg)
    code, refused = drive(["run", "decide", asked["run_id"], auto_apply.GATE, "apply",
                           "--actor", phone, "--continue"])
    assert refused["cause"]["reason"] == "decision-digest-required", refused
    code, refused = drive(["run", "decide", asked["run_id"], auto_apply.GATE, "apply",
                           "--actor", phone, "--expect-digest", "other", "--continue"])
    assert refused["cause"]["reason"] == "decision-digest-mismatch", refused
    _untouched(cfg, before)


# Who may approve


def test_a_never_removes_phone_approves_only_a_plan_with_no_removal(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    app, remover, remover_token = _waiting(tree, db, cfg, ("1", "dislike"))
    marker, token = _pair(app, cap="mark")
    _send(app, cfg, marker, token, ("4", "favorite"))
    shown = _shown(app, token)
    assert shown["counts"]["remove"] == 1
    # U1053: each phone is told whether it may approve a removal, by the rule the
    # approve route holds, so a never removes phone offers no Approve for one.
    assert shown["may_remove"] is False
    assert _shown(app, remover_token)["may_remove"] is True
    before = _database(cfg)
    reply = _approve(app, token, shown["digest"])
    assert (reply.status, reply.json()["error"]["code"]) == (403, "approval-not-allowed"), reply.body
    _untouched(cfg, before)
    assert not session.ack_path(cfg).exists()
    # The remover's dislike undone, the plan holds no removal, and the marker approves the rest.
    _send(app, cfg, remover, remover_token, ("1", "undo"), start=9)
    shown = _shown(app, token)
    assert shown["counts"]["remove"] == 0 and shown["counts"]["favourite"] == 1, shown
    reply = _approve(app, token, shown["digest"])
    assert reply.status == 200, reply.body
    assert "4" in _live(cfg, SOURCE) and "1" in _rows(cfg)


def test_a_revoked_phone_approves_nothing(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    app, phone, token = _waiting(tree, db, cfg, ("1", "dislike"))
    digest = _shown(app, token)["digest"]
    other, other_token = _pair(app)
    with store.open_store(cfg) as held:
        phones.revoke(held, phone, app._now())
    before = _database(cfg)
    assert _approve(app, token, digest).status == 401
    assert app.handle("GET", f"{API}/approval", {"Authorization": f"Bearer {token}"}).status == 401
    # Revoked while its approval waited for the lock: refused inside it too.
    done = approve.approve(cfg, phone, digest, wiring=swipe_serve.wiring(), lock=threading.Lock(), by_hand=True)
    assert done.outcome == approve.REVOKED
    assert _database(cfg) == before and _file(cfg, "1").exists()
    assert not session.ack_path(cfg).exists()
    # Its waiting answers were kept by the revoke (R-2270); the other phone sees no plan.
    assert _shown(app, other_token)["waiting"] is False
    del other


def test_two_phones_approving_the_same_digest_apply_once(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    app, _phone, token = _waiting(tree, db, cfg, ("1", "dislike"), ("4", "favorite"))
    _other, other_token = _pair(app)
    digest = _shown(app, token)["digest"]
    replies: list[service.Response] = []
    start = threading.Barrier(2)

    def tap(which: str) -> None:
        start.wait()
        replies.append(_approve(app, which, digest))

    taps = [threading.Thread(target=tap, args=(one,)) for one in (token, other_token)]
    for one in taps:
        one.start()
    for one in taps:
        one.join(120)
    assert sorted(reply.status for reply in replies) == [200, 409], [r.body for r in replies]
    (refused,) = [reply for reply in replies if reply.status == 409]
    assert refused.json()["error"]["code"] in ("approval-nothing-waits", "approval-stale")
    with store.open_store(cfg) as held:
        by = store.applied_by(held)
    assert len({one.run_id for one in by.values()}) == 1
    assert "1" not in _rows(cfg)


def test_every_apply_holds_the_one_lock(on, gates_pass, monkeypatch):
    turned = dataclasses.replace(on, swipe=dataclasses.replace(on.swipe, auto_apply=True))
    app = _app(turned)
    assert app.runner is not None and app._one_apply is app.runner.guard
    held = []
    runner = auto_apply.Runner(turned, lambda _cfg: held.append(runner.guard.locked()))
    runner.kick()
    runner.join()
    assert held == [True]


def test_the_status_says_applying_while_an_approval_holds_the_lock(tree, db, fresh, tmp_path, offline):
    app, _phone, token = _waiting(tree, db, fresh, ("1", "dislike"))
    assert _status(app, token)["applying"] is False
    with app._one_apply:
        assert _status(app, token)["applying"] is True


def test_a_service_with_no_dispatcher_approves_nothing(tree, db, fresh, tmp_path, offline):
    _ready(tree, db, fresh)
    app = service.App(fresh)
    phone, token = _pair(app)
    _send(app, fresh, phone, token, ("1", "dislike"))
    reply = _approve(app, token, _shown(app, token)["digest"])
    assert reply.status == 503
    assert _file(fresh, "1").exists()


def test_a_backup_four_days_old_applies_and_five_days_old_waits(tree, db, fresh, tmp_path, offline):
    cfg = fresh
    app, _phone, token = _waiting(tree, db, cfg, ("1", "dislike"))
    digest = _shown(app, token)["digest"]
    _backed_up(cfg, files=FOUR_DAYS, database=FIVE_DAYS)
    assert _approve(app, token, digest).status == 409
    _backed_up(cfg, files=FOUR_DAYS, database=FOUR_DAYS)
    assert _approve(app, token, digest).status == 200


def test_a_run_that_offers_another_plan_than_the_phone_saw_writes_nothing(
    tree, db, fresh, tmp_path, offline, monkeypatch
):
    """The phone's digest, not the run's own offer, is what the gate is answered over: a plan
    that moved between the counts and the run, the run's plan, its rehearsal and the write
    handle agreeing among themselves, is refused as changed and nothing is written."""
    from cratekit.swipe import apply as engine
    from cratekit.swipe import apply_cli

    cfg = fresh
    app, _phone, token = _waiting(tree, db, cfg, ("1", "dislike"))
    seen = apply_cli.waiting_plan(cfg)
    assert seen.digest == _shown(app, token)["digest"]
    real = engine.plan_apply
    monkeypatch.setattr(engine, "plan_apply",
                        lambda *a, **k: dataclasses.replace(real(*a, **k), digest="moved"))
    # The counts the phone saw still read as they were when the Approve's own check plans.
    monkeypatch.setattr(apply_cli, "waiting_plan", lambda _cfg: seen)
    before = _database(cfg)
    reply = _approve(app, token, seen.digest)
    assert (reply.status, reply.json()["error"]["code"]) == (409, "approval-stale"), reply.body
    _untouched(cfg, before)
    assert _last(cfg).reason == auto_apply.STALE


def test_a_never_removes_phone_counts_a_stopped_passs_rows_to_finish_as_removals(
    tree, db, fresh, tmp_path, offline, monkeypatch
):
    """A pass stopped after its rows left leaves them to finish, which moves their files to
    the Trash: a removal, so a never removes phone sees it counted and approves nothing."""
    from cratekit.core.cause import refuse
    from cratekit.deletion import run as deletion_run

    cfg = fresh
    app, _phone, token = _waiting(tree, db, cfg, ("1", "dislike"))
    real = deletion_run.finish_removed

    def stopped(*_args, **_kwargs):
        raise refuse("rekordbox-running", "rekordbox opened while the files were finished")

    monkeypatch.setattr(deletion_run, "finish_removed", stopped)
    assert _approve(app, token, _shown(app, token)["digest"]).status == 409
    assert "1" not in _rows(cfg) and _file(cfg, "1").exists()
    monkeypatch.setattr(deletion_run, "finish_removed", real)
    marker, marker_token = _pair(app, cap="mark")
    _send(app, cfg, marker, marker_token, ("4", "favorite"))
    shown = _shown(app, marker_token)
    assert shown["counts"]["remove"] == 1, shown
    reply = _approve(app, marker_token, shown["digest"])
    assert (reply.status, reply.json()["error"]["code"]) == (403, "approval-not-allowed"), reply.body
    assert _file(cfg, "1").exists()


# Several phones on one library (U1058)


def _pair_named(app, name: str, cap: str = "remove") -> tuple[str, str]:
    with store.open_store(app.cfg) as held:
        code, _expires = phones.new_code(held, app._now(), cap=cap)
    reply = app.handle("POST", f"{API}/pair", {}, json.dumps({"code": code, "name": name}).encode())
    assert reply.status == 200, reply.body
    found = reply.json()
    return found["phone"], found["token"]


def test_one_row_disliked_on_two_phones_is_one_removal_and_both_answers_settle(
    tree, db, fresh, tmp_path, offline
):
    cfg = fresh
    app, phone, token = _waiting(tree, db, cfg, ("1", "dislike"))
    other, other_token = _pair_named(app, "Second phone")
    _send(app, cfg, other, other_token, ("1", "dislike"), start=5)
    shown = _shown(app, token)
    assert shown["counts"]["remove"] == 1
    reply = _approve(app, token, shown["digest"])
    assert reply.status == 200, reply.body
    with store.open_store(cfg) as held:
        rows = store.history(held)
        by = store.applied_by(held)
        (off,) = store.off_account(held)
    assert [(one.answer.phone, one.state) for one in rows] == [
        (phone, answers.State.APPLIED), (other, answers.State.APPLIED)]
    # One removal: the later dislike stands and names the version; one run applied both.
    assert off.arrival == rows[1].arrival and off.content_id == "1"
    assert set(by) == {rows[0].arrival, rows[1].arrival}
    assert len({one.run_id for one in by.values()}) == 1
    assert "1" not in _rows(cfg)
    assert _status(app, token)["last_apply"]["removed"] == 1


def test_a_second_phones_approve_of_an_applied_digest_names_the_phone_that_applied_it(
    tree, db, fresh, tmp_path, offline
):
    cfg = fresh
    _ready(tree, db, cfg)
    app = _app(cfg)
    first, first_token = _pair_named(app, "First phone")
    _second, second_token = _pair_named(app, "Second phone")
    _send(app, cfg, first, first_token, ("1", "dislike"))
    digest = _shown(app, second_token)["digest"]
    assert _approve(app, first_token, digest).status == 200
    before = _database(cfg)
    refused = _approve(app, second_token, digest)
    assert refused.status == 409
    found = refused.json()
    assert found["error"]["code"] in ("approval-nothing-waits", "approval-stale")
    assert found["applied_by"] == "First phone"
    assert "already applied" in found["error"]["message"] and "First phone" in found["error"]["message"]
    assert _database(cfg) == before
    # A digest nobody applied is refused as before, naming no phone.
    stale = _approve(app, second_token, "a-digest-nobody-was-shown")
    assert stale.status == 409 and "applied_by" not in stale.json()


def test_two_phones_approving_at_once_apply_once_and_the_other_hears_who(
    tree, db, fresh, tmp_path, offline
):
    cfg = fresh
    _ready(tree, db, cfg)
    app = _app(cfg)
    first, first_token = _pair_named(app, "First phone")
    second, second_token = _pair_named(app, "Second phone")
    _send(app, cfg, first, first_token, ("1", "dislike"), ("4", "favorite"))
    digest = _shown(app, first_token)["digest"]
    replies: dict[str, service.Response] = {}
    start = threading.Barrier(2)

    def tap(name: str, token: str) -> None:
        start.wait()
        replies[name] = _approve(app, token, digest)

    taps = [threading.Thread(target=tap, args=one)
            for one in (("First phone", first_token), ("Second phone", second_token))]
    for one in taps:
        one.start()
    for one in taps:
        one.join(120)
    (won,) = [name for name, reply in replies.items() if reply.status == 200]
    (lost,) = [reply for reply in replies.values() if reply.status == 409]
    assert lost.json()["applied_by"] == won
    with store.open_store(cfg) as held:
        by = store.applied_by(held)
        off = store.off_account(held)
    assert len({one.run_id for one in by.values()}) == 1 and len(off) == 1
    assert {one.actor for one in by.values()} == {first if won == "First phone" else second}


def _states_by_phone(cfg, row: str) -> dict[str, tuple[str, str]]:
    with store.open_store(cfg) as held:
        return {one.answer.phone: (str(one.state), one.reason) for one in store.history(held)
                if one.answer.content_id == row}


def test_a_kept_dislike_settles_with_the_other_phones_dislike_of_its_row(tree, db, fresh, tmp_path, offline):
    """Row 2 sits in a playlist of yours: both phones' dislikes settle kept, none left waiting."""
    cfg = fresh
    _ready(tree, db, cfg)
    app = _app(cfg)
    first, first_token = _pair_named(app, "First phone")
    second, second_token = _pair_named(app, "Second phone")
    _send(app, cfg, first, first_token, ("2", "dislike"), ("1", "dislike"))
    _send(app, cfg, second, second_token, ("2", "dislike"), start=5)
    assert _approve(app, first_token, _shown(app, first_token)["digest"]).status == 200
    states = _states_by_phone(cfg, "2")
    assert set(states) == {first, second}
    assert {state for state, _reason in states.values()} == {str(answers.State.KEPT)}
    assert all("Warmup" in reason for _state, reason in states.values())
    assert "1" not in _rows(cfg) and "2" in _rows(cfg)


def test_a_marked_dislike_settles_with_the_other_phones_dislike_of_its_row(tree, db, fresh, tmp_path, offline):
    """The later dislike comes from a phone paired as never removes: both settle marked, nothing waits."""
    cfg = fresh
    _ready(tree, db, cfg)
    app = _app(cfg)
    first, first_token = _pair_named(app, "First phone")
    second, second_token = _pair_named(app, "Second phone", cap="mark")
    _send(app, cfg, first, first_token, ("1", "dislike"))
    _send(app, cfg, second, second_token, ("1", "dislike"), start=5)
    shown = _shown(app, first_token)
    assert shown["counts"]["remove"] == 0
    assert _approve(app, first_token, shown["digest"]).status == 200
    assert _states_by_phone(cfg, "1") == {
        first: (str(answers.State.KEPT), plan.MARKED_WHY), second: (str(answers.State.KEPT), plan.MARKED_WHY)}
    assert "1" in _rows(cfg)
    assert _status(app, first_token)["waiting"] == 0
