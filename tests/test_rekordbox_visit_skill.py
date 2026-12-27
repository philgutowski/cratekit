"""U173: the rekordbox visit skill says what the code it drives says.

Each value it spells is read from its owning module, it passes the skills lint,
and its settings table is pinned to the brief and ``crate sync land``.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from cratekit.analysis import head_adopt_cli
from cratekit.cli import doctor, registry, sync_land
from cratekit.core import analysis_store, cause, processes
from cratekit.core.exit_codes import ExitCode
from cratekit.intake import analyzed_cli, check_cli, drift, native
from cratekit.intake import rekordbox_check as rc
from tests.test_skills_lint import _real_scripts, lint_skills

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / ".claude" / "skills" / "rekordbox-visit"
SKILL = SKILL_DIR / "SKILL.md"

#: Phillip's standard, as the brief gives it (U173, filed 2026-10-27), Vocal on
#: since his decision of 2026-11-30 (U972).
STANDARD = {
    "Analysis Mode": "Normal", "High precision": "off", "BPM / Grid": "on", "Phrase": "on",
    "KEY": "on", "Vocal": "on", "CUE": "off",
}

_FENCED = re.compile(r"(?:```|~~~)[^\n]*\n(.*?)(?:```|~~~)", re.DOTALL)
_INDENTED = re.compile(r"^ {4,}(\S.*)$", re.M)


@pytest.fixture(scope="module")
def text() -> str:
    return SKILL.read_text()


@pytest.fixture(scope="module")
def flat(text) -> str:
    """The text with every run of white space one space, for phrases a line wraps."""
    return _flat(text)


def _commands(text: str) -> list[str]:
    """Every line the skill shows as something to run, fenced or indented."""
    lines = [line for block in _FENCED.findall(text) for line in block.splitlines()]
    return [line.strip() for line in lines + _INDENTED.findall(text)]


def _settings(text: str) -> dict[str, str]:
    """The field and value table under step 3, read row by row."""
    section = text.split("## 3.", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*$", section, re.M)
    return {field: value for field, value in rows if field != "Field" and not set(field) <= {"-"}}


def _summary(*rows: rc.Row) -> dict:
    """The summary ``crate analyze check`` emits over these rows of INBOX / Analyze."""
    ids = tuple(row.content_id for row in rows)
    scope = rc.Scope(kind=rc.SCOPE_ANALYZE, name=sync_land.ANALYZE_PLAYLIST, content_ids=ids)
    return check_cli.payload(rc.Check(scope=scope, rows=rows))["summary"]


def test_the_skill_passes_the_shipped_skills_lint(tmp_path):
    """Frontmatter, every crate line parsed by the real parser, no personal literal."""
    shutil.copytree(SKILL_DIR, tmp_path / SKILL_DIR.name)
    assert lint_skills(tmp_path, _real_scripts()) == []


def test_the_lint_reads_the_skills_commands_at_all(text):
    """Anti vacuity: a lint over a skill with no crate line proves nothing."""
    verbs = [line for line in _commands(text) if line.startswith("crate ")]
    for verb in ("job list", "analyze check", "inbox analyzed", "run decide"):
        assert any(verb in line for line in verbs), verb


def test_the_settings_are_the_brief_s_standard(text):
    assert _settings(text) == STANDARD


def test_the_settings_agree_with_the_step_crate_sync_land_prints(text):
    """The sync stop's settings clause is the table's, rendered whole, so either side moving fails."""
    table = _settings(text)
    assert table["BPM / Grid"] == table["Phrase"] == table["KEY"] == table["Vocal"]
    clause = (
        f"Analysis Mode {table['Analysis Mode']}, high precision "
        f"{table['High precision']}, BPM/Grid, Phrase, KEY and Vocal {table['Vocal']}, "
        f"CUE {table['CUE']}"
    )
    assert clause in sync_land.REKORDBOX_STEPS[0]
    assert clause == drift.NORMAL_SETTINGS


def test_the_mode_list_needs_a_held_press(flat):
    assert "opens only while the mouse is held down on it" in flat
    assert "Press and hold on the control" in flat


def test_it_selects_the_playlist_every_landing_fills(flat):
    assert sync_land.ANALYZE_PLAYLIST == f"INBOX / {native.ANALYZE}"
    assert sync_land.ANALYZE_PLAYLIST in flat
    assert f"`{native.ANALYZE}` directly under it" in flat


def test_the_second_run_is_for_the_mark_the_check_reads(flat):
    assert f"My Tag value named `{rc.DYN_VALUE}`" in flat
    assert f"My Tag `{rc.DYN_VALUE}`" in flat
    assert "**Dynamic**" in flat


def test_it_waits_on_the_processes_the_product_watches(text):
    for name in processes.REKORDBOX_PROCESSES:
        assert f"pgrep -x {name}\n" in text, name


def test_the_doctor_checks_it_reads_exist(flat):
    keys = {check.key for check in doctor.CHECKS}
    named = set(re.findall(r"`((?:backup|rekordbox)\.[a-z.]+)`", flat))
    assert named == {"backup.age.files", "backup.age.database", "rekordbox.closed"}
    assert named <= keys


def test_the_store_it_counts_is_the_analysis_store(flat):
    assert f"`{analysis_store.SHARE_DIRNAME}/PIONEER/USBANLZ` beside the configured database" in flat
    assert "-name ANLZ0000.DAT -newer \"$marker\"" in flat
    assert "marker=$(mktemp -t rekordbox-visit.XXXXXX)" in flat, "BSD and GNU both take this form"


def test_the_background_wait_is_handed_the_marker(text):
    """A background job is its own shell, so its fill in line names all three values."""
    loop = next(block for block in _FENCED.findall(text) + [text] if "while :; do" in block)
    head = loop.split("while :; do", 1)[0].strip().splitlines()[-2]
    for name in ("store=", "expected=", "marker="):
        assert name in head, (name, head)


def test_the_exit_codes_it_branches_on_are_the_check_s(flat):
    """0 done, 12 waiting, 27 suspect, each read off what the verb raises."""
    assert f"**{int(ExitCode.OK)}, {rc.DONE}.**" in flat
    assert f"**{int(ExitCode.PENDING_HUMAN)}, {rc.WAITING}.**" in flat
    assert f"**{int(cause.REASONS['analysis-suspect'])}, {rc.SUSPECT}.**" in flat
    assert f"It must exit {int(ExitCode.PENDING_HUMAN)} with" in flat
    suspect = int(cause.REASONS["analysis-suspect"])
    assert f"or {suspect} with a `data.summary.grids` count above zero" in flat


def test_the_json_fields_it_reads_are_the_check_s(flat):
    """Driven: the payload the verb emits carries every field the skill reads."""
    row = rc.Row(content_id="1", title="t", state=rc.NOT_ANALYSED, dyn=True)
    summary = _summary(row)
    assert summary["scope"] == rc.SCOPE_ANALYZE
    assert summary["rows"] == 1 and summary["not_analysed"] == 1
    assert summary["items"][0]["dyn"] is True
    assert f"Read `data.summary.scope` first. It must read `{rc.SCOPE_ANALYZE}`" in flat
    assert f"`data.summary.scope` must still read `{rc.SCOPE_ANALYZE}`" in flat, "the post check too"
    assert summary["analysed"] == 0 and summary["grids"][rc.VARIABLE] == 0
    assert f"count above zero under `{rc.VARIABLE}`" in flat
    assert (
        "the visit's two runs analyse again, a `dyn` row in the Dynamic run and every other "
        "row in the Normal run"
    ) in flat
    assert "`data.summary.analysed` plus `data.summary.not_analysed`" in flat
    assert "gone" in summary and "`data.summary.gone`" in flat
    for state in (rc.VARIABLE, rc.ABSENT, rc.MISSING, rc.UNREADABLE):
        assert state in summary["grids"] and f"`{state}`" in flat, state
    for name in ("rows", "not_analysed", "items"):
        assert f"`data.summary.{name}`" in flat, name
    assert "whose `dyn` is true" in flat


def test_each_gate_is_answered_by_its_own_name_and_option_the_adopt_before_the_clear(text):
    """U327 put ``analyze adopt``'s gate ahead of the clear's: the titles take
    rekordbox's answer while their rows are still in INBOX / Analyze. The
    resort comes last, when the adopt left a row it gave ``vox`` out of its
    ``with vox`` (Phillip, 2026-12-19; U1158 files the rest in the adopt)."""
    gates = (head_adopt_cli.CONFIRM_GATE, analyzed_cli.APPROVE_GATE, "route.resort.apply")
    specs = {
        gate.name: gate for entry in registry.ENTRIES for gate in entry.gates if gate.name in gates
    }
    decide = [line for line in _commands(text) if line.startswith("crate run decide")]
    assert [line.split()[-2] for line in decide] == list(gates)
    for line in decide:
        words = line.split()
        assert words[-1] in specs[words[-2]].options and words[-1] != "abort"
        assert "--actor session" in line
    assert set(gates) <= set(specs)


def test_the_resort_job_runs_under_the_answered_run(text):
    """A resort job run without the answered run plans again and stops at a
    fresh gate (sitting 134), so the skill names ``--run`` on its job line."""
    commands = _commands(text)
    assert "crate --output json route resort --rehearse" in commands
    assert "crate --output json --run RUN_ID route resort --job JOB_ID" in commands
    assert text.index("    crate inbox analyzed") < text.index("    crate --output json route resort --rehearse")


def test_the_adopt_runs_after_the_check_and_before_the_clear(text, flat):
    """The brief's order (U327), and the summary field the skill reads to know
    whether any title differs is one the check writes."""
    commands = _commands(text)
    for command in ("crate --output json analyze adopt", "crate inbox analyzed"):
        assert command in commands, command
    # In the order the text gives them, the last check first.
    last_check = text.rindex("    crate --output json analyze check")
    adopt = text.index("    crate --output json analyze adopt")
    clear = text.index("    crate inbox analyzed")
    assert last_check < adopt < clear
    assert "`data.summary.differs`" in flat
    assert "differs" in rc.Check(scope=rc.Scope(kind=rc.SCOPE_ANALYZE, name="x", content_ids=()),
                                 rows=()).summary()
    # THE ADOPT'S REHEARSAL NEVER APPLIES (U1138): it is the verb's own flag.
    assert "rehearsal stops short of the apply" in flat
    assert "    crate --output json analyze adopt --rehearse" in text
    assert "    crate --output json inbox analyzed --rehearse" in text
    assert text.index("analyze adopt --rehearse") < text.index("analyze.adopt.confirm apply")


def test_every_repository_file_it_cites_exists(flat):
    cited = set(re.findall(r"`((?:docs|src|scripts|tests)/[^`\s]+\.(?:md|py))`", flat))
    assert cited, "the skill cites the learnings it rests on"
    for path in sorted(cited):
        assert (REPO_ROOT / path).exists(), path


def test_the_contract_points_an_attended_session_at_it():
    """A procedure nothing names is a procedure nobody follows."""
    assert "`rekordbox-visit` skill" in (REPO_ROOT / "CLAUDE.md").read_text()


def test_the_acknowledgment_it_mints_is_the_sessions_one_command(flat):
    """U184: minted as the session in one command, a flag the verb takes."""
    from cratekit.cli import build_parser
    from cratekit.core import session as core_session
    named = re.search(r"`crate session ack --as ([a-z]+)`", flat)
    assert named and named.group(1) == core_session.SESSION_ACTOR
    args = build_parser().parse_args(["session", "ack", "--as", named.group(1)])
    assert args.as_actor == core_session.SESSION_ACTOR


# U319: the Auto Analysis path, first, and the Analyze Tracks path behind it

#: The fields beyond the table the launch dialog may show, as sitting 101 read them (A33).
BEYOND_THE_TABLE = ("BPM range 78 to 155", "Cloud Analysis off", "Radar Analysis on")


def _step(text: str, number: int) -> str:
    """The text of one numbered step, from its heading to the next step's."""
    return text.split(f"\n## {number}.", 1)[1].split("\n## ", 1)[0]


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _parts(text: str) -> tuple[str, str]:
    """Step 2 split into the Auto Analysis path and the Analyze Tracks path."""
    auto, tracks = _step(text, 2).split("\n### The Analyze Tracks path\n", 1)
    return auto, tracks


def test_the_auto_analysis_path_comes_before_the_analyze_tracks_path(text):
    """The brief's first path is step 2's first part, and today's path follows it."""
    assert _step(text, 2).startswith(" Open rekordbox: the Auto Analysis path first\n")
    auto, tracks = _parts(text)
    assert "Auto Analysis is starting." in _flat(auto)
    assert "Analyze Track" not in auto.replace("Analyze Tracks path", ""), "no selection on it"
    assert "Command A" in tracks and "Analyze Track)" in tracks
    head = _flat(text.split("\n## 1.", 1)[0])
    assert "**Two paths, the short one first** (U319)" in head
    assert (
        "With Auto Analysis off, or with that dialog not showing every field of Phillip's "
        "standard, or showing any field set otherwise, the visit is the Analyze Tracks path"
    ) in head
    description = next(
        line for line in text.split("---", 2)[1].splitlines() if line.startswith("description:")
    )
    assert (
        "answer its Auto Analysis dialog when it shows every field of Phillip's standard "
        "and nothing else, or else analyse INBOX / Analyze with Analyze Tracks"
    ) in description
    # Auto Analysis on since sitting 102 (A190), on Phillip's answer; his to keep.
    assert "**Auto Analysis is on**, turned on at sitting 102 (A190)" in head
    assert "so a launch brought to the front raises the dialog and the Auto Analysis path is tried first" in head
    assert "the visit itself never turns it on or off" in head
    assert "has not yet chosen" not in head and "raises no dialog" not in head


def test_its_numbered_steps_read_in_order(text):
    """Each part's steps numbered from one with none skipped, so none is missed."""
    auto, tracks = _parts(text)
    for part, count in ((auto, 5), (tracks, 4), (_step(text, 5), 5)):
        numbers = [int(n) for n in re.findall(r"^(\d+)\. ", part, re.M)]
        assert numbers == list(range(1, count + 1)), numbers


def test_it_is_attended_only(flat):
    """Blocker 4 of the brief's review: nothing but an attended session opens rekordbox."""
    assert "**Attended only.** A cloud session, a job, a verb and a test never open rekordbox" in flat
    assert "If this session is not one Phillip is present for, stop here." in flat


def test_the_visit_never_changes_the_setting(flat):
    """Auto Analysis is Phillip's: the visit reads it through the dialog and nothing else."""
    assert (
        "It never turns Auto Analysis on or off and never opens rekordbox's Analysis "
        "preference; it reads the fields only through the dialog below."
    ) in flat
    # U954: the fields a run's OK does move, the mode put back by the last; U972: Vocal set on.
    assert (
        "The fields a visit moves are those its runs set to the table in step 3: the "
        "Analysis Mode, which each run's OK writes"
    ) in flat
    assert "and Vocal, set on wherever a run's dialog opens on off" in flat
    assert "The one field a visit moves" not in flat
    assert "never changes a field of rekordbox's Analysis preference" not in flat
    assert "press Cancel, never OK, and touch no field of the dialog" in flat
    for verb in ("tick Auto Analysis", "turn Auto Analysis on", "untick"):
        assert verb not in flat, verb


def test_the_dialog_is_read_against_the_one_table_with_no_field_left_unread(text, flat):
    """Every field of step 3's table, CUE included, and every field beyond it pinned."""
    auto = _flat(_parts(text)[0])
    assert "read back every field of the table in step 3 from the dialog's screenshot" in auto
    assert "A table field the dialog does not show is unread, and unread is not equal, CUE included" in auto
    assert "a dialog that shows no CUE field is not the dialog measured and is cancelled" in auto
    assert "sitting 103's dialog showed CUE(Manual) and sitting 104 found its run set no cue" in auto
    assert "The launch dialog's own field list was not recorded." not in auto
    beyond = "(" + ", ".join(BEYOND_THE_TABLE) + ")"
    assert f"must read as the preference read back above {beyond}" in auto
    assert "any other field it shows, or another value, is not equal" in auto
    # The preference as sitting 101 read it back, the same values and no CUE.
    assert (
        "high precision off, Normal, BPM range 78 to 155, BPM / Grid, KEY and Phrase on, "
        "Vocal off, Cloud Analysis off, Radar Analysis on, with no CUE field; sitting 102's "
        "read back showed CUE's \"Set CUE during analysis\" off."
    ) in auto
    # Sitting 103's launch dialog, as docs/cutover.md records it.
    assert (
        "Sitting 103 recorded the launch dialog's own fields: BPM / Grid on (dimmed), High "
        "precision off, Analysis Mode Normal, BPM Range 78-155, KEY on, Phrase on, Vocal off, "
        "CUE(Manual) off."
    ) in auto
    assert "The Auto Analysis dialog of step 2 is only read against it, never set." in flat
    # The table both paths read is still Phillip's standard, whole.
    assert _settings(text) == STANDARD


def test_ok_only_on_every_field_equal_and_a_waiting_check(text, flat):
    """A 27 has rows to analyse again, which Auto Analysis leaves alone."""
    waiting = int(ExitCode.PENDING_HUMAN)
    suspect = int(cause.REASONS["analysis-suspect"])
    auto = _flat(_parts(text)[0])
    equal = auto.index(f"**Every field equal, and the check in step 1.5 exited {waiting}**")
    marker = auto.index("write the marker the wait counts from, as step 3 gives it, then press OK")
    assert equal < marker < auto.index("Then go to step 5.")
    assert f"**Any field differs or is unread**, or the check exited {suspect}: press Cancel" in auto
    assert (
        f"A check that exited {suspect} has rows to analyse again, which Auto Analysis leaves "
        "alone, so that visit takes the Analyze Tracks path whatever the launch shows."
    ) in flat


def test_no_dialog_and_a_cancel_each_take_the_analyze_tracks_path(text):
    auto = _flat(_parts(text)[0])
    assert "bring it to the front, and take a screenshot. Wait a further thirty seconds" in auto
    assert "the window in front and take another." in auto
    assert "**No dialog on either screenshot**" in auto
    assert "Take the Analyze Tracks path below." in auto
    assert "Then wait thirty seconds and count whether rekordbox wrote anyway" in auto
    assert "Zero: Cancel held; take the Analyze Tracks path below." in auto
    assert (
        "then take the Analyze Tracks path below, whose two runs analyse every row of the "
        "batch again, the Normal run on the table's fields and the Dynamic run on them but its mode"
    ) in auto
    assert "**A dialog that appears after the Analyze Tracks path has begun** is answered Cancel" in auto


def test_the_auto_analysis_wait_counts_the_rows_not_analysed(text, flat):
    """Auto Analysis leaves an analysed row alone, so the batch would stall the wait."""
    summary = _summary(
        rc.Row(content_id="1", title="t", state=rc.NOT_ANALYSED, dyn=False),
        rc.Row(content_id="2", title="u", state=rc.ANALYSED, dyn=False),
    )
    assert summary["not_analysed"] == 1 and summary["analysed"] + summary["not_analysed"] == 2
    assert "with `expected` the `data.summary.not_analysed` count from step 1.5, not the batch" in flat
    assert "on the Auto Analysis path `expected` is `data.summary.not_analysed`" in flat
    assert "the count can pass `expected`; the quiet still ends the wait" in flat
    assert "five minutes with no file written short of `expected`" in flat


def test_a_cancel_rekordbox_ignores_is_counted_from_before_the_launch(text, flat):
    """The launch marker is written before rekordbox opens, and the count reads it."""
    assert "opened=$(mktemp -t rekordbox-visit.XXXXXX)" in flat
    auto = _parts(text)[0]
    assert auto.index("opened=$(mktemp") < auto.index("Open rekordbox through desktop control")
    assert '-name ANLZ0000.DAT -newer "<the path step 2.1 printed>"' in flat
    assert "Wait as step 4 says with `marker` the path step 2.1 printed" in flat


def test_a_wrong_run_restarts_from_the_check(text):
    """Restarting at step 2 would meet a stale check and the Auto path's OK."""
    three = _flat(_step(text, 3))
    # The marker is written before each OK.
    assert three.index("Just before pressing OK, write the marker") < three.index("Then press OK.")
    assert "On the Auto Analysis path the same line is run just before that dialog's OK." in three
    assert "and start again from step 1.5, so the check is read again before step 2" in three
    assert "start again from step 2." not in three


def test_the_dynamic_run_serves_either_path(text):
    """U954: first on the Analyze Tracks path, after the Auto Analysis OK on the other."""
    five = _flat(_step(text, 5))
    assert "On the Auto Analysis path nothing is open yet: open the playlist as the Analyze Tracks path's first step says." in five
    assert "**Dynamic**" in five
    assert "until U157 lands" not in five and "since no visit has yet" not in five
    assert "**On the Analyze Tracks path it comes first**, at that path's step 2, steps 5.1 to 5.4 only" in five
    assert "after that run's wait the visit goes on to step 6" in five
    assert "**On the Auto Analysis path it comes after the Auto Analysis OK**" in five


# U954: the two dialogs share one Analysis Mode, so the visit's last OK is Normal


def _tracks_steps(text: str) -> list[str]:
    """The Analyze Tracks path's numbered steps, each flattened."""
    tracks = _parts(text)[1].split("\n**No Reload Tags", 1)[0]
    return [_flat(part) for part in re.split(r"^\d+\. ", tracks, flags=re.M)[1:]]


def test_the_head_names_the_shared_mode_and_the_measurement(text):
    head = _flat(text.split("\n## 1.", 1)[0])
    assert "**The two dialogs share one Analysis Mode** (U954)" in head
    assert "because the last Analyze Tracks OK writes the mode both show" in head
    assert "So **the visit's last OK is Normal** whenever the batch holds a row without `dyn`" in head
    assert (
        "on the Analyze Tracks path the Dynamic run comes first and the Normal run last, and "
        "on the Auto Analysis path a closing Normal run follows the Dynamic run"
    ) in head
    assert (
        "A batch whose every row is `dyn`, or a visit that stops between its Dynamic OK and "
        "its last Normal one, ends on Dynamic: record it"
    ) in head
    assert "end with the shared Analysis Mode on Normal whenever a row lacks `dyn` (step 5)" in head
    assert "the next launch's dialog is cancelled by step 2's rule" in head
    # U972: sitting 104's read back is dated, since it read Vocal off.
    assert "measured it, while Vocal off was still the standard" in head
    assert "every other field that standard" in head
    assert "only if Phillip turned it off since sitting 102" in _flat(text)
    assert "run the same second run" not in head


def test_the_analyze_tracks_path_runs_dynamic_first_and_normal_last(text):
    """The brief's recommended order, read off the path's own steps."""
    opened, dynamic, select, analyse = _tracks_steps(text)
    assert "directly under it" in opened
    assert dynamic.startswith("**The Dynamic run first**, when step 1.5 counted rows whose `dyn` is true")
    assert "make it now, steps 5.1 to 5.4, then come back here" in dynamic
    assert select.startswith("Select the rows without `dyn`")
    assert "Command A" in select
    assert analyse.startswith("Open Analyze Tracks on the selection (right click, Analyze Track).")
    assert "is the visit's last, and leaves the shared Analysis Mode on Normal" in analyse
    tracks = _flat(_parts(text)[1])
    assert tracks.index("**The Dynamic run first**") < tracks.index("Select the rows without `dyn`")
    # Reload Tags, for the old rows, goes before the first run, this path's step 2.
    assert "run Reload Tags on every row of the playlist first, before this path's step 2" in tracks


def test_the_normal_run_selection_excludes_the_dyn_rows(text, flat):
    """The two runs never overlap, so a Normal run cannot overwrite a Dynamic grid."""
    select = _tracks_steps(text)[2]
    assert "Command click each row carrying the My Tag `dyn` to take it out of the selection" in select
    assert "The status line reads the batch less the `dyn` count" in select
    assert (
        "The Normal run's selection is the rows whose `dyn` is false, so the two runs never "
        "overlap and no row is analysed twice"
    ) in select
    assert "With every row marked `dyn` there is no Normal run, so go to step 6 and record" in select
    # Its count, written down at the pre check and handed to the wait.
    assert "The Analyze Tracks path's Normal run counts to the batch less that `dyn` count." in flat
    four = _flat(_step(text, 4))
    assert "On the Analyze Tracks path's Normal run that is the batch from step 1.5 less its `dyn` count" in four
    assert "expected=<the count the run selected>" in four


def test_the_auto_analysis_path_names_the_step_that_leaves_normal_set(text):
    five = _step(text, 5)
    steps = [_flat(part) for part in re.split(r"^\d+\. ", five, flags=re.M)[1:]]
    assert "The count equals the `dyn` count from step 1.5, or stop and report both." in steps[0]
    assert "wait as step 4 says, with `expected` the `dyn` count" in steps[2]
    assert "since the track list's filter offers no My Tag (sitting 104)" in steps[0]
    assert steps[3].startswith("Click one row to end the selection")
    closing = steps[4]
    assert closing.startswith(
        "**The closing Normal run, on the Auto Analysis path only**, the step that leaves Normal set."
    )
    assert "one row of INBOX / Analyze without the My Tag `dyn`" in closing
    assert "Analysis Mode **Normal**, set with the same held press and read back" in closing
    assert "with `expected` 1" in closing
    assert "this OK, the visit's last, leaves the shared mode on Normal" in closing
    assert "With every row of the batch marked `dyn` there is no row for it" in closing
    assert "record that the visit ended on Dynamic" in closing
    # Every line that says the visit ends on Normal carries its exception (round two).
    flat = _flat(text)
    for line in (
        "its last OK leaves it on Normal whenever the batch holds a row without `dyn`",
        "its last OK on Normal whenever a row lacks `dyn`",
        "so the visit's last OK is Normal whenever a row lacks `dyn`:",
    ):
        assert line in flat, line
    assert "step 5.5, the closing Normal run, follows it" in _flat(five)


def test_step_two_names_the_dynamic_dialog_s_cause(text):
    auto = _flat(_parts(text)[0])
    cause_at = auto.index("**A dialog reading Analysis Mode Dynamic** after a visit with `dyn` rows is this cause")
    assert "that visit's last OK was its Dynamic run, which left the shared mode on Dynamic" in auto
    assert "It is not equal: cancel it as above, and the Analyze Tracks path then sets every field" in auto
    assert cause_at < auto.index("Record the dialog's fields as it showed them, its Analysis Mode among them")


def test_what_to_record_asks_the_launch_dialog_s_mode(text):
    record = _flat(text.split("\n## What to record\n", 1)[1])
    assert "the Analysis Mode the launch's Auto Analysis dialog showed, or that no dialog showed" in record
    assert "the runs in the order they ran and the Analysis Mode the last OK set" in record


def test_done_reads_the_key_column_before_the_clear(text):
    """An Auto run with KEY off reads done to the check, which reports Key and judges nothing."""
    summary = _summary(rc.Row(content_id="1", title="t", state=rc.ANALYSED, dyn=False))
    assert summary["key_filled"] == 0 and summary["analysed"] == 1
    seven = _flat(_step(text, 7))
    assert "`data.summary.key_filled` must equal `data.summary.analysed`" in seven
    assert "stop and report the rows its message names, and clear nothing" in seven
    assert "the Key column filled" not in seven


def test_what_to_record_names_the_path_and_the_dialog(flat):
    assert "which path ran and why (no dialog, a dialog whose fields were equal, or one cancelled" in flat
    assert "whether rekordbox wrote after Cancel" in flat


def test_the_docs_that_name_the_visit_say_both_paths():
    """GUIDE's visit and the two sibling skills, each sentence whole."""
    guide = _flat((REPO_ROOT / "docs" / "GUIDE.md").read_text())
    assert (
        "Press OK only when it shows every one of the Normal settings above and no field "
        "set otherwise, and it analyses every row waiting with no selection; otherwise, "
        "Cancel it and select as above. Until rekordbox's own Analysis preference has Vocal "
        "on, the dialog is expected to show Vocal off, and then it is cancelled and Analyze "
        "Tracks sets it."
    ) in guide
    assert "high precision off, BPM/Grid, Phrase, KEY and Vocal on, CUE off" in guide
    assert "Vocal is on so that rekordbox's own vocal reading exists for every new row." in guide
    assert "Cratekit never turns Auto Analysis on or off." in guide
    skills = REPO_ROOT / ".claude" / "skills"
    sync = _flat((skills / "crate-sync" / "SKILL.md").read_text())
    assert (
        "on Phillip's standard settings, by its Auto Analysis path when the launch dialog "
        "shows them or else by Analyze Tracks"
    ) in sync
    orchestrator = _flat((skills / "attended-orchestrator" / "SKILL.md").read_text())
    assert "in place of its first analysis, by either of its paths" in orchestrator
    # U954: the order that leaves the mode Normal, wherever the visit is told.
    assert (
        "the Dynamic run for rows marked `dyn` placed so the visit's last run is Normal "
        "whenever a row lacks it"
    ) in sync
    assert "a batch whose every row has `dyn` ends on Dynamic, and the next launch's dialog is cancelled" in guide
    assert "rows with the `dyn` My Tag first, with Analysis Mode Dynamic; then rows without `dyn` last" in guide
    assert "one row without `dyn` takes Analyze Tracks with Normal again, so the visit ends on Normal" in guide


# U972: Vocal on in the standard, decided by Phillip on 2026-11-30.
def test_the_table_pins_vocal_on_and_cue_off_with_the_decision_that_set_it(text, flat):
    table = _settings(text)
    assert table["Vocal"] == "on" and table["CUE"] == "off"
    assert (
        "These are Phillip's standard. **Vocal is on**, decided by him on 2026-11-30, "
        "reversing his answer of 2026-11-01 (R-1124): rekordbox's own vocal reading "
        "replaces the vocal model's (U971 to U974), so every row is analysed with it."
    ) in flat
    assert "Vocal off included" not in flat


def test_the_dialog_is_equal_only_on_vocal_on_and_cancelled_on_vocal_off(text):
    auto = _flat(_parts(text)[0])
    assert "**The dialog is equal only when it shows Vocal on**, the table's value in step 3." in auto
    assert (
        "Until rekordbox's own Analysis preference is changed, which the trial card A243 "
        "(#1101) does once, the dialog is expected to show Vocal off: that field differs, so "
        "step 2.4's rule cancels it and the Analyze Tracks path sets the field."
    ) in auto
    # Not measured whether a Vocal on run moves the dialog's Vocal, so it is read each launch.
    assert (
        "Whether a run's OK with Vocal on also moves the dialog's Vocal, as it moves the "
        "mode, is not yet measured, so read the field at every launch: Vocal on with every "
        "other field equal is equal."
    ) in auto
    # The rule it leans on is the one that cancels any field that differs.
    assert "**Any field differs or is unread**, or the check exited 27: press Cancel" in auto
    # What sittings 101 to 104 read is kept, dated before the decision.
    history = auto.index("Recorded before Phillip's decision of 2026-11-30, while Vocal off was his standard")
    assert history < auto.index("What sitting 101 measured (A33)") < auto.index("Sitting 103 recorded")


def test_every_run_takes_the_table_s_fields_vocal_on_among_them(text, flat):
    """The Dynamic run and the closing Normal run read the one table, Vocal on with it."""
    dynamic = _flat(_step(text, 5))
    assert (
        "Analyze Tracks with every field as the table in step 3 says, Vocal on among them, "
        "except Analysis Mode, which is **Dynamic**"
    ) in dynamic
    assert (
        "open Analyze Tracks on it with every field as the table in step 3 says, Vocal on "
        "among them, Analysis Mode **Normal**"
    ) in dynamic
    assert "the Dynamic run and the closing Normal run included" in flat


def test_the_wait_still_counts_the_dat_and_says_the_2ex_order_is_unknown(text):
    wait = _flat(_step(text, 4))
    assert "-name ANLZ0000.DAT -newer" in wait
    assert (
        "It counts `ANLZ0000.DAT` files only. Whether rekordbox writes its vocal section "
        "into the `.2EX` before or after the `.DAT` is not known"
    ) in wait
    assert (
        "so a row the wait counted may not carry its vocal reading yet; the trial card A243 "
        "(#1101) measures it, and step 7 names any row without one"
    ) in wait


def test_the_vocal_reading_it_reads_after_the_visit_is_the_check_s(text, flat):
    """Driven: the payload carries the count and the per row state the skill names."""
    absent = rc.VocalReading(state=rc.ABSENT, why="no section")
    row = rc.Row(content_id="1", title="t", state=rc.ANALYSED, vocal=absent)
    summary = _summary(row)
    assert summary["rekordbox_vocal"][rc.ABSENT] == 1
    assert summary["items"][0]["rekordbox_vocal"]["state"] == rc.ABSENT
    assert set(summary["rekordbox_vocal"]) == {rc.READ, rc.ABSENT, rc.MISSING, rc.UNREADABLE}
    after = _flat(_step(text, 7))
    assert "`data.summary.rekordbox_vocal` counts the analysed rows" in after
    states = f"`{rc.READ}`, `{rc.ABSENT}`, `{rc.MISSING}` or `{rc.UNREADABLE}`"
    assert states in after
    assert (
        f"Every analysed row whose `rekordbox_vocal.state` in `data.summary.items` is "
        f"`{rc.ABSENT}`, `{rc.MISSING}` or `{rc.UNREADABLE}` is named in the sitting record"
    ) in after
    assert "is named in the sitting record, by its title and that state" in after
    assert "It never stops the visit and never holds the adopt or the clear" in after
    assert after.index("rekordbox's vocal reading, whatever the exit status") < after.index(
        "crate --output json analyze adopt"
    )
    assert "the rows with no vocal reading, each with its state" in flat


#: Where "Vocal off" may still be said, and why: the ``absent`` reading names a
#: row analysed so, a dialog that shows it is cancelled, "while Vocal off was"
#: dates a sitting before the decision, and the skill keeps the sittings' read
#: backs as dated history.
_VOCAL_OFF = re.compile(r"\bVocal(?: and CUE)? off\b|`?Vocal`?\s*\|\s*off\b", re.IGNORECASE)
_AS_A_READING = re.compile(r"(?:analysed with|the dialog is expected to show|while) Vocal off$")


def _standard_sources() -> list[Path]:
    """The source, every skill, project and shipped, and the docs that say how a visit is now.

    ``docs/cutover.md`` is not among them: its sitting rows are records, kept as written.
    """
    found = sorted((REPO_ROOT / "src").rglob("*.py"))
    found += sorted((REPO_ROOT / ".claude" / "skills").rglob("*.md"))
    found += sorted((REPO_ROOT / "src" / "cratekit" / "skills").rglob("*.md"))
    docs = ("README.md", "CONCEPTS.md", "docs/GUIDE.md", "docs/METHOD-local.md")
    return [*found, *(REPO_ROOT / doc for doc in docs)]


def _history(flat_skill: str) -> tuple[int, int]:
    start = flat_skill.index("Recorded before Phillip's decision of 2026-11-30")
    return start, flat_skill.index("1. Write the marker the launch is measured from")


def test_no_sentence_in_the_tree_says_vocal_off_as_the_standard():
    sources = _standard_sources()
    assert SKILL in sources and len(sources) > 100, "anti vacuity: the sweep reads the tree"
    offenders = []
    for path in sources:
        body = _flat(path.read_text())
        window = _history(body) if path == SKILL else (0, 0)
        for match in _VOCAL_OFF.finditer(body):
            if _AS_A_READING.search(body[: match.end()]):
                continue
            if window[0] <= match.start() < window[1]:
                continue
            offenders.append(f"{path.relative_to(REPO_ROOT)}: {body[max(0, match.start() - 60):match.end()]}")
    assert offenders == []


def test_the_sweep_finds_the_standard_it_forbids():
    """Anti vacuity: each shape the old standard took is caught, and the reading is not."""
    for said in ("with Vocal and CUE off and", "| Vocal | off |", "Vocal off, CUE off"):
        assert _VOCAL_OFF.search(said), said
    for said in ("lowercase vocal off in a skill", "the Vocal | off row"):
        assert _VOCAL_OFF.search(said), said
    assert not _VOCAL_OFF.search("the Vocal offset of a frame")
    for reading in ("a row analysed with Vocal off", "the dialog is expected to show Vocal off"):
        match = _VOCAL_OFF.search(reading)
        assert match and _AS_A_READING.search(reading[: match.end()]), reading
    assert not _AS_A_READING.search("Phillip's standard, Vocal off")


def test_analyze_track_is_clicked_from_a_capture_never_reached_by_keys(text):
    """U1148: one row's menu opens on Load, so keys miss Analyze Track and a held press lands on the menu."""
    three = _flat(_step(text, 3))
    assert "**Analyze Track is clicked from a capture of the row menu, never reached by keys** (U1148)" in three
    assert "The row menu opened on one selected row starts on `Load`, enabled" in three
    assert "so Down then Return does not reach Analyze Track" in three
    assert "**never press and hold until a capture shows the Analysis Setting dialog**" in three
    assert "Right click the selection, capture the screen from the shell" in three
    assert "The row menu and the Analyze Tracks dialog show only to a shell capture" in three
    assert "Then capture again" in three
    assert "A held press that finds the menu still open is released over an empty part of the window" in three
    # The read back and the held press come from a capture too, since the dialog shows to no screenshot.
    assert "take a shell capture of the dialog, which shows to no screenshot" in three
    assert "each place read from a capture of the dialog and scaled" in three
    assert "take a screenshot of the dialog" not in three
    # The Analyze Tracks path's Normal run, the Dynamic run and the closing Normal run each point at it.
    assert "Click Analyze Track from a capture of the row menu, as step 3 says." in _tracks_steps(text)[3]
    five = [_flat(part) for part in re.split(r"^\d+\. ", _step(text, 5), flags=re.M)[1:]]
    for run in (five[1], five[4]):
        assert "Analyze Track where the capture shows it" in run
        assert "press and hold only once a capture shows the Analysis Setting dialog, as step 3 says" in run
    assert "Its row menu, on one row, opens on `Load`, so Down and Return never reach Analyze Track" in five[4]


def test_the_capture_scale_is_measured_once_and_the_figure_is_an_example(text):
    """U1148: which windows only a capture shows, and a scale read off the display, never a constant."""
    section = _flat(text.split("\n## Reading what a screenshot does not show\n", 1)[1].split("\n## ", 1)[0])
    assert "shows the Auto Analysis dialog and the Import Track file panel" in section
    assert "but not the row menu or the Analyze Tracks dialog" in section
    assert "**The capture's scale is measured once, never assumed.**" in section
    assert "multiplied by the screenshot's width over the capture's width" in section
    assert "`screencapture -x -C -t png <file>`" in section
    assert "Measure both widths at the first capture of the session, and measure again on another display" in section
    assert "when it fails, the next section's mapping applies instead" in section
    # The figure is an example and nothing else: once, after its frame.
    assert text.count("0.4537") == 1
    assert section.index("As an example,") < section.index("0.4537")
    assert "As an example," in section
    assert "that figure belongs to that display alone" in section
    assert "(see Reading what a screenshot does not show, below)" in _flat(_step(text, 3))
    order = [text.index(h) for h in (
        "\n## 7.", "\n## Reading what a screenshot does not show\n",
        "\n## When desktop control cannot take a screenshot\n",
    )]
    assert order == sorted(order)


def test_a_hand_import_goes_before_the_last_ok_and_is_recorded(text):
    """U1148: placed where the mode reads Normal, so the visit's last OK stays the closing Normal run."""
    section = _flat(text.split("\n## A hand import Phillip asks for\n", 1)[1].split("\n## ", 1)[0])
    assert "Only when Phillip asks, in this sitting, for a file he names imported by hand" in section
    assert "the visit imports nothing on its own" in section
    assert "so the visit's last OK stays Normal, the closing Normal run or the Analyze Tracks path's Normal run" in section
    assert "on the Auto Analysis path after that path's wait and before the Dynamic run" in section
    assert "or before step 6 with no `dyn` row" in section
    assert "Select Collection in the tree first and read its count in the status line before and after" in section
    assert "on the Analyze Tracks path after the Normal run's wait and before step 6" in section
    assert "so it makes no hand import and says why" in section
    assert "File, Import, Import Track" in section and "Go to Folder" in section
    assert "is read off its row, never assumed" in section
    assert "A dialog that appears is answered Cancel, never OK, and recorded." in section
    assert "before the next run's marker is written or rekordbox is quit" in section
    assert "**It is recorded**: the file's name, where in the visit it went" in section
    record = _flat(text.split("\n## What to record\n", 1)[1])
    assert "a hand import Phillip asked for, as its own section says" in record


def _background(text: str) -> str:
    return _flat(text.split("\n## When full screen control is refused or times out\n", 1)[1].split("\n## ", 1)[0])


def test_the_background_route_names_what_works_as_measured(text):
    """U1155: the app tools' route, step by step, beside the screenshot section and still attended."""
    route = _background(text)
    assert "`open_application` launches rekordbox." in route
    assert "The Auto Analysis dialog shows as its own window, which `app_screenshot` reads" in route
    assert "with the same rule: every field equal, or Cancel" in route
    assert "`app_click` on the dialog's OK analyses the waiting rows" in route
    assert "with `expected` the `data.summary.not_analysed` count" in route
    assert "The track search takes its text by `app_type` and then a Return key" in route
    assert "Quit works through `app_menu`, rekordbox, Quit rekordbox" in route
    # Every check before it keeps its force, and the cloud never opens rekordbox.
    assert "it changes no check in step 1, step 1.6 among them" in route
    assert "a cloud session, a job, a verb and a test still never open rekordbox" in route
    assert "changes nothing in the wait, the check, the adopt or the clear beyond what this section says" in route
    order = [text.index(h) for h in (
        "\n## When desktop control cannot take a screenshot\n",
        "\n## When full screen control is refused or times out\n",
        "\n## A hand import Phillip asks for\n",
    )]
    assert order == sorted(order)
    assert "Where full screen control is refused or times out, only the Auto Analysis path's dialog can run" in _flat(
        text.split("\n## 1.", 1)[0])


def test_the_background_route_folds_folders_but_selects_no_playlist(text):
    """U1215: sitting 137 measured the tree, so a playlist delete is never tried on this route."""
    route = _background(text)
    works, fails = route.split("**What does not work**", 1)
    assert "A click on a folder's triangle in the playlist tree folds or unfolds it" in works
    assert "folding the upper folders brings the lower ones into view" in works
    assert "a playlist row cannot be selected and the tree does not scroll, so Delete Playlist" in fails
    assert "needs full screen control" in fails
    # Presence covers both grants, and a pass's ask is for the second alone.
    one = _flat(text.split("\n## 1.", 1)[1].split("\n## 2.", 1)[0])
    assert "there this ask is for full screen control alone" in one
    assert "before the request for full screen control when this sitting already holds that access" in one
    assert "then makes the visit by the background route alone (step 1.6, U1215)" in _flat(text)
    assert "With the app access for rekordbox held, the visit then has a background route" in route


def test_the_background_route_says_what_does_not_work_and_leaves_every_dyn_row(text):
    """U1155: no Analyze Track in the background, so dyn rows wait with --leave and are named owed."""
    route = _background(text)
    assert "**What does not work**: Track, Analyze Track reads disabled while rekordbox is in the background" in route
    assert "There is no Dynamic run, no closing Normal run and no Analyze Tracks path." in route
    assert "nothing is analysed on this route" in route
    assert "or with a check in step 1.5 that exited 27, each of which step 2.4 answers Cancel" in route
    assert "adopt and clear nothing, and record every row it analysed as owed a run on the table's fields" in route
    assert "**The clear leaves every `dyn` row**" in route
    assert "`--leave CONTENT_ID` once for every row of step 1.5's `data.summary.items` whose `dyn` is true" in route
    assert "on the rehearsal and on the run that applies alike (U1154)" in route
    assert "name each row left this way, by its title, as owed a Dynamic run" in route
    assert "Normal after the dialog's OK, since no Analyze Tracks OK ran" in route
    assert "after a Cancel, the mode the dialog showed, Dynamic included" in route
    assert "A hand import is not measured on this route, so none is made on it" in route
    # The flag the route leans on is the clear's own.
    assert "``--leave CONTENT_ID``, repeatable" in analyzed_cli.__doc__
    record = _flat(text.split("\n## What to record\n", 1)[1])
    assert "on the background route, that it ran and why, each `dyn` row left owed a Dynamic run" in record
    assert "and the Analysis Mode it left" in record
    sync = _flat((REPO_ROOT / ".claude" / "skills" / "crate-sync" / "SKILL.md").read_text())
    assert "after the visit's background route, each row it left owed a Dynamic run" in sync


def test_the_resort_after_the_clear_is_a_check_that_the_adopt_left_nothing(text, flat):
    """U1158: the adopt files each row it gives ``vox`` in its own write, so the
    step after the clear checks its answer and runs a resort only when
    ``adopt-vox-to-file`` names a row left, never for every row that gained it."""
    assert "With no `adopt-vox-to-file` in the adopt's answer, every row was placed" in flat
    assert "`data.totals.changes.with_vox`" in flat
    assert "When it names a row a resort can file, run `crate route resort`" in flat
    assert "`data.totals.changes.vocal.vox_gained` above zero" not in flat
