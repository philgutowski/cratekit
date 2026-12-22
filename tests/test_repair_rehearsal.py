"""The three repair verbs on the rehearsal rule, always rehearsed (U1180).

``repair numbers``, ``repair rows`` and ``repair link`` each write into what the
library already holds, so every plan that writes is refused
``rehearsal-required`` for every actor until ``--rehearse`` wrote the same plan
on a copy with today's write code. One suite over the three, each on its own
library, since the rule is one.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from pathlib import Path

import pytest

from cratekit.cli.verbs import repair_link, repair_numbers, repair_rows
from cratekit.core import config, rb_writer
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import rehearsal, rehearsal_ask, rehearsal_rule, rehearsal_verbs
from tests import _rehearse_witness, test_repair_link, test_repair_numbers, test_repair_rows
from tests.cli_drive import drive
from tests.test_repair_rows import _bound as _bound  # noqa: PLC0414
from tests.test_repair_rows import _field_policies as _field_policies  # noqa: PLC0414
from tests.test_repair_rows import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_repair_rows import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_repair_rows import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_repair_rows import machine as machine  # noqa: PLC0414

#: A playlist name with a space, so the command a refusal names is quoted.
MINE = "Warm Up"
LINK_SET = f"101:{test_repair_link.LINK}={test_repair_link.HOUSE}"


def _whole_numbers(cfg: config.Config) -> str:
    """One playlist of a person's own, its rows numbered as they should be."""
    test_repair_rows.build(cfg)
    return test_repair_numbers._tree(cfg, "My Own", MINE)


def _numbers(cfg: config.Config) -> None:
    test_repair_numbers._gap(cfg, _whole_numbers(cfg), 1, 3, 5, 7)


@dataclasses.dataclass(frozen=True)
class Case:
    module: object
    argv: tuple[str, ...]
    seed: Callable[[config.Config], object]
    #: The library over which ``settled`` writes nothing.
    settle: Callable[[config.Config], object]
    settled: tuple[str, ...]
    changes: int
    command: str
    changed: str

    @property
    def gate(self) -> str:
        return self.module.CONFIRM_GATE


def _whole_rows(cfg: config.Config) -> None:
    test_repair_rows.build(cfg, landed=(), missing=())


CASES = {
    "numbers": Case(
        repair_numbers, ("repair", "numbers", "--playlist", MINE), _numbers,
        _whole_numbers, ("repair", "numbers", "--playlist", MINE), 1,
        f"crate repair numbers --playlist '{MINE}' --rehearse",
        "3 row(s) moved",
    ),
    "rows": Case(
        repair_rows, ("repair", "rows"), test_repair_rows.build, _whole_rows,
        ("repair", "rows"), 2,
        "crate repair rows --rehearse", "write the row 101: fill ",
    ),
    "link": Case(
        repair_link, ("repair", "link", "--set", LINK_SET), test_repair_link.seed,
        test_repair_link.seed,
        ("repair", "link", "--set", f"201:{test_repair_link.LINK}={test_repair_link.HOUSE}"), 1,
        f"crate repair link --set {LINK_SET} --rehearse",
        f"in {test_repair_link.LINK} of the row 101",
    ),
}


@pytest.fixture(params=sorted(CASES))
def case(request, acknowledged) -> tuple[Case, config.Config]:
    found = CASES[request.param]
    found.seed(acknowledged)
    return found, acknowledged


def _shown(case: Case) -> dict:
    code, refused = drive(list(case.argv))
    assert code == int(ExitCode.DECISION_REQUIRED), refused
    assert refused["cause"]["detail"]["gate"] == case.gate
    return refused


def _answered(case: Case, actor: str = "session") -> tuple[int, dict]:
    return _rehearse_witness.answered(list(case.argv), case.gate, actor=actor)[:2]


def _rehearse(case: Case, *flags: str) -> dict:
    code, done = drive([*case.argv, *(flags or ("--rehearse",))])
    assert code == int(ExitCode.OK), done
    return done


@pytest.mark.parametrize("actor", ["session", "app", "a-phone-id"])
def test_an_unrehearsed_apply_is_refused_for_every_actor_and_writes_nothing(case, actor):
    verb, cfg = case
    before = _rehearse_witness.live(cfg)[str(cfg.library.db_path)]

    code, out = _answered(verb, actor)

    assert code != int(ExitCode.OK), out
    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED, out
    detail = out["cause"]["detail"]
    assert detail["actor"] == actor and detail["gate"] == verb.gate
    assert detail["verb"] == verb.module.VERB.name
    # THE COMMAND THAT REHEARSES THIS PLAN, its own words with it.
    assert f"rehearse it with {verb.command}, then" in out["cause"]["message"]
    assert _rehearse_witness.live(cfg)[str(cfg.library.db_path)] == before


def test_the_gate_shows_every_item_as_a_change_and_no_rehearsal(case):
    verb, _cfg = case
    shown = _shown(verb)["cause"]["detail"]["shown"]
    assert shown["plan writes"] == {"adds": 0, "changes": verb.changes}
    assert "to what the library already holds" in shown["rehearsal requirement"]
    assert shown["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_NONE


@pytest.mark.rehearsal_unproven
def test_a_rehearsal_writes_a_copy_and_nothing_live_and_then_the_apply_lands_and_proves(case):
    verb, cfg = case
    live, music = _rehearse_witness.live_but_kept(cfg), _rehearse_witness.music(cfg)

    done = _rehearse(verb)

    assert _rehearse_witness.live_but_kept(cfg) == live and _rehearse_witness.music(cfg) == music
    assert _rehearse_witness.volume_areas(cfg) == [] and _rehearse_witness.areas_left(cfg) == []
    said = done["data"]["totals"]["rehearsal"]
    assert said["verdict"] == "rehearsed" and said["integrity"] == "ok"
    assert said["changes"] == verb.changes and said["required"]
    assert verb.changed in said["changed"][0]
    assert said["folders witnessed"] >= 1 and said["folders not found"] == []
    (note,) = [one for one in done["warnings"] if one["code"] == verb.module.REHEARSED]
    assert f"run {verb.command.removesuffix(' --rehearse')} to apply it" in note["message"]

    refused = _shown(verb)["cause"]["detail"]["shown"]
    assert refused["rehearsal_verdict"]["verdict"] == rehearsal_verbs.VERDICT_EQUAL
    # The gate's own digest says every change, so a person can compare the two.
    assert refused["digest"] == refused["rehearsal_verdict"]["plan_digest"] == said["plan_digest"]
    assert rehearsal_rule.last_proven(verb.module.VERB.name) is None
    code, acted = _answered(verb)
    assert code == int(ExitCode.OK), acted
    assert acted["data"]["totals"]["read_back"] == verb.changes
    proven = rehearsal_rule.last_proven(verb.module.VERB.name)
    assert proven is not None and proven["rehearsal_run"] == done["run_id"]


def test_an_equal_rehearsal_does_not_carry_to_a_second_plan(case, monkeypatch):
    """A rehearsal is read by the plan's digest, so it approves no other plan."""
    verb, _cfg = case
    _rehearse(verb)
    real = rehearsal.latest
    monkeypatch.setattr(
        rehearsal, "latest", lambda *, verb, key: real(verb=verb, key={"digest": "another"})
    )
    code, out = _answered(verb)
    assert code != int(ExitCode.OK)
    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED


def test_the_shell_is_its_verbs_own_write_code(case):
    """It writes, and it left the write package the net names, so the net names it."""
    verb, _cfg = case
    shell = Path(verb.module.__file__)
    assert f"cli/verbs/{shell.name}" in verb.module.VERB.sources
    assert set(rehearsal_verbs.WRITE_SOURCES) < set(verb.module.VERB.sources)


def test_a_rehearsal_of_other_write_code_is_no_rehearsal_of_this(case, monkeypatch):
    verb, cfg = case
    _rehearse(verb)
    monkeypatch.setattr(rehearsal_rule, "fingerprint", lambda _sources: "another-write-code")
    shown = _shown(verb)["cause"]["detail"]["shown"]["rehearsal_verdict"]
    assert shown["verdict"] == rehearsal_verbs.VERDICT_WRITES
    before = _rehearse_witness.live(cfg)[str(cfg.library.db_path)]
    code, out = _answered(verb)
    assert code != int(ExitCode.OK)
    assert out["cause"]["reason"] == rehearsal_verbs.REHEARSAL_REQUIRED
    assert _rehearse_witness.live(cfg)[str(cfg.library.db_path)] == before


def test_a_rehearsal_whose_write_fails_records_nothing_and_leaves_the_library(case, monkeypatch):
    verb, cfg = case
    live = _rehearse_witness.live_but_kept(cfg)

    def fails(*_args, **_kwargs):
        raise RuntimeError("the commit broke")

    monkeypatch.setattr(rb_writer, "commit_guarded", fails)
    code, out = drive([*verb.argv, "--rehearse"])
    assert code != int(ExitCode.OK)
    assert "the rehearsal area is kept at" in out["cause"]["message"]
    assert _rehearse_witness.live_but_kept(cfg) == live and len(_rehearse_witness.volume_areas(cfg)) == 1
    shown = _shown(verb)["cause"]["detail"]["shown"]["rehearsal_verdict"]
    assert shown["verdict"] == rehearsal_verbs.VERDICT_NONE


def test_if_required_rehearses_since_a_change_always_requires_it(case):
    verb, _cfg = case
    said = _rehearse(verb, "--if-required")["data"]["totals"]["rehearsal"]
    assert said["verdict"] == "rehearsed"


@pytest.mark.parametrize("name", sorted(CASES))
def test_a_plan_that_writes_nothing_asks_as_before_and_rehearses_nothing(
    acknowledged, monkeypatch, name
):
    verb = CASES[name]
    verb.settle(acknowledged)
    verb = dataclasses.replace(verb, argv=verb.settled)

    def copied(*_args, **_kwargs):
        raise AssertionError("a plan that writes nothing was copied")

    monkeypatch.setattr(rehearsal, "open_area", copied)
    done = _rehearse(verb)
    assert done["outcome"] == "no_op"
    said = done["data"]["totals"]["rehearsal"]
    assert said["verdict"] == rehearsal_verbs.VERDICT_SKIPPED and said["required"] is False
    assert done["warnings"][0]["code"] == verb.module.NOTHING_TO_WRITE
    assert "rehearsal_verdict" not in _shown(verb)["cause"]["detail"]["shown"]
    code, acted = _answered(verb)
    assert code == int(ExitCode.OK), acted
    assert acted["outcome"] == "no_op"


def test_a_rehearsal_that_touched_a_music_file_is_refused_as_the_defect_it_is(
    acknowledged, monkeypatch
):
    """THE WITNESS IS OVER EVERY FOLDER UNDER THE MUSIC FOLDER, however deep."""
    test_repair_rows.build(acknowledged)
    root = Path(acknowledged.library.root) / acknowledged.library.music_dir
    deep = root / "one" / "two"
    deep.mkdir(parents=True)
    (deep / "kept.flac").write_bytes(b"before")
    assert deep in rehearsal_ask.music_folders(acknowledged)
    real = repair_rows.row_defaults.apply_rows

    def meddles(cfg, db, plan, **kwargs):
        (deep / "kept.flac").write_bytes(b"after!")
        return real(cfg, db, plan, **kwargs)

    monkeypatch.setattr(repair_rows.row_defaults, "apply_rows", meddles)
    code, out = drive(["repair", "rows", "--rehearse"])
    assert code != int(ExitCode.OK)
    assert str(deep) in out["cause"]["message"] and "defect" in out["cause"]["message"]


def test_a_music_folder_that_is_the_library_root_rehearses_too(acknowledged):
    """The area is made under the state folder, so the walk leaves that folder alone."""
    whole = dataclasses.replace(
        acknowledged, library=dataclasses.replace(acknowledged.library, music_dir=".")
    )
    config.save(whole)
    config.reset_cache()
    test_repair_rows.build(whole)
    for _twice in range(2):
        _rehearse(CASES["rows"])
    state = config.library_state_dir(whole)
    walked = rehearsal_ask.music_folders(whole)
    assert state.is_dir() and not any(one.is_relative_to(state) for one in walked)
    assert Path(whole.library.root) / "Music" in walked


def test_a_rehearsal_that_left_a_live_state_file_is_refused_as_the_defect_it_is(
    acknowledged, monkeypatch
):
    test_repair_rows.build(acknowledged)
    real = repair_rows.row_defaults.apply_rows

    def meddles(cfg, db, plan, **kwargs):
        (config.library_state_dir(acknowledged) / "left-behind.json").write_text("{}")
        return real(cfg, db, plan, **kwargs)

    monkeypatch.setattr(repair_rows.row_defaults, "apply_rows", meddles)
    code, out = drive(["repair", "rows", "--rehearse"])
    assert code != int(ExitCode.OK)
    assert "left-behind.json" in str(out["cause"]) and "defect" in out["cause"]["message"]


def test_a_missing_music_folder_is_witnessed_as_absent(tmp_path, acknowledged):
    gone = dataclasses.replace(
        acknowledged, library=dataclasses.replace(acknowledged.library, music_dir="nowhere")
    )
    assert rehearsal_ask.music_folders(gone) == (Path(gone.library.root) / "nowhere",)
