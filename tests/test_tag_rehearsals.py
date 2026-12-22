"""U1179: ``tag rows``, ``tag suggest`` and ``tag set`` refuse an unrehearsed apply and rehearse
themselves, writing no music file.

Each verb is driven through the real dispatcher on a disposable database whose rows name real
containers, the live library hashed and listed before and after. D1 applies.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import shlex
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from cratekit.cli.verbs import tag_campaign
from cratekit.core import config, session, tags
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_scoped, rehearsal_verbs
from cratekit.tagging import (
    file_half,
    genre_set,
    genre_set_cli,
    published,
    rehearsed,
    rows_cli,
    searchers,
    suggest,
    suggest_cli,
)
from cratekit.tagging.tag import SearchHit
from tests import test_tag_rows as _rows_suite
from tests import test_tag_set as _set_suite
from tests import test_tag_suggest as _suggest_suite
from tests.cli_drive import drive
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414

machine = _rows_suite.machine
acknowledged = _rows_suite.acknowledged
silence = _rows_suite.silence
_release_process_locks = _rows_suite._release_process_locks
_field_policies = _rows_suite._field_policies
_reader_cache = _rows_suite._reader_cache
_platform_seams = _rows_suite._platform_seams

DEEP, MELODIC, OLD = _rows_suite.DEEP, _rows_suite.MELODIC, _rows_suite.OLD
AFRO = _set_suite.AFRO
Track = _rows_suite.Track
_genre_of = _rows_suite._genre_of

REHEARSE = "--rehearse"
OK = int(ExitCode.OK)


# The three verbs, each on a library whose plan rewrites one row


@dataclasses.dataclass(frozen=True)
class Case:
    """One verb over the row ``row``: what it gives it, and what its library is without a plan."""

    module: object
    argv: list[str]
    row: str
    was: str
    given: str
    build: Callable[[config.Config, Path], object]
    idle: Callable[[config.Config, Path], object]


CASES = {
    "rows": Case(
        rows_cli, ["tag", "rows"], "30", OLD, MELODIC,
        lambda cfg, one: _rows_suite.build(cfg, one, Track("30", OLD, MELODIC)),
        lambda cfg, one: _rows_suite.build(cfg, one, Track("30", DEEP, DEEP)),
    ),
    "suggest": Case(
        suggest_cli, ["tag", "suggest"], "10", "", MELODIC,
        lambda cfg, one: _suggest_suite._offered(cfg, one),
        lambda cfg, one: _suggest_suite.build(cfg, one, _suggest_suite.Track("10", DEEP, DEEP)),
    ),
    "set": Case(
        genre_set_cli, ["tag", "set", DEEP, "--row", "30"], "30", MELODIC, DEEP,
        lambda cfg, one: _rows_suite.build(cfg, one, Track("30", MELODIC, MELODIC)),
        lambda cfg, one: (
            _rows_suite.build(cfg, one, Track("30", DEEP, DEEP)), _set_suite._mark(cfg, "30")
        ),
    ),
}


@pytest.fixture(params=sorted(CASES))
def case(request) -> Case:
    return CASES[request.param]


def _music(cfg: config.Config) -> dict[str, tuple[str, int]]:
    """Every file of the music folder: its bytes and its modification time."""
    root = Path(cfg.library.root) / "Music"
    return {
        path.relative_to(root).as_posix(): (
            hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns
        )
        for path in sorted(root.rglob("*")) if path.is_file()
    }


def _live(cfg: config.Config) -> tuple:
    """The live database's bytes, every music file, and the live state folder's listing."""
    return (
        Path(cfg.library.db_path).read_bytes(), _music(cfg), rehearsal_scoped.state_listing(cfg),
    )


def _gate(argv: list[str], module) -> dict:
    code, refused = drive(argv)
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["detail"]["gate"] == module.CONFIRM_GATE
    return refused


def _shown(refused: dict) -> dict:
    return refused["cause"]["detail"]["shown"]


def _ok(argv: list[str]) -> dict:
    code, out = drive(argv)
    assert code == OK, out
    return out


def _failed(argv: list[str]) -> dict:
    code, out = drive(argv)
    assert code != OK, out
    return out


def _decide(refused: dict, module, actor: str = "session") -> None:
    _ok([
        "run", "decide", refused["run_id"], module.CONFIRM_GATE, "apply", "--actor", actor,
        "--expect-digest", _shown(refused)["digest"],
    ])


def _records(cfg: config.Config) -> list[Path]:
    root = rehearsal.local_root()
    return sorted(root.glob("*.json")) if root.is_dir() else []


# 1. The refusal


@pytest.mark.parametrize("actor", ["session", "app", "a-phone-id"])
def test_an_unrehearsed_apply_is_refused_for_every_actor_and_writes_nothing(
    acknowledged, silence, case, actor
):
    cfg = acknowledged
    case.build(cfg, silence)
    refused = _gate(case.argv, case.module)
    shown = _shown(refused)
    assert shown["plan writes"] == {"adds": 0, "changes": 1}
    assert "1 change(s) to what the library already holds" in shown["rehearsal requirement"]
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_NONE
    _decide(refused, case.module, actor)
    before = _live(cfg)[:2]

    out = _failed(["--run", refused["run_id"], *case.argv])

    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED, out
    detail = out["cause"]["detail"]
    assert (detail["actor"], detail["verb"]) == (actor, case.module.VERB.name)
    assert _live(cfg)[:2] == before and session.records(cfg) == ()


# 2. The rehearsal, and the apply after it


@pytest.mark.rehearsal_unproven
def test_a_rehearsal_writes_the_copy_and_no_live_file_then_the_apply_lands_and_proves(
    acknowledged, silence, case
):
    cfg = acknowledged
    case.build(cfg, silence)
    refused = _gate(case.argv, case.module)
    run = refused["run_id"]
    before = _live(cfg)

    out = _ok(["--run", run, *case.argv, REHEARSE])

    assert _live(cfg) == before, "a rehearsal moved the live library"
    facts = out["data"]["totals"]["rehearsal"]
    assert facts["verdict"] == "rehearsed" and facts["plan_digest"] == _shown(refused)["digest"]
    assert (facts["rows written"], facts["rows read back"]) == (1, 1)
    assert facts["integrity"] == "ok" and facts["area removed"] is True
    assert facts["folders witnessed"] == 1 and facts["folders not found"] == []
    assert out["warnings"][0]["code"] == case.module.REHEARSED
    assert session.records(cfg) == () and rehearsal_rule.last_proven(case.module.VERB.name) is None

    again = _gate(["--run", run, *case.argv], case.module)
    assert _shown(again)["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_EQUAL
    _decide(again, case.module)
    acted = _ok(["--run", run, *case.argv])

    assert acted["data"]["totals"]["written"] == 1
    assert _genre_of(cfg, case.row) == case.given
    if case.module is not rows_cli:
        paths = [name for name in _music(cfg) if _music(cfg)[name] != before[1][name]]
        assert len(paths) == 1, "the apply writes the one file the plan named"
        assert tags.read_genre_from_file(Path(cfg.library.root) / "Music" / paths[0]) == case.given
    proven = rehearsal_rule.last_proven(case.module.VERB.name)
    assert proven is not None and proven["run_id"] == run and proven["rehearsal_run"] == run


def test_a_rehearsal_of_other_write_code_is_refused(acknowledged, silence, case, monkeypatch):
    cfg = acknowledged
    case.build(cfg, silence)
    refused = _gate(case.argv, case.module)
    _ok(["--run", refused["run_id"], *case.argv, REHEARSE])
    real = rehearsal_rule.fingerprint
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda sources: real(sources) + "-changed")
    _decide(refused, case.module)
    before = _live(cfg)[:2]

    out = _failed(["--run", refused["run_id"], *case.argv])

    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED
    assert out["cause"]["detail"]["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_WRITES
    assert _live(cfg)[:2] == before


def test_the_write_code_of_this_package_is_in_every_verbs_fingerprint():
    for one in CASES.values():
        assert "tagging" in one.module.VERB.sources
        assert set(rehearsal_verbs.WRITE_SOURCES) <= set(one.module.VERB.sources)


def test_an_empty_plan_asks_its_gate_as_before_and_rehearses_nothing(acknowledged, silence, case):
    cfg = acknowledged
    case.idle(cfg, silence)
    refused = _gate(case.argv, case.module)
    before = _live(cfg)

    out = _ok(["--run", refused["run_id"], *case.argv, REHEARSE])

    assert out["outcome"] == "no_op" and "rehearsal" not in out["data"]["totals"]
    assert out["warnings"][0]["code"] == case.module.NOTHING_TO_WRITE
    assert _live(cfg) == before and _records(cfg) == []
    assert not list(rehearsal.volume_root(cfg).glob("*"))
    _decide(refused, case.module)
    assert _ok(["--run", refused["run_id"], *case.argv])["outcome"] == "no_op"


def test_a_plan_that_moved_since_the_gate_is_not_rehearsed_under_its_run(
    acknowledged, silence, case
):
    cfg = acknowledged
    case.build(cfg, silence)
    refused = _gate(case.argv, case.module)
    ((path, _was),) = [
        (Path(item["path"]), item) for item in _shown(refused)["items"]
        if item["content_id"] == case.row
    ]
    assert tags.write_tags(path, {"genre": "Zydeco"})

    out = _failed(["--run", refused["run_id"], *case.argv, REHEARSE])

    assert out["cause"]["reason"] == "decision-stale", out
    assert _records(cfg) == [] and _genre_of(cfg, case.row) == case.was


def test_with_no_acknowledgment_a_rehearsal_refuses_before_it_copies(machine, silence, case):
    case.build(machine, silence)
    out = _failed([*case.argv, REHEARSE])
    assert out["cause"]["reason"] == "backup-acknowledgment-missing"
    assert not list(rehearsal.volume_root(machine).glob("*")) and _records(machine) == []


def test_an_answer_is_pinned_to_the_database_file_its_gate_read(
    acknowledged, silence, case, tmp_path
):
    """The digest names no path, so the answer must (U161): the same plan over another file."""
    cfg = acknowledged
    case.build(cfg, silence)
    refused = _gate(case.argv, case.module)
    assert _shown(refused)["database"] == str(cfg.library.db_path)
    _ok(["--run", refused["run_id"], *case.argv, REHEARSE])
    _decide(refused, case.module)
    other = Path(cfg.library.db_path).with_name("other.db")
    shutil.copyfile(cfg.library.db_path, other)
    config.save(dataclasses.replace(cfg, library=dataclasses.replace(cfg.library, db_path=other)))
    config.reset_cache()
    files = _music(cfg)

    out = _failed(["--run", refused["run_id"], *case.argv])

    assert out["cause"]["reason"] == "decision-stale", out
    assert out["cause"]["detail"]["pinned"] == rehearsed.DATABASE_PIN
    assert _music(cfg) == files and _genre_of(cfg, case.row) == case.was


# 3. The command a refusal names rehearses this plan


def _named(out: dict) -> list[str]:
    """The command the refusal says to run, as the shell would split it."""
    said = out["cause"]["message"]
    return shlex.split(said.split("rehearse it with ", 1)[1].split(", then plan and answer", 1)[0])


def _rows_with_leave(cfg, silence, monkeypatch, tmp_path) -> list[str]:
    _rows_suite.build(
        cfg, silence, Track("30", OLD, MELODIC), Track("31", OLD, MELODIC), Track("32", "", DEEP)
    )
    return ["tag", "rows", "--leave", "31", "--leave", "32"]


def _suggest_with_flags(cfg, silence, monkeypatch, tmp_path) -> list[str]:
    _suggest_suite._scoped_library(cfg, silence)
    _catalogue(monkeypatch, lambda artist, title: SearchHit(genre=MELODIC, source="beatport"))
    return [
        "tag", "suggest", "--band", suggest.MEDIUM, "--leave", "12", "--set", f"11={DEEP}",
        "--catalogue", "--playlist", "Batch", "--playlist", "Gigs / Warmup",
    ]


def _set_with_rows(cfg, silence, monkeypatch, tmp_path) -> list[str]:
    _rows_suite.build(
        cfg, silence, Track("30", MELODIC, MELODIC), Track("31", OLD, OLD), Track("32", OLD, OLD)
    )
    listed = tmp_path / "the rows.txt"
    listed.write_text("31\n32\n")
    return ["tag", "set", DEEP, "--row", "30", "--rows-from", str(listed), "--leave", "32"]


def _set_with_playlist(cfg, silence, monkeypatch, tmp_path) -> list[str]:
    _rows_suite.build(cfg, silence, Track("30", MELODIC, MELODIC), Track("31", OLD, OLD))
    _set_suite._seed_picks(cfg, "30", "31")
    return ["tag", "set", DEEP, "--playlist", _set_suite.PICKS]


@pytest.mark.parametrize(
    ("library", "module"),
    [
        (_rows_with_leave, rows_cli), (_suggest_with_flags, suggest_cli),
        (_set_with_rows, genre_set_cli), (_set_with_playlist, genre_set_cli),
    ],
)
def test_the_refusal_names_the_command_with_the_runs_own_flags_and_it_rehearses_this_plan(
    acknowledged, silence, monkeypatch, tmp_path, library, module
):
    argv = library(acknowledged, silence, monkeypatch, tmp_path)
    refused = _gate(argv, module)
    _decide(refused, module)
    run = refused["run_id"]

    named = _named(_failed(["--run", run, *argv]))

    assert named == ["crate", "--run", run, *argv, REHEARSE]
    out = _ok(named[1:])
    assert out["data"]["totals"]["rehearsal"]["plan_digest"] == _shown(refused)["digest"]
    # THE ANSWER ALREADY RECORDED STANDS over the plan it was given for.
    assert _ok(["--run", run, *argv])["data"]["totals"]["written"] >= 1


def test_after_a_rehearsal_that_failed_the_command_it_names_rehearses_for_the_same_run(
    acknowledged, silence, case, monkeypatch
):
    cfg = acknowledged
    case.build(cfg, silence)
    refused = _gate(case.argv, case.module)
    under = ["--run", refused["run_id"], *case.argv]

    def stopped(*args, **kwargs):
        raise OSError("the copy could not be read")

    with monkeypatch.context() as patched:
        patched.setattr(case.module, "apply_plan", stopped)
        _failed([*under, REHEARSE])
    again = _failed([*under, REHEARSE])["cause"]
    assert again["reason"] == "output-exists", again

    (named,) = again["remediation"]["steps"]
    words = shlex.split(named)
    assert named in again["message"] and "--run" not in words and words[-1] == REHEARSE
    assert words[1 : 1 + len(case.argv)] == case.argv
    _ok(words[1:])
    _decide(refused, case.module)
    assert _ok(under)["data"]["totals"]["written"] == 1
    assert _genre_of(cfg, case.row) == case.given


def test_a_value_that_starts_with_a_hyphen_is_named_joined_to_its_flag():
    assert rehearsed.flags("--playlist", ["-Picks", "Batch"]) == [
        "--playlist=-Picks", "--playlist", "Batch",
    ]


# 4. tag suggest: a rehearsal asks no catalogue


def _catalogue(monkeypatch, search) -> None:
    monkeypatch.setattr(searchers, "for_taxonomy", lambda declared: search)
    monkeypatch.setattr(published, "for_suggestions", lambda declared: lambda hit, isrc: hit)


def _never(*args, **kwargs):
    raise AssertionError("the rehearsal asked a catalogue")


def _asked_once(cfg, silence, monkeypatch) -> tuple[list[str], dict]:
    _suggest_suite.build(cfg, silence, _suggest_suite.Track("10"))
    _catalogue(monkeypatch, lambda artist, title: SearchHit(genre=DEEP, source="beatport"))
    argv = ["tag", "suggest", "--catalogue"]
    return argv, _gate(argv, suggest_cli)


def test_a_catalogue_rehearsal_reads_the_kept_answers_and_asks_nobody(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    argv, refused = _asked_once(cfg, silence, monkeypatch)
    before = _live(cfg)
    _catalogue(monkeypatch, _never)
    monkeypatch.setattr(searchers, "for_taxonomy", _never)

    out = _ok(["--run", refused["run_id"], *argv, REHEARSE])

    assert out["data"]["totals"]["rehearsal"]["plan_digest"] == _shown(refused)["digest"]
    assert _live(cfg) == before


def test_a_catalogue_rehearsal_with_an_answer_not_kept_refuses_and_asks_nobody(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    argv, refused = _asked_once(cfg, silence, monkeypatch)
    _catalogue(monkeypatch, _never)
    suggest.catalogue_path(cfg).unlink()

    out = _failed(["--run", refused["run_id"], *argv, REHEARSE])

    assert out["cause"]["reason"] == "decision-stale", out
    assert "a rehearsal asks no catalogue" in out["cause"]["message"]
    assert _records(cfg) == [] and not suggest.catalogue_path(cfg).exists()


# 5. tag set: a genre the library lacks


def test_a_genre_row_to_make_is_made_on_the_copy_alone_and_the_plan_is_still_a_change(
    acknowledged, silence
):
    cfg = acknowledged
    _rows_suite.build(cfg, silence, Track("30", MELODIC, MELODIC))
    argv = ["tag", "set", AFRO, "--row", "30"]
    refused = _gate(argv, genre_set_cli)
    assert _shown(refused)["genre_row"] == genre_set.MINT
    assert _shown(refused)["plan writes"] == {"adds": 0, "changes": 1}

    facts = _ok(["--run", refused["run_id"], *argv, REHEARSE])["data"]["totals"]["rehearsal"]

    assert facts["genre row made"] is True and facts["rows read back"] == 1
    assert _set_suite._genre_rows(cfg, AFRO) == []
    _decide(refused, genre_set_cli)
    _ok(["--run", refused["run_id"], *argv])
    assert len(_set_suite._genre_rows(cfg, AFRO)) == 1 and _genre_of(cfg, "30") == AFRO


# 6. The file half


def _hand_row(cfg: config.Config, silence: Path) -> None:
    """Row 10 changed by hand in rekordbox, so ``tag rows`` copies its word to its file."""
    _rows_suite.build(cfg, silence, Track("10", MELODIC, MELODIC))
    _gate(["tag", "rows"], rows_cli)
    _rows_suite._hand_edit(cfg, "10", DEEP)


def test_a_hand_rows_copy_to_its_file_is_a_change_and_no_rehearsal_makes_it(
    acknowledged, silence
):
    cfg = acknowledged
    _hand_row(cfg, silence)
    refused = _gate(["tag", "rows"], rows_cli)
    assert _shown(refused)["copies"] == 1
    assert _shown(refused)["plan writes"] == {"adds": 0, "changes": 1}
    _decide(refused, rows_cli)
    run = refused["run_id"]
    before = _live(cfg)
    assert _failed(["--run", run, "tag", "rows"])["cause"]["reason"] == (
        rehearsal_verbs.REHEARSAL_REQUIRED
    )

    facts = _ok(["--run", run, "tag", "rows", REHEARSE])["data"]["totals"]["rehearsal"]

    assert _music(cfg) == before[1] and Path(cfg.library.db_path).read_bytes() == before[0]
    assert facts["files not written there"] == 1 and facts["rows written"] == 0
    _ok(["--run", run, "tag", "rows"])
    assert tags.read_genre_from_file(_rows_suite._file(cfg, "10")) == DEEP


def _switch_lost(monkeypatch, module, name: str) -> None:
    """The apply ``name`` of ``module`` reached with its file half on, whatever it was told."""
    real = getattr(module, name)
    monkeypatch.setattr(
        module, name, lambda *args, **kwargs: real(*args, **{**kwargs, "files": True})
    )


@pytest.mark.parametrize(
    ("library", "module", "argv", "lost"),
    [
        (_hand_row, rows_cli, ["tag", "rows"], (rows_cli, "apply_plan")),
        (CASES["suggest"].build, suggest_cli, CASES["suggest"].argv, (suggest_cli, "apply_plan")),
        (CASES["set"].build, genre_set_cli, CASES["set"].argv, (genre_set_cli, "apply_plan")),
    ],
)
def test_a_rehearsal_whose_file_half_would_run_refuses_and_writes_no_file(
    acknowledged, silence, monkeypatch, library, module, argv, lost
):
    cfg = acknowledged
    library(cfg, silence)
    refused = _gate(argv, module)
    before = _live(cfg)
    _switch_lost(monkeypatch, *lost)

    out = _failed(["--run", refused["run_id"], *argv, REHEARSE])

    assert out["cause"]["reason"] == "internal-error", out
    assert "a rehearsal reached the write of 1 music file(s)" in out["cause"]["message"]
    assert _live(cfg) == before and _records(cfg) == []


def test_a_rehearsal_that_wrote_the_live_state_is_refused_and_not_recorded(
    acknowledged, silence, case, monkeypatch
):
    cfg = acknowledged
    case.build(cfg, silence)
    real = case.module.apply_plan
    stray = config.library_state_dir(cfg) / "stray.json"

    def leaking(*args, **kwargs):
        stray.write_text("{}", encoding="utf-8")
        return real(*args, **kwargs)

    monkeypatch.setattr(case.module, "apply_plan", leaking)

    out = _failed([*case.argv, REHEARSE])

    assert out["cause"]["reason"] == "internal-error", out
    assert _records(cfg) == [] and _genre_of(cfg, case.row) == case.was


def test_the_hold_ends_with_the_rehearsal_and_a_plain_write_is_free():
    file_half.assert_free(3)
    with pytest.raises(CratekitError), file_half.held():
        file_half.assert_free(3)
    file_half.assert_free(3)


# 7. What is not proven


@pytest.mark.rehearsal_unproven
def test_an_apply_a_file_did_not_take_proves_nothing(acknowledged, silence, case, monkeypatch):
    cfg = acknowledged
    if case.module is rows_cli:
        _hand_row(cfg, silence)
    else:
        case.build(cfg, silence)
    run, _refused = _rows_suite.decided(case.argv, case.module.CONFIRM_GATE)
    monkeypatch.setattr(tags, "write_tags", lambda path, fields: False)

    drive(["--run", run, *case.argv])

    assert len(session.records(cfg)) == 1, "the apply ran"
    assert rehearsal_rule.last_proven(case.module.VERB.name) is None


# 8. The callers of the shared applies


def test_a_campaigns_rows_and_suggest_steps_meet_no_rehearsal_refusal(acknowledged, silence):
    """``tag campaign`` calls the two applies under its own gate and its own rehearsal (U1195),
    which stand for theirs: no rehearsal of ``tag rows`` or ``tag suggest`` is asked for."""
    cfg = acknowledged
    _suggest_suite.build(
        cfg, silence, *_suggest_suite._artist_of_eight(),
        _suggest_suite.Track("10", artist="The Artist"),
        _suggest_suite.Track("40", OLD, MELODIC),
    )
    argv = ["tag", "campaign"]
    refused = _gate(argv, tag_campaign)
    _ok(["--run", refused["run_id"], *argv, REHEARSE])
    _ok(["run", "decide", refused["run_id"], tag_campaign.CONFIRM_GATE, "apply", "--actor", "session"])

    _ok(["--run", refused["run_id"], *argv])

    assert (_genre_of(cfg, "10"), _genre_of(cfg, "40")) == (MELODIC, MELODIC)
    (record,) = _records(cfg)
    assert json.loads(record.read_text())["verb"] == tag_campaign.VERB.name


def test_the_shared_applies_write_with_no_rehearsal_asked(acknowledged, silence):
    """The refusal is each handler's: the applies the campaign and ``swipe apply`` call hold none."""
    cfg = acknowledged
    _rows_suite.build(cfg, silence, Track("30", OLD, MELODIC), Track("31", OLD, OLD))
    assert rows_cli.apply_plan(cfg, rows_cli.read_plan(cfg, _rows_suite.DECLARED, [])).written == 1
    _plan, done = _set_suite._apply(cfg, DEEP, ["31"])
    assert done.written == 1 and done.files.read_back == ("31",)
