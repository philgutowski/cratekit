"""U1195: ``crate tag campaign`` refuses an unrehearsed apply and rehearses itself, writing no
real file, and its answer holds only for the library it was shown.

Driven through the real dispatcher on the ``tag campaign`` suite's library, a disposable
database whose rows name real containers, with the live library hashed before and after. D1 applies.
"""

from __future__ import annotations

import dataclasses
import json
import shlex
import shutil
import unicodedata
from pathlib import Path

import pytest

from cratekit.cli.verbs import tag_campaign, taxonomy_word
from cratekit.core import (
    active_taxonomy,
    config,
    config_schema,
    locations,
    rb_writer,
    session,
    tags,
)
from cratekit.core.cause import CratekitError
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal, rehearsal_rule, rehearsal_verbs
from cratekit.tagging import (
    backlog,
    file_half,
    rehearsed,
    rows_cli,
    searchers,
    suggest,
    suggest_cli,
)
from cratekit.tagging.tag import SearchHit
from tests import _rehearse_witness, cli_drive
from tests import test_tag_campaign as _campaign_suite
from tests import test_tag_rehearsals as _rehearsal_suite
from tests.test_outbound_workers import _less_work as _less_work  # noqa: PLC0414

machine = _campaign_suite.machine
acknowledged = _campaign_suite.acknowledged
silence = _campaign_suite.silence
_release_process_locks = _campaign_suite._release_process_locks
_field_policies = _campaign_suite._field_policies
_reader_cache = _campaign_suite._reader_cache
_platform_seams = _campaign_suite._platform_seams
_lookups = _campaign_suite._lookups
_active_copy = _campaign_suite._active_copy

Track = _campaign_suite.Track
build = _campaign_suite.build
_library = _campaign_suite._library
_genre_of = _campaign_suite._genre_of
_first_act = _campaign_suite._first_act
_steps = _campaign_suite._steps
_music = _rehearsal_suite._music
_ok = _rehearsal_suite._ok
_failed = _rehearsal_suite._failed
_records = _rehearsal_suite._records

MELODIC, DEEP, INDIE, RNB = (
    _campaign_suite.MELODIC, _campaign_suite.DEEP, _campaign_suite.INDIE, _campaign_suite.RNB,
)
VERB, GATE = _campaign_suite.VERB, _campaign_suite.GATE
ALIAS = ["--alias", _campaign_suite.INDIE_ALIAS]
REHEARSE = "--rehearse"

#: One served row, one proposal and one word asked about, on two files.
SERVED, PROPOSED, FOLLOWS = "10", "12", ("15", "16")


def _small(cfg: config.Config, silence: Path) -> dict[str, Path]:
    return build(
        cfg, silence, *_campaign_suite._backlog_suite._eight(),
        Track(SERVED, "", MELODIC, artist="Someone", folder="two"),
        Track(PROPOSED, "", "", artist="Solo", folder="one"),
        Track(FOLLOWS[0], "", INDIE, artist="Another", folder="four"),
        Track(FOLLOWS[1], "", "indie tech", artist="Another", folder="four"),
    )


def _live(cfg: config.Config) -> tuple:
    """Every live database, state and taxonomy copy file hashed, and every music file's
    bytes and modification time; a failed rehearsal's kept area is its own, not live."""
    areas = str(rehearsal.volume_root(cfg))
    held = {
        path: digest for path, digest in _rehearse_witness.live(cfg).items()
        if not path.startswith(areas)
    }
    return held, _music(cfg)


def _shown(refused: dict) -> dict:
    return refused["cause"]["detail"]["shown"]


def _decide(run_id: str, refused: dict, actor: str = "session") -> None:
    _ok([
        "run", "decide", run_id, GATE, "apply", "--actor", actor,
        "--expect-digest", _shown(refused)["digest"],
    ])


def _codes(envelope: dict) -> list[str]:
    return [warning["code"] for warning in envelope["warnings"]]


def _said(envelope: dict, code: str) -> str:
    (message,) = [one["message"] for one in envelope["warnings"] if one["code"] == code]
    return message


# 1. The refusal


@pytest.mark.parametrize("actor", ["session", "app", "a-phone-id"])
def test_an_unrehearsed_campaign_is_refused_for_every_actor_and_writes_nothing(
    acknowledged, silence, actor
):
    cfg = acknowledged
    _small(cfg, silence)
    run_id, refused = _first_act(ALIAS)
    shown = _shown(refused)
    # The served row, the proposal, the word, its two files and the two rows that follow.
    assert shown["plan writes"] == {"adds": 0, "changes": 7}
    assert "7 change(s) to what the library already holds" in shown["rehearsal requirement"]
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_NONE
    assert shown["not_rehearsed"].startswith("2 row(s) follow a file")
    _decide(run_id, refused, actor)
    before = _live(cfg)

    out = _failed(["--run", run_id, *VERB, *ALIAS])

    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED, out
    detail = out["cause"]["detail"]
    assert (detail["actor"], detail["verb"], detail["gate"]) == (actor, "tag campaign", GATE)
    assert _live(cfg) == before and session.records(cfg) == ()


def test_a_rehearsed_digest_typed_by_hand_is_no_rehearsal(acknowledged, silence):
    cfg = acknowledged
    _small(cfg, silence)
    _run, first = _first_act(ALIAS)
    typed = [*ALIAS, "--rehearsed", _shown(first)["digest"]]
    run_id, again = _first_act(typed)
    assert _shown(again)["rehearsed"]["matches"] is True
    _decide(run_id, again)
    before = _live(cfg)
    out = _failed(["--run", run_id, *VERB, *typed])
    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED
    assert _live(cfg) == before


def test_the_refusal_names_the_command_with_the_runs_own_flags_and_it_rehearses_this_plan(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    build(cfg, silence, *_library(), Track("97", "zouk bass", "zouk bass", artist="Z", folder="z"),
          Track("98", "", _campaign_suite.GRIME, artist="Z", folder="z"))
    _campaign_suite._backlog_suite._catalogue(
        monkeypatch, lambda artist, title: SearchHit(genre=DEEP, source="discogs")
    )
    argv = [*ALIAS, "--folder", _campaign_suite.GRIME, "--leave-word", "zouk bass", "--catalogue"]
    run_id, refused = _first_act(argv)
    _decide(run_id, refused)

    said = _failed(["--run", run_id, *VERB, *argv])["cause"]["message"]
    named = shlex.split(said.split("rehearse it with ", 1)[1].split(", then plan and answer", 1)[0])

    assert named == ["crate", "--run", run_id, *VERB, *argv, REHEARSE]
    out = _ok(named[1:])
    assert out["data"]["totals"]["rehearsal"]["plan_digest"] == _shown(refused)["digest"]
    # The answer already recorded stands over the plan it was given for.
    assert _ok(["--run", run_id, *VERB, *argv])["outcome"] == "ok"


# 2. The rehearsal, and the campaign after it


@pytest.mark.rehearsal_unproven
def test_a_rehearsal_writes_the_copy_and_no_live_file_then_the_campaign_lands_and_proves(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    paths = _small(cfg, silence)
    run_id, refused = _first_act(ALIAS)
    before = _live(cfg)
    held: dict[str, object] = {}
    real = rehearsal.assert_copy_sound

    def reading(database, **kwargs):
        # The copy as the rehearsal left it, read before the area goes.
        (folder,) = rehearsal.volume_root(cfg).iterdir()
        area = dataclasses.replace(
            cfg, library=dataclasses.replace(
                cfg.library, db_path=Path(database),
                state_dirname=str((folder / "state").relative_to(cfg.library.root)),
            )
        )
        held["rows"] = {one: _genre_of(area, one) for one in (SERVED, PROPOSED, *FOLLOWS)}
        held["alias"] = active_taxonomy.load(area).tagging_alias(INDIE.lower())
        return real(database, **kwargs)

    monkeypatch.setattr(rehearsal, "assert_copy_sound", reading)
    out = _ok(["--run", run_id, *VERB, *ALIAS, REHEARSE])

    assert _live(cfg) == before, "a rehearsal moved the live library"
    assert active_taxonomy.load(cfg).tagging_alias(INDIE.lower()) is None
    # The first two steps' rows and the word on the copy, the rows that follow it not.
    assert held["rows"] == {SERVED: MELODIC, PROPOSED: MELODIC, FOLLOWS[0]: "", FOLLOWS[1]: ""}
    assert held["alias"] is not None
    facts = out["data"]["totals"]["rehearsal"]
    assert facts["verdict"] == "rehearsed" and facts["plan_digest"] == _shown(refused)["digest"]
    assert (facts["rows written"], facts["rows read back"]) == (2, 2)
    assert facts["words saved"] == [INDIE] and facts["files not written there"] == 3
    assert facts["rows planned and not written"] == list(FOLLOWS)
    assert facts["needs genre on the copy"] == {"before": 4, "after": 2}
    assert facts["area removed"] is True and facts["folders not found"] == []
    assert facts["folders witnessed"] == 3
    follow = next(step for step in facts["steps"] if step["step"] == tag_campaign.FOLLOW)
    assert (follow["state"], follow["written"]) == (tag_campaign.EMPTY, 0)
    assert follow["left"] == {} and tag_campaign.ROWS_LEFT not in _codes(out)
    words = next(step for step in facts["steps"] if step["step"] == tag_campaign.WORDS)
    assert words["files"] == 0 and words["words"][0]["files"] == 0
    # Said on the screen and kept in the record, never as rehearsed.
    assert _codes(out)[:2] == [tag_campaign.REHEARSED, tag_campaign.NOT_REHEARSED]
    unwritten = _said(out, tag_campaign.NOT_REHEARSED)
    assert "2 row(s) were planned and NOT rehearsed, 15, 16" in unwritten
    assert "retags 2 file(s) and then writes these rows" in unwritten
    (record,) = _records(cfg)
    assert json.loads(record.read_text())["facts"]["rows planned and not written"] == list(FOLLOWS)
    assert session.records(cfg) == () and rehearsal_rule.last_proven("tag campaign") is None

    _run, again = _first_act_of(run_id, ALIAS)
    assert _shown(again)["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_EQUAL
    _decide(run_id, again)
    acted = _ok(["--run", run_id, *VERB, *ALIAS])

    states = {key: step["state"] for key, step in _steps(acted).items()}
    assert states == {**dict.fromkeys(tag_campaign.STEPS, tag_campaign.LANDED), "resort": "next"}
    assert {_genre_of(cfg, one) for one in (SERVED, PROPOSED, *FOLLOWS)} == {MELODIC}
    assert {tags.read_genre_from_file(paths[one]) for one in (PROPOSED, *FOLLOWS)} == {MELODIC}
    proven = rehearsal_rule.last_proven("tag campaign")
    assert proven is not None and proven["run_id"] == proven["rehearsal_run"] == run_id


def _first_act_of(run_id: str, argv: list[str]) -> tuple[str, dict]:
    code, refused = cli_drive.drive(["--run", run_id, *VERB, *argv])
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    return refused["run_id"], refused


def test_a_folders_followers_are_rehearsed_since_nothing_retags_their_files(acknowledged, silence):
    """A folder answer rewrites no file, so the last step runs on the copy for its rows."""
    cfg = acknowledged
    _small(cfg, silence)
    before = _live(cfg)

    out = _ok([*VERB, "--folder", INDIE, REHEARSE])

    assert _live(cfg) == before
    facts = out["data"]["totals"]["rehearsal"]
    assert facts["words saved"] == [INDIE] and facts["rows planned and not written"] == []
    follow = next(step for step in facts["steps"] if step["step"] == tag_campaign.FOLLOW)
    # Row 16's word has no genre row in another case, so the verb leaves it, as it will live.
    assert follow["written"] == 1 and list(follow["left"]) == ["16"]
    assert tag_campaign.NOT_REHEARSED not in _codes(out)
    assert "16" in _said(out, tag_campaign.ROWS_LEFT)


def test_a_row_whose_file_the_word_does_not_retag_is_never_said_to_wait_on_it(
    acknowledged, silence
):
    """Row 17 carries the word and its file nothing; file 16 holds the word beside another."""
    cfg = acknowledged
    paths = build(cfg, silence, *_library())
    assert tags.write_tag_values(paths["16"], "genre", ["indie tech", DEEP])
    out = _ok([*VERB, *ALIAS, REHEARSE])
    facts = out["data"]["totals"]["rehearsal"]
    assert facts["rows planned and not written"] == ["15", "41"]


# 3. What a rehearsal does not cover


def test_any_move_of_the_plan_or_the_write_code_needs_another_rehearsal(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    paths = _small(cfg, silence)
    _ok([*VERB, *ALIAS, REHEARSE])

    def refused_until_rehearsed(argv: list[str]) -> None:
        run_id, refused = _first_act(argv)
        _decide(run_id, refused)
        before = _live(cfg)
        out = _failed(["--run", run_id, *VERB, *argv])
        assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED, out
        assert _live(cfg) == before

    # Another answer.
    refused_until_rehearsed(["--folder", INDIE])
    refused_until_rehearsed(["--leave-word", INDIE])
    # Other write code.
    real = rehearsal_rule.fingerprint
    with monkeypatch.context() as patched:
        patched.setattr(rehearsal_rule, "fingerprint", lambda sources: real(sources) + "-changed")
        refused_until_rehearsed(ALIAS)
    # One more file carrying the word.
    stray = _campaign_suite._stray(cfg, silence, "stray.flac", INDIE)
    refused_until_rehearsed(ALIAS)
    stray.unlink()
    # Another proposal at the floor: the neighbours in the folder agree on another genre.
    for content_id in (str(20 + n) for n in range(8)):
        assert tags.write_tags(paths[content_id], {"genre": DEEP})
    _regenre(cfg, [str(20 + n) for n in range(8)], DEEP)
    _run, moved = _first_act(ALIAS)
    (item,) = [one for one in _shown(moved)["items"] if one["kind"] == tag_campaign.SUGGEST]
    assert item["genre"] == DEEP
    refused_until_rehearsed(ALIAS)


def _regenre(cfg: config.Config, content_ids: list[str], genre: str) -> None:
    """Each row given ``genre`` in the fixture database, as its file already carries it."""
    from cratekit.write import metadata

    with _campaign_suite.opened(cfg) as db:
        genre_id = metadata.resolve_genre_id(db, genre)
        for row in db.get_content():
            if str(row.ID) in content_ids:
                row.GenreID = genre_id
        db.commit()


def test_a_copy_that_plans_otherwise_is_refused_naming_the_lines_and_nothing_is_written_there(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    _small(cfg, silence)
    before = _live(cfg)
    real = tag_campaign._planned

    def planned(cfg_, *args, **kwargs):
        plan, given, words = real(cfg_, *args, **kwargs)
        if cfg_.library.db_path != cfg.library.db_path:
            plan = dataclasses.replace(
                plan, rows=tuple(row for row in plan.rows if row.content_id != SERVED)
            )
        return plan, given, words

    monkeypatch.setattr(tag_campaign, "_planned", planned)
    monkeypatch.setattr(tag_campaign, "_run_steps", _rehearsal_suite._never)

    out = _failed([*VERB, *ALIAS, REHEARSE])

    assert out["cause"]["reason"] == "decision-stale", out
    assert f'+ rows.{SERVED}.status = "{backlog.SERVED}"' in out["cause"]["detail"]["differs"]
    assert f"rows.{SERVED}." in out["cause"]["message"]
    assert _live(cfg) == before and _records(cfg) == []


def test_a_plan_that_moved_since_the_gate_is_not_rehearsed_under_its_run(acknowledged, silence):
    cfg = acknowledged
    paths = _small(cfg, silence)
    run_id, refused = _first_act(ALIAS)
    assert tags.write_tags(paths[SERVED], {"genre": DEEP})
    out = _failed(["--run", run_id, *VERB, *ALIAS, REHEARSE])
    assert out["cause"]["reason"] == "decision-stale" and _records(cfg) == []


def test_with_no_acknowledgment_a_rehearsal_refuses_before_it_copies(machine, silence):
    _small(machine, silence)
    out = _failed([*VERB, REHEARSE])
    assert out["cause"]["reason"] == "backup-acknowledgment-missing"
    assert not list(rehearsal.volume_root(machine).glob("*")) and _records(machine) == []


def test_an_empty_plan_asks_its_gate_as_before_and_rehearses_nothing(acknowledged, silence):
    cfg = acknowledged
    build(cfg, silence, *_campaign_suite._backlog_suite._eight())
    run_id, refused = _first_act([])
    before = _live(cfg)

    out = _ok(["--run", run_id, *VERB, REHEARSE])

    assert out["outcome"] == "no_op" and "rehearsal" not in out["data"]["totals"]
    assert _codes(out) == [tag_campaign.NOTHING]
    assert _live(cfg) == before and _records(cfg) == []
    _decide(run_id, refused)
    assert _ok(["--run", run_id, *VERB])["outcome"] == "no_op"


# 4. The answer and the library


def test_an_answer_over_one_database_file_is_stale_over_another(acknowledged, silence):
    """R-1810: the digest names no copy, so the same plan over another file must refuse."""
    cfg = acknowledged
    _small(cfg, silence)
    run_id, refused = _first_act(ALIAS)
    assert _shown(refused)["database"] == str(cfg.library.db_path)
    _ok(["--run", run_id, *VERB, *ALIAS, REHEARSE])
    _decide(run_id, refused)
    other = Path(cfg.library.db_path).with_name("other.db")
    shutil.copyfile(cfg.library.db_path, other)
    config.save(dataclasses.replace(cfg, library=dataclasses.replace(cfg.library, db_path=other)))
    config.reset_cache()
    files = _music(cfg)

    out = _failed(["--run", run_id, *VERB, *ALIAS])

    assert out["cause"]["reason"] == "decision-stale", out
    assert out["cause"]["detail"]["pinned"] == rehearsed.DATABASE_PIN
    assert _music(cfg) == files and _genre_of(cfg, SERVED) == ""


# 5. The catalogue


def test_a_catalogue_rehearsal_uses_the_answers_the_plan_read_and_asks_nobody(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    suite = _campaign_suite._backlog_suite
    suite._nobodys(cfg, silence)
    suite._catalogue(monkeypatch, lambda artist, title: SearchHit(genre=DEEP, source="discogs"))
    run_id, refused = _first_act(["--catalogue"])
    before = _live(cfg)
    suite._catalogue(monkeypatch, _rehearsal_suite._never)
    monkeypatch.setattr(searchers, "for_taxonomy", _rehearsal_suite._never)

    out = _ok(["--run", run_id, *VERB, "--catalogue", REHEARSE])

    facts = out["data"]["totals"]["rehearsal"]
    assert facts["plan_digest"] == _shown(refused)["digest"] and facts["rows written"] == 1
    assert _live(cfg) == before


def test_a_catalogue_rehearsal_with_an_answer_not_kept_refuses_and_asks_nobody(
    acknowledged, silence, monkeypatch
):
    cfg = acknowledged
    suite = _campaign_suite._backlog_suite
    suite._nobodys(cfg, silence)
    monkeypatch.setattr(searchers, "for_taxonomy", _rehearsal_suite._never)
    out = _failed([*VERB, "--catalogue", REHEARSE])
    assert out["cause"]["reason"] == "decision-stale", out
    assert "a rehearsal asks no catalogue" in out["cause"]["message"]
    assert _records(cfg) == [] and not suggest.catalogue_path(cfg).exists()


# 6. The file half


@pytest.mark.parametrize(
    ("module", "count"),
    [((suggest_cli, "apply_plan"), 1), ((taxonomy_word, "apply_alias"), 2)],
    ids=["suggest", "words"],
)
def test_a_rehearsal_in_which_a_file_write_would_run_refuses_and_writes_no_file(
    acknowledged, silence, monkeypatch, module, count
):
    """R-1810: a step whose switch was lost reaches the guard behind it, never a file."""
    cfg = acknowledged
    _small(cfg, silence)
    before = _live(cfg)
    _rehearsal_suite._switch_lost(monkeypatch, *module)

    out = _failed([*VERB, *ALIAS, REHEARSE])

    assert out["cause"]["reason"] == "internal-error", out
    message = out["cause"]["message"]
    assert f"a rehearsal reached the write of {count} music file(s)" in message
    assert "The rehearsal of the campaign stopped on its copy" in message
    assert "nothing in the library was written" in message and "stays landed" not in message
    assert _live(cfg) == before and _records(cfg) == []


def test_every_step_is_told_to_leave_its_files_out_in_a_rehearsal_and_not_in_an_apply(
    acknowledged, silence, monkeypatch
):
    _small(acknowledged, silence)
    told: list[tuple[str, bool]] = []
    for owner, name in (
        (rows_cli, "apply_plan"), (suggest_cli, "apply_plan"), (taxonomy_word, "apply_alias")
    ):
        real = getattr(owner, name)

        def spy(*args, _real=real, _name=f"{owner.__name__}.{name}", **kwargs):
            told.append((_name.rsplit("verbs.", 1)[-1].rsplit("tagging.", 1)[-1], kwargs["files"]))
            return _real(*args, **kwargs)

        monkeypatch.setattr(owner, name, spy)
    _ok([*VERB, *ALIAS, REHEARSE])
    assert told == [
        ("rows_cli.apply_plan", False), ("suggest_cli.apply_plan", False),
        ("taxonomy_word.apply_alias", False),
    ]
    told.clear()
    run_id, refused = _first_act(ALIAS)
    _decide(run_id, refused)
    _ok(["--run", run_id, *VERB, *ALIAS])
    assert [files for _name, files in told] == [True] * 4


def test_a_retag_is_refused_while_a_rehearsal_holds_the_file_half(tmp_path, silence):
    path = tmp_path / "one.flac"
    shutil.copyfile(silence, path)
    assert tags.write_tags(path, {"genre": INDIE})
    item = taxonomy_word.FileItem(path=path, relative="one.flac", change="write", current=INDIE)
    with pytest.raises(CratekitError), file_half.held():
        taxonomy_word._retag((item,), MELODIC)
    assert tags.read_genre_from_file(path) == INDIE
    assert taxonomy_word._retag((item,), MELODIC).written == [item]


# 7. What is not proven, and the applies the steps share


@pytest.mark.rehearsal_unproven
def test_a_campaign_a_file_did_not_take_proves_nothing(acknowledged, silence, monkeypatch):
    cfg = acknowledged
    _small(cfg, silence)
    run_id, refused = _first_act(ALIAS)
    _ok(["--run", run_id, *VERB, *ALIAS, REHEARSE])
    _decide(run_id, refused)
    monkeypatch.setattr(tags, "write_genre", lambda path, genre: False)
    out = _failed(["--run", run_id, *VERB, *ALIAS])
    assert out["cause"]["reason"] == "taxonomy-word-unwritten", out
    assert _genre_of(cfg, SERVED) == MELODIC, "the apply ran"
    assert rehearsal_rule.last_proven("tag campaign") is None


def _step(key: str, **facts) -> tag_campaign.Step:
    return tag_campaign.Step(key, **facts)


@pytest.mark.parametrize(
    ("steps", "whole"),
    [
        ([_step("rows", planned=2, written=2), _step("suggest", planned=1, written=1)], True),
        ([_step("rows", planned=2, written=1)], False),
        ([_step("suggest", planned=1)], False),
        ([_step("follow", planned=3, written=1)], True),
        ([_step("follow", planned=1, written=1, not_copied=("9: moved",))], False),
    ],
)
def test_a_campaign_is_whole_only_when_all_the_gate_listed_was_written(steps, whole):
    assert tag_campaign._whole(steps) is whole


def test_a_rehearsal_with_rekordbox_open_refuses(acknowledged, silence, monkeypatch):
    cfg = acknowledged
    _small(cfg, silence)
    before = _live(cfg)
    monkeypatch.setattr(rb_writer, "rekordbox_running", lambda: True)
    out = _failed([*VERB, *ALIAS, REHEARSE])
    assert out["cause"]["reason"] == "rekordbox-running"
    assert _live(cfg) == before and _records(cfg) == []


def test_the_write_code_of_the_campaign_is_in_its_fingerprint():
    sources = tag_campaign.VERB.sources
    assert set(rehearsed.SOURCES) <= set(sources)
    for name in ("tag_campaign", "taxonomy_word", "taxonomy"):
        assert f"cli/verbs/{name}.py" in sources
    root = Path(tag_campaign.__file__).resolve().parents[2]
    assert all((root / source).exists() for source in sources)


def test_a_person_reads_the_rehearsal_and_the_rows_it_did_not_write(acknowledged, silence):
    _small(acknowledged, silence)
    code, text = cli_drive.drive_human([*VERB, *ALIAS, REHEARSE])
    assert code == int(ExitCode.OK), text
    flat = " ".join(text.split())
    assert "the plan was rehearsed on a copy: 2 row(s) took their genre there" in flat
    assert "2 row(s) were planned and NOT rehearsed" in flat


# 8. What the apply does to each row that follows a word, said before it is done


def _hand_edited(cfg: config.Config, content_id: str, genre: str) -> None:
    """The row read by a plain ``tag rows`` plan, then given ``genre`` as a person does."""
    rows_cli.read_plan(cfg, active_taxonomy.load(cfg), [])
    _regenre(cfg, [content_id], genre)


def _applied(argv: list[str]) -> tuple[dict, dict, dict]:
    """The gate, its rehearsal and its apply, on one run."""
    run_id, refused = _first_act(argv)
    rehearsal_out = _ok(["--run", run_id, *VERB, *argv, REHEARSE])
    _decide(run_id, refused)
    return _shown(refused), rehearsal_out, _ok(["--run", run_id, *VERB, *argv])


@pytest.mark.parametrize(
    ("answer", "waiting", "files"),
    [(["--folder", INDIE], [], 1), (ALIAS, ["16"], 3)], ids=["folder", "alias"],
)
def test_a_row_changed_by_hand_is_said_to_keep_its_word_and_have_its_file_written(
    acknowledged, silence, answer, waiting, files
):
    """Review F1: the last step writes a hand row's word over its file."""
    cfg = acknowledged
    paths = build(
        cfg, silence, Track("15", INDIE, INDIE, artist="A", folder="four"),
        Track("16", "", INDIE, artist="A", folder="four"),
    )
    _hand_edited(cfg, "15", _campaign_suite.GRIME)
    before = _live(cfg)
    _ok([*VERB, *answer, REHEARSE])
    assert _live(cfg) == before

    shown, out, _acted = _applied(answer)

    facts = out["data"]["totals"]["rehearsal"]
    assert "1 row(s) were changed by hand" in shown["not_rehearsed"]
    assert facts["rows planned and not written"] == waiting
    assert facts["files not written there"] == files
    file_word = INDIE if not waiting else MELODIC
    said = f"the file of row 15, changed by hand: {file_word} to {_campaign_suite.GRIME}"
    assert facts["files of rows changed by hand"] == [said]
    assert not any("row 15 follows" in line for line in facts["changed"])
    assert said in facts["changed"]
    message = _said(out, tag_campaign.NOT_REHEARSED)
    assert "1 row(s) were changed by hand, 15" in message and "COPIES ITS WORD TO ITS FILE" in message
    # And that is what the apply does.
    assert _genre_of(cfg, "15") == _campaign_suite.GRIME
    assert tags.read_genre_from_file(paths["15"]) == _campaign_suite.GRIME
    assert _genre_of(cfg, "16") == (MELODIC if waiting else INDIE)


def test_a_hand_rows_file_is_not_said_to_be_written_when_the_last_step_writes_no_row(
    acknowledged, silence
):
    cfg = acknowledged
    paths = build(cfg, silence, Track("15", INDIE, INDIE, artist="A", folder="four"))
    _hand_edited(cfg, "15", _campaign_suite.GRIME)
    shown, out, _acted = _applied(ALIAS)
    assert "not_rehearsed" not in shown and tag_campaign.NOT_REHEARSED not in _codes(out)
    assert out["data"]["totals"]["rehearsal"]["files of rows changed by hand"] == []
    assert tags.read_genre_from_file(paths["15"]) == MELODIC


def test_a_row_made_blank_by_hand_is_left_and_named(acknowledged, silence):
    cfg = acknowledged
    build(
        cfg, silence, Track("15", INDIE, INDIE, artist="A", folder="four"),
        Track("16", "", INDIE, artist="A", folder="four"),
    )
    rows_cli.read_plan(cfg, active_taxonomy.load(cfg), [])
    _blank(cfg, "15")
    _gate, out, acted = _applied(ALIAS)
    assert out["data"]["totals"]["rehearsal"]["rows planned and not written"] == ["16"]
    for envelope in (out, acted):
        assert "1 changed-by-hand" in _said(envelope, tag_campaign.ROWS_LEFT)
    assert _genre_of(cfg, "15") == "" and _genre_of(cfg, "16") == MELODIC


def test_a_file_holding_several_genres_is_never_said_to_be_written(acknowledged, silence):
    """Neither the row that follows it nor a row changed by hand beside it."""
    cfg = acknowledged
    paths = build(cfg, silence, *(
        Track(one, "" if one != "15" else INDIE, INDIE, artist="A", folder="four")
        for one in ("15", "16", "17")
    ))
    _hand_edited(cfg, "15", _campaign_suite.GRIME)
    for one in ("15", "16"):
        assert tags.write_tag_values(paths[one], "genre", [INDIE, DEEP])
    shown, out, _acted = _applied(["--folder", INDIE])
    assert "not_rehearsed" not in shown
    # The word itself and row 17.
    assert shown["plan writes"] == {"adds": 0, "changes": 2}
    assert out["data"]["totals"]["rehearsal"]["files of rows changed by hand"] == []
    assert [tags.read_tag_values(paths[one], "genre") for one in ("15", "16")] == [(INDIE, DEEP)] * 2
    assert (_genre_of(cfg, "16"), _genre_of(cfg, "17")) == ("", INDIE)


def _blank(cfg: config.Config, content_id: str) -> None:
    with _campaign_suite.opened(cfg) as db:
        db.get_content(ID=content_id).GenreID = None
        db.commit()


def test_the_first_steps_own_reading_of_the_library_is_counted_in_what_the_last_one_does(
    acknowledged, silence
):
    """A row and its file changed together agree: the first step's read takes them as they are."""
    cfg = acknowledged
    paths = build(
        cfg, silence, Track("10", "", MELODIC, artist="B", folder="two"),
        Track("15", DEEP, DEEP, artist="A", folder="four"),
    )
    _hand_edited(cfg, "15", INDIE)
    assert tags.write_tags(paths["15"], {"genre": INDIE})
    _gate, out, _acted = _applied(ALIAS)
    assert out["data"]["totals"]["rehearsal"]["rows planned and not written"] == ["15"]
    assert _genre_of(cfg, "15") == MELODIC


def _outside(cfg: config.Config, path: Path, tmp_path: Path) -> Path:
    """Row 15's file moved to a second mapped folder, outside the library root."""
    outside = tmp_path / "second" / path.name
    outside.parent.mkdir()
    shutil.move(path, outside)
    with _campaign_suite.opened(cfg) as db:
        db.get_content(ID="15").FolderPath = locations.location_url(outside)
        db.commit()
    second = str(outside.parent)
    pair = config_schema.PrefixMapping(from_prefix=second, to_prefix=second)
    config.save(dataclasses.replace(
        cfg, library=dataclasses.replace(
            cfg.library, location_prefix_map=(*cfg.library.location_prefix_map, pair)
        )
    ))
    config.reset_cache()
    return outside


def test_a_row_whose_file_is_outside_the_library_root_never_waits_on_a_retag(
    acknowledged, silence, tmp_path
):
    """Review F2: the walk retags what is under the root, so another folder's file stays."""
    cfg = acknowledged
    paths = _small(cfg, silence)
    outside = _outside(cfg, paths["15"], tmp_path)

    _gate, out, acted = _applied(ALIAS)

    facts = out["data"]["totals"]["rehearsal"]
    assert facts["rows planned and not written"] == ["16"]
    assert not any("row 15" in line for line in facts["changed"])
    for envelope in (out, acted):
        assert f"1 {tag_campaign.ANOTHER_SPELLING}" in _said(envelope, tag_campaign.ROWS_LEFT)
    assert _genre_of(cfg, "15") == "" and tags.read_genre_from_file(outside) == INDIE
    # The word is settled now, and no later campaign plans a change it will not make.
    _run, later = _first_act([])
    assert _shown(later)["plan writes"] == {"adds": 0, "changes": 0}


def test_a_row_whose_new_genre_the_library_has_no_entry_for_is_not_promised(acknowledged, silence):
    """Review F3: the files are retagged and ``tag rows`` leaves both rows."""
    cfg = acknowledged
    _small(cfg, silence)
    afro = ["--alias", f"{INDIE}={_campaign_suite._backlog_suite.AFRO}"]

    shown, out, acted = _applied(afro)

    assert "not_rehearsed" not in shown and tag_campaign.NOT_REHEARSED not in _codes(out)
    assert out["data"]["totals"]["rehearsal"]["rows planned and not written"] == []
    for envelope in (out, acted):
        left = _said(envelope, tag_campaign.ROWS_LEFT)
        assert "2 genre-unknown" in left and "retag the file by hand" not in left
    assert {_genre_of(cfg, one) for one in FOLLOWS} == {""}


@pytest.mark.parametrize("folds", [False, True], ids=["this-disk", "a-disk-that-answers-to-both"])
def test_one_file_named_in_two_unicode_forms_is_one_file(tmp_path, monkeypatch, folds):
    """A Mac's disk answers to both spellings of one name, so nothing is linked there. A Linux
    disk keeps them apart, so a hard link stands for the second name. The second case answers
    as a Mac's disk does on any machine, and links nothing."""
    composed, decomposed = tmp_path / "caf\u00e9.flac", tmp_path / "cafe\u0301.flac"
    composed.write_bytes(b"x")
    if folds:
        stat = Path.stat
        monkeypatch.setattr(Path, "stat", lambda path, **kwargs: stat(
            path.with_name(unicodedata.normalize("NFC", path.name)), **kwargs))
    if not decomposed.exists():
        decomposed.hardlink_to(composed)
    assert decomposed.exists()
    if folds:
        assert len(list(tmp_path.iterdir())) == 1
    assert tag_campaign._identity(composed) == tag_campaign._identity(decomposed)
    gone = tmp_path / "gone.flac"
    assert tag_campaign._identity(gone) == str(gone)


@pytest.mark.rehearsal_unproven
def test_a_campaign_that_landed_less_than_the_gate_listed_proves_nothing(
    acknowledged, silence, monkeypatch
):
    """Review F5: the last word on the proof is the handler's."""
    cfg = acknowledged
    _small(cfg, silence)
    run_id, refused = _first_act(ALIAS)
    _ok(["--run", run_id, *VERB, *ALIAS, REHEARSE])
    _decide(run_id, refused)
    real = suggest_cli.read_plan
    monkeypatch.setattr(
        suggest_cli, "read_plan", lambda *args, **kwargs: suggest.narrowed(real(*args, **kwargs), {})
    )
    acted = _ok(["--run", run_id, *VERB, *ALIAS])
    assert acted["outcome"] == "ok" and _genre_of(cfg, PROPOSED) == ""
    assert rehearsal_rule.last_proven("tag campaign") is None


def test_the_folders_of_every_word_file_and_of_every_row_that_follows_are_witnessed(
    acknowledged, silence, tmp_path
):
    """Review F6: a stray file no row names, and a row whose file no word rewrites."""
    cfg = acknowledged
    paths = _small(cfg, silence)
    _campaign_suite._stray(cfg, silence, "stray.flac", INDIE)
    _outside(cfg, paths["15"], tmp_path)
    out = _ok([*VERB, *ALIAS, REHEARSE])
    # Folders one, two and four, the stray's, and the one outside the root.
    assert out["data"]["totals"]["rehearsal"]["folders witnessed"] == 5


def test_a_served_row_does_not_make_a_row_changed_by_hand_agree(acknowledged, silence):
    """Only a row that agrees with its file is taken as it is by the first step's read."""
    cfg = acknowledged
    paths = build(
        cfg, silence, Track("10", "", MELODIC, artist="B", folder="two"),
        Track("15", INDIE, INDIE, artist="A", folder="four"),
        Track("16", "", INDIE, artist="A", folder="four"),
    )
    _hand_edited(cfg, "15", _campaign_suite.GRIME)
    _gate, out, _acted = _applied(ALIAS)
    facts = out["data"]["totals"]["rehearsal"]
    assert facts["rows planned and not written"] == ["16"]
    assert len(facts["files of rows changed by hand"]) == 1
    assert tags.read_genre_from_file(paths["15"]) == _campaign_suite.GRIME


def test_a_row_and_file_that_agree_with_no_step_before_them_are_read_as_changed_by_hand(
    acknowledged, silence
):
    """With no row the first step serves, nothing records the pair before the last step reads it."""
    cfg = acknowledged
    paths = build(
        cfg, silence, Track("15", DEEP, DEEP, artist="A", folder="four"),
        Track("16", "", INDIE, artist="A", folder="four"),
    )
    _hand_edited(cfg, "15", INDIE)
    assert tags.write_tags(paths["15"], {"genre": INDIE})
    _gate, out, _acted = _applied(ALIAS)
    facts = out["data"]["totals"]["rehearsal"]
    assert facts["rows planned and not written"] == ["16"]
    assert facts["files of rows changed by hand"] == [
        f"the file of row 15, changed by hand: {MELODIC} to {INDIE}"
    ]
    assert _genre_of(cfg, "15") == INDIE == tags.read_genre_from_file(paths["15"])


def test_a_folder_counts_no_change_for_a_row_that_agrees_or_whose_file_is_blank(
    acknowledged, silence
):
    cfg = acknowledged
    paths = build(
        cfg, silence, Track("15", INDIE, INDIE, artist="A", folder="four"),
        Track("16", "", INDIE, artist="A", folder="four"),
        Track("17", DEEP, DEEP, artist="A", folder="four"),
    )
    _hand_edited(cfg, "17", INDIE)
    assert tags.write_tags(paths["17"], {"genre": ""})
    shown, out, _acted = _applied(["--folder", INDIE])
    # The word itself and row 16.
    assert shown["plan writes"] == {"adds": 0, "changes": 2}
    assert out["data"]["totals"]["rehearsal"]["files of rows changed by hand"] == []
    assert not tags.read_genre_from_file(paths["17"])
