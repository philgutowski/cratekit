"""U1138: the scoped verdict, the refusal, the live state witness and the area's history.

The three visit verbs are driven in their own suites; here each piece of
``cratekit.intake.rehearsal_scoped`` is held to the brief on its own, over a
disposable library, expected values written out from the brief.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import threading
from contextlib import closing
from datetime import timedelta

import pytest

from cratekit.core import config, session
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode, Remedy
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_scoped, rehearsal_verbs
from cratekit.swipe import answers, store
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_session_ack_by_session import _backed_up

VERB = rehearsal_verbs.Verb(name="a made up verb", rehearse="crate made up --rehearse")
KEY = {"scope": "made-up"}
TODAY = "f" * 64
OTHER = "e" * 64


def _needed(*, required: bool = True, fingerprint: str = TODAY) -> rehearsal_rule.Requirement:
    return rehearsal_rule.Requirement(
        verb=VERB.name,
        classified=rehearsal_rule.Classified(adds=0, changes=1, changed=("a change",)),
        fingerprint=fingerprint,
        reasons=("the plan holds 1 change(s)",) if required else (),
    )


def _kept(run_id: str, digest: str, plan: list[str], fingerprint: str = TODAY) -> None:
    rehearsal.record(
        run_id, verb=VERB.name, key=KEY, digest=digest, plan=plan, facts={},
        fingerprint=fingerprint,
    )


def _verdict(digest: str, plan: list[str], **needed) -> dict:
    return rehearsal_scoped.verdict(VERB, KEY, digest=digest, plan=plan, needed=_needed(**needed))


def test_no_rehearsal_of_the_scope_reads_none(native_library):
    found = _verdict("d1", ["row = 1"])
    assert found["verdict"] == "none" and found["lines"] == []


def test_the_same_digest_of_todays_code_reads_equal(native_library):
    _kept("run-a", "d1", ["row = 1"])
    found = _verdict("d1", ["row = 1"])
    assert found["verdict"] == "equal" and found["rehearsal_run"] == "run-a", found


def test_another_plan_of_the_scope_reads_differs_naming_each_line(native_library):
    _kept("run-a", "d1", ["row = 1", "row = 2"])
    found = _verdict("d2", ["row = 1", "row = 3"])
    assert found["verdict"] == "differs-in-writes", found
    assert found["lines"] == ["- row = 2", "+ row = 3"], found


def test_a_digest_that_differs_with_no_line_differing_is_named_by_its_digest(native_library):
    _kept("run-a", "d1", ["row = 1"])
    found = _verdict("d2", ["row = 1"])
    assert found["verdict"] == "differs-in-writes"
    assert found["lines"] == ['- plan digest = "d1"', '+ plan digest = "d2"'], found


def test_the_same_digest_of_other_write_code_reads_differs(native_library):
    _kept("run-a", "d1", ["row = 1"], fingerprint=OTHER)
    found = _verdict("d1", ["row = 1"])
    assert found["verdict"] == "differs-in-writes", found
    assert found["lines"] == [
        f"- write code = {json.dumps(OTHER)}", f"+ write code = {json.dumps(TODAY)}",
    ], found


def test_an_equal_rehearsal_is_found_beside_another_kept_in_the_same_second(native_library):
    _kept("run-a", "d1", ["row = 1"])
    _kept("run-b", "d0", ["row = 0"])
    found = _verdict("d1", ["row = 1"])
    assert found["verdict"] == "equal" and found["rehearsal_run"] == "run-a", found


def test_an_equal_digest_of_other_code_beside_one_of_todays_reads_the_todays(native_library):
    _kept("run-a", "d1", ["row = 1"], fingerprint=OTHER)
    _kept("run-b", "d1", ["row = 1"])
    assert _verdict("d1", ["row = 1"])["rehearsal_run"] == "run-b"


def test_the_lines_shown_are_cut_and_the_rest_counted(native_library):
    _kept("run-a", "d1", [f"row = {n}" for n in range(30)])
    found = _verdict("d2", [])
    assert len(found["lines"]) == rehearsal_scoped.LINES_SHOWN and found["more_lines"] == 10
    shown = rehearsal_scoped.facts(_needed(), found)
    assert shown["rehearsal differs"][-1] == "and 10 more line(s)", shown


def test_an_apply_over_anything_but_equal_is_refused_naming_the_command(native_library):
    for found in (_verdict("d1", []), {**_verdict("d1", []), "verdict": "differs-in-writes"}):
        with pytest.raises(CratekitError) as refused:
            rehearsal_scoped.assert_may_apply(VERB, "a.gate", found, _needed(), actor="session")
        cause = refused.value.cause
        assert cause.reason == "rehearsal-required"
        assert "crate made up --rehearse" in cause.message, cause.message
        assert cause.detail["rehearse"] == "crate made up --rehearse"


def test_an_apply_the_rule_does_not_require_a_rehearsal_for_passes(native_library):
    found = _verdict("d1", [])
    rehearsal_scoped.assert_may_apply(VERB, "a.gate", found, _needed(required=False), actor="app")
    _kept("run-a", "d1", [])
    rehearsal_scoped.assert_may_apply(
        VERB, "a.gate", _verdict("d1", []), _needed(), actor="session"
    )


def test_a_write_to_the_live_library_state_is_named_and_the_areas_root_is_not(native_library):
    cfg, _root = native_library
    before = rehearsal_scoped.state_listing(cfg)
    areas = rehearsal.volume_root(cfg) / "an-area"
    areas.mkdir(parents=True)
    (areas / "copied.json").write_text("{}")
    rehearsal_scoped._assert_state_untouched(cfg, before)
    (config.library_state_dir(cfg) / "written.json").write_text("{}")
    with pytest.raises(CratekitError) as refused:
        rehearsal_scoped._assert_state_untouched(cfg, before)
    assert refused.value.cause.reason == "internal-error"
    assert "written.json" in refused.value.cause.message


def test_the_area_carries_the_session_log_only_when_asked(native_library):
    cfg, _root = native_library
    log = config.state_path("session_log", cfg)
    log.mkdir(parents=True, exist_ok=True)
    (log / "a-record.json").write_text("{}")
    for history, carried in ((False, False), (True, True)):
        area = rehearsal.open_area(cfg, f"run-{history}", history=history)
        try:
            copied = config.state_path("session_log", area.cfg) / "a-record.json"
            assert copied.is_file() is carried, (history, copied)
            assert rehearsal_scoped.copied(area)["library state bytes"] >= 0
        finally:
            rehearsal.remove(area)
        assert rehearsal_scoped.area_removed(area)


def test_an_area_the_removal_left_is_said_left_and_never_removed(native_library):
    assert rehearsal_scoped.removal_said({"area removed": True}) == "the rehearsal area was removed"
    said = rehearsal_scoped.removal_said({"area removed": False, "area left": ["/a", "/b"]})
    assert said == "the rehearsal area could not be removed and is left at /a, /b"


def test_the_backup_facts_and_the_locks_another_process_writes_are_not_witnessed(native_library):
    cfg, _root = native_library
    facts = config.state_path("backup_facts", cfg)
    facts.parent.mkdir(parents=True, exist_ok=True)
    before = rehearsal_scoped.state_listing(cfg)
    facts.write_text('{"written": "by the menu bar app"}')
    (config.library_state_dir(cfg) / "a.lock").write_text("held")
    rehearsal_scoped._assert_state_untouched(cfg, before)


def test_the_backup_facts_writers_temporary_file_is_not_witnessed(native_library):
    cfg, _root = native_library
    facts = config.state_path("backup_facts", cfg)
    facts.parent.mkdir(parents=True, exist_ok=True)
    before = rehearsal_scoped.state_listing(cfg)
    (facts.parent / "tmpabc123.tmp").write_text("{}")
    rehearsal_scoped._assert_state_untouched(cfg, before)


def test_a_removal_that_left_the_area_is_said_on_success_and_on_failure(
        native_library, monkeypatch):
    cfg, _root = native_library
    monkeypatch.setattr(rehearsal, "remove", lambda area: None)

    def body(area):
        return "d1", ["row = 1"], {}

    kept = rehearsal_scoped.rehearse(cfg, "run-left", VERB, key=KEY, body=body, needed=_needed())
    assert kept["area removed"] is False and kept["area left"], kept

    def fails(area):
        raise RuntimeError("a fault on the copy")

    with pytest.raises(CratekitError) as refused:
        rehearsal_scoped.rehearse(cfg, "run-fails", VERB, key=KEY, body=fails, needed=_needed())
    assert "the rehearsal area could not be removed and is left at" in refused.value.cause.message
    assert refused.value.cause.detail["rehearsal_area_removed"] is False


# The phones' answers store, opened by the swipe service for each request (R-2961)


def _answer(number: int) -> answers.Answer:
    return answers.Answer(
        phone="a made up phone", answer_id=f"id-{number}", content_id=str(number),
        artist="A Made Up Artist", title="A Made Up Title", location="/made/up.flac",
        kind=answers.Kind.LIKE, value="", phone_time="2026-12-23T01:00:00.000000Z",
    )


def _send(held: store.AnswerStore, number: int) -> None:
    replies = store.record(held, [_answer(number)], now="2026-12-23T01:00:01.000000Z")
    assert [one.outcome for one in replies] == [store.RECORDED]


@pytest.fixture
def answered(native_library):
    """The live config and its answers store, one answer recorded and every connection closed."""
    cfg, _root = native_library
    with store.open_store(cfg) as held:
        _send(held, 1)
    path = store.store_path(cfg)
    assert path.is_file() and not _log(path).exists()
    return cfg, path


def _log(path):
    return path.with_name(path.name + "-wal")


def _scoped(cfg, during):
    def body(_area):
        during()
        return "d1", ["row = 1"], {}

    return rehearsal_scoped.rehearse(cfg, "run-made-up", VERB, key=KEY, body=body, needed=_needed())


def _verbs(cfg, during):
    def write(_cfg, _db):
        during()
        return {}

    return rehearsal_verbs.rehearse(
        cfg, "run-made-up", VERB, digest="d1", plan=["row = 1"], needed=_needed(), write=write,
        witness_state=True,
    )


BOTH = pytest.mark.parametrize("rehearse", [_scoped, _verbs], ids=["scoped", "verbs"])


def _refused(rehearse, cfg, during):
    with pytest.raises(CratekitError) as refused:
        rehearse(cfg, during)
    assert not (rehearsal.local_root() / "run-made-up.json").exists(), "a refusal was recorded"
    return refused.value.cause


def _said_moved(cause, path) -> None:
    """The brief's refusal: the store moved while the rehearsal ran, plan again."""
    assert cause.reason == "rehearsal-library-moved"
    assert cause.code is ExitCode.EXTERNAL_WRITER
    assert cause.remediation.remedy is Remedy.PLAN_AGAIN
    assert f"the phones' answers store {path} moved while the rehearsal ran" in cause.message
    assert "plan again, and report it if no phone" in cause.message
    assert "a rehearsal changed" not in cause.message
    assert cause.detail["changed"] == ["local/swipe/answers.db"]


@BOTH
def test_a_request_open_before_a_rehearsal_and_closed_during_it_never_fails_it(answered, rehearse):
    cfg, path = answered
    request = store.open_store(cfg)
    assert _log(path).exists()
    assert rehearse(cfg, request.close)["verdict"] == "rehearsed"
    assert not _log(path).exists()


@BOTH
def test_a_request_opened_during_a_rehearsal_never_fails_it(answered, rehearse):
    cfg, path = answered
    opened: list[store.AnswerStore] = []
    try:
        assert rehearse(cfg, lambda: opened.append(store.open_store(path=path)))["verdict"] == (
            "rehearsed")
        assert _log(path).exists()
    finally:
        for one in opened:
            one.close()


@BOTH
def test_an_answer_sent_before_a_rehearsal_and_folded_in_during_it_never_fails_it(
        answered, rehearse):
    cfg, path = answered
    request = store.open_store(cfg)
    _send(request, 2)
    main = path.read_bytes()

    def during():
        request.close()
        assert path.read_bytes() != main

    assert rehearse(cfg, during)["verdict"] == "rehearsed"


@BOTH
@pytest.mark.parametrize("folded", [False, True], ids=["in the log", "in the main file"])
def test_an_answer_sent_during_a_rehearsal_is_said_to_have_moved_the_store(
        answered, rehearse, folded):
    cfg, path = answered
    request, main = store.open_store(cfg), path.read_bytes()

    def during():
        _send(request, 2)
        if folded:
            request.close()
        assert (path.read_bytes() != main) is folded

    try:
        _said_moved(_refused(rehearse, cfg, during), path)
    finally:
        request.close()


@BOTH
def test_an_answer_the_rehearsal_wrote_itself_never_passes_unseen(answered, rehearse):
    cfg, path = answered

    def during():
        with store.open_store(path=path) as held:
            _send(held, 2)

    _said_moved(_refused(rehearse, cfg, during), path)


@BOTH
def test_a_store_made_during_a_rehearsal_is_said_to_have_moved(native_library, rehearse):
    cfg, _root = native_library
    path = store.store_path(cfg)
    assert not path.exists()
    cause = _refused(rehearse, cfg, lambda: store.open_store(path=path).close())
    _said_moved(cause, path)


@BOTH
def test_an_answer_beside_a_rehearsal_that_failed_is_still_said(answered, rehearse):
    cfg, path = answered

    def during():
        with store.open_store(path=path) as held:
            _send(held, 2)
        raise RuntimeError("the made up body failed")

    _said_moved(_refused(rehearse, cfg, during), path)


def test_the_area_a_moved_store_leaves_behind_is_named_only_where_one_is_left(
        answered, monkeypatch):
    cfg, path = answered
    numbers = iter((2, 3, 4))

    def during():
        with store.open_store(path=path) as held:
            _send(held, next(numbers))

    assert "the rehearsal area is kept" not in _refused(_scoped, cfg, during).message
    left = [rehearsal.volume_root(cfg) / "run-made-up", rehearsal.local_root() / "run-made-up"]
    monkeypatch.setattr(rehearsal, "remove", lambda area: None)
    for home in (_verbs, _scoped):
        cause = _refused(home, cfg, during)
        assert sorted(cause.detail["kept"]) == sorted(map(str, left)), cause.message
        assert f"; the rehearsal area is kept at {', '.join(cause.detail['kept'])}" in cause.message
        for one in left:
            shutil.rmtree(one)


@BOTH
@pytest.mark.parametrize("name", ["written.json", "swipe/written.json", "swipe/other.db-wal"])
def test_another_state_file_written_beside_an_open_store_is_still_the_defect(
        answered, rehearse, name):
    cfg, _path = answered
    written = config.library_state_dir(cfg) / "local" / name
    cause = _refused(rehearse, cfg, lambda: written.write_text("{}"))
    assert cause.reason == "internal-error"
    assert f"a rehearsal changed the live library state (local/{name})" in cause.message
    assert "this is a defect, report it" in cause.message
    assert "answers store" not in cause.message
    assert cause.detail["changed"] == [f"local/{name}"]


@BOTH
def test_another_state_file_beside_an_answer_is_the_defect_and_the_answer_is_not(
        answered, rehearse):
    cfg, path = answered

    def during():
        with store.open_store(path=path) as held:
            _send(held, 2)
        (config.library_state_dir(cfg) / "written.json").write_text("{}")

    cause = _refused(rehearse, cfg, during)
    assert cause.reason == "internal-error"
    assert "a rehearsal changed the live library state (written.json)" in cause.message
    assert f"; the phones' answers store {path} moved while the rehearsal ran too" in cause.message
    assert cause.detail["changed"] == ["local/swipe/answers.db", "written.json"]


def test_the_area_a_moved_database_leaves_behind_is_named_too(answered, monkeypatch):
    cfg, _path = answered
    monkeypatch.setattr(rehearsal, "remove", lambda area: None)

    def during():
        with closing(sqlite3.connect(cfg.library.db_path)) as conn, conn:
            conn.execute("CREATE TABLE made_up (id INTEGER)")

    cause = _refused(_scoped, cfg, during)
    assert f"the live database {cfg.library.db_path} moved" in cause.message
    assert "; the rehearsal area is kept at " in cause.message
    assert str(rehearsal.local_root() / "run-made-up") in cause.detail["kept"]


def _minted(cfg) -> None:
    """What the swipe service mints before it applies an answer, written as another process does."""
    session.ack_path(cfg).write_text('{"decided_by": "app"}')


@BOTH
def test_the_acknowledgment_the_service_mints_after_an_answer_is_said_to_have_moved_with_it(
        answered, rehearse):
    cfg, path = answered

    def during():
        with store.open_store(path=path) as held:
            _send(held, 2)
        _minted(cfg)

    cause = _refused(rehearse, cfg, during)
    assert cause.reason == "rehearsal-library-moved"
    assert cause.remediation.remedy is Remedy.PLAN_AGAIN
    assert (f"the phones' answers store {path} and the backup acknowledgment moved while the "
            f"rehearsal ran") in cause.message
    assert "a rehearsal changed" not in cause.message
    assert cause.detail["changed"] == ["local/backup_ack.json", "local/swipe/answers.db"]


# The backup acknowledgment, minted beside a rehearsal with no answer (R-2973)

ACK = "local/backup_ack.json"
MINTERS = pytest.mark.parametrize(
    "decided_by", [None, "a made up person", "session", "app", "phone-0123456789ab"])


def _elsewhere(call) -> None:
    """``call`` on a thread of its own, as a request to the swipe service has, joined."""
    failed: list[BaseException] = []

    def run():
        try:
            call()
        except BaseException as exc:  # noqa: BLE001 - raised again on the test's own thread
            failed.append(exc)

    other = threading.Thread(target=run)
    other.start()
    other.join()
    if failed:
        raise failed[0]


@pytest.fixture
def backed_up(answered):
    """Both backups a day old, so every actor may mint, and one acknowledgment on record."""
    cfg, path = answered
    _backed_up(cfg, files=timedelta(days=1), database=timedelta(days=1))
    session.record_acknowledgment(cfg, terminal=lambda: True)
    return cfg, path


def _mint(cfg, decided_by="app") -> None:
    session.record_acknowledgment(cfg, terminal=lambda: True, decided_by=decided_by)


def _said_minted(cause, cfg) -> None:
    """The brief's refusal: it moved, plan again, and report it if nothing else was minting one."""
    assert cause.reason == "rehearsal-library-moved"
    assert cause.code is ExitCode.EXTERNAL_WRITER
    assert cause.remediation.remedy is Remedy.PLAN_AGAIN
    assert (f"the backup acknowledgment {session.ack_path(cfg)} moved while the rehearsal ran, "
            f"so this rehearsal was not recorded; plan again") in cause.message
    assert "plan again, and report it if nothing else was minting one" in cause.message
    assert "a rehearsal changed" not in cause.message and "defect" not in cause.message
    assert "answers store" not in cause.message and "phone" not in cause.message
    assert cause.detail["changed"] == [ACK]


@BOTH
@MINTERS
def test_an_acknowledgment_minted_elsewhere_alone_is_refused_as_having_moved(
        backed_up, rehearse, decided_by):
    cfg, _path = backed_up
    _said_minted(_refused(rehearse, cfg, lambda: _elsewhere(lambda: _mint(cfg, decided_by))), cfg)


def test_the_first_acknowledgment_of_a_library_minted_elsewhere_is_said_to_have_moved(backed_up):
    cfg, _path = backed_up
    session.ack_path(cfg).unlink()
    before = rehearsal_scoped.state_listing(cfg)
    _elsewhere(lambda: _mint(cfg))
    with pytest.raises(CratekitError) as refused:
        rehearsal_scoped.assert_state_untouched(cfg, before)
    _said_minted(refused.value.cause, cfg)


@BOTH
def test_an_acknowledgment_minted_elsewhere_beside_a_rehearsal_that_failed_is_said(
        backed_up, rehearse):
    cfg, _path = backed_up

    def during():
        _elsewhere(lambda: _mint(cfg))
        raise RuntimeError("the made up body failed")

    _said_minted(_refused(rehearse, cfg, during), cfg)


@BOTH
@MINTERS
def test_an_acknowledgment_the_rehearsals_own_body_minted_is_still_the_defect(
        backed_up, rehearse, decided_by):
    cfg, _path = backed_up
    cause = _refused(rehearse, cfg, lambda: _mint(cfg, decided_by))
    assert cause.reason == "internal-error"
    assert f"a rehearsal changed the live library state ({ACK})" in cause.message
    assert "this is a defect, report it" in cause.message
    assert "moved while the rehearsal ran" not in cause.message
    assert cause.detail["changed"] == [ACK]


@BOTH
def test_an_answer_beside_an_acknowledgment_the_rehearsal_minted_does_not_hide_it(
        backed_up, rehearse):
    cfg, path = backed_up

    def during():
        with store.open_store(path=path) as held:
            _send(held, 2)
        _mint(cfg)

    cause = _refused(rehearse, cfg, during)
    assert cause.reason == "internal-error"
    assert f"a rehearsal changed the live library state ({ACK})" in cause.message
    assert f"; the phones' answers store {path} moved while the rehearsal ran too" in cause.message
    assert "and the backup acknowledgment" not in cause.message


@BOTH
def test_an_acknowledgment_a_rehearsal_minted_before_another_did_is_the_others(backed_up, rehearse):
    """The body's own mint before the rehearsal never claims the one minted during it."""
    cfg, _path = backed_up
    assert session.read_acknowledgment(cfg).minted_here()
    _said_minted(_refused(rehearse, cfg, lambda: _elsewhere(lambda: _mint(cfg))), cfg)
    assert not session.read_acknowledgment(cfg).minted_here()


@BOTH
def test_an_acknowledgment_gone_after_a_rehearsal_is_still_the_defect(backed_up, rehearse):
    cfg, _path = backed_up
    cause = _refused(rehearse, cfg, session.ack_path(cfg).unlink)
    assert cause.reason == "internal-error"
    assert f"a rehearsal changed the live library state ({ACK})" in cause.message
    assert "moved while the rehearsal ran" not in cause.message


@BOTH
@pytest.mark.parametrize("answer", [False, True], ids=["alone", "with an answer"])
def test_another_state_file_beside_an_acknowledgment_minted_elsewhere_is_still_the_defect(
        backed_up, rehearse, answer):
    cfg, path = backed_up

    def during():
        if answer:
            with store.open_store(path=path) as held:
                _send(held, 2)
        _elsewhere(lambda: _mint(cfg))
        (config.library_state_dir(cfg) / "written.json").write_text("{}")

    cause = _refused(rehearse, cfg, during)
    assert cause.reason == "internal-error"
    assert "a rehearsal changed the live library state (written.json), which" in cause.message
    said = (f"the phones' answers store {path} and the backup acknowledgment" if answer
            else f"the backup acknowledgment {session.ack_path(cfg)}")
    assert f"report it; {said} moved while the rehearsal ran too" in cause.message
    assert ACK in cause.detail["changed"] and "written.json" in cause.detail["changed"]


@BOTH
@pytest.mark.parametrize("held", ["{", "[]", '{"schema_version": 1}', '{"schema_version": 99}', "[" * 200_000],
                         ids=["cut", "a list", "no fields", "another schema", "too deep"])
def test_an_acknowledgment_that_cannot_be_read_is_never_said_to_be_the_rehearsals_write(
        backed_up, rehearse, held):
    cfg, _path = backed_up
    _said_minted(_refused(rehearse, cfg, lambda: session.ack_path(cfg).write_text(held)), cfg)


def test_an_acknowledgment_is_the_minters_own_thread_alone(backed_up):
    cfg, _path = backed_up
    assert session.read_acknowledgment(cfg).minted_here()
    seen: list[bool] = []
    _elsewhere(lambda: seen.append(session.read_acknowledgment(cfg).minted_here()))
    assert seen == [False]


@BOTH
def test_a_store_removed_during_a_rehearsal_is_still_the_defect(answered, rehearse):
    cfg, path = answered
    cause = _refused(rehearse, cfg, path.unlink)
    assert cause.reason == "internal-error"
    assert "a rehearsal changed the live library state (local/swipe/answers.db)" in cause.message


def test_a_store_being_made_is_never_said_to_be_the_rehearsals_write(native_library):
    """The journal SQLite keeps while it first makes the store, met by the second listing."""
    cfg, _root = native_library
    path = store.store_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    before = rehearsal_scoped.state_listing(cfg)
    making = sqlite3.connect(path, isolation_level=None)
    try:
        making.execute("BEGIN IMMEDIATE")
        making.execute("CREATE TABLE made_up (id INTEGER)")
        assert path.with_name("answers.db-journal").exists()
        with pytest.raises(CratekitError) as refused:
            rehearsal_scoped.assert_state_untouched(cfg, before)
    finally:
        making.close()
    cause = refused.value.cause
    assert cause.reason == "rehearsal-library-moved"
    assert cause.detail["changed"] == ["local/swipe/answers.db", "local/swipe/answers.db-journal"]


def test_a_store_that_cannot_be_read_is_listed_as_any_other_file(answered, monkeypatch):
    cfg, path = answered

    def unreadable(_path):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(rehearsal_scoped, "committed_content", unreadable)
    before = rehearsal_scoped.state_listing(cfg)
    assert [one for one in before if one[0] == "local/swipe/answers.db"] == [
        ("local/swipe/answers.db", path.stat().st_size, path.stat().st_mtime_ns)]
    rehearsal_scoped.assert_state_untouched(cfg, before)
    _log(path).write_bytes(b"a log")
    with pytest.raises(CratekitError) as refused:
        rehearsal_scoped.assert_state_untouched(cfg, before)
    assert refused.value.cause.detail["changed"] == ["local/swipe/answers.db-wal"]


def test_a_log_with_no_store_beside_it_is_listed(native_library):
    cfg, _root = native_library
    path = store.store_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    before = rehearsal_scoped.state_listing(cfg)
    _log(path).write_bytes(b"a log")
    with pytest.raises(CratekitError) as refused:
        rehearsal_scoped.assert_state_untouched(cfg, before)
    assert refused.value.cause.detail["changed"] == ["local/swipe/answers.db-wal"]
