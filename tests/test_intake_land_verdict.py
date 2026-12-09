"""A live landing's gate carries its rehearsal's verdict, and the app applies only over a match (U964).

The verdict is computed where the screen's sentence is, from the newest
rehearsal of the same folder and batch: ``equal``, ``differs-in-paths``,
``differs-in-writes`` or ``none``. An answer recorded as the app is refused
before anything moves unless the verdict is ``equal`` or ``differs-in-paths``;
a session's answer is as it was. All on the disposable native database.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from cratekit.cli import sync_land
from cratekit.core import config, session
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import land_cli, land_native, rehearsal
from tests import test_intake_land_native as land
from tests import test_intake_land_owned_hearts_native as owned_hearts
from tests.cli_drive import drive
from tests.test_intake_land_hearts_native import NOV
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import _release_process_locks as _release_process_locks
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414
from tests.test_intake_land_rehearse import _bytes, _database

REFUSED = land_native.REHEARSAL_VERDICT_REFUSED


@pytest.fixture
def cfg(native_library, silence) -> config.Config:
    """The native library with One.flac staged."""
    cfg, _root = native_library
    land._stage(cfg, silence, "One.flac")
    return cfg


def _rehearsed(*extra: str) -> dict:
    code, rehearsed = drive(land._land(*extra, "--rehearse"))
    assert code == int(ExitCode.OK), rehearsed
    return rehearsed


def _verdict(verb: list[str]) -> dict:
    return land._shown(verb)["rehearsal_verdict"]


def _decided(verb: list[str], actor: str) -> tuple[dict, str]:
    """The first act, then ``apply`` recorded as ``actor``, bound to the screen's digest."""
    refused = land._asked(verb)
    run_id = refused["run_id"]
    digest = refused["cause"]["detail"]["shown"]["digest"]
    code, decided = drive(
        ["run", "decide", run_id, land.GATE, "apply", "--actor", actor, "--expect-digest", digest]
    )
    assert code == int(ExitCode.OK), decided
    return refused, run_id


def _applied(verb: list[str], actor: str) -> tuple[int, dict]:
    _refused, run_id = _decided(verb, actor)
    return drive(["--run", run_id, *verb])


def _assert_nothing_written(cfg: config.Config, staged: dict, database: str) -> None:
    assert land._landed_rows(cfg) == []
    assert _bytes(land._staging(cfg)) == staged
    assert _database(cfg) == database
    assert not land._music(cfg).exists()


def _assert_app_refused(cfg: config.Config, verb: list[str], verdict: str) -> dict:
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    code, refused = _applied(verb, session.APP_ACTOR)
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    cause = refused["cause"]
    assert cause["reason"] == REFUSED
    assert cause["detail"]["rehearsal_verdict"]["verdict"] == verdict
    assert cause["detail"]["actor"] == session.APP_ACTOR
    assert "a person at a terminal" in cause["message"]
    _assert_nothing_written(cfg, staged, database)
    return refused


# The verdict on the gate screen


@pytest.mark.rehearsal_unproven
def test_no_rehearsal_reads_none_and_the_prose_stays_away(cfg):
    shown = land._shown(land._land())
    verdict = shown["rehearsal_verdict"]
    assert verdict == land_native.no_rehearsal(shown["digest"])
    assert verdict["verdict"] == "none"
    assert "rehearsal" not in shown and "differs from the rehearsal" not in shown


def test_a_rehearsal_of_the_same_plan_reads_equal_with_both_digests(cfg):
    rehearsed = _rehearsed()
    shown = land._shown(land._land())
    verdict = shown["rehearsal_verdict"]
    assert verdict["verdict"] == "equal"
    assert verdict["rehearsal_run"] == rehearsed["run_id"]
    assert verdict["rehearsal_digest"] == rehearsed["data"]["digest"] == shown["digest"]
    assert verdict["plan_digest"] == shown["digest"]
    assert verdict["lines"] == [] and verdict["fields"] == [] and verdict["at"]
    assert shown["rehearsal"].endswith("equal to this plan's")


def test_an_extra_file_reads_differs_in_writes_naming_it(cfg, silence):
    _rehearsed()
    land._stage(cfg, silence, "Two.flac")
    shown = land._shown(land._land())
    verdict = shown["rehearsal_verdict"]
    assert verdict["verdict"] == "differs-in-writes"
    assert verdict["rehearsal_digest"] != verdict["plan_digest"] == shown["digest"]
    assert any(line.startswith("+ ") and "Two.flac" in line for line in verdict["lines"])
    assert "files" in verdict["fields"], verdict["fields"]
    # The sentence and the verdict come from one comparison.
    assert verdict["lines"] == shown["differs from the rehearsal"]


def test_lines_past_the_screen_s_are_counted_beside_them_never_among_them(cfg, monkeypatch, silence):
    monkeypatch.setattr(land_cli, "REHEARSAL_LINES_SHOWN", 2)
    _rehearsed()
    land._stage(cfg, silence, "Two.flac")
    verdict = _verdict(land._land())
    assert len(verdict["lines"]) == 2
    assert all(line[:2] in ("- ", "+ ") for line in verdict["lines"]), verdict["lines"]
    assert verdict["more_lines"] > 0
    assert _verdict(["intake", "land", "--name", "never rehearsed"])["more_lines"] == 0


def test_the_staging_folder_spelled_another_way_reads_differs_in_paths(cfg, tmp_path):
    rehearsed = _rehearsed()
    spelled = tmp_path / "staging-spelled"
    spelled.symlink_to(land._staging(cfg), target_is_directory=True)
    verb = ["intake", "land", str(spelled), "--name", land.BATCH]
    shown = land._shown(verb)
    verdict = shown["rehearsal_verdict"]
    assert verdict["rehearsal_run"] == rehearsed["run_id"]
    assert verdict["verdict"] == "differs-in-paths", verdict
    assert set(verdict["fields"]) <= land_cli.REHEARSAL_PATH_FIELDS
    assert "folder" in verdict["fields"]


def test_the_path_set_is_every_field_a_scratch_path_appears_in(cfg, monkeypatch):
    """With the mapping off, the area's plan differs from the live one in exactly these fields."""
    monkeypatch.setattr(land_cli, "_mapped_back", lambda *_args: ())
    code, refused = drive(land._land("--rehearse"))
    assert code == int(ExitCode.DECISION_STALE), refused
    fields = set(land_cli._fields_of(refused["cause"]["detail"]["differs"]))
    # A path beside a reading in one field is a write, never a path.
    assert fields - land_cli.REHEARSAL_PATH_FIELDS == {"vox.rows", "dyn.rows"}
    assert land_cli.REHEARSAL_PATH_FIELDS <= fields


@pytest.mark.parametrize(
    ("differ", "paths"),
    [
        ([], False),
        (['- gate.folder = "/a"', '+ gate.folder = "/b"'], True),
        (['- plan.rows[0].from = "/a/x"', '+ plan.rows[0].from = "/b/x"'], True),
        # A path only one side has is a row only one side writes.
        (['+ plan.rows[1].from = "/b/y"'], False),
        (['- gate.folder = "/a"', '+ gate.target = "/b"'], False),
        (['- gate.batch = "a"', '+ gate.batch = "b"'], False),
        (['- plan.vox.rows[0][0] = "/a"', '+ plan.vox.rows[0][0] = "/b"'], False),
        (['- gate.folder = "/a"', '+ gate.folder = "/b"', '+ gate.files = "d"'], False),
    ],
)
def test_a_line_is_a_path_only_in_a_path_field_with_its_other_side(differ, paths):
    assert land_cli._paths_only(differ) is paths


def test_a_digest_that_differs_with_no_differing_line_is_a_write(cfg, monkeypatch):
    rehearsed = _rehearsed()
    record = Path(rehearsed["data"]["totals"]["rehearsal"]["record"])
    body = rehearsal.json.loads(record.read_text())
    body["digest"] = "another"
    record.write_text(rehearsal.json.dumps(body))
    verdict = _verdict(land._land())
    assert verdict["verdict"] == "differs-in-writes"
    assert verdict["lines"] == [] and verdict["rehearsal_digest"] == "another"


# The app's answer, refused where the landing applies


def test_an_app_answer_over_an_equal_rehearsal_lands(cfg):
    _rehearsed()
    code, acted = _applied(land._land(), session.APP_ACTOR)
    assert code == int(ExitCode.OK), acted
    assert [row[1].rsplit(" - ", 1)[-1] for row in land._landed_rows(cfg)] == ["One"]


def test_an_app_answer_over_a_paths_difference_lands(cfg, tmp_path):
    _rehearsed()
    spelled = tmp_path / "staging-spelled"
    spelled.symlink_to(land._staging(cfg), target_is_directory=True)
    code, acted = _applied(["intake", "land", str(spelled), "--name", land.BATCH], "app")
    assert code == int(ExitCode.OK), acted
    assert len(land._landed_rows(cfg)) == 1


def test_an_app_answer_over_a_write_difference_is_refused_and_writes_nothing(cfg, silence):
    _rehearsed()
    land._stage(cfg, silence, "Two.flac")
    refused = _assert_app_refused(cfg, land._land(), "differs-in-writes")
    assert "files" in refused["cause"]["message"]


@pytest.mark.rehearsal_unproven
def test_an_app_answer_with_no_rehearsal_is_refused(cfg):
    refused = _assert_app_refused(cfg, land._land(), "none")
    assert "no rehearsal of" in refused["cause"]["message"]


def test_an_app_answer_over_a_rehearsal_older_than_the_plan_is_refused(cfg):
    """The staged file changed after it was rehearsed, so the rehearsal is not this plan's."""
    _rehearsed()
    one = land._staging(cfg) / "One.flac"
    os.utime(one, ns=(one.stat().st_atime_ns, one.stat().st_mtime_ns + 10**9))
    _assert_app_refused(cfg, land._land(), "differs-in-writes")


@pytest.mark.rehearsal_unproven
def test_the_refusal_is_read_off_the_recorded_decision(cfg):
    """An answer the app recorded and continued in the same command is refused there too."""
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    refused = land._asked(land._land())
    digest = refused["cause"]["detail"]["shown"]["digest"]
    code, acted = drive([
        "run", "decide", refused["run_id"], land.GATE, "apply", "--actor", session.APP_ACTOR,
        "--expect-digest", digest, "--continue",
    ])
    assert code == int(ExitCode.REFUSED_BY_POLICY), acted
    assert acted["cause"]["reason"] == REFUSED
    _assert_nothing_written(cfg, staged, database)


def test_a_session_answer_over_a_write_difference_applies_as_today(cfg, silence):
    _rehearsed()
    land._stage(cfg, silence, "Two.flac")
    code, acted = _applied(land._land(), session.SESSION_ACTOR)
    assert code == int(ExitCode.OK), acted
    assert sorted(row[1].rsplit(" - ", 1)[-1] for row in land._landed_rows(cfg)) == ["One", "Two"]


@pytest.mark.rehearsal_unproven
def test_a_session_answer_over_a_write_difference_the_rule_requires_is_refused(cfg, silence):
    """Unproven, the plan must match a rehearsal; one that moved since does not (U1092)."""
    _rehearsed()
    land._stage(cfg, silence, "Two.flac")
    staged, database = _bytes(land._staging(cfg)), _database(cfg)
    code, acted = _applied(land._land(), session.SESSION_ACTOR)
    assert code == int(ExitCode.REFUSED_BY_POLICY), acted
    assert acted["cause"]["reason"] == land_native.REHEARSAL_REQUIRED
    assert acted["cause"]["detail"]["rehearsal_verdict"]["verdict"] == "differs-in-writes"
    _assert_nothing_written(cfg, staged, database)


def test_an_app_answer_on_owned_hearts_alone_is_refused_and_places_nothing(native_library, silence):
    cfg, _root = native_library
    folder_id, _source_id = owned_hearts.hearts._home(cfg)
    owned_hearts._owned(cfg, silence, "Owned")
    owned_hearts.hearts.hearts_swept(cfg, {"Owned": NOV})
    before = owned_hearts.hearts._favorites(cfg, folder_id)
    database = hashlib.sha256(Path(cfg.library.db_path).read_bytes()).hexdigest()
    code, refused = _applied(owned_hearts.LAND, session.APP_ACTOR)
    assert code == int(ExitCode.REFUSED_BY_POLICY), refused
    assert refused["cause"]["reason"] == REFUSED
    assert refused["cause"]["detail"]["rehearsal_verdict"]["verdict"] == "none"
    assert "owned hearts" in refused["cause"]["message"]
    assert owned_hearts.hearts._favorites(cfg, folder_id) == before
    assert hashlib.sha256(Path(cfg.library.db_path).read_bytes()).hexdigest() == database


# The pass's choice to rehearse


def test_sync_land_rehearses_every_native_landing_and_the_owned_hearts_alone(
        native_library, tmp_path):
    cfg, _root = native_library
    empty = tmp_path / "empty"
    empty.mkdir()
    # The owned hearts alone are rehearsed on a copy of their own (U1093).
    assert sync_land._unrehearsed(cfg, empty) is None
    assert sync_land._unrehearsed(cfg, tmp_path / "absent") is None
    full = tmp_path / "full"
    full.mkdir()
    (full / "One.flac").write_bytes(b"x")
    assert sync_land._unrehearsed(cfg, full) is None


def test_a_medium_that_cannot_be_read_is_rehearsed_so_the_rehearsal_names_it(
        native_library, tmp_path, monkeypatch):
    from cratekit.core.cause import refuse
    from cratekit.intake import ingest

    cfg, _root = native_library
    full = tmp_path / "full"
    full.mkdir()
    (full / "One.flac").write_bytes(b"x")

    def unreadable(_cfg):
        raise refuse("tree-unconverged", "the taxonomy cannot be read")

    monkeypatch.setattr(ingest, "intake_medium", unreadable)
    assert sync_land._unrehearsed(cfg, full) is None
