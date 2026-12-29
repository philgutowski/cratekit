"""U1187: a landing waiting at its gate can be approved from a paired phone.

Decided by Phillip on 2026-12-22, "Yes with app rules". Off for every phone
until it is turned on for that phone at the Mac; on, the phone is shown the
landing's counts and digest and nothing else of the plan, and its Approve lands
it as the phone under the menu bar app's own rule. Every refusal writes
nothing. All on the disposable native database, through the service's own
routes and the real dispatcher.
"""

from __future__ import annotations

import dataclasses
import json
import threading
from datetime import timedelta
from types import MappingProxyType, SimpleNamespace

import pytest

from cratekit import cli
from cratekit.cli import gates, swipe_serve
from cratekit.core import config, preflight, session
from cratekit.core.backup_lock import RUNNING, STATE_KEY
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import land_native, rehearsal
from cratekit.modules.tools import backup_alone
from cratekit.swipe import auto_apply, landing, phones, service, status, store
from tests import test_intake_land_native as land
from tests.cli_drive import drive
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414
from tests.test_intake_land_rehearse import _bytes, _database
from tests.test_rehearsal_scoped import BOTH, _elsewhere, _refused, _said_minted
from tests.test_session_ack_by_session import _backed_up

API = service.PREFIX
FOUR_DAYS = timedelta(days=4)
FIVE_DAYS = timedelta(days=5)
#: A phone id of the paired shape that no pairing made, for an answer typed at a terminal.
TYPED_PHONE = "phone-0123456789ab"


@pytest.fixture
def cfg(native_library, silence):
    """The native library with the swipe module on, One.flac staged, both backups four
    days old, and no acknowledgment once a test brings the landing to its gate: only
    the phone's own mint lets it through."""
    found, _root = native_library
    explicit = MappingProxyType({**found.modules.explicit, "swipe": True})
    cfg = dataclasses.replace(found, modules=dataclasses.replace(found.modules, explicit=explicit))
    config.save(cfg)
    config.reset_cache()
    land._stage(cfg, silence, "One.flac")
    _backed_up(cfg, files=FOUR_DAYS, database=FOUR_DAYS)
    return cfg


def _rehearsed() -> None:
    code, rehearsed = drive(land._land("--rehearse"))
    assert code == int(ExitCode.OK), rehearsed


def _waiting() -> dict:
    """The landing brought to its gate and left there, as a pass leaves it, and the
    acknowledgment the terminal minted for it gone."""
    cfg = config.load()
    try:
        return land._asked(land._land())
    finally:
        session.ack_path(cfg).unlink(missing_ok=True)


def _app(cfg) -> service.App:
    return service.App(cfg, wiring=swipe_serve.wiring())


def _pair(app, *, cap: str = "remove", name: str = "p", landing_on: bool = True) -> tuple[str, str]:
    with store.open_store(app.cfg) as held:
        code, _expires = phones.new_code(held, app._now(), cap=cap)
    reply = app.handle("POST", f"{API}/pair", {}, json.dumps({"code": code, "name": name}).encode())
    assert reply.status == 200, reply.body
    found = reply.json()
    if landing_on:
        with store.open_store(app.cfg) as held:
            phones.set_landing(held, found["phone"], True)
    return found["phone"], found["token"]


def _shown(app, token: str) -> dict:
    reply = app.handle("GET", f"{API}/landing", {"Authorization": f"Bearer {token}"})
    assert reply.status == 200, reply.body
    return reply.json()


def _land(app, token: str, run_id, digest) -> service.Response:
    return app.handle("POST", f"{API}/land", {"Authorization": f"Bearer {token}"},
                      json.dumps({"run_id": run_id, "digest": digest}).encode())


def _untouched(cfg, staged: dict, database: str) -> None:
    assert land._landed_rows(cfg) == []
    assert _bytes(land._staging(cfg)) == staged
    assert _database(cfg) == database
    assert not land._music(cfg).exists()


def _undecided(run_id: str) -> None:
    assert landing.GATE not in gates.load(run_id).decisions


def _ready(cfg, *, rehearse: bool = True, **paired):
    """A rehearsed landing waiting at its gate, the service, one phone paired."""
    if rehearse:
        _rehearsed()
    asked = _waiting()
    app = _app(cfg)
    phone, token = _pair(app, **paired)
    return app, phone, token, asked


# Off until the Mac turns it on


def test_landing_approval_is_off_for_every_phone_until_turned_on_at_the_mac(cfg):
    app = _app(cfg)
    phone, _token = _pair(app, landing_on=False)
    code, listed = drive(["swipe", "phones"])
    assert code == int(ExitCode.OK), listed
    assert [one["landing"] for one in listed["data"]["items"]] == [False]
    code, turned = drive(["swipe", "phones", "--landing-on", phone])
    assert code == int(ExitCode.OK), turned
    assert [one["landing"] for one in turned["data"]["items"]] == [True]
    code, back = drive(["swipe", "phones", "--landing-off", phone])
    assert [one["landing"] for one in back["data"]["items"]] == [False]


def test_a_phone_with_landing_approval_off_is_offered_nothing_and_lands_nothing(cfg):
    app, _phone, token, asked = _ready(cfg, landing_on=False)
    shown = _shown(app, token)
    assert shown["enabled"] is False and shown["waiting"] is False
    assert (shown["digest"], shown["run_id"], shown["counts"], shown["playlists"]) == (None, None, None, [])
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    reply = _land(app, token, asked["run_id"], asked["cause"]["detail"]["shown"]["digest"])
    assert reply.status == 403 and reply.json()["error"]["code"] == "landing-not-allowed"
    _untouched(cfg, staged, database)
    _undecided(asked["run_id"])


# On: the counts, and an Approve that lands


def test_on_a_never_removes_phone_sees_the_counts_and_its_approve_lands_as_the_phone(cfg):
    app, phone, token, asked = _ready(cfg, cap="mark")
    shown = _shown(app, token)
    assert shown["enabled"] is True and shown["waiting"] is True
    assert shown["run_id"] == asked["run_id"]
    assert shown["digest"] == asked["cause"]["detail"]["shown"]["digest"]
    assert shown["counts"] == {"land": 1, "set_aside": 0, "present": 0}
    assert len(shown["playlists"]) == 1 and land.BATCH in shown["playlists"][0]
    assert set(shown) == {"version", "enabled", "waiting", "run_id", "digest", "counts", "playlists", "note"}
    reply = _land(app, token, shown["run_id"], shown["digest"])
    assert reply.status == 200, reply.body
    assert reply.json()["outcome"] == landing.APPLIED
    assert [row[1].rsplit(" - ", 1)[-1] for row in land._landed_rows(cfg)] == ["One"]
    decided = gates.load(asked["run_id"]).decisions[landing.GATE]
    assert (decided.actor, decided.option) == (phone, "apply")
    kept = session.read_acknowledgment(cfg)
    assert kept is not None and kept.decided_by == phone
    # Landed, nothing waits: the phone is shown nothing more.
    assert _shown(app, token)["waiting"] is False


def test_a_stale_digest_refuses_and_records_nothing(cfg):
    app, _phone, token, asked = _ready(cfg)
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    reply = _land(app, token, asked["run_id"], "0" * 64)
    assert reply.status == 409 and reply.json()["error"]["code"] == "landing-stale"
    other = _land(app, token, "another-run", _shown(app, token)["digest"])
    assert other.status == 409 and other.json()["error"]["code"] == "landing-stale"
    _untouched(cfg, staged, database)
    _undecided(asked["run_id"])
    assert session.read_acknowledgment(cfg) is None


def test_a_landing_that_moved_since_the_phone_read_it_plans_again_and_writes_nothing(cfg, silence):
    """The run still offers the digest the phone was shown, but the folder changed: the
    continued landing plans again, its bound gate refuses, and the new counts are shown."""
    app, _phone, token, asked = _ready(cfg)
    shown = _shown(app, token)
    land._stage(cfg, silence, "Two.flac")
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    reply = _land(app, token, shown["run_id"], shown["digest"])
    assert reply.status == 409, reply.body
    assert reply.json()["error"]["code"] == "landing-stale"
    _untouched(cfg, staged, database)
    again = _shown(app, token)
    assert again["run_id"] == asked["run_id"] and again["digest"] != shown["digest"]
    assert again["counts"]["land"] == 2


@BOTH
def test_a_landing_approval_the_mac_refuses_beside_a_rehearsal_is_never_said_to_be_its_write(
        cfg, silence, monkeypatch, rehearse):
    """R-2973: the phone's mint alone, by the real service, moves the acknowledgment only."""
    app, phone, token, _asked = _ready(cfg)
    shown = _shown(app, token)
    land._stage(cfg, silence, "Two.flac")
    session.record_acknowledgment(cfg, terminal=lambda: True)
    opened, replies = rehearsal.open_area, []

    def approving(*args, **kwargs):
        area = opened(*args, **kwargs)
        if not replies:
            # The service is another process: it acts outside the rehearsal's redirection.
            _elsewhere(lambda: replies.append(_land(app, token, shown["run_id"], shown["digest"])))
        return area

    monkeypatch.setattr(rehearsal, "open_area", approving)
    cause = _refused(rehearse, cfg, lambda: None)
    (reply,) = replies
    assert reply.status == 409 and reply.json()["error"]["code"] == "landing-stale"
    assert session.read_acknowledgment(cfg).decided_by == phone
    _said_minted(cause, cfg)


def test_a_second_phone_approving_the_same_landing_is_told_which_phone_landed_it(cfg):
    app, _phone, token, _asked = _ready(cfg, name="Fixture Phone A")
    _second, again = _pair(app, name="Fixture Phone B")
    shown = _shown(app, token)
    assert _land(app, token, shown["run_id"], shown["digest"]).status == 200
    reply = _land(app, again, shown["run_id"], shown["digest"])
    assert reply.status == 409, reply.body
    assert reply.json()["error"]["code"] == "landing-nothing-waits"
    assert reply.json()["applied_by"] == "Fixture Phone A"
    assert len(land._landed_rows(cfg)) == 1


# The Mac's rules, each refusing with nothing written


def test_rekordbox_running_refuses_and_records_nothing(cfg, monkeypatch):
    app, _phone, token, asked = _ready(cfg)
    shown = _shown(app, token)
    monkeypatch.setattr(status.session, "rekordbox_processes_running", lambda **_: True)
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    reply = _land(app, token, shown["run_id"], shown["digest"])
    assert reply.status == 409 and reply.json()["error"]["code"] == "landing-waits"
    assert reply.json()["reason"] == status.REKORDBOX_OPEN
    assert "rekordbox" in reply.json()["error"]["message"]
    _untouched(cfg, staged, database)
    _undecided(asked["run_id"])
    assert session.read_acknowledgment(cfg) is None


def test_a_backup_five_days_old_refuses_and_records_nothing(cfg):
    app, _phone, token, asked = _ready(cfg)
    shown = _shown(app, token)
    _backed_up(cfg, files=FIVE_DAYS)
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    reply = _land(app, token, shown["run_id"], shown["digest"])
    assert reply.status == 409 and reply.json()["reason"] == status.BACKUP_STALE
    _untouched(cfg, staged, database)
    _undecided(asked["run_id"])
    assert session.read_acknowledgment(cfg) is None


def test_the_volume_away_refuses_and_records_nothing(cfg, monkeypatch):
    app, _phone, token, asked = _ready(cfg)
    shown = _shown(app, token)
    monkeypatch.setattr(preflight, "default_identity_provider", lambda: (lambda _path: "another-volume"))
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    reply = _land(app, token, shown["run_id"], shown["digest"])
    assert reply.status == 409 and reply.json()["reason"] == status.VOLUME_AWAY
    _untouched(cfg, staged, database)
    _undecided(asked["run_id"])


def test_a_differs_in_writes_verdict_refuses_and_writes_nothing(cfg, silence):
    _rehearsed()
    land._stage(cfg, silence, "Two.flac")
    app, _phone, token, _asked = _ready(cfg, rehearse=False)
    shown = _shown(app, token)
    assert shown["counts"]["land"] == 2
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    reply = _land(app, token, shown["run_id"], shown["digest"])
    assert reply.status == 409, reply.body
    assert reply.json()["error"]["code"] == "landing-waits"
    assert reply.json()["reason"] == land_native.REHEARSAL_VERDICT_REFUSED
    assert "paired phone" in reply.json()["error"]["message"]
    _untouched(cfg, staged, database)


def test_a_revoked_phone_approves_nothing(cfg):
    app, phone, token, asked = _ready(cfg)
    shown = _shown(app, token)
    with store.open_store(cfg) as held:
        phones.revoke(held, phone, app._now())
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    assert _land(app, token, shown["run_id"], shown["digest"]).status == 401
    _untouched(cfg, staged, database)
    _undecided(asked["run_id"])


def test_a_phone_turned_off_while_it_waited_approves_nothing(cfg):
    app, phone, token, asked = _ready(cfg)
    shown = _shown(app, token)
    with store.open_store(cfg) as held:
        phones.set_landing(held, phone, False)
    reply = _land(app, token, shown["run_id"], shown["digest"])
    assert reply.status == 403
    _undecided(asked["run_id"])


# A phone's id takes the app's verdict rule, whatever route records it


@pytest.mark.rehearsal_unproven
def test_a_phone_id_answering_through_run_decide_takes_the_apps_verdict_rule(cfg):
    """No rehearsal kept: a session's answer would apply over it, a phone's is refused."""
    asked = _waiting()
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    digest = asked["cause"]["detail"]["shown"]["digest"]
    session.record_acknowledgment(cfg, decided_by=TYPED_PHONE)
    code, acted = drive([
        "run", "decide", asked["run_id"], landing.GATE, "apply", "--actor", TYPED_PHONE,
        "--expect-digest", digest, "--continue",
    ])
    assert code == int(ExitCode.REFUSED_BY_POLICY), acted
    cause = acted["cause"]
    assert cause["reason"] == land_native.REHEARSAL_VERDICT_REFUSED
    assert cause["detail"]["actor"] == TYPED_PHONE
    assert f"the paired phone {TYPED_PHONE}" in cause["message"]
    _untouched(cfg, staged, database)


@pytest.mark.parametrize("actor", ["app", TYPED_PHONE, "phone-unpaired-shape"])
def test_the_app_and_every_phone_spelled_id_are_answered_by_the_app(actor):
    state = SimpleNamespace(decisions={landing.GATE: SimpleNamespace(actor=actor)})
    assert gates.Gates(state=state).answered_by_app(landing.GATE) is True


@pytest.mark.parametrize("actor", ["session", "cli", "a-person", "phones"])
def test_a_session_or_a_person_is_not_answered_by_the_app(actor):
    state = SimpleNamespace(decisions={landing.GATE: SimpleNamespace(actor=actor)})
    assert gates.Gates(state=state).answered_by_app(landing.GATE) is False


# Only the landing's own gate is ever dealt


def _offered(*waiting: dict, unreadable: tuple[str, ...] = ()):
    wired = auto_apply.Wiring(dispatch=lambda argv: None, offered=lambda *_: None, actor="app",
                              landings=lambda: (list(waiting), list(unreadable)))
    return landing.offered(wired)


_SHOWN = {"adds": 3, "left in staging": 1, "already present": 2,
          "playlist": "2026-12-01_fixture under INBOX (row 7)"}


def _one(gate: str = landing.GATE, verb: str = landing.VERB, run_id: str = "run-a", **shown) -> dict:
    return {"run_id": run_id, "verb": verb, "gate": gate, "digest": "d" * 64, "shown": {**_SHOWN, **shown}}


@pytest.mark.parametrize("gate,verb", [
    ("sync.pair.rekordbox", "sync.pair"), ("sync.pair.account", "sync.pair"),
    ("metadata.mytags_vocals.confirm", "metadata.mytags-vocals"),
    ("intake.land.confirm", landing.VERB), (landing.GATE, "sync.land"),
])
def test_a_pair_vocals_or_other_gate_is_never_dealt(gate, verb):
    assert _offered(_one(gate=gate, verb=verb)) == (None, landing.NONE_WAITS)


def test_one_landing_is_dealt_with_its_counts_and_playlists():
    found, why = _offered(_one(), _one(gate="sync.pair.rekordbox", verb="sync.pair", run_id="run-b"))
    assert why == ""
    assert found == landing.Offer("run-a", "d" * 64, {"land": 3, "set_aside": 1, "present": 2},
                                  ("2026-12-01_fixture under INBOX (row 7)",))


def test_two_landings_or_an_unread_record_deal_neither():
    assert _offered(_one(), _one(run_id="run-b")) == (None, landing.MANY_WAIT)
    assert _offered(_one(), unreadable=("run-c",)) == (None, landing.UNREAD)


@pytest.mark.parametrize("broken", [{"adds": None}, {"adds": True}, {"adds": -1}, {"left in staging": "1"},
                                    {"playlist": None}, {"account playlists": "Fixture Mix"}])
def test_a_screen_whose_counts_cannot_be_read_is_never_dealt(broken):
    assert _offered(_one(**broken)) == (None, landing.UNCOUNTED)


def test_the_account_playlists_and_a_written_batch_are_each_named():
    split = {"account playlists": ["Fixture Mix (2 file(s))"], "batch playlist holds": "1 file(s) no account playlist claimed"}
    found, _ = _offered(_one(**split))
    assert found.playlists == ("Fixture Mix (2 file(s))", _SHOWN["playlist"])
    found, _ = _offered(_one(**{**split, "batch playlist holds": "nothing, so it is not written"}))
    assert found.playlists == ("Fixture Mix (2 file(s))",)


def test_the_reader_names_the_landing_a_run_waits_with(cfg):
    asked = _waiting()
    waiting, unreadable = swipe_serve.landings()
    assert unreadable == []
    assert [(one["run_id"], one["verb"], one["gate"]) for one in waiting] == [
        (asked["run_id"], landing.VERB, landing.GATE)]
    assert waiting[0]["digest"] == asked["cause"]["detail"]["shown"]["digest"]


def test_a_run_record_the_reader_cannot_read_is_named_and_nothing_is_offered(cfg):
    """Review round one: a record that does not read is said, never skipped as no landing."""
    asked = _waiting()
    (gates.run_dir() / "unreadable-run.json").write_text("{not json", encoding="utf-8")
    waiting, unreadable = swipe_serve.landings()
    assert unreadable == ["unreadable-run"]
    assert [one["run_id"] for one in waiting] == [asked["run_id"]]
    app = _app(cfg)
    _phone, token = _pair(app)
    shown = _shown(app, token)
    assert (shown["waiting"], shown["note"]) == (False, landing.UNREAD)
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    reply = _land(app, token, asked["run_id"], asked["cause"]["detail"]["shown"]["digest"])
    assert reply.status == 409 and reply.json()["error"]["code"] == "landing-nothing-waits"
    _untouched(cfg, staged, database)


def test_a_phone_revoked_while_its_approve_waited_for_the_lock_is_refused_as_revoked(cfg):
    """Review round one: past the token check, the phone is read again under the lock."""
    app, phone, _token, asked = _ready(cfg)
    with store.open_store(cfg) as held:
        phones.revoke(held, phone, app._now())
    done = landing.approve(cfg, phone, asked["run_id"], asked["cause"]["detail"]["shown"]["digest"],
                           wiring=app.wiring, lock=app._one_apply)
    assert done.outcome == landing.REVOKED
    _undecided(asked["run_id"])


# Beside a backup of the database (U1237)


def test_a_landing_approved_during_a_backup_records_no_answer_and_lands_after(cfg):
    app, _phone, token, asked = _ready(cfg)
    shown = _shown(app, token)
    with backup_alone.held(cfg, job_id="job-9"):
        reply = _land(app, token, shown["run_id"], shown["digest"])
        assert reply.status == 409 and reply.json()["error"]["code"] == "landing-waits"
        assert reply.json()["reason"] == RUNNING
        _undecided(asked["run_id"])
    again = _shown(app, token)
    assert (again["run_id"], again["digest"]) == (shown["run_id"], shown["digest"])
    assert _land(app, token, again["run_id"], again["digest"]).status == 200


def test_no_backup_starts_between_a_landings_answer_and_its_write(cfg, monkeypatch):
    met = []

    class Asked:
        exit_code = 0
        cause = None

    def driven(_argv, **_):
        handle, had = config.lock_now(config.state_path(STATE_KEY, cfg))
        handle.close()
        met.append(had)
        return Asked

    monkeypatch.setattr(landing, "_phone", lambda cfg, phone: (True, True))
    monkeypatch.setattr(landing, "offered", lambda wiring: (landing.Offer("r", "d", {}, ()), ""))
    monkeypatch.setattr(landing.status, "blockers", lambda cfg: [])
    monkeypatch.setattr(session, "record_acknowledgment", lambda cfg, **_: None)
    monkeypatch.setattr(cli, "dispatch", driven)
    done = landing.approve(
        cfg, "phone:p", "r", "d", lock=threading.Lock(), wiring=swipe_serve.wiring())
    assert done.outcome == landing.APPLIED and met == [False]
    # Let go again, and a run's plan or its answer of no holds nothing.
    for line in (["swipe", "apply"], ["run", "decide", "r", "g", "abort"]):
        assert swipe_serve.dispatch(line) is Asked
    assert met == [False, True, True]
