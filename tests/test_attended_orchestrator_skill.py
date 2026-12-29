"""U316: the attended-orchestrator skill is a project skill that lints clean.

It is text, so nothing breaks when it rots: it must never say a step another
skill owns, name a card the board should be read for, or carry a personal
literal into a public repository. Each is read here from the files themselves.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_skills_lint import (
    _FRONTMATTER,
    _real_scripts,
    _verb_problems,
    lint_skills,
    real_parser,
    scan,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / ".claude" / "skills" / "attended-orchestrator"
SKILL = SKILL_DIR / "SKILL.md"
WORKER = SKILL_DIR / "WORKER.md"

#: The one length a skill description is held to by the harness that loads it.
DESCRIPTION_LIMIT = 1024

#: The card numbers the skill may name, whose rules are about them by nature: U29,
#: the cutover, and A5, the live proofs it reads, each by number and issue.
ALLOWED_CARDS = {"U29", "#29", "A5", "#178"}

#: A card in any of the forms a brief or a record writes one: U29, u287, A 178,
#: A-178, R-1631, #29, issue 838. A markdown heading's ``## 1.`` is not one.
_CARD = re.compile(
    r"(?<![\w-])(?:[UuAaRr][ -]?\d+|#\d+|issues?\s+\d+)\b",
)


@pytest.fixture(scope="module")
def text() -> str:
    return SKILL.read_text()


@pytest.fixture(scope="module")
def flat(text) -> str:
    """The text with every run of white space one space, for phrases a line wraps."""
    return re.sub(r"\s+", " ", text)


def _frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    """The frontmatter's keys and lines, read line by line since PyYAML is not declared."""
    block = _FRONTMATTER.match(text)
    assert block, "no frontmatter"
    lines = block.group(1).splitlines()
    return dict(line.split(": ", 1) for line in lines if ": " in line), lines


def _spans(body: str) -> list[str]:
    """Every inline crate command, a span wrapped across a line joined back."""
    return sorted({" ".join(span.split()) for span in re.findall(r"`(crate\s[^`]+)`", body)})


def test_the_skill_passes_the_shipped_skills_lint(tmp_path):
    """Frontmatter, every crate line parsed by the real parser, no personal literal."""
    shutil.copytree(SKILL_DIR, tmp_path / SKILL_DIR.name)
    assert lint_skills(tmp_path, _real_scripts()) == []


def test_every_crate_command_it_names_parses(text):
    """Anti vacuity for the lint: each inline crate span goes through its parse, so
    a renamed verb or flag fails."""
    spans = _spans(text)
    worker = _spans(WORKER.read_text())
    assert {
        "crate --version",
        "crate backup run",
        "crate backup run --job ID",
        "crate session ack",
    } <= set(spans)
    # The two verbs only the orchestrator runs, and the doctor read on a copy.
    assert worker == ["crate backup run", "crate doctor", "crate session ack"], worker
    for span in spans + worker:
        assert _verb_problems(span, SKILL_DIR.name, real_parser) == [], span


def test_the_span_parse_refuses_a_flag_the_verb_does_not_take():
    """Anti vacuity: the parse above answers a bogus flag as a problem."""
    assert _verb_problems("crate backup run --bogus", SKILL_DIR.name, real_parser)


def test_the_frontmatter_names_the_skill_and_says_when_to_use_it(text):
    fields, lines = _frontmatter(text)
    assert set(fields) == {"name", "description"}, fields
    assert fields["name"] == SKILL_DIR.name == "attended-orchestrator"
    description = fields["description"]
    # One line each, so the length read is the length a loader reads.
    assert len(lines) == 2 and lines[1] == f"description: {description}", lines
    assert len(description) < DESCRIPTION_LIMIT, len(description)
    for phrase in (
        "/attended-orchestrator",
        "run the attended work",
        "work the attended cards",
        "start an attended sitting",
    ):
        assert phrase in description, phrase


def test_it_points_to_the_skills_that_own_their_steps(flat):
    """The visit, the pass and a new card are other skills', named and not repeated."""
    for skill in ("rekordbox-visit", "crate-sync", "file-card"):
        assert f"`{skill}` skill" in flat, skill
        assert (REPO_ROOT / ".claude" / "skills" / skill / "SKILL.md").is_file(), skill
    # Not repeated: each owning skill's steps, by the commands and fields that
    # spell them; the skill points to their owners instead.
    owned = (
        "crate job list",  # both preflights
        "pgrep -x",  # the visit's check that rekordbox is gone
        "sort -t U",  # file-card's next U number
        "Analysis Mode",  # the visit's settings
        "High precision",
        "Analyze Track",
        "inbox analyzed",  # the visit's clear
        "analyze check",
        "sync land",  # the pass
        "intake.land.native",
        "--rehearse",
        "organize --only",
        "**Depends on:**",  # file-card's body form
        "labels[]=unit",
    )
    worker = WORKER.read_text()
    for step in owned:
        assert step not in flat and step not in worker, step
    # `/mcp` is named once, in readiness, to enable the computer use server;
    # the visit's release of the desktop control lock stays the visit's.
    assert flat.count("/mcp") == 1 and "/mcp" not in worker
    assert "the project's computer use server is off until enabled through `/mcp`" in flat


def test_the_worker_rules_ship_beside_it_and_are_copied_into_the_state_folder(flat):
    assert WORKER.is_file()
    worker = WORKER.read_text()
    assert worker.startswith("# Cratekit attended worker\n")
    assert "`WORKER.md`" in flat and "copy this skill's `WORKER.md` into it" in flat
    # The placeholder the orchestrator writes the date and sitting into on the copy.
    assert ".local/attended/<DATE>-s<N>/" in worker
    flat_worker = " ".join(worker.split())
    for rule in (
        "never write a beat grid",
        "never open rekordbox or its agent",
        "never touch the live rekordbox database",
        "only with rekordbox and rekordboxAgent both confirmed gone",
        "DJ_tools is read only",
        "You never commit, push, pull, check out, comment on or close a card, use "
        "desktop control, run `crate backup run` or `crate session ack`, or answer "
        "`apply` on any gate.",
        "answer `abort` there, after `crate doctor` in that environment shows the "
        "copy's state folder; that is the one gate answer you give.",
        "Never a verb that writes the live database, the library's files or the streaming account.",
        "Never ask Phillip anything.",
    ):
        assert rule in flat_worker, rule


def test_the_state_folder_is_under_an_ignored_directory(text):
    flat = " ".join(text.split())
    assert "the checkout's ignored `.local/` directory" in flat
    assert "folder inside" in flat and "`.local/attended/<DATE>-s<N>/`" in flat
    # Every place the folder is spelled, the wait loop included, is under .local.
    for body in (text, WORKER.read_text()):
        places = re.findall(r"(\S*)attended/<DATE>-s<N>/", body)
        assert places and all(p.lstrip("`").endswith(".local/") for p in places), places
    probe = ".local/attended/2026-11-21-s103/STATE.md"
    ignored = subprocess.run(
        ["git", "check-ignore", "--no-index", "-q", probe], cwd=REPO_ROOT, check=False
    )
    assert ignored.returncode == 0, "the state folder is not ignored"


def test_it_names_no_card_but_u29_and_a5(text):
    """The board is read fresh, so no card is named but the two whose rules are theirs."""
    for path, body in ((SKILL, text), (WORKER, WORKER.read_text())):
        named = set(_CARD.findall(body))
        assert named <= ALLOWED_CARDS, (path.name, sorted(named - ALLOWED_CARDS))
    assert {"U29", "#29", "A5", "#178"} <= set(_CARD.findall(text))


def test_it_says_the_four_things_it_never_does(flat):
    for never in (
        "never cuts a release",
        "never writes the decisions page",
        "never retires, moves, disables or changes anything of DJ_tools",
        "never starts a restore onto a drive",
    ):
        assert never in flat, never


def _prose(body: str) -> str:
    """The text without frontmatter fences, code blocks and spans, which may wrap a
    line; a flag's double hyphen is code, and the house rule is about prose."""
    body = re.sub(r"\A---\n|\n---\n", "\n", body, count=2)
    body = re.sub(r"(?:```|~~~).*?(?:```|~~~)", "", body, flags=re.DOTALL)
    body = re.sub(r"^ {4,}\S.*$", "", body, flags=re.M)
    return re.sub(r"`[^`]+`", "", body)


def test_no_dash_and_no_personal_literal_in_either_file(text):
    """No em or en dash anywhere, code included, and no double hyphen in prose."""
    for path, body in ((SKILL, text), (WORKER, WORKER.read_text())):
        for dash in ("\u2014", "\u2013"):
            assert dash not in body, (path.name, dash)
        assert "--" not in _prose(body), path.name
        violations = scan.portability_violations(
            body, identity_tokens=scan.machine_identity_tokens()
        )
        assert violations == [], (path.name, violations)


def test_the_prose_reader_still_sees_a_dash_outside_code():
    """Anti vacuity: the reader that strips code leaves a dash in prose standing."""
    sample = "---\nname: x\n---\n\nRun `crate\n--version`, then wait -- no.\n"
    assert "--" in _prose(sample) and "version" not in _prose(sample)


def test_the_docs_name_it_as_how_a_whole_sitting_runs():
    """Docs always current: CLAUDE.md and METHOD-local each name the skill."""
    for doc, sentence in (
        (
            "CLAUDE.md",
            "A whole attended sitting, every open attended card driven with "
            "worker sessions, follows the project's `attended-orchestrator` skill (U316).",
        ),
        (
            "docs/METHOD-local.md",
            "A whole attended sitting, every open attended card at "
            "once with worker sessions the orchestrator launches itself, runs by the project's "
            "`attended-orchestrator` skill (U316)",
        ),
    ):
        flat = " ".join((REPO_ROOT / doc).read_text().split())
        assert sentence in flat, doc


def _section(text: str, heading: str) -> str:
    """One bold headed paragraph of the skill, to the next bold or section heading."""
    start = text.index(heading)
    ends = [i for i in (text.find(m, start + len(heading)) for m in ("\n\n**", "\n## ")) if i != -1]
    return " ".join(text[start : min(ends) if ends else None].split())


def test_the_state_folder_carries_the_sitting_number_and_a_fresh_one_resumes(flat):
    """Two sittings on one day never share a folder (U321, sitting 102)."""
    worker = " ".join(WORKER.read_text().split())
    for body in (flat, worker):
        assert "attended/<DATE>-s<N>/" in body
        assert "attended/<DATE>/" not in body
    assert "`<N>` the sitting number, this sitting's own" in flat
    # The resume reads the folder whose ledger is not at its end state, and the
    # end state is one the ledger can be read for.
    assert flat.count("`none, the sitting is over`") == 2, "the ledger's line and the end step"
    assert "a folder named by date alone predates this form and is finished" in flat
    assert "resumes from the folder whose STATE.md is not at its end state" in flat


def test_each_worker_is_launched_headless_on_the_rules_and_never_with_desktop_control(text, flat):
    """The orchestrator launches its own workers (#1227): each launch line points the
    worker at the copied rules, runs in the checked mode and bars desktop control."""
    launch = (
        '"You are a Cratekit attended worker. Read .local/attended/<DATE>-s<N>/WORKER.md, '
        "then carry out .local/attended/<DATE>-s<N>/orders/NN-slug.md and write its report "
        'to .local/attended/<DATE>-s<N>/reports/NN-slug.md."'
    )
    assert launch in text, "the launch line"
    assert "--permission-mode auto --no-chrome --disallowedTools 'mcp__computer-use__*'" in text
    assert "The permission mode is `auto`, never a mode that bypasses checks" in flat
    assert "bypassPermissions" not in text and "dangerously" not in text
    assert "A worker never holds desktop control." in flat
    assert "When the shell exits, read the report, not the log" in flat
    # The old clipboard kickoff, a worker Phillip starts, is gone whole.
    for old in ("pbcopy", "worker W1", "W1's first"):
        assert old not in text, old


def test_copies_go_on_the_library_volume_and_never_in_the_state_folder(text, flat):
    """The checkout is mirrored to Google Drive, so no audio or database copy sits in it."""
    worker = " ".join(WORKER.read_text().split())
    assert (
        "no copy of a library audio file and no copy of a database ever goes in the "
        "state folder, `scratch/` included" in flat
    )
    assert (
        "a copy of a library audio file or of a database never goes in the state "
        "folder, scratch/ included" in worker
    )
    for body in (flat, worker):
        assert "one level down in the library volume's scratch folder" in body
        assert "mirrored to Google Drive" in body
        assert "the volume copies folder" in body
    assert (
        "The state folder keeps orders, reports, STATE.md, the worker rules, the run "
        "logs, JSON summaries and the throwaway audio only." in flat
    )
    # The sweep and the settlement each name the volume, and the end deletes it.
    for heading in (
        "**Who does what.**",
        "**Sweeps and other reads on copies",
        "**Settlements in rekordbox",
    ):
        assert "the volume copies folder" in _section(text, heading), heading
    assert "the volume copies folder deleted" in flat and "the throwaway audio deleted" in flat
    assert "an order names it to the worker" in flat
    # The old places that sent a copy into the state folder are gone, each one.
    for old in ("copies in `scratch/`", "temporary copies", "to copy them into scratch/"):
        assert old not in flat and old not in worker, old
    assert (
        "scratch/ keeps reports, JSON summaries, long output and the throwaway audio only" in worker
    )


def test_a_worker_reads_a_database_copy_and_never_the_live_file():
    worker = " ".join(WORKER.read_text().split())
    assert (
        "a dated backup the orchestrator made, fetched read only from the backup remote" in worker
    )
    assert "the disposable copy run CLAUDE.md describes" in worker
    assert "Never a direct read of the live database file." in worker
    assert "The one exception is its sha256, taken with `shasum` before and after" in worker
    # Not even a read only verb runs on the live database from a worker.
    assert "You never run a verb against the live database, to read it or to write it." in worker


def test_the_backup_from_a_session_is_driven_by_its_job(flat):
    """With no terminal the verb only queues; the job it prints is driven under nohup."""
    assert "`crate backup run --job ID` under `nohup`" in flat
    assert "only queues, with a terminal or without" in flat
    assert "queues its job, prints the job's identifier and exits" in flat
    assert "waits on that process, and read the job's result" in flat
    # A BEFORE over an unchanged database is the newest earlier snapshot.
    assert "a database portion that reads `unchanged` made no new snapshot" in flat


def test_the_worker_takes_the_conservative_reading_and_names_no_personal_literal():
    worker = " ".join(WORKER.read_text().split())
    assert "no library paths, absolute home paths, credentials or personal data" in worker
    # The report's draft keeps the same rule, where the brief's "no paths" stood.
    assert "with no dashes and no library paths, absolute home paths or personal data" in worker
    assert "take the conservative reading" in worker
    assert "the orchestrator's to take, not yours" in worker


def test_ask_nothing_departs_from_the_stop_and_nothing_else(text):
    ask = _section(text, "**Ask at the start, then nothing.**")
    assert "the one place" not in ask
    assert "departs from CLAUDE.md's stop" in ask
    assert "a worker still takes the conservative reading" in ask


def test_settlements_stay_inside_claude_md_and_their_throwaway_can_be_analysed(text):
    """The skill points to CLAUDE.md's clause, which carries the list (U321, R-1754)."""
    claude = " ".join((REPO_ROOT / "CLAUDE.md").read_text().split())
    assert (
        "Where an attended card asks what rekordbox itself writes, it may also "
        "make, on a throwaway track and a playlist made by hand for the check, "
        "the change that card names"
    ) in claude
    assert (
        "(removing it from the collection, setting cues, playing it on a deck, deleting "
        "that playlist), and may change an analysis setting a probe names and put it back "
        "to Phillip's standard, read back by a screenshot; never on a real track, and never "
        "a change the card does not name"
    ) in claude
    settle = _section(text, "**Settlements in rekordbox")
    assert "only what CLAUDE.md's rekordbox constraint allows" in settle
    assert "silent unless the card needs it analysed, and then a click track" in settle
    assert "ten second silent AIFF" not in settle
    assert "never touches a real track" in settle
    assert "A probe changes only the setting it names" in " ".join(text.split())


def test_a_cutover_line_is_proven_live_until_phillip_has_lived_on_it(text):
    u29 = _section(text, "**U29 (#29), the cutover")
    assert '"proven live"' in u29
    assert 'moves to "cut over" only on Phillip\'s word that he has lived on' in u29
    assert "quotes him and names the sitting" in u29
    cutover = (REPO_ROOT / "docs" / "cutover.md").read_text()
    blocks = cutover[
        cutover.index("## What blocks retiring DJ_tools") : cutover.index("## Sitting 43,")
    ]
    flat_blocks = " ".join(blocks.split())
    assert "Sitting 101's 19 per workflow lines" in flat_blocks
    assert "read as proven live until Phillip says he has lived on each" in flat_blocks
    assert 'From U321 a sitting writes "proven live"' in flat_blocks


def test_new_music_is_checked_before_a_sitting_plans_on_it(text):
    """U1029: sitting 113 planned two cards on a playlist whose six tracks were all owned."""
    new = _section(text, "**New music is checked before it is planned on.**")
    assert "tracks not already in his library" in new
    assert "reads its intake against the library" in new
    assert "before the plan relies on it" in new
    assert "an intake job of that playlist, or the pass itself run early" in new
    # The early job holds the playlist out of the pass, so it is the intake.
    assert "holds it out of the later sync pass" in new
    assert "`crate intake missing --job JOB_ID`" in new


def test_the_session_makes_its_account_edits_on_the_streaming_site(text, flat):
    """U1029, changed at sitting 114: desktop control refuses the streaming app by
    policy, so the session makes its own account edits on the website instead."""
    site = _section(text, "**The streaming account is reached through its website.**")
    assert "Desktop control refuses the streaming desktop app by policy, with no override" in site
    assert "the session makes its own account edits there and asks him for none of them" in site
    assert "Only a change to a playlist of Phillip's own is his" in site
    # No line still sends desktop control into the streaming app.
    assert "desktop control for rekordbox, the streaming app" not in flat
    assert "the streaming app and every app dialog need it" not in flat
    assert "(the orchestrator, with desktop control)" not in flat
    # Neither the access check nor the orchestrator's list puts it back.
    access = flat[flat.index("**Desktop control.**") : flat.index("**The library drive.**")]
    assert "streaming app" not in access.replace("The streaming app is not asked for", "")
    who = _section(text, "**Who does what.**")
    orchestrator = who[: who.index("Workers:")]
    assert "rekordbox, the streaming app" not in orchestrator
    assert "the account edits on the streaming site" in orchestrator
    # A check's change and its undo are the session's, never a step for him.
    account = _section(text, "**Checks that need a change on Phillip's account")
    assert "make the change on the streaming site" in account
    assert "make the undo there" in account
    assert "give him the change" not in account
    assert "A change to a playlist of his own stays his" in account
    assert "Never buy, delete, unfollow, or send anything outside the project" in account
    # No line still hands Phillip an account step, and the opening and
    # readiness's order agree: no step in the order is the streaming app's.
    for gone in ("batched streaming app step", "the steps it gives Phillip for the streaming app"):
        assert gone not in flat, gone
    assert "makes its own account edits on the streaming site in the browser" in flat
    order = flat[flat.index("Order the steps so") : flat.index("then choices only he can make")]
    assert "streaming" not in order, order
    needs = flat[flat.index("**Needs Phillip.**") : flat.index("**Needs the world.**")]
    assert "a change to a playlist of his own" in needs
    assert "account" not in needs
    triage = flat[flat.index("**Supply it.**") : flat.index("**Needs Phillip.**")]
    assert "a throwaway on the account, made by the session on the streaming site" in triage


def test_a_step_for_his_hands_is_a_numbered_list_of_single_actions(text):
    """U1029: Phillip asked for this form at sitting 113."""
    step = _section(text, "**A step for Phillip's hands is a numbered list")
    for phrase in (
        "of single actions",
        "naming each screen and control as the device shows it",
        "what done looks like",
        "the exact reply",
    ):
        assert phrase in step, phrase


def test_a_test_a_person_runs_is_verified_off_the_systems_record(text):
    """U1029: never only his word; the phone's answers carry both clocks."""
    rec = _section(text, "**A test a person runs is verified off the system's own record**")
    assert "never only his word" in rec
    assert "`recorded_at` against `phone_time`" in rec
    assert "recorded in a batch on reconnect" in rec
    assert "the undo window on every row means online" in rec


def test_a_step_that_ends_the_host_is_the_sittings_last(text):
    """U1029, from U1008's log out check: nothing is left unrecorded behind a logout."""
    last = _section(
        text, "**A step that logs out, restarts or quits the session's host is the sitting's last**"
    )
    assert "after the record, the cards, the keychain hand off, every worker exited" in last
    assert "STATE.md at its end state" in last
    # It is the list's last item, after the closing report.
    assert text.rindex("A step that logs out") > text.index("Bring STATE.md to its end state")


#: The one sentence section 3 and METHOD-local's attended work section share (U1029).
RECORD_ROUTE = (
    "Records reach `main` by a record branch and its pull request, merged by the "
    "session once its checks pass, as sittings 112 and 113 did, matching Phillip's "
    "rule of a pull request per change: the branch is cut from a fresh `main`, takes "
    "the sitting's records, merges `origin/main` in when it moved (a merge, never a "
    "rebase or a force), and is merged as a merge commit; a card's Progress comment "
    "and its close follow that merge."
)


def test_records_reach_main_by_a_record_branch_and_its_pull_request(text, flat):
    """U1029: the same words in the skill and in METHOD-local, and no direct commit left."""
    local = " ".join((REPO_ROOT / "docs" / "METHOD-local.md").read_text().split())
    assert RECORD_ROUTE in _section(text, "## 3. How each card is closed")
    assert RECORD_ROUTE in local
    assert "commit on `main`, then a merge pull" not in flat
    assert (
        "write the record (`docs/cutover.md` or the card's own file), commit on `main`" not in local
    )
    # The merge stays a merge: never a rebase or a force.
    assert "never a rebase or a force" in flat
    assert "never a rebase or a force" in local


def test_each_worker_is_its_own_background_command(flat):
    """U1029: a worker's exit wakes the orchestrator only when it has a command of its own."""
    assert "Each worker is launched as its own background command" in flat
    assert "never several with `&` in one shell" in flat
    assert "macOS has no `timeout`" in flat
    assert "the keychain touch's watchdog is a loop" in flat


def test_readiness_lists_every_permission_and_holds_nothing_on_a_dialog(text):
    """U1215: the crate-sync rule, read against readiness."""
    ready = " ".join(text.split("\n## 1a. Readiness", 1)[1].split("\n## 2.", 1)[0].split())
    plan = ready[ready.index("**3. Lay out the plan in one message.**"): ready.index("**4. Ask for each")]
    for named in ("list every permission", "the app access for rekordbox, asked for now",
                  "full screen control, asked for once", "the keychain prompts", "the gates"):
        assert named in plan, named
    asks = ready[ready.index("**4. Ask for each"):]
    assert "A `request_access` goes out only straight after a message of his" in asks
    assert "with any backup the ages call for already running in the background" in asks
    assert "but the one request for full screen control the plan named" in asks
    assert "one nobody answers is recorded and not sent again until he writes" in asks


def test_the_sitting_lists_the_playlists_it_made_as_it_closes(text, flat):
    """U1241: from the sitting's start, both sides, before the last record, whose form names none."""
    end = text.split("\n## 5. Before the end", 1)[1]
    step = " ".join(end[end.index("4a. "): end.index("4b. ")].split())
    assert "scripts/sitting_playlists.py --since <START> --account --json" in step
    assert "Before the sitting's last record branch is cut" in step
    assert "carries what `--show FILE --record` prints" in step
    assert "one the session did not make is left alone" in step
    assert "the sitting number, the time it started, in ISO form with its offset" in flat
    assert "Every test playlist in either group, a landing's copy of one included" in step
    script = (REPO_ROOT / "scripts" / "sitting_playlists.py").read_text()
    for flag in set(re.findall(r"--[a-z]+", step)):
        assert f'"{flag}"' in script, flag
