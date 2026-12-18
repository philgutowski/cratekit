"""U1138: the scoped verdict, the refusal, the live state witness and the area's history.

The three visit verbs are driven in their own suites; here each piece of
``cratekit.intake.rehearsal_scoped`` is held to the brief on its own, over a
disposable library, expected values written out from the brief.
"""

from __future__ import annotations

import json

import pytest

from cratekit.core import config
from cratekit.core.cause import CratekitError
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_scoped, rehearsal_verbs
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414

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
