"""``crate organize``'s rekordbox side on the rehearsal rule, always rehearsed (U1194).

An approved area no equal rehearsal covers is refused after both gates are
answered and before EITHER area writes. ``--rehearse`` writes the plan once
made, step by step, on a copy: no job queued, no provider asked, no file or
account touched, and a step it cannot write whole named as not written.
"""

from __future__ import annotations

import dataclasses

import pytest

from cratekit.adopt import apply_cli, collection
from cratekit.core import jobs, session
from cratekit.core.cause import CratekitError
from cratekit.intake import rehearsal_rule
from cratekit.organize import account, rehearsed, rekordbox
from cratekit.organize import cli as organize_cli
from cratekit.organize.steps import Area, Step
from tests import _rehearse_witness as witness
from tests import test_organize as suite
from tests.cli_drive import drive
from tests.test_organize import _platform_seams as _platform_seams  # noqa: PLC0414 - fixture
from tests.test_organize import _release_process_locks as _release_process_locks  # noqa: PLC0414
from tests.test_organize import machine as machine  # noqa: PLC0414 - fixture
from tests.test_organize import seams as seams  # noqa: PLC0414 - fixture
from tests.test_organize import world as world  # noqa: PLC0414 - fixture
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414 - fixture

OK = suite.OK
VERB = suite.VERB
REHEARSE = [*VERB, "--rehearse"]


def _answered_as(actor: str, argv: list[str] = VERB) -> tuple[int, dict]:
    """Both gates answered with a yes by ``actor``, and the run that would write."""
    done = suite._refused(argv, suite.DB_GATE)
    run_id = done["run_id"]
    for gate, option in ((suite.DB_GATE, "approve"), (suite.ACCOUNT_GATE, "apply")):
        digest = done["cause"]["detail"]["shown"]["digest"]
        code, said = drive(["run", "decide", run_id, gate, option, "--actor", actor,
                            "--expect-digest", digest])
        assert code == OK, said
        code, done = suite._again(run_id, argv)
    return code, done


def _refused(answer: tuple[int, dict]) -> dict:
    code, out = answer
    assert code != OK and out["cause"]["reason"] == "rehearsal-required", out
    return out["cause"]


def _queued() -> list:
    with jobs.open_store() as store:
        return list(jobs.list_jobs(store))


def _account(held) -> tuple:
    return list(held.created), list(held.folders_created), list(held.moves)


@pytest.mark.parametrize("actor", ["session", "app"])
def test_both_areas_approved_and_unrehearsed_neither_writes(world, actor):
    cfg, _fake, held, _inbox, _ids = world
    before, account_before = witness.live(cfg), _account(held)
    cause = _refused(_answered_as(actor))
    assert cause["detail"]["rehearsal_verdict"]["verdict"] == "none"
    assert cause["detail"]["actor"] == actor and cause["detail"]["gate"] == suite.DB_GATE
    assert f"crate organize --as-of {suite.TODAY.isoformat()} --rehearse" in cause["message"]
    database = str(cfg.library.db_path)
    after = witness.live(cfg)
    assert {k: v for k, v in after.items() if k.startswith(database)} == {
        k: v for k, v in before.items() if k.startswith(database)
    }
    assert _account(held) == account_before and _queued() == []


class _NoProvider:
    """What the account and the catalogue become once the plan is made: any call fails."""

    def __getattribute__(self, name: str):
        raise AssertionError(f"a rehearsal asked a provider for {name!r} after its plan")


def test_no_provider_is_asked_once_the_plan_is_made_and_the_account_side_is_never_planned(
        world, monkeypatch):
    _cfg, fake, held, _inbox, _ids = world
    real = rehearsed.rehearse

    def with_no_provider(*args):
        kinds = [(one, type(one)) for one in (fake, held)]
        for one, _kind in kinds:
            object.__setattr__(one, "__class__", _NoProvider)
        try:
            return real(*args)
        finally:
            for one, kind in kinds:
                object.__setattr__(one, "__class__", kind)

    monkeypatch.setattr(rehearsed, "rehearse", with_no_provider)
    monkeypatch.setattr(account, "plan_area", suite._not_planned)
    done = suite._ok(REHEARSE)
    kept = done["data"]["summary"]["rehearsal"]
    assert kept["area removed"] is True and kept["integrity"] == "ok"
    assert set(kept["steps"]) == {rekordbox.ADOPT, rekordbox.ROTATE}, kept
    assert kept[rehearsed.NOT_REHEARSED] == []
    (said,) = [w for w in done["warnings"] if w["code"] == organize_cli.REHEARSED]
    assert "nothing was queued" in said["message"]
    assert list(suite._areas(done)) == [rekordbox.AREA]


def _live_after(cfg, held, before, account_before) -> None:
    assert witness.live(cfg) == before, "the rehearsal wrote the live library"
    assert witness.areas_left(cfg) == []
    assert _account(held) == account_before and _queued() == []


@pytest.mark.rehearsal_unproven
def test_a_rehearsal_leaves_everything_live_as_it_was_and_admits_the_equal_plan(world):
    cfg, _fake, held, inbox, ids = world
    before, account_before = witness.live(cfg), _account(held)
    kept = suite._ok(REHEARSE)["data"]["summary"]["rehearsal"]
    _live_after(cfg, held, before, account_before)
    assert rehearsal_rule.last_proven(organize_cli.VERB.name) is None

    shown = suite._refused(VERB, suite.DB_GATE)["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == "equal", shown
    assert shown["digest"] == kept["plan_digest"]
    code, done = _answered_as("session")
    assert code == OK, done
    assert suite._filed(cfg) == ["r-one", "r-two"] and len(_queued()) == 1
    assert suite._parent(cfg, ids["batch"]) != inbox
    assert rehearsal_rule.last_proven(organize_cli.VERB.name)["rehearsal_run"] == kept["run"]


def test_another_scope_or_other_write_code_is_no_rehearsal_of_this_plan(world, monkeypatch):
    held = world[2]
    account_before = _account(held)
    suite._ok([*VERB, "--only", rekordbox.ADOPT, "--rehearse"])
    assert _refused(_answered_as("session"))["detail"]["rehearsal_verdict"]["verdict"] == "none"
    suite._ok(REHEARSE)
    real = rehearsal_rule.fingerprint
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: real(sources) + "-changed")
    found = _refused(_answered_as("session"))["detail"]["rehearsal_verdict"]
    assert found["verdict"] == "differs-in-writes" and found["lines"]
    assert _account(held) == account_before and _queued() == []


def test_the_command_a_refusal_names_carries_the_runs_own_flags(world):
    argv = [*VERB, "--only", rekordbox.ADOPT]
    run_id = suite._refused(argv, suite.DB_GATE)["run_id"]
    suite._decided(run_id, suite.DB_GATE, "approve")
    cause = _refused(suite._again(run_id, argv))
    command = f"crate organize --only {rekordbox.ADOPT} --as-of {suite.TODAY.isoformat()} --rehearse"
    assert cause["detail"]["rehearse"] == command


def test_a_side_with_nothing_to_write_rehearses_nothing(world):
    suite._applied()
    collection.reset_cache()
    done = suite._ok([*VERB, "--only", rekordbox.ROTATE, "--rehearse"])
    assert done["outcome"] == "no_op"
    assert organize_cli.NOTHING_TO_WRITE in {w["code"] for w in done["warnings"]}


def test_a_numbering_gap_made_after_the_rehearsal_makes_it_no_rehearsal_of_this_plan(
        world, monkeypatch):
    """The adoption's commit closes the gap, moving a membership the copy never held apart."""
    argv = [*VERB, "--only", rekordbox.ADOPT]
    suite._ok([*argv, "--rehearse"])
    real = apply_cli.reading
    gapped = lambda *a, **k: dataclasses.replace(real(*a, **k), gaps=(("pl-1", "song-1", 3, 1),))  # noqa: E731
    monkeypatch.setattr(apply_cli, "reading", gapped)
    shown = suite._refused(argv, suite.DB_GATE)["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == "differs-in-writes", shown
    assert "from place 3 to 1" in str(shown["rehearsal_verdict"]["lines"])
    # REHEARSED OVER THE GAP, it covers the plan that closes it.
    suite._ok([*argv, "--rehearse"])
    shown = suite._refused(argv, suite.DB_GATE)["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == "equal", shown


def test_the_copy_reads_the_live_music_folder_and_its_own_database(world, monkeypatch):
    """A step's write reads each file under the music folder, and every other path is the copy's."""
    cfg, read = world[0], []
    real = apply_cli.filed_on_copy
    monkeypatch.setattr(
        apply_cli, "filed_on_copy",
        lambda area_cfg, *a: read.append((
            area_cfg.library.music_dir, area_cfg.library.db_path,
            sorted(one.name for one in session.log_dir(area_cfg).glob("*")),
        )) or real(area_cfg, *a),
    )
    log = session.log_dir(cfg)
    log.mkdir(parents=True, exist_ok=True)
    (log / "kept-by-hand.txt").write_text("")
    suite._ok([*VERB, "--only", rekordbox.ADOPT, "--rehearse"])
    ((music, database, carried),) = read
    assert music == cfg.library.music_dir and database != cfg.library.db_path
    # AND THE SESSION LOG IS CARRIED, which the write's own sessions read.
    assert "kept-by-hand.txt" in carried


# A step a rehearsal does not write whole


def _area_of(step: Step) -> Area:
    return Area(name=rekordbox.AREA, steps=[step], only=(step.key,))


def test_a_step_that_says_neither_how_nor_why_is_refused_as_the_defect_it_is(world):
    step = Step(key="new", title="A new step", state="planned", detail="", apply=dict)
    with pytest.raises(CratekitError) as caught:
        rehearsed._written(_area_of(step), world[0])
    assert caught.value.cause.reason == "internal-error"
    assert "neither how a rehearsal writes it" in caught.value.cause.message
