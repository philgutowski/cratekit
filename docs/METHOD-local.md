# Method, local and attended

The part of the method only a session on Phillip's Mac needs, moved out of
`CLAUDE.md` and `docs/METHOD.md` by U196 so a cloud session does not read it on
every call. Nothing here was dropped on the way. A cloud
session reads `docs/METHOD.md` and the `cloud-unit` skill, and comes here only
when a card is set aside for the machine or Phillip asks for a release.

## The local board commands

A restart prompt names a board item and nothing else, because the issue is the
brief. "Take #56" is a complete instruction once `CLAUDE.md` and METHOD are
read. A local session also reads `RESTART-cratekit.md` at orientation.

**Start every session here:**

    .venv/bin/python scripts/board.py next

That prints what is ready, ranked by how much of the remaining build each unit
releases, and names the one to take. **It will name #29 and you must not take
it.** U29 is attended. METHOD's do-not-touch section says why. A cloud session
reads `board.py cloud` instead, which never offers an attended card.

**Take a unit:**

    .venv/bin/python scripts/board.py start 11

That refuses if the unit is blocked, if the working tree is dirty, or if you
are not on `main`. Otherwise it branches, marks the issue In Progress, and
prints the closing trailer to use. Cloud builders share the board and read
only a card's comments (METHOD's Sharing the board), so a local session that
takes a card which is not attended first checks with `board.py comments N`
(U1221) that it carries no live `Started` from a cloud session, then posts `Started` on it itself.

`board.py show 11` reads the brief; CLAUDE.md's board section has the rest.

**Opening rekordbox** (CLAUDE.md's standing constraints): a sync pass
lists every permission it may need in its first message and asks for the app
access in its first minutes, beside a command already running (U1215). It
opens rekordbox last, once every step that needs no screen is done, and asks
in chat whether Phillip is at the Mac before it asks for full screen control,
unless his last message is under ten minutes old (U1137, the `crate-sync` and
`rekordbox-visit` skills). A request nobody answers is recorded and never
sent again until he writes; before opening rekordbox, no
Cratekit job is running and `crate doctor` reads both backup ages under five
days; after quitting it, `rekordbox` and `rekordboxAgent` are both confirmed
gone before any verb runs. Below five days a session opens rekordbox and
mints the acknowledgment without running `crate backup run` first; at or over
five days, or with either age unknown, it runs the backup before anything
else. **The `placeholder-track` skill is the exception**, decided by Phillip on
2026-12-24: it adds silent tracks through rekordbox and runs no backup,
whatever the ages. The menu bar app backs the database up each time it sees
rekordbox quit and the files once a day from the time its Sync and night pass section
keeps (U1102), so a sitting normally finds both ages fresh and runs no
backup; its Library section says while one runs, and for an owed one what it
waits for, or why the last try failed and when the next is (U1243). **The backup acknowledgment** is one
command since U184, `crate session ack --as session`, with no gate and no run
left waiting; since U138 the verb accepts that answer with no controlling
terminal and itself refuses unless both ages are under five days. Since
U1177 the ages are read again at every live write an acknowledgment the
ages rule minted answers for, so a sitting that runs past the moment a
backup turns five days is refused `backup-acknowledgment-backup-too-old` at
its next write: run `crate backup run`, then the same command again, which
also refuses over a valid record while an age is five days or more and
leaves that record as it is. Until the installed copy carries U184, use the
gate; until it carries U138, run it under `script -q /dev/null`. Answer as
`session` either way.

**A rehearsal is read off the gate, not assumed** (U1092, decided by Phillip
on 2026-12-09): a landing's gate says in `rehearsal requirement` whether its
plan needs one, and a `skipped` verdict (a plan that only adds, its verb
proven by an equal rehearsal of today's code) is answered as `session` with no
copy, recorded in the sitting record as skipped with its reason. A
`rehearsal-required` refusal names why: rehearse with the verb's own
`--rehearse`, then answer the gate again. `sync twins` and the pass's owned
hearts alone read the same lines (U1093), and `favorites add` (U1094).
`playlist add` reads them too, with the one exemption (U1142, decided by
Phillip on 2026-12-17): its plan that only adds, at or under
`gates.rehearsal_threshold`, reads `skipped` before its first rehearsed apply
and after its write code changes, so a small add by hand is answered with no
copy. `sync removed` and `adopt move` read the same lines and are always
rehearsed (U1178): run `crate --run RUN sync removed --rehearse` under the run
its gate showed, or `crate adopt move --rehearse`, before answering. `favorites
refresh` and `backfill` read the same lines, `--rehearse --if-required`
rehearsing only when the rule asks, and `favorites split` and `order` are
always rehearsed (U1193), each by its own `--rehearse`. So are `tag rows`, `tag
suggest`, `tag set` (U1179) and `tag energy` (U1244): run `crate --run RUN tag set GENRE --row ID
--rehearse`, the verb with its own flags under the run its gate showed, before
answering. It writes the rows on a copy and no music file. `tag campaign`
(U1195) takes the same step with its own answers and flags, and its rehearsal
lists the rows that follow a retagged file, and the files of rows changed by
hand, as planned and not rehearsed: read those rows and files after the apply,
since its report counts the rows and names only the ones it left. So are `repair
numbers`, `repair rows` and `repair link`, by their own `--rehearse`, and
`metadata mytags-vocals`, `inbox refill` and `intake inspiration` read
`skipped` or are rehearsed by theirs (U1180). So are
`organize`'s rekordbox side, `intake shelve`, `route inbox` and `route pending`
(U1194), each by the same command with `--rehearse`: `route pending` asks
nothing and refuses instead, a shelve's folder renames and the organize steps
named `not written by a rehearsal` are what the live run does first, and
`intake file` reads `skipped` when it only adds. A verb not
yet on the rule is rehearsed every time, as CLAUDE.md says.

**The two recoveries are exempt from that refusal on purpose** (U1196):
`restore run` and `rebuild` are never refused for want of a rehearsal, and a
sitting still walks them first. The restore's gate names its own `--dry-run`
command under `dry run`, and a rebuild is run on a disposable copy by hand.

**What the phone app applied on its own** (U994): with `swipe.auto_apply` on,
`crate swipe serve` runs `crate swipe apply --unattended` once the answers a
phone sends stop coming for a minute (U1229), and the menu bar app runs the same run through `crate swipe serve
--apply-waiting` when rekordbox quits (U1012), each answering its gate as `app`. A sitting reads it before opening
rekordbox: `crate swipe verdicts --state applied` lists each answer applied,
its `applied_by` naming the run, the actor (`app` for the service or the menu bar app) and the
time; `crate swipe verdicts --state waiting` gives each waiting answer's
`waits`, the reason the last unattended run waited, a plan that would remove more
than `swipe.auto_apply_max_removals` (50) among them, which stays at its gate
for a person (U1235); `crate run show RUN`
reads that run's gate, `recorded by app`. A removal is undone as one a person
approved: `crate restore list` names its session, and `crate restore run`
takes that session back.

## The board stays true on its own

End the merge commit with the trailer `board.py start` printed, `Closes #11`;
`.github/workflows/board.yml` then relabels what it released, and labels and
cards are never edited by hand (CLAUDE.md).

**Before ending a session:**

    .venv/bin/python scripts/board.py audit

- **Exit 1, drift.** A derived value fell out of date. `board.py sync` repairs
  it.
- **Exit 2, contradiction.** A unit's issue is closed while a register still
  owes it a module, so the board says work landed that the repository says did
  not. Two registers are read: `tests/_pending.py`, and the `planned_in`
  markers on the verb registry. `sync` deliberately will not touch these,
  because repairing them automatically means picking one source of truth to
  overwrite, which is how the wrong one wins silently. Either reopen the issue
  or clear the register entry.

Run the audit even when you changed nothing.

**Before writing a merge commit that closes a unit:**

    .venv/bin/python scripts/board.py closing --since main

Exit 2 means the trailer you are about to write closes a unit that a register
still owes a module. That is the same comparison `audit` makes, asked before the
close instead of after it, and it is the last moment it is cheap: once the close
has cascaded, `sync` will not repair it. It is network-free, so it works with no
token. It runs in CI on every push and in a `commit-msg` hook if you installed
that hook type, and it is here as well because the hook is absent from a fresh
clone (R1) and CI answers after the push rather than before it.

## The order

`board.py next` orders the queue; the issue is the brief. The order of
2026-09-07, Phase G (U67 onward, from the parity audit of 2026-09-18) and
`docs/ideation/2026-09-18-parity-to-feature-complete.md` are history, read
for reasoning, never for instruction. **#29, U29, stays attended and is never
a session's to take.** METHOD's do-not-touch section says why.

## Relay, retired 2026-10-27

Native Relay, the feeder, the watcher, the fable builder and `/board-up` ran
METHOD's pipeline on Phillip's machine from 2026-09-07 to 2026-10-27. They
are abandoned, decided by Phillip on 2026-10-27, and METHOD's cloud lane
replaces them. Their manifests and run state live outside this repository and
are not read. What they taught stays in `docs/solutions/` and in METHOD's driver
rules, and `docs/history/` has how they ran.

## Releases, decided by U159 on 2026-10-28

**People install tagged releases, never raw `main`.** A release is cut when
Phillip asks, in any session, by the `release` skill in the repository's
Claude Code skills directory: `scripts/release.py plan` lists the pull
requests (and, before U158, the merges) since the last `vX.Y.Z` tag, read
over the whole range and not only its first parent line, so a landing behind
a local `Merge branch 'main' of ...` is counted (U215), and proposes a
semantic version bump with a reason for each; the session judges
it; `scripts/release.py cut --bump <kind>` refuses off a clean `main` equal
to `origin/main`, without a clean battery on that commit, or with no README
install line naming a tag, then writes the version into three files together,
`pyproject.toml`, `src/cratekit/__init__.py` and the README's install lines
(U1182), reads all three back, commits `release: vX.Y.Z`, tags it, pushes `main` and the tag, and publishes the
GitHub release with its notes. The release commit is the one commit that
reaches `main` without a pull request, because it carries nothing but the
version. `crate doctor`'s `install.release` check tells an installed copy
when a newer release exists and prints the pipx command that upgrades it,
keeping its extras. No package index, no automatic upgrade, no cadence.
**The cut runs on the Mac or in the release workflow**, never in a cloud
container, whose proxy refuses tag pushes and the releases API. On the Mac it
runs with `--mac-battery`, and the green cut writes the standing battery's
line (below). `.github/workflows/release.yml` (U1181), dispatched by hand and
by nothing else, runs the nightly battery on a GitHub macOS runner and, only
when it is green and its `cut` input is true, `release.py cut --expect SHA
--battery-line FILE`, which also refuses when `main` moved since the bump was
judged. Its default is a dry run that publishes nothing. A session dispatches
a cut only when Phillip asked for that release in his own words, on the
decisions page or a card; the `release` skill has the command.

## Local attended work, decided 2026-10-28

**Work only Phillip's Mac can do is an attended card**, titled `A<N>:` and
labelled `attended`, so the cloud never offers it. `board.py local` lists
them, ready first, and a local Claude Code session shows that list when it
starts. **Each carries a `**Needs:**` line** under its `**Depends on:**` line
(U1185), what the sitting must have at hand from `account` (the streaming
account or a shop, signed in), `database` (the live rekordbox database, so
both backups under five days and rekordbox confirmed gone), `rekordbox`
(rekordbox opened and driven by desktop control), `phone` (a paired phone in
hand) and `hands` (a person's ear, choice or physical act no stand in
replaces), or `none` for the Mac alone; `board.py local` groups the ready
cards by it, those needing neither rekordbox nor the database first, a card
with no line or an unknown word last under `Needs not stated`, and shows each
waiting card's needs, so a short sitting without rekordbox or the phone knows
what it can close. A cloud worker files one card per live check its landing
owes, rather than leaving it in a comment. A whole attended sitting, every
open attended card at once with worker sessions the orchestrator launches
itself, runs by the project's `attended-orchestrator` skill (U316), which
closes each card by the steps below.

**How a local session takes one without colliding with the cloud**, which
writes `main` at any hour:

1. Start from a fresh `main`: `git checkout main && git pull --ff-only`.
2. **A run and its record** (most attended cards): do the run and write the
   record (`docs/cutover.md` or the card's own file). Records reach `main`
   by a record branch and its pull request, merged by the session once its
   checks pass, as sittings 112 and 113 did, matching Phillip's rule of a
   pull request per change: the branch is cut from a fresh `main`, takes the
   sitting's records, merges `origin/main` in when it moved (a merge, never
   a rebase or a force), and is merged as a merge commit; a card's Progress
   comment and its close follow that merge. Records are append only and per sitting, so
   a merge of them is clean.
3. **A run that shows code must change:** do not fix it locally. File a card
   with the `file-card` skill, carrying what the run showed, and let the cloud
   build it. Only a card that cannot be built without the machine is built
   locally, on a branch from `board.py start N` and merged after the battery,
   between cloud landings: check `board.py cloud` shows no held card touching
   the same files, merge `origin/main` in again just before the merge, and
   run the battery once more if it moved.
4. Close the card with a comment naming the record's commit.
5. Before the session ends, list every playlist made since it began, so none
   made for a test is left behind unsaid (U1241):
   `.venv/bin/python scripts/sitting_playlists.py --since <START> --account`,
   with rekordbox closed. It only reads, it lists first the ones no session
   record says a run made, and it never says whose one is. CLAUDE.md's rule on
   test playlists says what goes; the `attended-orchestrator` skill's step 4a
   is how a whole sitting runs it and what its record carries.

**The standing macOS battery, decided by Phillip on 2026-11-24.** The cloud
runs on Linux, so the tests bound to the machine (METHOD's battery on
Linux) run only here. That debt belongs to `main`, not to a unit, and one
green run settles every merge before the commit it ran on. It is run on a fresh `main` at the start of
every attended sitting, at every local build before its merge, and by every
release cut on the Mac (`--mac-battery`), and recorded in `docs/cutover.md` as one line
in this form, so the next session finds the last one with a grep:

    macOS battery green at <full sha>: N passed, N skipped, ruff and scan clean

A release cut by the workflow (U1181) leaves its line in that run's summary
and job log, on the commit before the release commit, and the next local
session records it in `docs/cutover.md` with the words "by the release
workflow" after it. It is a runner's line, so like a green nightly one (below)
it does not settle the standing battery, which is still run.

Before it runs, the venv is reinstalled with `.venv/bin/pip install -e
'.[dev]'` whenever `pyproject.toml` moved since the venv was built, so it holds
the SQLAlchemy minor and the rapidfuzz major every battery measures (U1174);
`crate doctor`'s `install.dependency_versions` row reads ok when it does.

A failure is not recorded as green: the line reads `red` and names each
failing test id, and each failure is a card by the `file-card` skill. No
attended card is ever filed for the battery itself (the `cloud-unit` skill's
rules for filing attended cards). A card still open from before this rule
whose only owed step is the battery is closed against the line that covers
its merge; one with a live step keeps the live step only.

**The nightly macOS run** (`.github/workflows/macos-battery.yml`, U1005)
runs the same three commands on a GitHub macOS runner against `main` every
night, and on demand from its Actions page, with ffmpeg and rclone
installed, and writes the line above into its job log, its run summary and its
`macos-battery-<sha>` artifact. It installs the dev and analysis extras
(U1175), so the analysis tests the Mac runs run there too. After the verdict
its line names the failing ids new since the run before and those gone since
it, read from the ids each run keeps in an Actions cache entry, or says that
no earlier run's ids were found, which is no comparison and never nothing
new. It runs in two parts at once (U1222), and the line is its last job's, over
both: a part cut off or missing reads `suite missing` and red. It settles the
rest of what a clean macOS settles. It cannot settle what reads this Mac (the
timing calibration's magnitude, which a runner refuses to size a threshold from
while its test proves the file's shape there, the library volume, the live
account, rekordbox, the keychain). Since U1175 a green line means a clean macOS
passed the whole battery, analysis included; a red one is read by its new ids
first, each against the ledger, never filed whole. A sitting reads its last
verdict on the Actions page and runs the standing battery for what it leaves.
Whether a green nightly verdict stands in for the standing battery on a merge
is Phillip's call at the next sitting; until then the standing battery is still
run.

