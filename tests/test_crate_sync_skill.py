"""U174: the crate-sync skill says what the code it drives says.

Every value the skill spells (gates and options, JSON fields, organize kinds, doctor
checks) is read from the module that owns it and compared with the text, and the skill
passes the shipped skills lint. Step 3 is driven, not read: the stopped landing, the
rehearsal, the re-plan naming it, and one decide as the session.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from cratekit.cli import build_parser, doctor, registry, sync_land, tail
from cratekit.cli.verbs import runs
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import land_cli
from cratekit.organize import account as account_area
from cratekit.organize import cli as organize_cli
from cratekit.swipe import unheart_cli, unlist_cli
from cratekit.sync import mark_cli, removed_cli
from tests.cli_drive import drive
from tests.test_intake_land_native import _land, _landed_rows, _stage
from tests.test_intake_land_native import _platform_seams as _platform_seams  # noqa: PLC0414
from tests.test_intake_land_native import (
    _release_process_locks as _release_process_locks,  # noqa: PLC0414
)
from tests.test_intake_land_native import acknowledged as acknowledged  # noqa: PLC0414
from tests.test_intake_land_native import library as library  # noqa: PLC0414
from tests.test_intake_land_native import machine as machine  # noqa: PLC0414
from tests.test_intake_land_native import native_library as native_library  # noqa: PLC0414
from tests.test_intake_land_native import silence as silence  # noqa: PLC0414
from tests.test_skills_lint import _real_scripts, lint_skills

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / ".claude" / "skills" / "crate-sync"
SKILL = SKILL_DIR / "SKILL.md"

_FENCED = re.compile(r"(?:```|~~~)[^\n]*\n(.*?)(?:```|~~~)", re.DOTALL)
_INDENTED = re.compile(r"^ {4,}(\S.*)$", re.M)


@pytest.fixture(scope="module")
def text() -> str:
    return SKILL.read_text()


@pytest.fixture(scope="module")
def flat(text) -> str:
    """The text with every run of white space one space, for phrases a line wraps."""
    return re.sub(r"\s+", " ", text)


def _commands(text: str) -> list[str]:
    """Every line the skill shows as something to run, fenced or indented."""
    lines = [line for block in _FENCED.findall(text) for line in block.splitlines()]
    return [line.strip() for line in lines + _INDENTED.findall(text)]


def _gate(name: str):
    return next(gate for entry in registry.ENTRIES for gate in entry.gates if gate.name == name)


def test_the_skill_passes_the_shipped_skills_lint(tmp_path):
    """Frontmatter, every crate line parsed by the real parser, no personal literal."""
    shutil.copytree(SKILL_DIR, tmp_path / SKILL_DIR.name)
    assert lint_skills(tmp_path, _real_scripts()) == []


def test_the_lint_reads_the_skills_commands_at_all(text):
    """Anti vacuity: a lint over a skill with no crate line proves nothing."""
    verbs = [line for line in _commands(text) if line.startswith("crate ")]
    for verb in ("job list", "sync land", "intake land", "run decide", "organize --only"):
        assert any(verb in line for line in verbs), verb


def test_it_runs_the_steps_the_brief_names_in_order(flat):
    """Preflight, the pass, the rehearsal and gate, the pairs, the account, the visit, the report.

    U1137: every step that needs no screen comes before the visit, and the
    presence ask heads the visit, before rekordbox is opened.
    """
    order = [
        "crate job list --state running", "crate --output json sync land",
        "`data.summary.rehearsal.verdict`", "intake.land.native apply --actor session --continue",
        "crate --output json sync pair", "review list --queue version-match",
        "organize --only marks", "RUN_ID organize --only sets --if-writes",
        "organize --only file", "crate --output json sync removed",
        "crate --output json swipe unlist", "crate --output json swipe unheart",
        "Ask whether Phillip is at the Mac** as", "`rekordbox-visit` skill",
        "inbox rotate --rehearse", "Then the swipe steps once more", "One closing report",
    ]
    places = [flat.index(phrase) for phrase in order]
    assert places == sorted(places), dict(zip(order, places, strict=True))


def test_every_gate_it_answers_is_answered_by_its_own_name_and_option(text):
    decides = [line for line in _commands(text) if line.startswith("crate run decide")]
    # Two since U184 (the acknowledgment needs no gate), three since U288 (the removal),
    # four since U1001 (the disliked tracks off the account), and a second answer of
    # the account gate since U1159 (the mirror the pass leaves waiting there).
    assert len(decides) == 6, decides
    for line in decides:
        words = line.split()
        gate, option = words[4], words[5]
        spec = _gate(gate)
        assert option in spec.options and option != "abort", line
        assert "--actor session" in line and "--continue" in line, line
    gates = {
        tail.LAND_GATE, organize_cli.ACCOUNT_GATE, removed_cli.CONFIRM_GATE,
        unlist_cli.CONFIRM_GATE, unheart_cli.CONFIRM_GATE,
    }
    assert {line.split()[4] for line in decides} == gates
    assert tail.LAND_OPTION == "apply" and organize_cli.APPLY == "apply"


def test_the_acknowledgment_is_minted_in_one_command_as_the_session(text):
    """U184. The one command, parsed by the real parser into the session's road."""
    acks = [line for line in _commands(text) if line.startswith("crate session ack")]
    assert acks == ["crate session ack --as session"], acks
    args = build_parser().parse_args(acks[0].split()[1:])
    assert args.as_actor == runs.SESSION_ACTOR


def test_the_actor_it_answers_as_is_the_one_the_decide_verb_reads_as_the_session():
    assert runs.SESSION_ACTOR == tail.SESSION_ACTOR == "session"


@pytest.mark.parametrize(
    ("argv", "flag"), [
        pytest.param(
            ["run", "decide", "R", tail.LAND_GATE, tail.LAND_OPTION, "--actor", "session",
             "--continue"], "continue_run", id="continue-is-a-flag-the-decide-verb-takes"),
    ])
def test_a_flag_the_skill_passes_is_one_its_verb_takes(argv, flag):
    assert getattr(build_parser().parse_args(argv), flag) is True


def test_the_stops_it_branches_on_are_the_ones_sync_land_makes(flat):
    assert f"It stopped at `{tail.LAND_GATE}`" in flat
    assert f"It stopped at `{tail.ACK_STOP}`" in flat
    assert "crate session ack --as session" in flat


def test_the_summary_fields_it_reads_are_the_ones_sync_land_writes(flat):
    """Read off the pass's own record, and off the chain's stop, by name."""
    report = sync_land._report(None)
    written = set(report.summary)
    # The stop for a person and the pass's own steps add these as they go.
    source = Path(sync_land.__file__).read_text() + Path(tail.__file__).read_text()
    for name in ("stopped_at", "gate_run", "pass_run", "staging", "land_name",
                 "download_refused", "open_passes"):
        assert f"`data.summary.{name}`" in flat, name
        assert name in written or f'summary["{name}"]' in source, name


def test_the_rehearsal_verdicts_it_branches_on_are_the_landings_own(flat):
    """U964: each verdict the gate and the pass give is a branch, read off the code."""
    from cratekit.intake import land_native

    for verdict in (
        land_native.VERDICT_EQUAL, land_native.VERDICT_PATHS, land_native.VERDICT_WRITES,
        land_native.VERDICT_NONE, tail.REHEARSAL_FAILED,
    ):
        assert f"`{verdict}`" in flat, verdict
    for key in tail.VERDICT_KEYS[2:]:
        assert f"`data.summary.rehearsal.{key}`" in flat, key
    assert "`data.summary.rehearsal.cause`" in flat
    assert f"`sync.land.{sync_land.REHEARSE}`" in flat
    for key in ("lines", "fields"):
        assert f"`cause.detail.shown.rehearsal_verdict.{key}`" in flat, key
    assert land_cli.REHEARSAL_VERB == "intake land"


def test_the_organize_kinds_it_runs_exist_and_root_is_never_run(text, flat):
    assert {account_area.MARKS, account_area.FILE} <= set(organize_cli.KINDS)
    runs_of = [line for line in _commands(text) if " organize " in f" {line} " and "decide" not in line]
    kinds = {line.split("--only", 1)[1].split()[0] for line in runs_of}
    # U1159, U1202: and the mirror and the sets the pass leaves waiting, planned again in place.
    left_waiting = {account_area.MIRROR, account_area.SETS}
    assert kinds == {account_area.MARKS, account_area.FILE} | left_waiting
    parser = build_parser()
    for line in runs_of:
        kind = line.split("--only", 1)[1].split()[0]
        if kind in left_waiting:
            args = parser.parse_args(line.split()[1:])
            assert args.only == [kind] and args.if_writes, line
    assert f"**Never `crate organize --only {account_area.ROOT}`**" in flat


def test_the_account_steps_it_reads_are_where_organize_puts_them(flat):
    assert f"`data.summary.areas.{account_area.AREA}.steps`" in flat


def test_the_one_playlist_mark_it_names_is_the_flag_sync_mark_takes(flat):
    parser = build_parser()
    args = parser.parse_args(["sync", "mark", "--pass", "P", "--playlist", "ID"])
    assert args.playlist == ["ID"]
    assert "`crate sync mark --pass PASS --playlist ID`" in flat
    assert mark_cli.ONLY_SAID


def test_the_doctor_checks_it_reads_exist(flat):
    keys = {check.key for check in doctor.CHECKS}
    named = set(re.findall(r"`((?:backup|rekordbox|install)\.[a-z.]+)`", flat))
    assert named == {
        "backup.age.files", "backup.age.database", "rekordbox.closed", "install.release"
    }
    assert named <= keys


def test_the_visit_is_the_visit_skill_and_not_a_copy_of_it(flat):
    """Delegated: none of the visit's own settings or waits is spelled here."""
    assert "Follow the project's `rekordbox-visit` skill step by step" in flat
    visit = REPO_ROOT / ".claude" / "skills" / "rekordbox-visit" / "SKILL.md"
    assert visit.is_file()
    for owned in ("Analysis Mode", "ANLZ0000.DAT", "High precision"):
        assert owned not in flat, owned


def test_it_links_the_shipped_sync_skill_rather_than_repeating_it(flat):
    shipped = "src/cratekit/skills/assets/sync-and-publish/SKILL.md"
    assert f"`{shipped}`" in flat
    assert (REPO_ROOT / shipped).is_file()


def test_every_repository_file_it_cites_exists(flat):
    cited = set(re.findall(r"`((?:docs|src|scripts|tests)/[^`\s]+\.(?:md|py))`", flat))
    assert cited, "the skill cites the plan it carries out"
    for path in sorted(cited):
        assert (REPO_ROOT / path).exists(), path


def test_the_contract_points_an_attended_session_at_it():
    """A procedure nothing names is a procedure nobody follows."""
    assert "`crate-sync` skill" in (REPO_ROOT / "CLAUDE.md").read_text()


def test_questions_wait_for_the_report(flat):
    assert "never stops mid run to ask" in flat
    assert "The questions no rule answers" in flat


def test_step_three_re_planned_on_its_stopped_run_reads_the_verdict_and_lands(
    native_library, silence):
    cfg, _root = native_library
    _stage(cfg, silence, "One.flac")
    _stage(cfg, silence, "Two.flac")
    # The live plan stops at its gate, as crate sync land leaves it.
    code, stopped = drive(_land())
    assert code == int(ExitCode.DECISION_REQUIRED), stopped
    assert stopped["cause"]["detail"]["gate"] == tail.LAND_GATE
    assert "rehearsal" not in stopped["cause"]["detail"]["shown"]
    gate_run = stopped["run_id"]
    code, rehearsed = drive(_land("--rehearse"))
    assert code == int(ExitCode.OK), rehearsed
    # The same run, planned again, now names the rehearsal and says equal.
    code, again = drive(["--run", gate_run, *_land()])
    assert code == int(ExitCode.DECISION_REQUIRED), again
    assert again["run_id"] == gate_run
    shown = again["cause"]["detail"]["shown"]
    assert shown["rehearsal_verdict"]["verdict"] == "equal", shown["rehearsal_verdict"]
    assert shown["rehearsal_verdict"]["rehearsal_run"] == rehearsed["run_id"]
    assert shown["rehearsal_verdict"]["lines"] == []
    assert _landed_rows(cfg) == []
    decide = ["run", "decide", gate_run, tail.LAND_GATE, tail.LAND_OPTION, "--actor", "session"]
    code, landed = drive([*decide, "--continue"])
    assert code == int(ExitCode.OK), landed
    assert len(_landed_rows(cfg)) == 2


def test_the_night_fields_and_outcomes_it_reads_are_the_night_passs_own(flat):
    """U293: the record ``crate sync night --last`` prints, read by name."""
    from cratekit.cli import sync_night
    firing = sync_night._Firing(night="n", started=sync_night._clock(), run_id="r")
    record = firing.record(sync_night.NOTHING, "line")
    named = set(re.findall(r"`data\.summary\.night\.([a-z_]+)`", flat))
    assert {"outcome", "staging", "land_name", "gate_run", "pass_run", "line",
            "rehearsal_verdict"} <= named
    assert named <= set(record), sorted(named - set(record))
    branched = set(re.findall(r"\*\*`(waiting-[a-z-]+)`\.\*\*", flat))
    assert branched == {sync_night.WAITING_GATE, sync_night.WAITING_ACK}
    assert "crate --output json sync night --last" in flat


def test_the_presence_ask_comes_before_rekordbox_is_asked_for(flat):
    """U1137: asked once the screenless steps are done, and in the visit's own preflight."""
    assert "unless his last message is under ten minutes old" in flat
    visit = re.sub(r"\s+", " ", (REPO_ROOT / ".claude" / "skills" / "rekordbox-visit" / "SKILL.md").read_text())
    ask = visit.index("**Phillip is at the Mac** (U1137)")
    assert visit.index("## 1. Before rekordbox opens") < ask < visit.index("## 2. Open rekordbox")
    assert "before the visit's first `request_access` for rekordbox" in visit


def test_the_docs_that_stated_the_old_order_state_it_no_more():
    """U1137: each phrasing of the old order found in these docs is gone from them."""
    old = (
        "runs `sync pair` after the visit",
        "After the visit's clear and before the account's marks",
        "Skip to step 4b",
        "From step 4b",
        "Every pass runs `sync pair` after the rekordbox visit",
        "2. The rekordbox visit, below. 3. `crate sync mark --pass PASS`",
        "through steps 2 to 4",
    )
    docs = [
        SKILL_DIR / "SKILL.md",
        REPO_ROOT / ".claude" / "skills" / "rekordbox-visit" / "SKILL.md",
        REPO_ROOT / "docs" / "GUIDE.md",
        REPO_ROOT / "docs" / "METHOD-local.md",
        REPO_ROOT / "src" / "cratekit" / "skills" / "assets" / "sync-and-publish" / "SKILL.md",
    ]
    for path in docs:
        text = re.sub(r"\s+", " ", path.read_text())
        assert not [phrase for phrase in old if phrase in text], path


def _step(flat: str, head: str, following: str) -> str:
    return flat.split(head, 1)[1].split(following, 1)[0]


def test_the_preflight_opens_by_listing_every_permission(flat):
    """U1215: one message, before any check, each permission with why and when."""
    one = _step(flat, "## 1. Preflight", "## 2. ")
    opening, checks = one.split("The message asks him for no reply", 1)
    assert opening.strip().startswith("**Open with one message that lists every permission the pass may need**")
    listed = [opening.index(item) for item in (
        "**App access for rekordbox**, for the visit.",
        "**Full screen control**, for the visit's dialogs and menus.",
        "**A keychain prompt**, possible when",
        "**The gates**, nothing to answer: CLAUDE.md already gives the session a standing yes",
    )]
    assert listed == sorted(listed)
    assert "it is asked for once, at the visit (step 6), never now" in opening
    assert "what those rules stop still stops" in opening
    assert "The answer is Always Allow." in opening
    assert "Items 1 to 4 hold, or the pass does not start" in one
    assert "crate job list --state running" in checks


def test_the_access_request_follows_a_background_start_and_comes_before_the_pass(flat):
    """U1215: asked in the first minutes, beside work already running, only while he is there."""
    one = _step(flat, "## 1. Preflight", "## 2. ")
    item = one[one.index("5. **The app access goes out now, beside work already running**"):]
    start = item.index("First start in the background the next command that needs no screen")
    sent = item.index("Only once it runs, send `request_access` for rekordbox")
    assert start < sent
    # An owed backup is that start, never waited out first, and is driven, not only queued.
    assert "a backup is owed first" in one and "start it as item 5 says" in one
    assert "the backup when item 3 calls for one" in item[start:sent]
    assert "with `crate backup run --job ID` under `nohup`" in item[start:sent]
    assert "**Already held**, as in an attended orchestrator's sitting" in item
    assert "**Granted**: record that this sitting holds it, and go on." in item
    # Named nowhere earlier, so no check sends it before the background start.
    assert "`request_access`" not in flat[: flat.index("5. **The app access goes out now")]
    assert "only while Phillip's last message is under ten minutes old" in item
    assert "**His last message is older**" in item and "send nothing, record that" in item
    assert "It opens nothing: rekordbox stays closed as item 4 says." in item


def test_nothing_waits_behind_an_unanswered_dialog(flat):
    """U1148 kept under U1215: an unanswered request is recorded, not repeated, and holds no step."""
    one = _step(flat, "## 1. Preflight", "## 2. ")
    assert "a refusal or no answer at item 5 never stops the pass" in one
    assert "**Refused, or nobody answered**: record it with the time and go on with the pass." in one
    assert "**never sent again until he writes**" in one
    six = _step(flat, "## 6. The rekordbox visit", "## 7.")
    assert "**No answer never stops the pass.** Ten minutes after the presence ask with no reply, kept" in six
    assert "or when the full screen request is refused or closes unanswered" in six
    assert "which analysed nothing, is read as no visit" in six
    assert "send nothing more until he writes, and go on" in six
    assert "**With the app access held**, make the visit by its background route" in six
    assert "**Without it**, make no visit" in six
    assert "the steps below that need no visit still run" in six
    visit = re.sub(r"\s+", " ", (REPO_ROOT / ".claude" / "skills" / "rekordbox-visit" / "SKILL.md").read_text())
    assert "**With no reply in ten minutes**, or a request nobody answered, record it" in visit
    assert "without it, there is no visit and the rows wait" in visit
    # A message from before a refusal is not a new word from him.
    for asks in (six, visit):
        assert "and came after the last request that was refused or went unanswered" in asks


def test_step_six_asks_for_full_screen_control_alone(flat):
    """U1215: the app access was step 1's, so the presence ask is for the screen, once."""
    six = _step(flat, "## 6. The rekordbox visit", "## 7.")
    assert "before the request for full screen control, unless his last message is under ten minutes old" in six
    assert "**This step asks for full screen control alone, once** (U1215)" in six
    assert "never while any step of the pass still runs, a download among them (U1148)" in six
    assert "`request_access`" not in six
    assert "Only where this sitting does not hold the app access does his reply send that" in six
    assert "the time each permission was asked for and its answer" in flat


def test_a_closing_question_names_the_permission_its_yes_needs(flat):
    seven = flat.split("## 7. One closing report", 1)[1]
    questions = seven.split("**The questions no rule answers**", 1)[1].split("8. **State.**", 1)[0]
    assert "**A question whose yes needs a permission names it** (U1215)" in questions
    assert "needs full screen control again, and the request goes out straight after his yes" in questions


def test_the_local_method_states_the_same_rule():
    method = re.sub(r"\s+", " ", (REPO_ROOT / "docs" / "METHOD-local.md").read_text())
    assert "asks for the app access in its first minutes, beside a command already running (U1215)" in method
    assert "a sync pass asks for it last" not in method
