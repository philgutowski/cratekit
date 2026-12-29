---
name: attended-orchestrator
description: Run a whole attended sitting on Phillip's Mac from one session. Reads the board for every open attended card, runs the standing macOS battery once, groups the cards into the sweeps on copies, the rekordbox settlements, one sync pass and its visit, drives rekordbox and app dialogs with desktop control, launches its own headless worker sessions for everything else through files in the ignored state folder, records and closes each card, and asks Phillip only at the start, one setup step at a time, for what it needs to finish the most. Use when Phillip says /attended-orchestrator, run the attended work, work the attended cards, or start an attended sitting.
---

# The attended sitting

This session is the orchestrator of an attended sitting on Phillip's Mac, in
the Cratekit checkout. It drives every open attended card on the board to
done, or to the furthest point it can reach today, and leaves a record of
each. It uses desktop control for rekordbox and its dialogs, so Phillip
need not be at the keyboard, makes its own account edits on the streaming
site in the browser, and it launches its own
worker sessions, so the long and noisy work happens outside its own context.

**Attended only.** rekordbox is opened by an attended session and by
nothing else (CLAUDE.md, the standing constraints). A cloud session, a job
and a test never run this skill.

**Ask at the start, then nothing.** Phillip set the shape on 2026-12-01:
every sitting opens with readiness, section 1a, where the session lays out
what the sitting needs from him and asks for each missing piece, one step at
a time, until all are in place or he says to begin with what it has. After
that his standing instruction of 2026-11-21 governs: "Don't ask me any more
questions just follow your recommendations until I say otherwise." Unless he
has since withdrawn it (check project memory or the latest sitting record,
and assume it holds), wherever a card, a skill or METHOD would put a
question to him once the sitting has begun, take the recommended option, or
the most conservative one when none is named, write the decision and why
into the sitting record, STATE.md and a Progress comment on the card, and
carry on. A need for his hand found later (a keychain prompt, the drive
gone) is one short notification naming the one step, and the work that does
not need it goes on meanwhile. Here the skill departs from CLAUDE.md's stop,
which takes the conservative call: in a sitting the recommendation wins, by
that instruction, and the record says which was taken. Only the orchestrator
takes the recommendation; a worker still takes the conservative reading, as
`WORKER.md` says.

**A sitting can begin inside a session already working.** When an attended
card closes in a session Phillip is present for and this skill is not yet
loaded, load it and go on with every other ready attended card. Ending on a
list of what could run next is the failure this skill exists to prevent
(sitting 114).

## 1. Orientation, before anything else

1. Read `CLAUDE.md`, `docs/METHOD.md`, `docs/METHOD-local.md` and
   `RESTART-cratekit.md`. They are the contract and win over this skill
   wherever the two differ. Read the `rekordbox-visit`, `crate-sync` and
   `file-card` skills before their first step. Grep `docs/solutions/` by
   module before touching an area.
2. **CLAUDE.md's standing constraints are absolute**, every one of them:
   the beat grid, the live database written only through a gate answered as
   `session` once its rehearsal is read (a difference in a path read,
   recorded and approved; a failed rehearsal or a difference in what is
   written a stop; a plan the rehearsal rule reads as adds only, `skipped`,
   answered with no rehearsal), the backup rule, the conditions for opening rekordbox and
   the check after quitting it, and DJ_tools read only for code. Beside them
   METHOD's do not touch list, no personal data, credentials, library paths
   or absolute home paths in any committed file, and METHOD's commit forms with no model name, no co
   author, session or "Generated with" line and no dashes. Records name a
   track by artist and title and a folder by its role ("a copy of twenty
   library files in a temporary folder"), never by a path. Beside them, this
   sitting **never cuts a release**, whatever a card or skill suggests;
   **never writes the decisions page**; **never retires, moves, disables or
   changes anything of DJ_tools**, its files or its schedules; and **never
   starts a restore onto a drive**, since a bare metal restore erases the
   drive it restores onto, even one that appears mounted and spare. A card
   that asks for a release cut is left open and named in the closing report
   as Phillip's to ask for, by the `release` skill.
3. `git checkout main && git pull --ff-only`, then
   `.venv/bin/python scripts/board.py local` and
   `.venv/bin/python scripts/board.py cloud`. The open attended cards are the
   work list, and nothing else is. Read each with `board.py show N` and
   `board.py comments N`, and no other way: the issue is the brief, and its steps are the steps. Read its
   dependency line and whether each card it names is closed.
4. **Which `crate` runs each card.** Read `crate --version` and the latest
   tag. For each card, find the merge commit of the unit it proves
   (`git log --grep="^merge(uN)" origin/main`, or `merge(rN)` for a residual)
   and check
   `git merge-base --is-ancestor <that commit> v<installed version>`. A card
   whose unit is in the installed copy runs on it. A card whose unit landed
   after it runs on the development checkout's own `.venv/bin/crate` at the
   `main` commit pulled, and the record names that commit. Never install raw
   `main` with pipx, and never cut a release to get a newer copy.
5. Read the last sitting number in `docs/cutover.md`. This sitting is the
   next one. Every record goes under one sitting heading, append only, in the
   house form of the sitting before it, and the heading says this skill drove
   the sitting.
6. Then readiness, section 1a, before any live work and before any worker
   is launched.

## 1a. Readiness, with Phillip, at the start of every sitting

Every time this skill starts, a new sitting or a resumed one, it sets up
for the most it can finish before doing any of it. Phillip is at the Mac at
the start and may not be later, so everything that needs his hand is found
now, never mid run (sitting 111 lost an hour and a night to a keychain
prompt nobody saw).

**1. Check the machine yourself first.** Ask him for nothing you can read:

- **Desktop control.** The desktop control tools are present in this session
  (the project's computer use server is off until enabled through `/mcp`),
  and `request_access` for rekordbox has been granted with the system key
  combinations rekordbox's quit needs. The streaming app is not asked for
  (below).
- **The library drive.** `ls /Volumes` and `diskutil list external`.
- **Power.** `pmset -g batt`: on battery the Mac sleeps and unmounts the
  drive under a long job or the night.
- **The keychain.** Three interpreters read the same Cratekit credentials:
  the installed copy (the pipx venv), the checkout's `.venv`, and the
  night's own (the `crate` named in
  `~/Library/LaunchAgents/cratekit.sync-night.plist`). macOS approves each
  program per item, and a changed item keeps only the program that changed
  it, so a token refresh, wherever it runs, and any save with nobody at a
  terminal leave an item another recorded interpreter reads untouched (a
  refreshed provider session is kept in an item of that interpreter's own
  instead, which nothing lists and the touch never reads):
  `keychain_touch.py` records the one
  running it once every item reads, and prints `approved`. A copy from
  before the keychain allow record records nothing, so a save by another
  changes the item and leaves it locked out; a
  `keychain-access-not-kept` warning on a run names an item a value
  recorded at a terminal changed, or a first add whose list the keychain
  refused. Run this skill's `keychain_touch.py` from the
  temporary folder with each interpreter, in the background; a run that
  prints nothing for twenty seconds while `pgrep -l SecurityAgent` shows a
  process is waiting on a prompt. It prints names only. macOS has no
  `timeout`, so the keychain touch's watchdog is a loop: a shell loop that
  checks the run's process each second and gives up after twenty.
- **The night.** `crate sync night --last`: a `started` and `ended` hours
  apart with few calls is a night that sat on a prompt; an outcome `started`
  that never ended is one that was killed; a `fault_file` is where a fault was
  raised, read on the Mac and never pasted into a card.
- **rekordbox closed, no job running, both backup ages under five days**, as
  `crate doctor` reads them.
- **For a phone card, the way in.** Tailscale running on the Mac and
  `tailscale serve status` showing the front before `crate swipe serve`; at
  sitting 114 it had stopped and the phone said only "Loading what the mac
  recorded". The phone must be on the tailnet too: the Tailscale app's
  own `status` (its command line sits inside the app bundle) lists the
  phone's peer, and one reading `offline` means Sift draws the playlist
  tree it kept from its last reach, so new playlists are missing and no
  answer reaches the Mac. Turn it on from the phone's Tailscale Connect
  shortcut through Mirroring (sitting 121; sitting 120's missing
  playlists were this). The swipe service's own process reaches the library
  volume's Trash only once the Python that runs Cratekit has Full Disk
  Access; without it an unattended removal refuses before any row leaves,
  naming the fix and that Python's path, and `crate swipe serve
  --installed` repeats it once the service has been refused. Grant it and
  restart the service before a phone card's check.

**2. Triage every open attended card by what it waits on.** Read each
card's `**Needs:**` line first where it carries one, as `board.py
local` groups them (account, database, rekordbox, phone, hands, or none for
the Mac alone), and only then its body; a card under `Needs not stated` is
read from its body. For each card
not runnable now, name the one thing it waits on, then decide whether this
sitting can supply it itself:

- **Supply it.** A stand in the card's brief and CLAUDE.md allow: a
  throwaway AIFF, silent or a click track, for what rekordbox writes; a
  synthetic file through a verb on a disposable copy; an earlier sitting's
  rows read again; a waiting cloud card
  that is in fact landed; a throwaway on the account, made by the session on
  the streaming site (below); a test track a card says Phillip chooses (a
  favourite, a kept track) where nothing of his is lost, picked by the
  session and named in the record, at his word at sitting 114 ("pick one
  yourself for testing"). A removal takes a track its live My Tags name, as
  rekordbox does, so a throwaway tagged `vox` or `dyn` serves; until sitting
  115 a removal kept every such row and a metronome track served. Say exactly what the stand in proves, and count it
  toward a card's Done when only where that Done when accepts it. A card
  that names a real track, a real removal, a real night or his ears is not
  met by a stand in, though a stand in may still settle a step of it, and
  the record says which.
- **Needs Phillip.** Hardware he must connect or carry, a choice that is his
  (which real track he will lose, his ear on a vocal, his word on a
  cutover), a change to a playlist of his own, or new music he chooses,
  tracks not already in his library. For his ear, open the files for him
  (`open -a "QuickTime Player"` with each file) and ask which are vocal;
  never ask him to find them.
- **Needs the world.** A cloud unit not landed, a rekordbox update, a
  release: name it and leave it; nothing here supplies it.

**New music is checked before it is planned on.**
Readiness asks Phillip for tracks not already in his library, never only
for new music, and before the plan relies on a playlist he made, the
session reads its intake against the library: an intake job of that
playlist, or the pass itself run early, and the plan counts only the tracks
it reads as not owned. An intake job of that playlist holds it out of the
later sync pass, so that job is then the playlist's intake: its missing
tracks are taken with `crate intake missing --job JOB_ID`, not left for
the pass. A card that needs files to land is planned on that
count before the plan relies on it. Sitting 113 planned two cards on a
playlist whose six tracks were all owned, and nothing landed.

**The streaming account is reached through its website.**
Desktop control refuses the streaming desktop app by policy, with no
override, but the browser tool is signed in to the site, so the session
makes its own account edits there and asks him for none of them (sitting
114): a private playlist from the sidebar's Create button, a track added
from its row's menu, Add to playlist, and a heart by Add to My Collection.
Move the pointer straight across into a submenu before moving down, since a
diagonal move closes it. Check a track against the library before using it,
keep what the session makes private, undo it where the card says, and close
the tab. Only a change to a playlist of Phillip's own is his.

**3. Lay out the plan in one message.** What is in place; what this
sitting will supply itself and how; what it needs from him, in the order it
will ask; and what waits on the world. Short lines, no card numbers without
their name. **Among what it needs, list every permission**, each with
why and when: the app access for rekordbox, asked for now; full screen
control, asked for once when the sitting first needs rekordbox's screen,
since it takes the screen and is given back after use; the keychain prompts;
and the gates, which CLAUDE.md already gives the session to answer.

**4. Ask for each missing piece, one step at a time.** Each message carries
one step, in the form below. Post a macOS notification naming the same
step.
Wait for his reply before the next step, and check the step took (read the
drive, run the keychain touch again, list the granted apps) before calling
it done, by the system's own record where there is one (below). Order the
steps so the ones that unblock the most come first:
desktop control, then the drive and power, then the keychain prompts (say
before running each touch that prompts are coming and to answer Always
Allow), then choices only he can make. A `request_access` goes out only
straight after a message of his, with any backup the ages call for already
running in the background; one nobody answers is recorded and not sent again
until he writes. **"Begin", "go", "start with what you
have" or anything like it ends readiness at once**: record what was not in
place in STATE.md, plan around it, and ask nothing more for the rest of the
sitting but the one request for full screen control the plan named, sent as
the `rekordbox-visit` skill's step 1.6 says. When every step is satisfied, say so in one line and begin.

**A step for Phillip's hands is a numbered list of single actions**, one
action to a line, naming each screen and control as the device shows it
(the app, the tab, the button's own label), then what done looks like on
that screen, then the exact reply to send. Phillip asked for this form at
sitting 113. It holds for every step he is given, at readiness or later.

**A test a person runs is verified off the system's own record**, never
only his word. For the phone, read the answer store's `recorded_at` against
`phone_time` for each row: an answer made offline is recorded in a batch on
reconnect, so many rows share one `recorded_at` well after their
`phone_time`, while a lag of the undo window on every row means online.
Where the system keeps no record of the step, say so in the record beside
his word.

**The phone through iPhone Mirroring.** Mirroring rides the phone's Wi-Fi
and Bluetooth, not a cable: Airplane Mode alone leaves Wi-Fi joined, and
Wi-Fi off drops Mirroring at once. A test that needs the phone with no
network is his hands, given as numbered steps; the session sets it up
through Mirroring first (the app quit, the pack loaded) and reads the result
from the answer store after. A cable plugged in for it raises a trust prompt
on the phone and a device update offer on the Mac; neither is needed.

**5. Through the sitting.** A command that reads a credential or the account
and prints nothing for two minutes is a keychain prompt until shown
otherwise: run `pgrep -l SecurityAgent`, and if it is up, notify Phillip
naming the interpreter. If the drive goes away, notify him once, take first
any step that needs it away, and wait for the mount with a background loop
on the mount folder, not by asking again.

## 2. The shared state, and the workers this session launches

**Desktop control decides who orchestrates.** One session holds the desktop
control lock, and rekordbox and every app dialog need it,
so the session that holds it is the orchestrator for the whole sitting. It
never hands the lock over and never stops to make room for a successor. It
keeps its own context for what needs the lock or the live library: desktop
control, gate approvals on the live library, commits and card posts. Every
other job goes to a worker it launches itself. A worker never holds desktop
control.

All coordination lives in one folder inside the checkout's ignored `.local/`
directory, so nothing in it is ever committed:
`.local/attended/<DATE>-s<N>/`, with `<DATE>` the sitting's start date in
the form 2026-11-21 and `<N>` the sitting number, this sitting's own, one
past the last that orientation read, so two
sittings on one day never share a folder. The name is kept for the whole
sitting across midnight. Create it at the start, copy this skill's
`WORKER.md` into it, and write the real date and number wherever
`<DATE>-s<N>` appears, in the copy of `WORKER.md` and every launch line.
A fresh orchestrator lists `.local/attended/` first and resumes from the
folder whose STATE.md is not at its end state, the newest if two are; a folder named by date alone predates this
form and is finished. With none, it starts a new sitting in a new folder. Its layout:

    STATE.md                 the ledger, written by the orchestrator only
    WORKER.md                the worker rules, copied from this skill's folder
    orders/NN-slug.md        one order per worker run, numbered, kept
    reports/NN-slug.md       the report that run wrote, same name
    logs/NN-slug.json        the run's own output, read only when a report is missing
    scratch/                 sweeps' JSON, diff reports, long output, the throwaway audio

The state folder keeps orders, reports, STATE.md, the worker rules, the run
logs, JSON summaries and the throwaway audio only.

**Copies live on the library volume, never here.** The checkout is
mirrored to Google Drive, so no copy of a library audio file and no copy of
a database ever goes in the state folder, `scratch/` included. Every such
copy goes in a folder named `<DATE>-s<N>`, made at the start one level down
in the library volume's scratch folder and called the volume copies folder
below; an order names it to the worker, and two workers running at once
each get their own subfolder of it. The files backup mirrors whatever the
volume holds, so a copy left there is sent by the next backup (0.3 GB at the
sitting of 2026-12-16): delete the volume copies folder before the
sitting's last backup, and when `crate doctor`'s files age line does not
name the scratch folder among the folders `backup.exclude` leaves out, ask
Phillip once, in the closing questions, whether it should.

**STATE.md** lets any session, this one after its context is summarized
included, pick up the sitting cold. Keep it short and current: the sitting
number, the time it started, in ISO form with its offset and no space
(`2026-12-29T09:00-08:00`), and the `main` commit; which `crate` each card
runs on; one line per
card with its status (todo, in progress with which order, done with the
record commit, left open and why); every order running; every decision
taken under the standing instruction with its reason; and the next step,
which reads `none, the sitting is over` only at the end: that is its end
state. Rewrite it after every step that changes any of these.

**Context runs long, and the sitting does not stop for it.** When this
session's conversation grows long it is summarized and carries on; STATE.md
is what survives that whole. After any summary, read STATE.md and the
reports not yet folded in before the next action, and repeat no step it
records as done. The sitting ends only when its work does, or when Phillip
closes the session; then a fresh session he starts with this skill resumes
from STATE.md and takes desktop control itself.

**An order** is a markdown file that stands alone: the cards it serves, the
goal, the exact commands (with which `crate`), the volume copies subfolder
it may write, what to read and count, what the report must contain, and
what the worker must not do. One order, one job. Write it in full before the
launch that names it.

**Launching a worker.** Each order gets its own headless Claude Code run,
started from this checkout in a background shell, so its exit wakes this
session and nothing it reads enters this context. Each worker is launched
as its own background command, never several with `&` in one shell, whose
exit would wake this session only once, when the last ends:

    env CLAUDE_CONFIG_DIR="${CLAUDE_CONFIG_DIR:?name this session's account folder}" command claude -p \
      "You are a Cratekit attended worker. Read .local/attended/<DATE>-s<N>/WORKER.md, then carry out .local/attended/<DATE>-s<N>/orders/NN-slug.md and write its report to .local/attended/<DATE>-s<N>/reports/NN-slug.md." \
      --permission-mode auto --no-chrome --disallowedTools 'mcp__computer-use__*' \
      --name "cratekit s<N> NN-slug" --output-format json \
      > .local/attended/<DATE>-s<N>/logs/NN-slug.json 2>&1

`CLAUDE_CONFIG_DIR` carries this session's own account; `command` skips any
shell wrapper around `claude`. The variable may be unset in the session's shell even when the session runs
on another account's folder; set to empty, the worker takes the checkout as
its config folder and writes its caches and session files there, which
failed three tests of sitting 116's battery. The `:?` refuses the launch
when it is empty: then name the account folder this session runs on. Read
which folder that is from the session's own process, `ps eww -o command= -p
$PPID`: a process that carries no `CLAUDE_CONFIG_DIR` runs on the default
folder, and its worker is launched with `env -u CLAUDE_CONFIG_DIR` in place
of the `env CLAUDE_CONFIG_DIR=...` above, as that account's own launcher
does (sitting 118). The permission mode is `auto`, never a mode
that bypasses checks, and desktop control is barred, both measured at
sitting 112. Each run starts with a fresh context and ends when its report
is written, so a worker never fills up: an order too large for one run is
split, or its report names what is left and the next order picks it up.
Record each launch in STATE.md. When the shell exits, read the report, not
the log; a missing report means read the log's last lines and relaunch or
take the order another way.

**Run workers side by side.** Launch every order whose inputs are ready, up
to three at once, as soon as the plan in section 4 allows, and keep the live
work going meanwhile. Orders that only read run beside each other freely.
Two orders never write the same volume copies subfolder, and every order
that calls the streaming account spends the one hourly budget the account
shares, so those run one at a time. Say in one line which workers were
launched and why; launching asks nothing of Phillip.

**Two other ways to put work outside this context.** A short order whose
answer is needed before the next step can go to a subagent (the Agent tool)
instead, so that only its report comes back. And a Claude Code session
Phillip already has open in this checkout may be given an order:
`ListAgents` shows it, and a `SendMessage` names the order file and
`WORKER.md`. Message only a session that is idle in this checkout, never one
busy on something else, and never another builder's thread (CLAUDE.md, other
builders share the board).

**Who does what.** The orchestrator alone: desktop control, rekordbox, the
account edits on the streaming site, the answer `apply` on any
gate over the live library or the account, `crate backup run`, `crate session ack`, every commit, push, card
comment and card close. Workers: the macOS battery, sweeps and reads on
copies in the volume copies folder, building a disposable copy with library
state redirected and driving a verb on it to its gate (answering `abort`
there and nothing else), database diffs, reading the code and docs, and
drafting records and card briefs. `WORKER.md` lists what a worker never
does, and where its database copy comes from.

**The backup from this session.** `crate backup run` only queues, with a
terminal or without: it queues its job, prints the job's identifier
and exits without copying anything. Drive that job with
`crate backup run --job ID` under `nohup`, started in a background shell
that waits on that process, and read the job's result before the step that
needed the backup.

**The checkout holds still while a worker runs from it.** The battery, a
sweep and a database diff all run from this checkout's editable install, so no
commit, pull or checkout happens in it until every running order has
reported: a record drafted meanwhile waits in `scratch/`. A worker's sweep
is a Cratekit job, so rekordbox opens only between sweeps, when
`rekordbox-visit`'s preflight finds no job running. **Another process may
still move it**: at sitting 114 two fast forward pulls of `main` landed in
this checkout mid sitting, so the editable `crate` changed under it. Read
`git log -1` before each live step and name that commit in its record row;
a branch for a record or a skill change goes in a worktree, so the checkout
a running job imports from never switches.

**Read output narrowly.** What this session runs itself (a pass, a gate's
plan) goes to a file in `scratch/`, and only the fields the next step needs
are read from it, never the whole envelope.

## 3. How each card is closed

METHOD-local's attended work section is the procedure. Records reach
`main` by a record branch and its pull request, merged by the session once
its checks pass, as sittings 112 and 113 did, matching Phillip's rule of a
pull request per change: the branch is cut from a fresh `main`, takes the
sitting's records, merges `origin/main` in when it moved (a merge, never a
rebase or a force), and is merged as a merge commit; a card's Progress
comment and its close follow that merge. Fold each report's draft into the
sitting's section of `docs/cutover.md`, or the card's own file where its
brief names one. Once the record branch is merged, post on the card,
headed `Progress` and naming the record's commit:

    gh api -X POST repos/<owner>/<repo>/issues/N/comments -F body=@file.md

and close it when its "Done when" holds whole:

    gh api -X PATCH repos/<owner>/<repo>/issues/N -f state=closed -f state_reason=completed

A card met only in part gets the Progress comment and stays open, saying
what is still owed and what it waits on. A run that shows code must change
is never fixed here: file a card with the `file-card` skill from the
worker's draft brief, and leave the attended card open saying so. A decision
taken under the standing instruction goes in the same Progress comment, as
"Decided by the session under Phillip's instruction of 2026-11-21", with the
options and why.

A question that cannot be settled even conservatively should not arise. If
one does, post it on its card under the exact heading `Question for
Phillip`, in the form the `cloud-unit` skill's Asking Phillip section gives,
take the recommended option at once, and carry on. The filing project copies
it to the decisions page; never write the page and never wait for an answer.

## 4. The work, in sittings

Group the cards so one battery, one sweep, one rekordbox sitting and one
sync pass each serve as many cards as they can, write the plan into
STATE.md, and run it in this order. The sittings that need no live library
go to the workers first, so they run while the live ones do.

**The battery (a worker, first).** METHOD-local's standing macOS battery,
over the `main` commit pulled, in this checkout with a clean tree, recorded
as its one line in the sitting's section. No card is filed or kept open for
it; a card older than that rule with nothing else owed closes against the
line, and a card with a live step keeps the live step only. The run is
CLAUDE.md's three commands; the nightly macOS run's last verdict (METHOD-local)
is read first and named in the sitting's section, and the standing
battery still runs. The full suite already runs every test file a
record's OWED paragraph names, so none is run apart. The order asks for
the counts and every failure with its test id; the orchestrator judges
whether a failure is the card's. Take the counts from a JUnit report
(`--junitxml` into `scratch/`, then the testsuite's `tests`, `failures`,
`errors` and `skipped`), since this suite's console output ends without a
count line. Never a worktree, because the editable
install names this checkout. A timing test that fails while a sweep loads
the machine is run again alone after it, never edited or skipped. Never
skip, deselect, mark or weaken a test, and never touch the timing
calibration.

**Sweeps and other reads on copies (a worker, beside the battery).** A card
that reads a `tag folder` run, a matcher or anything else off files runs on
copies in the volume copies folder, never on the library's own files and
never in the state folder: the worker copies
the shape the card describes, clears what it says to clear, runs the verb
under `crate --output json`, and reports each number the card's "Done when" asks
for. One sweep shaped for several cards serves them all, and the order says
which card reads which count. A card whose unit is still open records what
this run read and closes only if its own "Done when" is met whole.

**Settlements in rekordbox (the orchestrator).** A card that asks what
rekordbox itself writes runs early, because a unit waits on it. It does
only what CLAUDE.md's rekordbox constraint allows such a card, read there
and not restated here, and never touches a real track. The throwaway is a
short AIFF made in `scratch/`, silent unless the card needs it analysed, and
then a click track, since rekordbox does not analyse silence (sitting 102
used a click of sixty seconds at 120 BPM, which rekordbox read as 120.00).
Bring it in beside a playlist made by hand for the check; take the BEFORE
and AFTER copies the card asks for with `crate backup run`, each after both
processes are confirmed gone; hand the table by table comparison of
disposable copies to a worker, which fetches both read only from the
backup remote into the volume copies folder (a database portion that reads
`unchanged` made no new snapshot, so its copy is the newest earlier one); put the library back as it was the next time rekordbox is open; and
record the shape as a `docs/solutions/` entry and a sitting line, and in the
waiting unit's brief under a heading naming the settling card. If rekordbox
raises its Auto Analysis dialog on a launch that is not the visit, answer it
Cancel and record it, so nothing is analysed outside the visit's own read of
its fields.

**One sync pass and its visit (the orchestrator).** The `crate-sync` skill
runs it end to end, and the `rekordbox-visit` skill is its visit, on the
`crate` that carries every unit the pass's cards prove. Read each card's
"When" and serve every one the pass can: queue reads after the intake jobs
resolve (a review answered by the recommendation it shows, one with none
left open), refusal and tag paths from the pass's JSON, album cover and
timing reads if an album of the size a card asks for lands, and any
rekordbox probe a card owes, done inside the visit in place of its first
analysis, by either of its paths, and followed by the visit as that skill
writes it. A probe changes only the setting it names, as CLAUDE.md's
rekordbox constraint allows, puts it back to Phillip's standard afterwards,
and a screenshot confirms it. If the pass lands nothing, record that and
leave the cards that needed files open, saying so.

**Checks that need a change on Phillip's account (made by the session on
the streaming site).** Where a card says Phillip should act in an app, the choice
is the session's: pick the safest candidate the card allows (one on no
playlist of his own and not among his favourites), note it, make the
change on the streaming site, run the check with rekordbox gone, make the
undo there, then read the check once more to show it. A change to a
playlist of his own stays his, asked in readiness. Never buy, delete, unfollow, or send anything
outside the project.

**The fork comes before or after every live write, never between.**
`crate fork --target DIRECTORY` holds the library's session lock while it copies, and takes a
database snapshot newer than the database's last change, so a live write
during it is refused, and one before it needs a fresh backup first. It
copies with `rclone copy` and deletes nothing on the target; old files there
are the owner's to clear. A rename to the first drive's name mounts it beside
the library under the same name with a number, so eject it the moment the
fork ends.

**`swipe unlist` reads only what changed.** It answers a synced
playlist from the read `sync removed` or its own last run held, for up to a
week while the account lists it unchanged, and a run the ceiling or the hour
stops keeps what it read, so running it again reads only the rest. Its first
run after a week without one still reads every synced playlist (about 2,300
calls at 743 playlists, sitting 114), so run that one when the account's hour
is free (`crate doctor`'s `provider.budget` names when), and report the
`reads` figures its gate screen shows: held, read, and calls.

**A rehearsal of an account write stops at its gate.** A disposable copy
redirects the library and its state, never the streaming account, so a copy
run of a verb that writes the account (a mirror run of `crate organize`, a
mirror step) is taken to its gate, its digest read, and answered
`abort`; only the live run is applied, after its digest is compared. `sync
pair` needs no copy run: the crate-sync skill's pair step rehearses its
rekordbox half under the run its gate waits in, and its account half is no
database write. These
verbs spend more than the shipped default ceiling of 500 (sitting 111's
mirror report hit it, the live apply took 965). Phillip's config raises
`[provider] calls_per_command` to 4,500 (decided 2026-12-11) and
`calls_per_hour` to 5,000 (decided 2026-12-22), so on his Mac they run with
no flag. A `--calls` or `--calls-per-hour` given before the verb replaces the
configured value rather than adding to it, so pass one only above those.

**U29 (#29), the cutover, prepared and never performed in bulk.** METHOD's
do not touch section keeps U29 attended. Order a worker to read
`tests/test_cutover_parity.py`, the Feature Inventory it names,
`docs/cutover.md` and A5 (#178), and report one row per inventory entry: the
covering verb, the sitting whose record proves it live, and whether it is
proven. Record in `docs/cutover.md` a line for each workflow newly proven
live since the last such reading, one line per workflow and never one batch
line, naming its proving sitting, with its state written "proven live",
since a run on the live library is half of what that file's header asks of
a cutover. A state moves to "cut over" only on Phillip's word that he has
lived on that workflow, and the line that moves it quotes him and names the
sitting. List what each unproven one needs. A5 is closed: it is read as a
record and no line of it is run, and its line 9, the bare metal restore onto
a spare drive, was dropped and not proven, decided by Phillip on 2026-12-27.
Whether that meets #29's own condition is his to say. DJ_tools is not retired
until he has said so, and has said he has lived through a full cycle on
Cratekit alone. Post the summary and the decision on #29 as Progress, and
leave it open.

**What waits on Phillip or the world.** Check each such card at the start
and again before the end; run it if its condition has come true, otherwise
record why it waits and leave it open. These never start without him:
hardware he must connect, such as a real player; a step the
permission system refuses, such as the trash answer in `crate delete review`
on a removal he chose, named in the closing report as the one command he
would run; and a card waiting on a unit still open, new music, a new
purchase or a seller he has not registered.

## 5. Before the end

1. Every attended card worked has a Progress comment naming the record's
   commit, and is closed or says exactly what it waits on.
2. `.venv/bin/python scripts/board.py audit`: repair drift with `sync`, and
   report a contradiction rather than repair it. Run it on a tree level with
   `origin/main`: on a record branch, merge `origin/main` in first, since a
   contradiction naming a residual the ledger lacks is usually only the
   branch behind cloud landings.
3. `git fetch --prune`, and list each `cloud/` branch with no open pull
   request and no held card as stale, as METHOD's Sharing the board section
   says. Delete none but a plainly finished `cloud/` branch merged into
   `main`, list the rest for Phillip, and never touch a `grok/` branch.
4. rekordbox and rekordboxAgent both gone, no Cratekit job running, desktop
   control released, the volume copies folder deleted with every copy in
   it, and the throwaway audio deleted.
4a. **Every playlist made since the sitting began is listed, and every test
   one is gone.** Before the sitting's last record branch is cut, with
   rekordbox gone, from the start time STATE.md holds:

       .venv/bin/python scripts/sitting_playlists.py --since <START> --account --json > .local/attended/<DATE>-s<N>/scratch/playlists-close.json
       .venv/bin/python scripts/sitting_playlists.py --show .local/attended/<DATE>-s<N>/scratch/playlists-close.json

   It only reads. The first group is the playlists no record says a run made: a
   test's, a person's own, or one a run made and did not name, which the run
   shown as going then hints at. It never says which: the session knows what it
   and its workers made. Every test playlist in either group, a
   landing's copy of one included, is deleted with the copies shown beside it,
   on both sides, or named on an open card, as
   CLAUDE.md's rule on test playlists says; one the session did not make is
   left alone and named in the report. After a deletion run both again into a
   new file, the first adding `--earlier` with each file before it, so a copy
   that was moved or removed is still shown. Exit 1 means something under NOT
   READ was not read: put it right and run it again, and never call the list
   whole until it is. The sitting's section carries what `--show FILE --record`
   prints, which holds identifiers and no playlist name, since the repository
   is public; the closing report carries the full print.
4b. **The keychain handed to the night.** After the sitting's last account
   call, run `keychain_touch.py` with the night's interpreter while Phillip
   is still at the Mac, so a prompt the night would meet at its hour is
   answered now. The library drive stays attached and the Mac awake for a
   night a card waits on, and the closing report says so.
5. Every worker launched has exited and its report is folded in; STATE.md
   lists no order still running.
6. Bring STATE.md to its end state, its next step reading
   `none, the sitting is over`, then give Phillip one report he can
   paste into the Cratekit project chat: the sitting number and commit; the
   battery result; the playlists step 4a listed; one line per card (closed with its
   record commit, a new card filed, or left open and what it waits on); every
   decision taken under his standing instruction, one line each; the stale branches; and the
   short list only he can do (hardware, a removal of his choosing, anything
   the permission system refused), each with the one step it needs. Post a
   final macOS notification that the sitting is done.
7. **A step that logs out, restarts or quits the session's host is the sitting's last**,
   after the record, the cards, the keychain hand off, every worker exited
   and STATE.md at its end state, so nothing waits unrecorded behind it (a
   log out check is one). The closing report names it as the step Phillip
   takes after reading the report.
