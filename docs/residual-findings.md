# Residual findings

Findings that are accepted but not yet fixed. The Definition of Done requires
this file to be current before each merge, so a known problem is a recorded
decision rather than something a future reader has to rediscover.

Each entry says what was found, why it was not fixed here, and what closes it.

The older findings are archived by number range in `docs/ledger/`, every entry
byte for byte as filed, and `board.py residuals --search WORDS` searches them
all. An amendment to an archived entry is made in its archive file.

---

## R-2603. counter_at_commit counts another live handle's buffer entries, which commit_guarded now sets aside, so a removal's read back would report a stamp above the counter

**Found:** at the review of #1455, U1098, round two, 2026-12-10.

**The mechanism.** `rb_removal.counter_at_commit` predicts the local update count as the count now plus the length of the binding's whole buffer. Since U1098, `commit_guarded` commits inside `registry_buffer_kept(closing=db.session)`, which sets another live handle's entries aside, so the binding's autoincrement no longer counts them. `rb_positions._stamp`, reached through `close_gaps`, reads the same count. A held entry from another handle therefore makes the prediction one or more above what the commit counts. The docstring's "the count now plus the buffer's length" no longer describes what the commit does.

**Measured cost.** Driven with a second handle on a copy holding a flushed `ColorID` while `CollectionRemoval.prepare(...).commit()` ran on the live handle: `read_back()` said "localUpdateCount reads 280 after the commit, and the renumbered rows were stamped 281", so a removal that landed is told as one that did not verify. That shape was not reached through a verb: the review spied on `commit_guarded` and `counter_at_commit` across 24 write path suites, 1056 calls, and none had another live session's entry in the buffer.

**Closes when:** `counter_at_commit` counts only the entries no other live session holds (`_held_by_another(entry, db.session)` false), as the commit does, with a test of a second handle's held entry beside a removal. Ledger only: left at the two fix round cap, since no verb reaches it.

---

## R-2604. setbuild --from-sets reads only the sets set79's track page renders, never the ones its script loads later

**Found:** at the review of #1458, U1100, 2026-12-10.

**The mechanism.** set79's track page carries its sets list as `#sets-list` with `data-ssr-count` and `data-total`, and its script loads the rows past the rendered ones from a track appearances address, fifty at a time. `set79.set_rows` reads the rendered `div.set-row` rows only and never compares their count with `data-total`, so a track with more sets than the page renders is read as holding only the rendered ones, with no failure and no warning.

**Measured cost.** Driven at the review on the recorded live page with `data-total` raised to 120: eight sets, nothing said. The recorded page renders all eight of its eight sets, so whether a live page ever renders fewer than it holds, and how many, is unmeasured; the appearances address's answer was never recorded, so a reader for it cannot be built from the cloud.

**Closes when:** an attended run records a track page whose `data-total` exceeds its rendered rows, and the appearances answer for it, and the reader follows it or names the shortfall in the report.

---

## R-2605. A session whose recorded snapshot store is itself gone names the store as its capture

**Found:** at the review of #1462, U1101, 2026-12-10.

**The mechanism.** `restore.capture_root_of` returns the recorded path's parent when that parent is not a directory, so a session recorded under a store that no longer exists at that path (a library whose root moved) is reported as "the capture <store> is gone", naming the store rather than the capture.

**Measured cost.** Driven at review round two with a recorded `.../elsewhere/snapshots/stamp-x`: the message named `.../elsewhere/snapshots`. A misleading path in a refusal; nothing is lost. The producer, a volume remounted under another name, was not driven.

**Closes when:** a gone capture is named by the recorded path whenever no directory along it holds a manifest. Ledger only.

---

## R-2606. A snapshot prune that fails part way reports nothing of what it had already deleted

**Found:** at the review of #1462, U1101, 2026-12-10.

**The mechanism.** `restore_retention.prune` deletes the plan's captures one `shutil.rmtree` at a time and raises on the first that fails. `crate restore prune` lets that raise reach the command line, so a run that deleted three captures and failed on the fourth ends `internal-error` with empty data, and `rmtree` can leave the failing capture half deleted. If the half deleted capture has lost its `.db`, retention no longer lists it, so doctor's `restore.snapshots` no longer counts it.

**Measured cost.** Driven by review round one: an `EIO` on the second `rmtree` gave `internal-error`, `report-defect` and `data {}`, with the first capture already gone. The report says nothing false, only less than happened. The half deleted folder is read from the code, not driven.

**Closes when:** `prune` returns what it removed alongside the failure (or renames each capture aside before deleting it), and the verb reports both. Ledger only: no row or file is lost that the prune was not asked to delete.

---

## R-2607. A restore waiting at its gate does not protect the capture it offered from a prune

**Found:** at the review of #1462, U1101, 2026-12-10.

**The mechanism.** `crate restore run SESSION_ID` asks its question before it opens a session, so while the answer is pending nothing in the session log or the reconciliation latches names the capture it offered. A clean write in that window prunes the store after it closes (`session.assert_gates`, then `restore_retention.prune_after_write`), and `crate restore prune` lists it, so a capture past the newest five and older than thirty days can go before the person answers.

**Measured cost.** Driven at review round two: a session's capture aged sixty days with five newer, `crate restore run` left at its gate, then a clean write, printed the capture gone; the gated prune listed it too. The person approving is then told the capture is gone. It needs a write run while a restore waits, which already makes the restore's plan stale, and the capture is one the decided rule drops.

**Closes when:** a restore's pending offer protects the capture it names (a pin the provider reads), or the restore re-reads its plan and says the capture was pruned since it was offered. Ledger only.

---

## R-2608. Rehearsal files already mirrored stay on the remote after the backup starts leaving them out

**Found:** at the review of #1462, U1101, 2026-12-10.

**The mechanism.** U1101 adds the library's rehearsal areas to the mirror's excludes. The mirror's sync passes no `--delete-excluded`, so by rclone's documented behaviour a file already on the remote under an excluded path is neither updated nor removed, and `restore bare-metal` would pull it back. Separately, the exclude set is part of the backup record, so the first backup after this lands is a full check (`manifest_mismatch` reads "kept for another exclude set").

**Measured cost.** The full check was driven at the review. The rclone behaviour was not, since no rclone runs in the container. The cost is about 2.7 GB of scratch kept on the remote, and a first backup after landing that is slower than the card's timing comparison assumes.

**Closes when:** a one off `rclone delete` of the rehearsal folder on the mirror at an attended sitting, or a mirror run with `--delete-excluded` scoped to it, and the attended timing is read from the second backup after landing. Ledger only.

---

## R-2609. An account set playlist the ledger never recorded, whose rekordbox twin took a number in the run that refused its retitle, is held by every rerun

**Found:** at the review of #1466, U1105, 2026-12-10.

**The mechanism.** `crate playlist redate --account` renames a set's rekordbox playlists to `<new> 2` when `<new>` is already held, and the account copy the ledger never recorded is recorded under its old name, then retitled to match. If the account refuses that retitle, the rerun reads the set through its ledger record and finds the new name held as both `<new>` and `<new> 2`. Under R-2598's rule, which never guesses, the copy is listed `referenced` and left for good. The failure message still says a rerun finishes it. This is the class of R-2598, reached from U1105's found playlists.

**Measured cost.** Driven at round one with a fake account (probe B): the rerun ends `no_op` and lists the copy as held, "its new name is held under several numbers (1, 2)". It is named, not hidden. A person retitles it by hand.

Beside it, round two measured one extra `playlist.redate.approve` gate when a set whose only holder is a job is rerun after a refused retitle, since the rerun's ledger item moves the job through the rekordbox half, as U1097's recorded path does.

**Closes when:** the found playlist's record carries the number the plan chose, and the job it moves, so a rerun reads them rather than guessing. Ledger only: it closes at a person's hand and is listed, never silent.

---

## R-2610. A set playlist on the account ending in a zero padded month, a form Cratekit never wrote, is listed and left by playlist redate, so A266's account step cannot reach it

**Found:** at the build of #1466, U1105, 2026-12-10.

**The mechanism.** `batch_name.old_set_form` reads only the month form Cratekit wrote (`5-26`). The card names two account playlists that end `05-26` and `06-26`. U1105 lists any set folder playlist in that near form as `elsewhere`, "a form Cratekit never wrote", and leaves it. The question is on the card, and its recommended option was taken: the reader stays exact.

**Measured cost.** Two account playlists keep the old form, by the card's own list. A person renames them by hand. Nothing is renamed that Cratekit cannot prove it wrote.

**Closes when:** Phillip answers the card's question. If he picks the second option, the account half reads a zero padded month as Cratekit's form. Ledger only: listed, never silent, and a wording of scope.

---

## R-2611. A tag write equal to a value an MP3 holds only in its ID3v1 trailer is a no op, so the ID3v2 tag never gets the field

**Found:** at the review of #1464, U1103, 2026-12-10.

**The mechanism.** `core.tags._rewrite` compares the tag values mutagen reads before and after the edit and saves only when they differ (U1103). On an MP3 whose ID3v2 tag lacks a field that its ID3v1 trailer carries, mutagen merges the v1 value into what it reads, so a write of that same value compares equal and nothing is saved: the v2 tag stays without the field. Before U1103 the save wrote it into v2.

**Measured cost.** Driven on fixtures: a v1 only MP3 given `title` "Hello" kept no ID3v2; an MP3 with v2 lacking TCON and a v1 genre "House" given genre "House" kept no TCON. Whether rekordbox reads a v1 genre or title was not measured, and no verb that writes a value equal to a v1 only one was driven.

**Closes when:** the comparison reads the ID3v2 frames alone (mutagen's v1 merge left out), or a test shows rekordbox reads the v1 value. Ledger only.

---

## R-2612. crate tag folder and the fallback fetch still save one file more than once in one verb

**Found:** at the review of #1464, U1103, 2026-12-10.

**The mechanism.** U1103 made a set and a clear on one file one save (`write_tags(..., clear=...)`, used by mirror edits and the restore's tag put back), but `crate tag folder` still saves a FLAC up to three times (art repair, genre, cover art) and the fallback fetch twice (strip, then write), each logged as its own row.

**Measured cost.** Driven by the review on fixtures. A backup sends the final file once whatever the number of saves before it, so the cost is local disk writes and extra rows in `crate report tag-writes`, which name the verb correctly; no backup bytes.

**Closes when:** each verb gathers its edits on one open handle and saves once, or the sitting level queue proposed on #1464 lands. Ledger only.

---

## R-2613. The tag write log's age out drops a torn line, so the report's unreadable count goes back to zero

**Found:** at the review of #1464, U1103, 2026-12-10.

**The mechanism.** When the oldest row of `tag_writes.jsonl` is past retention, the next append rewrites the log from the rows that parse (`core.tag_write_log._append`), so a torn line is dropped with the expired rows and `crate report tag-writes` stops reporting it as unreadable.

**Measured cost.** Driven by the review on a seeded log: one append took the unreadable count from 1 to 0. A crash mid append was not driven. The writes the torn line held were already uncounted, so the report understates the same writes before and after; it loses only the warning.

**Closes when:** age out keeps unparsable lines newer than the cutoff by position, or counts what it dropped. Ledger only.

---

## R-2614. The no op comparison's MP4 data format and an equal write's ID3v2.3 version are held by no test

**Found:** at the review of #1464, U1103, 2026-12-10.

**The mechanism.** `core.tags._stored` compares an MP4 freeform atom by its bytes and its declared data format; dropping the format from the comparison kills no test, since no writer changes the format alone. And an equal write no longer saves, so an ID3v2.3 MP3 is no longer upgraded to v2.4 by a write that changes nothing.

**Measured cost.** None found: the review read every tag write caller under `src` and found none that relies on a save to upgrade the version, and no writer sets a format the atom did not have.

**Closes when:** a test pins the format half of the comparison, or the half is removed as unreachable. Ledger only.

---

## R-2615. One file reached through a symlinked folder or another Unicode form of its name is two files in crate report tag-writes

**Found:** at the review of #1464, U1103, 2026-12-10.

**The mechanism.** The tag write log keys a row on `os.path.abspath` of the path the writer was given, which joins a relative and an absolute spelling but neither resolves a symlinked folder nor folds NFC against NFD names, so `crate report tag-writes` counts such a file twice and its bytes twice, and a file rewritten by two verbs through two spellings is not flagged as rewritten by several verbs.

**Measured cost.** Driven by the review on a seeded pair: 4 rows and 4000 bytes for 2 files. No verb was driven passing two spellings of one file, so reachability is unmeasured; the report overstates, never understates.

**Closes when:** rows key on the resolved, NFC folded path, or the report folds them. Ledger only.

---

## R-2616. A backup driver killed outright leaves a running job that holds every later backup the app starts, and the quit apply

**Found:** at the review of #1463, U1102, 2026-12-10.

**The mechanism.** A backup job whose driver dies by SIGKILL (power loss, a
forced restart, a crash) stays `running` in the queue, and `crate status`'s
glance lists it in `jobs_running` because the glance does not reconcile a dead
driver. `crate backup run --only database` then reports that job as already
queued, the app's `BackupAvailability` reads `Backing up...`, and `SwipeWatch`
holds the quit apply behind the job. SIGTERM to the process group ends the job
`cancelled`, so only an outright kill produces it.

**Measured cost.** Driven at the review: the job forked, killed mid copy, the
glance and both `--only` asks read as above. The app's own backups and the quit
apply wait until a person runs `crate job resume` or `crate job cancel` in the
terminal. Pre-existing for Back up now; U1102 makes the producer more frequent
by starting backups with nobody at the Mac.

**Closes when:** the glance reconciles a running job whose driver is gone, as
`crate backup run --job` already does. Ledger only: it closes at a terminal
with one command and nothing is lost.

---

## R-2617. A snapshot marker uploaded in the moment the watch stops it is said to be unwritten

**Found:** at the review of #1463, U1102, 2026-12-10.

**The mechanism.** `run_watched` in `src/cratekit/modules/tools/backup_watch.py`
reports -15 for a command it stopped that exited zero, so `run_backup` reads the
identity marker as not written and the refusal says the copy is not marked and
a restore does not pull it unless named. If `rclone touch` finished writing the
marker in the stop window, the marker is on the remote and the default restore
walk does pull that snapshot, whose database is whole (the fingerprint is asked
before the marker).

**Measured cost.** Driven at review round two with a stand in command that
writes its file and exits zero on SIGTERM. Reachability with real rclone is
unmeasured: the touch must complete inside the stop. A person is told a
restore will not pull a snapshot it would pull, and that snapshot is sound.

**Closes when:** a stopped command that exited zero keeps its own code, or the
refusal says the marker's state is unknown when the marker command was the one
stopped. Ledger only: a wording over a sound snapshot.

---

## R-2618. When one of the app's portions backs up and the next is refused, Library says only the refusal

**Found:** at the review of #1463, U1102, 2026-12-10.

**The mechanism.** `BackupController.start(portions:)` in
`app/Sources/CrateEngine/BackupRun.swift` runs every owed portion and ends on
the first that was not backed up, so the lines of a portion that did back up
are dropped from its ending. The files portion also runs right after a
database portion refused because rekordbox opened, which the verb allows since
only the database portion needs rekordbox closed.

**Measured cost.** Read off the App workflow's green
`testAPortionRefusedStillRunsTheRestAndSaysTheRefusal`. Library says `Not backed
up: ...` while the backup age line, read again from status when the run ends,
shows the portion that did back up as fresh. Nothing is lost or misstated about
the library.

**Closes when:** the ending carries both, the ages backed up and the refusal.
Ledger only: a wording.

---

## R-2619. crate backup run --only reports an open job for the other portion as the backup asked for

**Found:** at the review of #1463, U1102, 2026-12-10.

**The mechanism.** `_open_twin` in `src/cratekit/backup/cli.py` compares the
verb, the library, the rehearsal flag and the destinations, not `--only`. Asking
`--only files` while a `--only database` job is open returns the database job
with `backup-already-queued`, and no files job is filed.

**Measured cost.** Driven at the review from the terminal. The menu bar app runs
its portions one after the other, so it cannot reach it. A person is shown a
job that backs up the other portion, and the warning does not say so; resuming
it and asking again backs up what was asked.

**Closes when:** the twin rule says the portion differs, or treats jobs for two
different portions as not twins. Ledger only: a wording and a terminal path.

---

## R-2620. A database copy stopped before its marker leaves an unmarked dated folder no rotation ever deletes

**Found:** at the review of #1463, U1102, 2026-12-10.

**The mechanism.** The rotation deletes only snapshots whose one marker names
this library, so the dated folder a stopped copy leaves before its marker is
kept for ever, by the automatic rotation and by `crate backup prune` alike, and
nothing deletes on a stop by design. A restore's default walk reads the newest
`NEWEST_WALK` (8) snapshots for a marked one.

**Measured cost.** Not driven against a real remote: whether a killed `rclone
copy` leaves a folder at all depends on the backend. Remote space per stop, and
eight stopped copies in a row with no completed one between would make a
default restore refuse and ask for a named snapshot.

**Closes when:** the prune verb also offers unmarked folders older than thirty
days at its gate, or a stopped copy's folder is recorded by the run that made it
so the next completed backup can remove it. Ledger only.

---

## R-2621. The node change check's refusal says changed for track rows added or gone and sorts their keys as text, and two other writers name no row at all

**Found:** at the review of #1465, U1104, 2026-12-10.

**The mechanism.** `rb_nodes.node_change_violations` lists the track rows a
node change touched as "N djmdContent row(s) changed", whether a row changed,
was added or is gone, and sorts their keys as text, so row 10 reads before
row 2. `favorites/spine.py` and `intake/redate.py` name no row. U1104 gave
the twins check the count, the wording and the numeric order; the siblings
keep the old shape.

**Measured cost.** Wording only: driven with row 1 gone and rows 2 to 13
added, the node change check said "13 djmdContent row(s) changed ... 1, 10,
11, 12, 13, 2, 3, 4, 5, 6". Every such refusal rolls back with nothing
written.

**Closes when:** the siblings share the twins check's wording and order.
Ledger only.

---

## R-2622. Five other writers take their reading before after reads that flush on SQLAlchemy 2.1, so their own SQL check misses work already pending on the handle

**Found:** at the build of #1465, U1104, 2026-12-10.

**The mechanism.** U1104 moved the `sync twins` write's reading before to the
start of the write, with the automatic flush suspended. The same shape stands
in `sync/pair_reverse.py`, `favorites/split.py`, `favorites/order.py`,
`intake/redate.py` and `intake/rotate.py`: each reads `node_tables` after a
recheck, the gates and the capture, whose textual reads flush the session on
SQLAlchemy 2.1, so a change pending on the handle before the write would sit
in both readings and the writer's own comparison would not see it. The
guarded commit's whitelist and, where the handle is marked, the adds only
check still refuse it.

**Measured cost.** Not driven, so the reachability is unmeasured: no producer
of work pending on the handle before one of these writes was driven, and
their callers were not read for one. A defence in depth gap, and the Mac's
full battery read the five writers' suites green on 2.0.

**Closes when:** each takes its reading before first under `no_autoflush`,
with a test forcing a flush in its recheck. Ledger only.

**Closed 2026-12-22, U1174 (issue #1689).** All five take `node_tables` first
inside `db.session.no_autoflush`, before the recheck, the gates and the
capture, the split for both its commits, each with a test that leaves a rename
pending on the handle and forces a flush in its recheck, refused by the
writer's own check; each test fails on the old order.

---

## R-2623. The twins refusal tests find row 1 in the message by substring, so a refusal naming the wrong rows or too many would still pass

**Found:** at the review of #1465, U1104, 2026-12-10.

**The mechanism.** `_refused_by_the_twins_check` in
`tests/test_sync_twins.py` asserts that `ROW_ONE_CHANGED`, which ends in
"touches no track: 1", is in the refusal's message. A message naming row 12
alone, or rows 1 to 11, contains it too.

**Measured cost.** Maintainer facing: driven with `addition_violations` on
row 12 alone and on rows 1 to 11, both messages carry the substring. No
producer outside a test mutant.

**Closes when:** the check matches the violation line whole. Ledger only.

---

## R-2624. SQLAlchemy is not pinned, so the Mac and the cloud container run different minor versions and the Linux battery does not measure the Mac's library

**Found:** at the build of #1465, U1104, 2026-12-10.

**The mechanism.** `pyproject.toml` pins `pyrekordbox==0.4.4` and leaves
SQLAlchemy to it, so a venv takes whatever SQLAlchemy 2 resolves when it is
built: 2.0.51 on the Mac, 2.1.10 in the container. 2.1 flushes the session on
a textual read and 2.0 does not, which is what U1104 found behind four tests
that read differently on each.

**Measured cost.** Maintainer facing: a refusal's order read green on Linux
and red on the Mac and stopped a release cut. A DJ installing fresh gets 2.1.

**Closes when:** a decision on pinning SQLAlchemy to one minor version, or a
CI job on the other, so both are measured. Ledger only.

**Closed 2026-12-22, U1174 (issue #1689).** `pyproject.toml` declares
`SQLAlchemy>=2.1.10,<2.2`, the minor the container and the nightly runner
measure, and `crate doctor`'s `install.dependency_versions` row names a venv
outside it or installed before it, as a note. The Mac moves to 2.1 at its next
reinstall, which the standing battery then measures.

---

## R-2625. A landing dismissed from the menu's Older approvals, or refused before its answer was recorded and then answered elsewhere, is said imprecisely by the sync's ending

**Found:** at the review of #1473, U1106, 2026-12-10.

**The mechanism.** The sync's ending learns of the app's own answers only
through the approval window's `GateSession` (U1106). A Dismiss of an old
landing from the menu's Older approvals goes through `GateDismissal` instead,
so the next status reading says the landing was answered elsewhere, not
dismissed. And an answer the engine refuses before it records the decision
(the gate still listed) is remembered as refused, so if the same landing is
then answered from a terminal, the ending says it was refused in the app.

**Measured cost.** Not driven. Both are a sentence less precise than it could
be; neither says a gate waits that does not, and Details names the run.

**Closes when:** the Older approvals' Dismiss hands its result to the sync
model as the approval window does, and a refusal is remembered only when the
next reading shows its gate gone. Ledger only: wording, no wrong state.

---

## R-2626. The night pass's next line offers the approval window for a pair run answered in part even when it has no gate open

**Found:** at the review of #1474, U1107, 2026-12-10.

**The mechanism.** `sync_night.py`'s nothing new `next` line says to answer the pair run or Approve it in the menu bar app's approval window for any `pair_run`, never reading `summary["pairs"]["openable"]`, which U1107 added. For a run answered in part with no gate open, which no approval window lists, it repeats the sentence U1107 removed from the app.

**Measured cost.** Not reached: the review drove four candidates through the real `sync pair` verb (the plan moved after the rekordbox answer alone, both gates answered, the account gate still open, the list moved with the hold kept) and none produces a run answered in part with no gate open; U1107's own test builds that record by hand. The app and `summary["pairs"]["message"]` say it right.

**Closes when:** the night line reads `openable` and, for a run with none open, names `clears` instead of the approval window. Ledger only: no producer was found.

---

## R-2627. A pair run is read as settled when every pair gate it reached is answered, not both of its gates

**Found:** at the review of #1474, U1107, 2026-12-10.

**The mechanism.** `sync_pair_step.kind_of` calls a run settled when every pair gate it reached (offered, screened, answered or held open) holds an answer and one binds a moved offer. The brief says every gate. The review drove the real verb to the case: the rekordbox gate answered, then the plan moved before the account gate was reached. Such a run is now planned past under a new run instead of left, and its parametrized test name, `every_gate_answered`, overclaims for that case.

**Measured cost.** None found: the run's only answer binds a plan its next resume refuses as stale, so leaving it would block the pair step as sitting 125's run did; the pass names it with the command that clears it and writes nothing to it.

**Closes when:** the brief's wording or the test's name says the gates a run reached. Ledger only, a wording finding.

---

## R-2628. A repair rows test needs its temp file's inode above two million, so it fails wherever the filesystem numbers lower

**Found:** at the final battery of #1475, U1108, 2026-12-11.

**The mechanism.** `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random` writes a file under the test's temporary folder and gives its row that file's own inode as the file id, expecting it past the plan's bound of 2,000,000. Whether it is past the bound is the filesystem's numbering, not the test's: once this cloud container's temporary folders numbered new files near 713,000, the plan counted the row within the bound (`within_bound` 3, `matched` 0) and the test failed. It passed at the same code earlier in the same session.

**Measured cost.** Driven: the test fails alone three times at U1108's head and at the base commit `23c6252db` in a fresh worktree, and a new file in `/tmp`, the home folder, `/var/tmp` and the scratch folder each got an inode between 640,000 and 713,000. Maintainer facing: a cloud battery reads it as newly failing on a branch that did not touch it. APFS numbers files far higher, so the Mac is not expected to see it.

**Closes when:** the test builds an inode past the bound it is about, or a bound below the inode it was given, rather than relying on the filesystem. Ledger only.

**Closed 2026-12-22, U1173 (issue #1688).** The above the bound test no longer reads the allocator: the inode the plan reads for its file is given through the stat seam `row_defaults._file_inode` reads by, above the bound by construction, with the real file's device and mode, and every other path still meets the real `os.stat`. The real bound test asserts the device, the filesystem and the untouched state directory everywhere, and a fresh inode above an older one only where the filesystem reads `apfs`. Both pass on disk and under `--temp memory`, and the test left `ON_DISK` in `scripts/cloud_battery.py`.

---

## R-2629. Six backup CLI tests still read the machine's rclone rather than the file's stand in

**Found:** at the review of #1475, U1108, 2026-12-10.

**The mechanism.** Six tests in `tests/test_backup_cli.py` plan a backup with no rclone fixture, so they pass where rclone resolves (the Mac, by Homebrew) and fail with "rclone was not found" where it does not (the cloud container, where each is one of the base's machine bound failures): `test_no_portion_named_still_runs_the_whole_plan`, `test_a_failing_rehearsal_is_not_reported_as_a_passing_one`, `test_a_half_failed_rehearsal_says_it_too_on_the_other_refusal`, `test_a_record_that_cannot_be_written_does_not_replace_the_transfer_failure`, `test_a_retry_that_fails_another_way_does_not_show_the_last_attempt_s_commands` and `test_a_record_that_cannot_be_staged_does_not_fail_a_completed_backup`. U1108 gave the narrowing test the file's stand in `rclone` and left these alone, out of its scope. Whichever of them runs a database portion that publishes would, given the stand in, also list U1102's rotation through its runner, so each needs reading before it takes it.

**Measured cost.** Driven by U1108's review round one, the file at base and at the branch head with no rclone on PATH: all six fail on both, and pass with rclone on PATH. Maintainer facing: the Linux baseline carries six failures it need not, so a regression in them is read only on the Mac. Nothing a user runs changes.

**Closes when:** each of the six takes the stand in `rclone` (and `rotation_stands_still` where its subject is not the rotation) and passes on Linux. Ledger only.

---

## R-2630. An open session whose write took no capture holds none, so the earlier capture that could undo it may be pruned

**Found:** at the review of #1476, U1109, 2026-12-10.

**The mechanism.** `restore_retention.open_session_holds` reads an open session with no `snapshot_path` as holding nothing, the card's second requirement. `restore.plan` refuses such a session as recorded with no capture, so its own undo reads nothing; the only way to put the database back before it would be restoring an earlier, finished session's capture with `--discarding`, and that capture is now offered by `crate restore prune` once the retention rule offers it.

**Measured cost.** Not driven. The eight sessions of sitting 125 are imports from September and October whose import is proven and whose placement waits for the cutover; the captures before them are already past thirty days, and the newest five are always kept.

**Closes when:** Phillip says an import proven session waiting for placement should hold the capture before it, if he ever does. Ledger only.

---

## R-2631. The prune after a write still prunes nothing while any session is open, so the store grows until crate restore prune is run

**Found:** at the build of #1476, U1109, 2026-12-10.

**The mechanism.** U1109 lets `crate restore prune` keep only what each open session holds. The prune a guarded write runs once it closes clean, `restore_retention.prune_after_write`, still calls `prune` with no session named and no `hold_open_sessions`, so a session open anywhere in the log refuses it, as U1101 built it. With the eight XML bridge sessions of sitting 125 open until the U29 cutover, no write prunes the store after itself.

**Measured cost.** Not driven on the live store. On the fixtures the automatic prune refuses while an import proven session is open (`test_the_automatic_prune_still_refuses_while_a_session_is_open`). At sitting 125 the store grew about 280 MB per live write; each run of the gated verb clears what has built up. Kept as built because widening a prune nobody answers was not the card's, and the conservative reading keeps a capture when in doubt.

**Closes when:** the automatic prune reads the holds as the verb does, if Phillip wants writes to prune behind open sessions without a gate, or the eight sessions end at the cutover. Ledger only: nothing is lost and the verb finishes the job.

---

## R-2632. The prune verb's second read of the holds under the lock is reached only by a race the tests drive through a patched lock

**Found:** at the review of #1476, U1109, 2026-12-10.

**The mechanism.** `cli/restore_prune.py` reads the open sessions' holds before its question and again under the session lock, and `restore_retention.prune` reads them a third time for the deletion. Review round one measured the verb's second read killing no test, since a rerun with `--run` passes the first read again before it reaches the lock; a test now drives it by writing an unreadable record inside a patched lock, and the held captures in the plan's digest are driven by a hold taken on a kept capture after the answer.

**Measured cost.** None to a person: without the second read the deletion still refuses, under the engine's own check, with `internal-error` in place of `restore-prune-session-open`.

**Closes when:** nothing; recorded so the mutation table's rows for these guards read as a race's, not a user path's. Ledger only.

---

## R-2633. A candidate accepted in review between the from-sets gate and its continue joins only on the next run

**Found:** at the review of #1480, U1111, 2026-12-11.

**The mechanism.** Since U1111 a continued `setbuild --from-sets` run writes
the picks its gate showed and searches nothing, so a neighbour left out as
ambiguous at the gate and then accepted with `review resolve` is not added on
that continue. Before U1111 the continue matched again, found the accepted
answer, refused stale, and a fresh answer added it.

**Measured cost.** Driven on the fixture: Quill with two exact hits is left out
at the gate, `t-quill-b` is accepted, and the continue applies without it; the
next fresh run on the anchor adds it ("reuse, add 1"), as the left out reason
says. At A263's size that next run rereads every set, over a thousand provider
calls. Nothing is lost or misreported; the brief asks for exactly this
behaviour.

**Closes when:** a continue rereads the review store's accepted answers for
the picks it left out (no provider call) and offers them as a changed write
set, or the left out reason names the cost of the next run. Ledger only.

---

## R-2634. export set's continue matches every row again, so a search that answers otherwise makes its gate stale

**Found:** at the review of #1480, U1111, 2026-12-11.

**The mechanism.** The same shape U1111 fixed in `setbuild --from-sets`, one
module over: `export set` calls `set_match.match_rows` on every invocation
(`src/cratekit/export/set_cli.py`, the plan before its gate), so a continued
run searches the provider again for every row, and a row whose search answers
otherwise a minute later changes the write set and the digest.

**Measured cost.** Driven on fakes: `export set` on a five row list, then the
fifth row gains an exact hit, then `run decide ... apply --continue`: the run
refused DECISION_STALE after five more searches, writing nothing. On a long set
the provider's drift can keep the gate from ever applying, as A263 met at
sitting 125 with from-sets, so a workflow a DJ needs may not finish.

**Closes when:** `export set` freezes its matched rows on the run at the gate,
as U1111 does (`RunState.frozen`), and a continue decides only the write set
from them. Earns an issue: a workflow a DJ needs cannot finish (board bar c).

**Closed 2026-12-11, R-2634 (issue #1486).** Both of `export set`'s gates, the
tracklist run and the backfill, freeze each set's matched rows on the run with
a fingerprint of the list they came from (`src/cratekit/export/set_frozen.py`);
a continue over the same list searches nothing and decides only the write set,
which stays the digest, and a write set that moved refuses stale naming each
playlist and track that moved since the answer.

---

## R-2635. The plan setbuild --from-sets freezes on its run record has no size bound and is kept after the gate passes

**Found:** at the review of #1480, U1111, 2026-12-11.

**The mechanism.** `from_sets.freeze` writes the whole report (every ranked
item, every set and its neighbours, every pick) into `RunState.frozen` beside
the gate's offer, and the record keeps it after the gate passes so a continue
after a broken apply reads the same plan. Nothing bounds it, unlike the kept
screen, which `gates.cut_shown` holds to `SCREEN_LIMIT` (U961).

**Measured cost.** On the fixture's sizes scaled to A263's run (269 items, an
assumed 100 sets, 279 picks) the frozen part is about 150 KB compact and the
record about 290 KB on disk; loading such a record took about 0.95 ms against
0.03 ms without it (five repeats of a hundred). Every scan of the run records
(status, run retire, the sibling warnings) pays that per from-sets run kept.
No slowdown a person would notice was measured.

**Closes when:** the frozen record keeps only what a continue reads (the
picks, the write sets and the report's rows), or `run retire` drops it from a
run whose gate passed and applied. Ledger only.

---

## R-2636. An unrecorded set copy in the account's Exports folder is told by its name alone, and its namesake check reads plain playlists only

**Found:** at the review of #1479, U1110, 2026-12-11.

**The mechanism.** `crate playlist redate --account` renames a set's old form name in the Exports folder that the export ledger does not record when its set in rekordbox carries the new name (`_export_item` in `intake/redate.py`). Nothing says which library playlist it was exported from, so it is held only while a playlist outside the landing folders still carries the old name (`stays`). That read is `_found`, which keeps plain playlists alone, so a smart playlist outside the landing folders carrying the old name does not hold it. A recorded copy is decided by its record's library path instead (round two) and is not affected.

**Measured cost.** Not driven: whether an export of a smart playlist leaves an unrecorded copy in Exports is unmeasured; 0 candidates were driven. At worst a copy exported from a person's own namesake playlist, before the ledger recorded exports, takes the set's new name.

**Closes when:** the namesake check reads every playlist kind outside the landing folders, or an unrecorded copy is held whenever any namesake stands. Ledger only.

---

## R-2637. The account gate's line for an export's copy whose record is already under its new name kills no test, and the apply does not read its twin again

**Found:** at the review of #1479, U1110, 2026-12-11.

**The mechanism.** `_where` in `intake/redate_cli.py` shows "its record already <path>" for an export's copy whose record needs no move; replacing its condition with `False` leaves the suite green and the line reads "<path> -> <path>". `_export_retitled` reads the title, folder, the export records and the new path's holder again before the retitle, but, as U1105's found sets, not the twin, the archive mark or the Exports folder's titles.

**Measured cost.** A gate line that names a move of a record onto itself; nothing written differs. The apply's unread inputs were not driven.

**Closes when:** a test reads the gate's context for that line, and the apply reads the mark and the Exports titles again. Ledger only.

**Amended 2026-12-22, U1189 (issue #1678).** The test half is held: `tests/test_playlist_redate.py::test_an_exported_copy_whose_record_is_already_under_its_new_name_says_so_at_the_gate` reads the gate's line and that it never names a move onto itself (row D1 of `docs/mutation/u1189.md`, killed). The code half, the apply reading the archive mark and the Exports titles again, stays open here.

---

## R-2638. A backfill apply that breaks after creating a set's playlist leaves it recorded and empty, and the backfill never fills it

**Found:** at the review of #1486, R-2634, 2026-12-11, on main's code as well.

**The mechanism.** `export set`'s backfill (`_export_set_backfill` in
`src/cratekit/export/set_cli.py`) lists INSPIRATION playlists with no account
playlist recorded in the ledger. `sets.apply_set` records the playlist when it
is created, before any track is added, so an apply that fails on a set's first
add leaves that set recorded with no tracks. The next backfill, continued or
fresh, reads it as already on the account and plans nothing for it, while the
failure's advice says "resume or run crate export set again for the rest".

**Measured cost.** Driven on fakes at the review, identical with main's
`set_cli.py`: a backfill of sets A and B with the account failing B's add made
A, created B empty and recorded it; the continue and a fresh `export set` both
said every INSPIRATION playlist already has an account playlist. B stays empty
until a person runs `export set TRACKLIST --name B`. The product's advice is
false (METHOD's board bar, b).

**Closes when:** the backfill plans a recorded set whose ledger holds no added
or refused track, or the failure names the set and the `export set TRACKLIST
--name` that fills it. A test drives the broken apply and the next backfill.

**Closed 2026-12-11, R-2638 (issue #1489).** The backfill plans a recorded
INSPIRATION set as missing when its ledger holds no added or refused track and
its account playlist holds no track (`_left_empty` in
`src/cratekit/export/set_cli.py`), so `sets.plan_set` fills the recorded
playlist and makes none; its gate names it `recorded empty, filled here`. A
set `playlist redate --account` recorded from the account is skipped while its
playlist holds a track, and a recorded playlist the account cannot read is
named for a later sitting without stopping the other sets.

---

## R-2639. A candidate accepted in review between export set's gate and its continue joins only on the next run

**Found:** at the review of #1486, R-2634, 2026-12-11.

**The mechanism.** R-2633's shape one module over. Since R-2634 a continued
`export set` applies the rows its gate showed, frozen on the run, and reads no
review answer again (`src/cratekit/export/set_frozen.py`, `plan_from_wanted`
in `src/cratekit/export/set_cli.py`), so a candidate a person accepts in review
after the plan and before the continue is not on the playlist that continue
makes. A new `export set` run plans afresh and adds it.

**Measured cost.** Driven on fakes at the review: row five shown unmatched with
two exact hits, `tid-5b` accepted in review, then `run decide ... apply
--continue` wrote four tracks; a fresh run then added `tid-5b`. One more run
and gate, nothing wrong written, as the brief asks the continue to apply what
was shown.

**Closes when:** a continue reads the review store for the rows its gate showed
unmatched and offers what was accepted as a changed write set, or the row's
reason says the accepted answer is used by a new run rather than the next.
Ledger only: nothing is lost and the next run finishes the workflow.

---

## R-2640. A recorded set playlist deleted on the account is named on every backfill with advice that cannot clear it

**Found:** at the review of #1489, R-2638, 2026-12-11.

**The mechanism.** Since R-2638 `export set`'s backfill reads the account
playlist of a recorded INSPIRATION set whose ledger holds no added or refused
track (`_left_empty` in `src/cratekit/export/set_cli.py`). When a person
deleted that playlist on the account, the read fails and the set is named
under `left for a later sitting` (`export-set-backfill-unread`), carrying the
adapter's own advice, "resume the job to retry this item". The ledger still
records the deleted playlist, so every later backfill names it again, and no
verb forgets a set playlist's record.

**Measured cost.** Driven at round two of the review with the real adapter's
404 translation: two backfills in a row named the set, exit 0, nothing written
and the other sets planned. A repeated line on the gate, nothing lost; the set
is filled only once a person runs `export set TRACKLIST --name` after clearing
the record by hand.

**Closes when:** a 404 on a recorded set playlist is told from an outage, and
the backfill then plans the set afresh (a new playlist, the stale record
replaced) or names the step that clears it. Ledger only: a repeated warning.

---

## R-2641. A set playlist redate recorded from the account and a person then emptied is filled again by the backfill

**Found:** at the review of #1489, R-2638, 2026-12-11.

**The mechanism.** Since R-2638 `export set`'s backfill fills a recorded
INSPIRATION set whose ledger holds no added or refused track and whose account
playlist holds none (`_left_empty` in `src/cratekit/export/set_cli.py`).
`playlist redate --account` (U1105) records a set playlist found on the account
with an empty ledger (`record_found_set_playlist`), so if a person then takes
every track off it, the ledger cannot tell it from an apply broken on its first
add, and the next backfill offers to put its set job's tracks back.

**Measured cost.** Driven at the review with `record_found_set_playlist` called
directly and the playlist emptied on the fake account: the gate showed
`recorded empty, filled here` for the set and an apply put four tracks back.
Not driven through `playlist redate --account` end to end. The gate names the
set before anything is written, so a person sees it and can abort; nothing is
lost.

**Closes when:** a set recorded from the account is told apart in the ledger
(say, recorded with the tracks it held), so the backfill fills only a playlist
`apply_set` made. Ledger only: the write is shown at its gate first.

---

## R-2642. The set backfill reads the account before its gate for every set recorded from the account, on every run

**Found:** at the review of #1489, R-2638, 2026-12-11.

**The mechanism.** To tell a set left empty by a broken apply from one
`playlist redate --account` recorded (U1105), `_left_empty` in
`src/cratekit/export/set_cli.py` reads the account playlist of each recorded
INSPIRATION set whose ledger holds no added or refused track. A set recorded
from the account never gains a ledger track, so every backfill resolves the
account and reads its playlist before the gate, even when nothing is missing;
before R-2638 such a backfill spent no login. With no provider session stored,
each such set is named as unread for a later sitting rather than the gate
showing nothing to write with no account touched.

**Measured cost.** Driven at the review on fakes: two sets recorded from the
account, nothing missing, one account resolve and two playlist reads before
the gate where main made none. A read costs one provider call per such set.

**Closes when:** the ledger tells a set recorded from the account apart (the
residual on refilling one is the same fix), so only a set `apply_set` recorded
is read. Ledger only: a few reads, nothing written or lost.

---

## R-2643. The set backfill's nothing missing gate freezes a write set its thaw rejects, so its stale refusal names nothing

**Found:** at the review of #1489, R-2638, 2026-12-11, on main's code as well.

**The mechanism.** `_export_set_backfill` in `src/cratekit/export/set_cli.py`
holds the nothing missing gate's identity, `{"kind": "export-set-backfill",
"names": []}`, on the run so "a stale refusal here names the sets a broken
apply left behind". `set_frozen._write_set` accepts only a write set of the
shape the planned branch writes, so `thawed` returns None for the whole record
and the next continue has nothing to name against.

**Measured cost.** Driven at round two of the review: a backfill whose only
recorded empty set could not be read at the gate (nothing missing), then read
at the continue, refused DECISION_STALE as it should, with no `changed since
it was shown` line. Nothing written wrongly; the screen names less than its
comment says.

**Closes when:** the nothing missing gate holds a write set `thawed` accepts
(a `sets` list, empty), and a test drives that continue and reads the line.
Ledger only: a screen that names less.

---

## R-2644. A second app pass stopped while the first held the landing cannot be continued after the first lands, and its fix names the same refused command

**Found:** at attended sitting 126, 2026-12-10, A261 (#1411).

**The mechanism.** A second Sync now at 02:53Z started pass 2026-12-11T02:31:01Z-c81ca382c4d6f69f while the first pass's landing was still open, and it stopped in 50 s. The app's windows showed no new reason; Details still showed the first pass's refusal. After the first pass landed the 55 tracks, `crate sync land --pass-run 2026-12-11T02:31:01Z-c81ca382c4d6f69f` failed `intake-list-unusable`: the second pass's synced manifest already exists, naming the 55 tracks that are no longer missing. The fix it prints ends "continue the pass with" that same command, which refuses again.

**Measured cost.** One pass left open with no way forward but moving its manifest aside by hand; nothing was written. Whether the night pass trips on it is not read.

**Closes when:** a pass whose missing tracks another pass landed meanwhile continues by dropping them, or ends `nothing-new`, and the app's stopped ending names its own run's cause rather than the earlier one. Ledger only until a night is seen to stall on such a pass.

---

## R-2645. The menu bar app offers Approve on a landing whose backup acknowledgment has expired, and the landing it approves is refused

**Found:** at attended sitting 126, 2026-12-10, A261 (#1411).

**The mechanism.** The app's Sync now ran a pass to its landing gate, and its Approve was pressed at 02:51Z. The landing was refused, nothing landed, because the backup acknowledgment the session had minted ran out at 02:48:53Z ("no backup acknowledgment within its validity window"). The app showed Approve on a gate the landing could not carry out, and it neither mints an acknowledgment as `app` nor says one is needed before offering Approve. The ending it then showed was U1106's wording, read live: "The landing was answered in the app but not carried out, so nothing landed; Details says why."

**Measured cost.** One refused landing. The session minted a new acknowledgment and continued the pass from the shell, and the same 55 rows landed at 03:00Z.

**Closes when:** the app reads the acknowledgment before it offers Approve, and either mints one as `app` when both backups are under five days old or says what is missing in place of Approve. Ledger only: the refusal is safe and its ending says why.

---

## R-2646. setbuild --unowned writes the close playlist without its anchor, which the card expects first

**Found:** at attended sitting 126, 2026-12-10, A263 (#1432).

**The mechanism.** `crate setbuild --from-sets --unowned "Chris Lake - Turn Off The Lights"` read 20 sets that played the anchor and planned 269 items. Answered apply as the session, it made the private playlists "Turn Off The Lights" (30 tracks) and "Turn Off The Lights related" (29) in the account's Pairings folder. A263's brief reads "the anchor first on close", and the close playlist does not hold the anchor at all. The anchor was not owned and set79 lists no track page for it, so the plan may never have placed it; which of the two left it out was not read.

**Measured cost.** A person opening the close playlist to dig around a track does not find the track the playlist is named for. Nothing else in the run misread.

**Closes when:** the close playlist carries the anchor first whenever the account can find it, or the report names it as not found, with a fixture test. Ledger only: the rest of the playlist is right.

---

## R-2647. A track a person took off a paired playlist is kept in its twin for good when the catalogue's one offer read answers not found or nothing

**Found:** at the build and review of #1490, U1112, 2026-12-11.

**The mechanism.** `RemoteAccount.track_offered` asks the catalogue once per
gone release, and a not found on that attempt (the adapter's `_call` answers
it at once, unretried) or an answer naming nothing keeps the row and records
the release kept off. A later sync never asks again, so a person's removal met
by a passing not found is never applied.

**Measured cost.** Driven on the fake catalogue only: an untold answer keeps
the row and the next sync asks nothing. The cost is a track left in a twin,
the missed removal Phillip's rule of 2026-12-09 accepts over a lost one; the
live provider's rate of a false not found is unmeasured.

**Closes when:** a kept off release is asked again on a later sync only when
its first answer was untold, or Phillip decides a missed removal is acceptable
as it stands. Ledger only.

---

## R-2648. A track the service swaps or withdraws is still taken out of a paired twin when a stopped write added it, or when the service folds two twin rows of one recording into one release

**Found:** at the review of #1490, U1112, 2026-12-11, round one.

**The mechanism.** `sync/pair_plan._service_edits` reads what left the account
against the pair's recorded base, `held.account`. After a write that stopped
part way through its order and committed rekordbox, the merge reads a folded
base built from the stopped write's start instead, so a track that write added
is not in the base the service edits are read against, and a withdrawal of it
reaches the merge as a removal with no catalogue call. Separately, when two
twin rows of one recording (linked to two releases) are both replaced by one
new release, the first row is relinked and the second release, still offered,
reads as a person's removal.

**Measured cost.** Driven by the review on the disposable database: the stopped
order harness of `tests/test_sync_pair_stopped_order.py` stopped a write after
two moves, the service withdrew the track that write added, and the next sync
removed its row with no offer asked; rows 2 and 7 sharing an ISRC, linked to
two releases, both replaced by one, removed row 7. Neither is a regression:
the base removes both. Whether the live provider produces either is unmeasured.

**Closes when:** the service edits are read against the base the merge reads
(the folded base included), and a release that replaced several gone releases
of one recording relinks every row it stands for.

**Closed 2026-12-11, R-2648 (issue #1494).** `plan_pair` chooses the account
base once, before the service's edits, the stopped write's folded one with the
releases kept off included, and `_service_edits` and the merge both read it, so
a track a stopped write added that the service withdrew asks the catalogue and
is kept. A joined release relinks every gone row of its recording, each further
row kept with its gone releases kept off (`src/cratekit/sync/pair_plan.py`).
Tests in `tests/test_sync_pair_stopped_order.py` and
`tests/test_sync_pair_relink.py`.

---

## R-2649. One failed catalogue offer read stops a sync of every pair, where a person's removal needed no read before U1112

**Found:** at the review of #1490, U1112, 2026-12-11, round one.

**The mechanism.** `sync/pair_plan._service_edits` calls
`RemoteAccount.track_offered` for each release gone from a pair, and a read
that fails raises the provider's refusal, which `PER_PAIR_REASONS` does not
take per pair, so the whole command stops.

**Measured cost.** Driven by the review: `track_offered` raising
`unavailable-transient` in a sync of two pairs exits 41 and neither pair
syncs. It writes nothing, the conservative way, and match lookups already
stop a sync the same way; the cost is a sync blocked until the provider
answers.

**Closes when:** a failed offer read holds only its own pair, named and left
for the next sync. Ledger only.

---

## R-2650. crate sync removed reads a track the service withdrew from a downloaded playlist as one a person took off, and offers it for removal from the collection

**Found:** at the review of #1490, U1112, 2026-12-11, round one (pattern five).

**The mechanism.** `src/cratekit/sync/removed.py` treats any track gone from a
downloaded account playlist as taken off and offers it to Remove from
Collection under `sync.removed.confirm`, which the crate-sync skill answers as
`session`. It asks the catalogue nothing, so a track the service withdrew or
swapped for another release of the same recording reads exactly as a person's
removal. U1112 settled this for `crate sync pair` only.

**Measured cost.** Read and driven by the review: the input of
`test_a_new_track_taken_off_is_offered_and_an_owned_one_is_kept_as_held_before`
cannot be told from a withdrawal, and the verb offers the track. The keep
folders still protect a GIG READY twin's rows. Whether a live withdrawal has
reached it is unmeasured; the cost, a library file moved to the Trash that no
person chose to remove, is the board bar's first.

**Closes when:** `sync removed` reads a gone track as U1112's pair sync does:
relinked by ISRC, kept when the catalogue no longer offers it, offered for
removal only when the catalogue still does.

**Closed 2026-12-11, R-2650 (issue #1495).** A row every other answer of
`plan_removed` would offer is asked last, in `_by_the_service`
(`src/cratekit/sync/removed.py`): its ISRC, the database's else its file's,
listed again on a playlist it was taken off keeps it as relinked, asking
nothing; otherwise each release it was listed as asks
`RemoteAccount.track_offered` once, through `removed.Offers`, which the
apply's replan reads again, and it stays offered only when every answer is
True. A withdrawn, untold or failed read keeps it, named in
`sync-removed-relinked` or `sync-removed-withdrawn` and on the gate.

---

## R-2651. The menu bar app's approval window shows no row a pair sync kept as relinked or withdrawn

**Found:** at the review of #1490, U1112, 2026-12-11, round one.

**The mechanism.** `GateSummary.pairs` in
`app/Sources/CrateEngine/GateSummary.swift` lists a pair's adds, removes and
acquires only, so the `relinked` and `withdrawn` items and the screen's two
headings U1112 added reach the window's Details alone, never its headline.

**Measured cost.** Read, not driven: no Swift toolchain in the container. A
person approving from the window is not told why a track gone from Tidal was
not removed, though nothing is written that the window does not show.

**Closes when:** the window lists each kept row under its own line. Ledger only.

---

## R-2652. A paired twin keeps a row of one recording a person took off when the service put one release in place of two, and keeps it silently when that release is later taken off

**Found:** at the review of #1494, R-2648, 2026-12-11, round one.

**The mechanism.** `sync/pair_plan._service_edits` relinks every gone twin
row of one recording to the one release the service put in their place
(R-2648): the first takes the release's link, and each further row is kept,
its gone releases recorded kept off, never asked about. A person who takes
one twin off while the service swaps the other for a new release reads the
same, byte for byte, so that row is kept for good, and with the rows in the
other order the release is linked to the row the person took off. After a
fold is kept, a person who takes the one release off the account removes the
row it is linked to; the other stays under `KEPT_BEFORE`, which the gate
names in no warning. Removing the linked row in rekordbox removes the release
from the account while the other row stays.

**Measured cost.** Driven by the review on the disposable database: rows 2
and 7 of one ISRC, linked to t2 and t7; t2 swapped for t2r and t7 taken off
by a person (still offered) kept row 7 with no offer asked, where the base
removed it; after a kept fold, t2r taken off left rekordbox `[1, 3, 7]` and
the gate named only row 2. Pinned by
`test_a_folded_release_a_person_then_takes_off_takes_out_the_row_it_is_linked_to`.
Rows are kept, never lost: the safe direction under Phillip's rule of sitting
126. Whether the live provider folds two releases is unmeasured.

**Closes when:** a row kept beside another's relink is read as the release
it was folded into on a later sync, so the release taken off removes every
row it stands for and a kept row is named on the gate. Ledger only: no row
is lost and nothing false is said.

---

## R-2653. crate sync removed offers a track whose withdrawal the catalogue lifted while the playlist still lacks it, since it keeps no record of what it kept as withdrawn

**Found:** at the review of #1495, R-2650, 2026-12-11, round one.

**The mechanism.** `_by_the_service` in `src/cratekit/sync/removed.py` asks
`RemoteAccount.track_offered` on every run and keeps a removed track only
while the catalogue says it no longer offers it. U1112's pair sync carries a
track it kept as withdrawn (`kept_off`, `KEPT_BEFORE`) and never asks about it
again; `sync removed` keeps no such record, so a withdrawal the catalogue later
lifts, while the account playlist still lacks the track, reads as a person's
removal on the next run and is offered at `sync.removed.confirm`.

**Measured cost.** Driven by the review on the fake account only: a track
kept withdrawn on one run and offered on the next once the fake offered it
again, the listing unchanged. Whether the real catalogue reinstates a track
without putting it back on the playlist is unmeasured. The keep folders still
protect a track any playlist under them holds, and the branch is stricter than
`main`, which offered it on the first run.

**Closes when:** it earns an issue by the board bar's first cost, unmeasured as R-2650 was. `sync removed` records each track it kept as withdrawn or
untold by the catalogue (not by a failed read), keeps it on every later run
without asking, and lets the record go once a synced playlist lists it again.

**Closed 2026-12-11, R-2653 (issue #1498).** `sync removed` keeps each release
the catalogue itself answered withdrawn or untold in the locked record
`sync_removed_withdrawn.json` (`src/cratekit/sync/removed_withdrawn.py`), read
before the account is asked; `_by_the_service` keeps a recorded release under
the reason it was recorded with, asking nothing, so the digest a gate was
answered on holds on the resumed drive. A failed read or a release with no id
records nothing. An entry is let go once a playlist it was taken off, read
whole, lists its release again. An unreadable record refuses the run, so
nothing is offered.

---

## R-2654. sync removed never lets go a withdrawn release the playlist lists again under another id, so a later removal of it by a person is never offered

**Found:** at the build of #1498, R-2653, 2026-12-11.

**The mechanism.** `held_withdrawn` in `src/cratekit/sync/removed.py` lets
an entry of `sync_removed_withdrawn.json` go only when a playlist it was
taken off, read whole, lists the recorded release by its own id. A track the
service puts back under another release id, or by its ISRC alone, is held by
the playlist again (so it is no removal), but its entry stays; when a person
later takes it off, the downloaded report still names the recorded id, so
the row is kept as the service's edit and never offered. An entry whose row
has left the collection also stays, so the record only grows.

**Measured cost.** Not driven: reasoned from the let-go's test. It errs
toward keeping, as the rule of sitting 126 asks, so the cost is a person's
removal that waits to be taken out of rekordbox by hand, and a record a few
entries larger than it needs to be.

**Closes when:** a later reading lets an entry go whenever its row is held by
a playlist it was taken off by any of the three tests (id, ISRC, recording),
or its row has left the collection. Ledger only: it never offers a track no
person removed.

---

## R-2655. On a GitHub macOS runner the database portion of a backup also lists the snapshot rotation, where three tests expect only the snapshot and its marker

**Found:** at attended sitting 127, reading the nightly macOS run of 2026-12-10 on 93094ec0, 2026-12-11.

**The mechanism.** The nightly macOS run (`.github/workflows/macos-battery.yml`)
on `93094ec0` read red on seven ids. One is the timing calibration, which
fails on a runner by design, and three are R-2313's backup comparison ids.
The other three are not in the ledger:
`tests/test_backup_cli.py::test_a_named_portion_runs_only_its_own_half`,
`tests/test_backup_quick.py::test_a_database_change_only_takes_a_snapshot_and_skips_the_files`
and `tests/test_backup_quick.py::test_the_second_reading_of_the_database_waits_on_a_second_scan`.
The first two say the database portion ran `snapshot-database`,
`snapshot-identity` and `list-snapshot-rotation`, the step
`src/cratekit/modules/tools/backup_rotation.py` names `LIST_ROTATION`,
where the test expects the snapshot and its marker alone; the third asserts
False. All three pass on Phillip's Mac: the standing battery of sitting 127
at `7e82058d` read 26921 passed, 1 skipped.

**Measured cost.** None on the Mac. On the runner they keep the nightly
verdict red, so a red night says less than it could.

**Closes when:** the three ids pass on the runner, or a reading shows why
the rotation listing runs there and not here and the tests say which.

**Closed 2026-12-22, U1175 (issue #1690), on the evidence.** None of its
three ids failed on any of the 11 nightly macOS runs from 2026-12-11 to
2026-12-21 (runs 48901550042 to 50841756248), after U1108 landed, nor on the
branch's dispatched run 51077921313.

---

## R-2656. intake missing --run with a run no pass carries writes a list whenever earlier playlists owe something

**Found:** at the review of the U1113 branch, round one, 2026-12-11.

**The mechanism.** U1113 lets `intake missing --run RUN_ID` list a run that
queued no intake job of its own when the leftovers log or a held playlist owes
anything, so a quiet pass still takes them. Nothing checks that `RUN_ID` is a
run `sync all` recorded, since the listing lives in the intake layer and the
run records are the shell's, so a mistyped run writes `RUN_ID_synced.list.json`
where the base refused it as `job-unknown`.

**Measured cost.** Driven at review (`intake missing --run not-a-run-at-all`
exits 0 and writes the list). Nothing is downloaded or landed without a
further command naming that list, and `sync land` passes only the run it got
from `sync all`.

**Closes when:** a run with no intake job is listed only when the run record
says `sync all` made it, read through a core seam the intake layer may import.
Ledger only: a list nobody downloads costs nothing.

---

## R-2657. A held playlist whose intake reports cannot be read puts a failing held-back-unread row on every pass's listing

**Found:** at the review of the U1113 branch, round one, 2026-12-11.

**The mechanism.** `mark_cli.held_back` reads the reports of every taken,
unmarked playlist of an earlier landed pass. A job whose reports cannot be
read (an old job with no items, a report that no longer parses) is named on a
failing `held-back-unread` row of the listing rather than read as owing
nothing, and since nothing marks that playlist, the row repeats on every pass.

**Measured cost.** Read, not driven against Phillip's store: whether any such
job exists there is unmeasured. The row does not stop the pass; the cost is a
repeated failing line in each pass's report.

**Closes when:** a sitting that sees the row lets the playlist go (`crate sync
unmark`, or `crate job cancel` on the job), or a unit gives such a job a way
to be marked or set aside. Ledger only.

---

## R-2658. A quiet pass lists nothing earlier playlists owe while the staging folder holds any file a landing would take

**Found:** at the review of the U1113 branch, round one, 2026-12-11.

**The mechanism.** A pass whose `sync all` queued nothing new lists what
earlier playlists owe only when the staging folder holds no landable file
(`sync_land._staging_clear`), so a quiet night beside a pass waiting at its
landing gate ends as it did before U1113 rather than refusing at its download.
The check reads the folder, not whose files they are, so a stray file nobody
lands keeps every quiet pass from listing. A file stray there is said on the pass's report as "so they alone start no pass".

**Measured cost.** Driven in `tests/test_sync_held_back.py`: the pass ends
NO_OP saying why. A non quiet pass is refused by `_alone` naming each file as
before, so the stray file is found by the next pass that queues new music.

**Closes when:** the quiet pass reads the folder through `beside.beside` and
lists when everything there is its own. Ledger only.

---

## R-2659. sync land --pass-run accepts a quiet pass a land run recorded whatever library it was run on

**Found:** at the review of the U1113 branch, round two, 2026-12-11.

**The mechanism.** A pass whose `sync all` queued nothing new is known to
`--pass-run` by its land run's record, under `owed_pass_run`
(`sync_land._known_pass`). Run records are not kept per library, so the same
run is accepted on another library, where a pass known by its intake jobs or
its download is checked by library.

**Measured cost.** Driven at review on the predicate alone: True for another
library's quiet pass. Two libraries sharing one state folder were not driven,
and the continued pass then lists that library's own owed tracks under the
other's run name, so the reachability and the cost are unmeasured.

**Closes when:** the land run records the library its quiet pass ran on, and
`_known_pass` compares it. Ledger only.

---

## R-2660. The mutation driver's null control kills the behaviour capture equality test now and then on the cloud container

**Found:** at the mutation table of the U1113 branch, 2026-12-11.

**The mechanism.** `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal`
was killed by the null control of `scripts/mutate.py` twice on this branch, at
`4e5436ce3` (batch `u1113`) and at `c0f67c575` (batch `u1113-b`), each batch
INVALID, and was clean when each was run again on the same commit. The driver
does not keep the failing run's output, so what differed is not known. The
test passed every other way it was run: alone three times, in two full
`cloud_battery.py compare` runs, and in one full run under the driver's own
sandbox environment; and two captures of the branch, one taken under load,
compared equal over all 223 scenarios.

**Measured cost.** Maintainer facing: each INVALID batch costs a full suite
run, about 25 minutes on the container. No verdict was changed, since an
INVALID batch is discarded whole.

**Closes when:** the driver keeps the output of a null control that kills a
test, so the next occurrence names the difference, or a run on the base shows
the same kill and it is filed as the base's. Ledger only.

**Closed 2026-12-22, U1173 (issue #1688).** `scripts/behaviour_compare.py` reads a byte count, a number standing as the value of a JSON key ending in `bytes` in what a command prints, a written file or a table's row, as the same in two captures when the two differ by what the process words' lengths account for, the sum of at most four of the words' length changes; two counts off by anything else, a different amount, the other sign or more than four times, still differ. The capture side changed; no rehearsal record loses a figure and nothing in `src/cratekit` changed.

---

## R-2661. Plain intake missing over a kept copy says fewer tracks than the copy holds and offers a second download over it

**Found:** at the review of #1507, U1114, 2026-12-11.

**The mechanism.** When `intake missing` keeps a list's earlier copy (`_earlier_copy_kept` in `src/cratekit/intake/missing_cli.py`), its `written` count and its next step are the list read now, while the file is the copy. Run alone, not under `sync land`, it says "2 missing track(s) written to LIST; next: crate acquire download LIST" over a file of 3, and that command queues a second download job over all three.

**Measured cost.** Driven by the reviewer to the queue, not to a fetch. `sync land`, the path a pass takes, finds the existing job by the copy's path and never runs that command. A person running the plain verb and then its next step would queue a second download of the copy.

**Closes when:** the plain verb, keeping a copy, names the copy's own count and the existing download job's resume instead of a new download. Ledger only.

---

## R-2662. A continued pass's left behind warning counts a declined track the library holds since

**Found:** at the review of #1507, U1114, 2026-12-11.

**The mechanism.** A pass continued over a kept copy reads its download job's settled items for the left behind count (`sync land`'s download step), and a track the download declined that the library came to hold since is still counted as left behind.

**Measured cost.** A wrong count in one warning; the reviewer stood ownership in with a test helper. Nothing is fetched or landed wrongly.

**Closes when:** the count leaves out a declined track the library now holds. Ledger only.

---

## R-2663. U1114's kept copy guards are not each killed by a test, and no sync land test continues a pass over a kept copy

**Found:** at the review of #1507, U1114, 2026-12-11.

**The mechanism.** The reviewer's mutation of the first round's guards in `_earlier_copy_kept` and `_download_queued_over` (the manifest check, the document header comparison, the empty list check, the job's handler key, library and list path) and `written_file`'s own suffix exclusion left eight rows alive. The fix round added tests for the manifest naming the copy, a row the reader refuses, and the settled items rule, but no test drives `sync land --pass-run` itself over a kept copy; the live continuation at sitting 128 is that proof.

**Measured cost.** Maintainer facing: a later change could loosen one of these guards with the suite green. Not driven past the reviewer's table.

**Closes when:** a mutation table over the guards reads every row killed, with a sync land continuation test among them. Ledger only.

**Closed 2026-12-22, U1189 (issue #1678).** Each guard fails a test with it alone removed: the header comparison, the empty list check and the job's handler key, library and list path in `tests/test_intake_missing.py`, `written_file`'s suffix exclusion in `tests/test_adapter_contract.py` (on a filesystem that tells case apart), and `tests/test_sync_land.py::test_a_pass_continued_over_its_kept_copy_retries_its_download_and_reaches_its_gate` drives `sync land --pass-run` over a kept copy (rows B2 to B8 of `docs/mutation/u1189.md`, killed). The manifest check was already killed by `test_only_a_list_that_lost_tracks_keeps_the_copy`.

---

## R-2664. A kept copy's manifest rewritten by hand under the same ids is accepted

**Found:** at the second review round of #1507, U1114, 2026-12-11.

**The mechanism.** `_earlier_copy_kept` in `src/cratekit/intake/missing_cli.py` checks that the manifest beside the copy names the copy's track ids, not that each row's provenance is what the pass wrote. Rows rewritten with another `source_ref` and title under the same ids were accepted with a shorter list; a manifest that does not parse is refused.

**Measured cost.** Not driven past the acceptance: no consumer of a hand rewritten manifest was run. Only a person editing Cratekit's own list files by hand produces it.

**Closes when:** the kept copy's manifest rows are compared with the provenance the pass would write for the rows still listed. Ledger only.

---

## R-2665. Three guards of the held pair reads kill no test, and no test holds a stopped pair's misses

**Found:** at the second review round of #1510, U1115, 2026-12-11.

**The mechanism.** In `SyncedReads.keep` (`sync/removed_kept.py`) the carry over of another verb's fields asks the prior entry's `reader` to match and leaves out the module's own keys (`_OWN`); neither condition is reached by a test, since `READER` is one constant and no test reads a held read that did not name every track. `_unread_stop` in `sync/pair_cli.py` adds its "left out unread" clause only when pairs were left out, and no test reads the message of a stop in discovery with none left out. A pair stopped part way keeps the misses it was told (`pair_screen.plan`'s `whole()`), and no test reads a stopped pair's miss back in the next plan.

**Measured cost.** None measured. The review's mutations M6, M7 and M9 left 407 tests passing; its driven run of a stopped pair's misses showed the next plan asking only the row not yet asked, as intended.

**Closes when:** a test reads a carried entry under a bumped reader and under a read naming fewer tracks, a test reads a discovery stop's message, and a test reads a stopped pair's miss reused. Ledger only.

**Closed 2026-12-22, U1189 (issue #1678).** `tests/test_sync_pair_held.py` reads a carried entry under a bumped reader and under a read naming fewer tracks (rows C5, C6), a discovery stop's message with none left out, through the verb and on the planner (C7), and a stopped pair's miss not asked again (C8). C6 to C8 are in `docs/mutation/u1189.md`, C5 past its cap, all killed.

---

## R-2666. A sync removed or swipe unlist run opened before a pair run drops the pair's held field, and a carried field outlives its own week

**Found:** at the second review round of #1510, U1115, 2026-12-11.

**The mechanism.** `SyncedReads.keep` carries another verb's fields only from the entries its run loaded when it opened the store, and `flush` takes the later entry whole. A `sync removed` or `swipe unlist` run opened before a `sync pair` run, keeping the same playlist after it, writes the entry without the `pair` field. The carry over also stamps the carried field with the later read's `read_at`, so a pair read kept under an unchanged mark can be taken more than `MARKED_FOR` after the pair itself read it.

**Measured cost.** Calls only: the pair reads that playlist again on its next run. Driven by the review at function level (two `SyncedReads` interleaved); no scheduler was found running the verbs side by side, so reachability at verb level is unmeasured. The carried field is the playlist the account still lists under the same count and stamp, so its age costs nothing while the mark is honest.

**Closes when:** `flush` merges another verb's fields from the document it reads back, and a carried field keeps its own read time, or the ledger records the cost as accepted.

---

## R-2667. The pass names an owned whole playlist's mark and twin and does not plan them, so the app's Sync and a night never make them

**Found:** at the review of #1511, U1116, 2026-12-11.

**The mechanism.** U1116's brief asks that a pass whose intake job finds every track of a playlist already owned plan that playlist's twin and its mark in the same pass, and that its report say "every track already owned, twin made". The unit took the conservative reading: `crate sync land` names each such playlist in its `owned` row and `summary.owned_whole` with the two commands, `crate sync mark --job` and `crate sync twins --job`, and the crate-sync skill's step 5 runs them on their own gates at an attended sitting, whose closing report says "twin made". `crate sync night` and the menu bar app's Sync run `sync land` and never run either command, so a DJ who syncs only from the app sees the playlist named and never gets its twin or its mark. A playlist `crate intake playlist` took by hand with every track owned is named by no pass, since the pass reads only the jobs the sync source queued; `sync mark --job` and `sync twins --job` both take it when named.

**Measured cost.** Driven in the review: a pass over a playlist owned whole names it and plans no gate; the app's fixture `sync_land_nothing.json` carries the row. Whether Phillip wants the night and the app to open a database gate for these is his call.

**Approach.** Either the pass dispatches `sync mark --job` and `sync twins --job --rehearse --if-required` at its end and leaves their gates waiting, as the pair step (U1089) does for `sync pair`, with the app's approval window offering them; or the twin joins the next landing's commit when there is one. A hand job could be read beside the source's.

**Closes when:** a pass with an owned whole playlist plans its mark and twin at gates the app can answer, or Phillip decides the attended sitting is where they are made.

---

## R-2668. An owned whole job whose reports cannot be read is warned on every pass until the playlist is queued again by hand

**Found:** at round two of the review of #1511, U1116, 2026-12-11.

**The mechanism.** `mark_cli.owned_whole` names a job whose reports cannot be read in `unread`, and `sync land`'s `owned` row warns it. The job succeeded, so `sync all` records the playlist as swept and never queues it again; the warning repeats on every pass until a person queues the playlist by hand with `crate intake playlist` and marks and twins that job, which the refusals of `sync mark --job` and `sync twins --job` now name.

**Measured cost.** Driven by deleting one report file in a scratch copy; no producer of a damaged intake artifacts folder was found, so the reachability is unmeasured. Nothing is written or lost; the warning is true.

**Closes when:** a damaged job can be let go or re-read by a verb, or a producer is shown never to exist. Ledger only.

---

## R-2669. A mark or twin gate the pass left waiting stays offered once the playlist is finished another way

**Found:** at the review of #1514, R-2667, 2026-12-12.

**The mechanism.** `crate sync land --pairs` dispatches `sync mark --job` and `sync twins --job` for an owned whole playlist and leaves each run at its gate (`cli/sync_owned_step.py`). A row already marked or paired is never dispatched again, so a run left waiting is never planned again in place. When the playlist is marked by a later landing's `sync mark --pass`, or its twin made by hand with `crate sync twins --job` in a new run (GUIDE and the crate-sync skill name that command), the old run keeps its offer and its open gate: `twins_cli.sync_twins` and `mark_cli.sync_mark` do not withdraw an offer when a run that showed its gate plans to nothing, as `sync pair` does (`pair_cli.py`, U1089).

**Measured cost.** Driven in the review through `plan_owned`: the twin made by hand in a new run, the pass's run still listed by `crate status` with `sync.twins.approve` open, and a re-dispatch in place answering `same` while the gate stays open. The menu bar app's approval window keeps offering a twin that exists; its Approve writes nothing.

**Closes when:** both verbs withdraw the offer, screen and open gate of a run that plans to nothing, and the step re-dispatches in place a waiting unanswered run of a row now done.

---

## R-2670. A waiting twin is rehearsed again on every pass, and a failed rehearsal sticks to its run

**Found:** at the review of #1514, R-2667, 2026-12-12.

**The mechanism.** The owned step plans a waiting unanswered twin run again in place and runs `sync twins --job --rehearse --if-required` under it every pass (`cli/sync_owned_step.py`, `rehearse`). `--if-required` asks whether the rule requires a rehearsal, not whether an equal one is kept, so a twin the rule requires to rehearse is copied again each night and each Sync. A rehearsal whose write fails keeps its area under the run, so every later rehearsal of that run refuses `output-exists`; the step's message names answering the run `abort`, after which the next pass plans afresh. `sync_pair_step.rehearse` has the same shape (U1095).

**Measured cost.** Driven in the review: a second pass copied the live database again under the same run; a forced write failure left the run refusing every later rehearsal. Time and disk only; a real producer of a rehearsal write failure was not driven.

**Closes when:** the step skips a rehearsal an equal kept record already answers, and plans a fresh run when the reused one's rehearsal failed.

---

## R-2671. A mark or twin answered abort is asked again on the next pass

**Found:** at the review of #1514, R-2667, 2026-12-12.

**The mechanism.** An owned whole playlist is named, and with `--pairs` planned at its gates, until it is both marked and twinned (U1116, R-2667). An `abort` answer records nothing about the playlist, so the next pass plans a fresh run and asks again.

**Measured cost.** Driven in the review: the mark answered `abort` as `app` with `--expect-digest` and `--continue`, and the next `sync land --pairs` planned a fresh mark run waiting again. A person who says no is asked every night; there is no way to decline a playlist for good. Whether there should be is Phillip's call.

**Closes when:** a decline per playlist is recorded and honoured, or Phillip decides asking each pass is right.

---

## R-2672. The first landing of a year beside an owned twin may plan the same year folder

**Found:** at the review of #1514, R-2667, 2026-12-12.

**The mechanism.** At the landing's gate the owned step plans the twin beside it. Where `Custom Playlists <year>` does not exist yet, both the landing and the twin may plan to make it, and the folder's id is part of the twin's identity (`sync/twins.py`). If the twin is approved first, the landing's plan may then write other than its rehearsal did, and the app applies a landing only over an equal rehearsal or one differing in paths.

**Measured cost.** Not driven: read from the source only, so neither reachability nor cost is measured.

**Closes when:** a test drives a pass at its first landing of a year with an owned twin approved first, and the landing is approved after it.

**Closed 2026-12-22, U1172 (#1687).** `tests/test_u1172_year_folder_once.py` drives a real native landing and the owned step's real twin on one disposable database with no `Custom Playlists 2027`, their gates answered with `run decide` in both orders. Whichever is approved second refuses `decision-stale`, writing nothing, and planned again it writes into the folder the first made, so one folder holds both twins. The same holds for a folder made by hand between plan and answer and for a pass begun on New Year's Eve. A landing on the rehearsal rule is refused to the app until rehearsed again, recorded as its own residual. No code change was needed.

---

## R-2673. The night's line and the app's notification do not name the owned gates waiting

**Found:** at the review of #1514, R-2667, 2026-12-12.

**The mechanism.** A night pass and the app's Sync now leave an owned whole playlist's mark and twin waiting at their gates (`summary.owned_gates`, R-2667), and the app's approval window lists both runs. The night's record and line (`cli/sync_night.py`) and the app's notification and sync sentences (`SyncPairs` in `app/Sources/CrateEngine/SyncPass.swift`, and `SyncSaid.swift`) read `summary.pairs` and not `summary.owned_gates`, so they say nothing of them.

**Measured cost.** Not driven in the app: a DJ sees the gates in the approval window with no notification naming them.

**Closes when:** the night's record and line and the app's notification name the owned gates waiting.

---

## R-2674. An owned twin does not join the next landing's commit, and a hand job owned whole is named by no pass

**Found:** at the review of #1514, R-2667, 2026-12-12.

**The mechanism.** R-2667 took the card's first approach: the pass dispatches the mark and the twin to their own gates. The card's other approach, the twin joining the next landing's commit so one approval writes both, was not built. The pass reads only the jobs the sync source queued (`mark_cli.owned_whole`), so a playlist `crate intake playlist` took by hand with every track owned is named and planned by no pass; `sync mark --job` and `sync twins --job` take it when named.

**Measured cost.** Two approvals where one could serve; a hand job's mark and twin wait for a person to run the commands.

**Closes when:** the twin joins a landing's commit, or the pass reads hand jobs beside the source's, or Phillip decides the separate gates and the attended commands are enough.

---

## R-2675. A fresh sync mark with nothing to plan still opens its gate, so an owed mark the verb plans nothing for is withdrawn and offered in turn

**Found:** at the review of #1516, R-2669, 2026-12-12.

**The mechanism.** `sync mark` asks `sync.mark.confirm` on a new run even when it plans no playlist to mark (`sync/mark_cli.py`, `sync_mark`), and since R-2669 withdraws that gate only when the same run is planned again in place. The pass's owned step owes the mark while `sync land` reads the playlist unmarked (`cli/sync_land.py`, `_owned`). If the two readings ever differ, the step plans a fresh run at a gate that marks nothing, withdraws it on the next pass, and plans a fresh one again on the pass after, one more withdrawn run record each time. The legacy `DOWNLOADED ` prefix was one such difference, and R-2669 now reads the playlist as the mark does.

**Measured cost.** Driven in the review with the legacy prefix, before the fix: passes 2 and 4 withdrew, passes 3 and 5 offered an Apply that marks nothing under a new run. With the prefix read as the mark reads it, no other difference was driven, so the reachability is unmeasured. The base offered that Apply on every pass.

**Closes when:** a fresh `sync mark` with nothing to plan ends NO_OP with no gate, as `sync twins` does, or the pass owes a mark only by the verb's own plan.

---

## R-2676. A tag rows copy anywhere in a row's history keeps the backfill from offering it, whatever Cratekit wrote after

**Found:** at review round two of #1518, U1117, 2026-12-12.

**The mechanism.** `genre_backfill._judged` leaves a row `copied-from-a-hand-change` when any `tag rows` session record or log row names a copy for it, with no ordering by time, so a later `tag set` of the same row (a person's own choice through Cratekit) does not make it offered.

**Measured cost.** Driven by the reviewer (probe P8); under offering only, the row stays filed twice. How many rows have such a history is unmeasured.

**Closes when:** the copy and the evidence are compared by time and the later decides. Ledger only.

---

## R-2677. The backfill cannot tell a track a person dragged into an Electronica / Other band from one a routing pass filed there

**Found:** at review round one of #1518, U1117, 2026-12-12.

**The mechanism.** `crate adopt backfill` offers on `held.holds(fallback)`, the declared band subs, so a track a person put in one of those bands by hand, whose genre Cratekit wrote and which names another folder, is offered and `adopt move` takes it out. A playlist a person made in the folder keeps the track and its Favorites; a hand drag into a declared band does not, the shape U339 accepted for `tag set`.

**Measured cost.** Not driven on real data; no record tells the two memberships apart.

**Closes when:** a record of which memberships a routing pass made exists and the backfill asks it. Ledger only.

---

## R-2678. A too coarse word that a taxonomy files into a bucket other than the fallback records the fallback, not that bucket

**Found:** at review round one of #1518, U1117, 2026-12-12.

**The mechanism.** `bucket_was` asks `named_bucket` first, then the fallback for a too coarse word; a taxonomy whose too coarse word is an alias of another bucket records that bucket, and one routed by the fallback tier alone records the fallback. The shipped taxonomy has neither shape.

**Measured cost.** Not in the shipped taxonomy; whether the active one has such a word is unmeasured.

**Closes when:** an active taxonomy is found with such a word. Ledger only.

---

## R-2679. The backfill ignores the tag write log's unreadable line count

**Found:** at review round two of #1518, U1117, 2026-12-12.

**The mechanism.** `genre_backfill.read_records` reads `tag_write_log.read().rows` and drops `.unreadable`, so a torn line, which could have named a write or a copy, is counted nowhere and the plan does not say it could not read it.

**Measured cost.** Read, not driven. The session record is the copy check that matters and is read whole, so a lost log line costs fewer offers, not a wrong one.

**Closes when:** the plan counts the log's unreadable lines and says so beside the counts. Ledger only.

---

## R-2680. A genre move entry outlives a later move to a word no folder takes, and adopt move lists the row no-reading every run

**Found:** at review round one of #1518, U1117, 2026-12-12.

**The mechanism.** `tag set` blank to Deep House records Electronica / Other; a later `tag rows` to a word only the fallback tier places names no bucket, so `record`'s per row `into` is empty and the entry stays. `adopt move` then lists the row `no-reading` on each run.

**Measured cost.** Driven by the reviewer; nothing is removed, the listing repeats.

**Closes when:** `record` spends an entry whose row's new word files it into the fallback bucket. Ledger only.

---

## R-2681. A row whose old genre only the fallback tier placed records no move out of Electronica / Other

**Found:** in the plan of #1518, U1117, 2026-12-12.

**The mechanism.** `genre_moves.bucket_was` gives the fallback bucket for a blank old word and a too coarse one, as the brief names, and nothing for a word no tier but the fallback places (a word no folder takes). Adoption files neither, but a routing pass that used the fallback may have put such a row in Electronica / Other; once a tag verb gives it a genre, nothing records its move out.

**Measured cost.** Not driven on a real library; how many rows carry such a word in Electronica / Other is unmeasured. Such a row stays filed twice, as every row did before U1117.

**Closes when:** the attended sitting's count shows such rows, and `bucket_was` names the fallback bucket for a fallback tier word too, where the tree holds the row there. Ledger only.

---

## R-2682. Neither half of bucket_was's fallback rule is killed alone, since the shipped taxonomy lists the blank word as too coarse

**Found:** at review round one of #1518, U1117, 2026-12-12.

**The mechanism.** `bucket_was` names the fallback for `not word.strip() or is_too_coarse_as_source(word)`, and the shipped `too_coarse_as_source` holds `""`, so removing either half leaves the other answering. The several genres file check in `genre_backfill._judged` is likewise unpinned by a test that writes two genre values.

**Measured cost.** A maintainer facing gap; a taxonomy without `""` in the list is the only one where it matters.

**Closes when:** a test on a taxonomy without the blank word pins each half, and a two value genre file pins the check. Ledger only.

---

## R-2683. A row whose genre Cratekit wrote before the tag write log, with no hand mark or retag answer, is never offered by the backfill

**Found:** in the build of #1518, U1117, 2026-12-12.

**The mechanism.** `crate adopt backfill` offers a row only on a write on record: the tag write log (from U1103, 2026-12-10, kept 90 days), the file's genre hand mark, or an accepted `tag retag` answer. A row given its genre earlier by `tag rows` from a file a catalogue answer filled, or by `tag folder`, has none, so it is listed `no-write-on-record` and stays in Electronica / Other beside its folder.

**Measured cost.** Unmeasured until the attended rehearsal counts the plan's `no-write-on-record` rows against the about 950 the card names.

**Closes when:** the attended sitting reads the count; a person may then move such rows by hand or ask for a wider rule. Ledger only.

---

## R-2684. tag rows and tag suggest record a genre move but their answer does not name crate adopt move

**Found:** in the build of #1518, U1117, 2026-12-12.

**The mechanism.** `tag set`'s answer names `crate adopt move` where a row leaves a genre folder (U339); `tag rows` and `tag suggest` now record the same entries (U1117) and say nothing of the move, so a person reads the next step only in the guide.

**Measured cost.** A wording gap; the entries wait for the next `adopt move`, which a sync pass's filing runs anyway.

**Closes when:** both answers count the rows recorded and name the move. Ledger only.

---

## R-2685. tag campaign's gate is bound to the backlog's digest, which does not cover the genre move entries its steps record

**Found:** at review round one of #1518, U1117, 2026-12-12.

**The mechanism.** `tag campaign` asks one gate over the backlog and applies through `tag rows` and `tag suggest`, whose plans now digest the folder each row leaves; the campaign's own digest does not.

**Measured cost.** Read, not driven. The entries are questions; `adopt move` asks its own gate before any removal.

**Closes when:** the campaign's digest covers each step's plan digest. Ledger only.

---

## R-2686. tag rows and tag suggest record their genre move entries before the commit, so a failed commit leaves them behind

**Found:** at review round one of #1518, U1117, 2026-12-12.

**The mechanism.** `rows.apply_rows` records the entries after the capture and before `commit_guarded`, U339's order, so a restore takes them back; a commit that raises leaves entries for rows whose genre did not change.

**Measured cost.** Not driven. `adopt move` asks the old folder only where the genre no longer names it, so such an entry moves nothing while the genre is unchanged.

**Closes when:** the entries are written after the commit returns, still inside the session. Ledger only.

---

## R-2687. A native landing still finds the label catalogue tree by its declared name, so after a rename it makes a second Record Labels beside it

**Found:** at the build of #1520, U1118, 2026-12-12.

**The mechanism.** `label_filing._resolve` finds the catalogue tree's folder at the playlist root by the taxonomy's display (`Record Labels`). U1118 records the folder a landing files under as the tree's root in the registry, and pair discovery leaves out every recorded root, but the landing itself never reads that root: once a person renames the tree (`LABELS`), the next native landing with label tracks makes a new `Record Labels` folder and files there, so the label folders split across two trees.

**Measured cost.** Not driven against a live library. On the fixtures both trees are left out of `crate sync pair`, so nothing reaches the account; the cost is a second folder in rekordbox the person has to merge by hand. Left by the brief, which asked only for discovery.

**Closes when:** the landing resolves the catalogue tree by a recorded root that is still live before its display, or the person's taxonomy names the tree as rekordbox does.

---

## R-2688. A label folder of a renamed catalogue tree is still offered to the account when neither a landing record nor the followed labels name it

**Found:** at the build of #1520, U1118, 2026-12-12.

**The mechanism.** For a tree renamed before any root was recorded, discovery finds the catalogue only through `label_filing.filed_folders`: a year playlist a native landing's record names, still under its label folder under a top folder at the playlist root that no keep folder names. Under that top, a folder is cut only when its name is a label those records name or a followed label; a label folder named for neither (a label since unfollowed, one built by hand), a tree no native landing filed into, and a session log that cannot be listed are offered again as new account playlists. The derived folders are read on every run and never written to the registry, since a folder written once would stick on one a person later reshapes. A followed label's name on a folder of the author's own under the same top would be cut. `crate label playlists` reads only the account, so the brief's second recording seam was taken as the landing records' read.

**Measured cost.** Driven on the fixtures (`tests/test_sync_pair_catalog.py`): an unfollowed label folder under a renamed tree is planned as `create`, on the gate where it can be skipped. Whether Phillip's `LABELS` is found whole is read at the next attended pass.

**Closes when:** the next pass lists every LABELS playlist under `not paired` with `pair_skip_folders` at its default, or a verb records a named root by hand.

---

## R-2689. A set landing that pushes a playlist already in INBOX down now rehearses, and its rehearsal refuses with no remedy named

**Found:** at the review of #1521, U1119, 2026-12-12.

**The mechanism.** Since U1119 a landing leaves INBOX newest first in its own
commit, so every playlist already in INBOX that its new playlist pushes down
is a change to the rehearsal rule (`native_plan.inbox_moves`, classified by
`land_native.classify`), and the landing is rehearsed. A set landing whose set
holds a track an earlier landing brought in (a set's second part, the usual
way a mix lands) rehearses into R-1870: the copy's ownership view reads only
the area's clones, the live plan calls the track owned, and the rehearsal
refuses `decision-stale`; the live apply is then refused `rehearsal-required`.
Round two of the review found the refusal wider than R-1870: beside its
member lines the copy's plan differs in `batch_playlist`, `playlist`,
`set_playlist.playlist`, `set_playlist.name`, `posted_fallback` and
`inbox_leftovers`, read from session records the rehearsal area does not
hold, so a forced rehearsal of a set's second part refused before U1119 too.
`tests/test_u135_set_inbox_join.py` drove it: the second part could not land
until the reorder was stood out of that test.

**Measured cost.** Driven in the suite, not on the live library. The set does
not land until INBOX is already in order (`crate inbox rotate` first, whose
rehearsal passed in that state, so the set's part pushes nothing down), or
until `intake set` refreezes its reports for R-1870's half; no refusal names
either step. Before U1119 such a landing only added and was not rehearsed.

**Closes when:** a set landing's rehearsal plans against the live session
records and files (R-1870 and the record lines), or the refusal names a
remedy. Phillip answered on #1521 on 2026-12-12 to keep the renumbering a
change, so the rehearsal stays and R-1870 is the fix. It meets the board bar (c): a set a DJ
needs lands only after a step nothing names.

**Closed 2026-12-12, R-2689 (issue #1528).** The landing's planner takes the
library whose session records and files the set's reads ask
(`land_native.native_planner`), and the rehearsal's area plans with the live
library's (`land_cli._rehearse_in`): the recorded INBOX and set playlists, the
leftovers and the library view read as the live plan reads them, and every
write stays the area's. A set's part that pushes INBOX down rehearses equal
and lands with neither `crate inbox rotate` nor `intake set` first
(`tests/test_r2689_set_part_rehearsal.py`).

---

## R-2690. The binding's move out of INBOX still lowers the Seq of a removed row above it, though the order leaves removed rows alone

**Found:** at the review of #1521, U1119, 2026-12-12.

**The mechanism.** `inbox rotate` moves a batch into Old through the
binding's `move_playlist`, whose close up of the old parent lowers every row
above the moved one by one, a removed row included. U1119's renumbering never
touches a removed row, but the close up before it already has; the
confinement check allows it, since INBOX is a parent a node left.

**Measured cost.** Driven by the review on a fixture: a removed row at `Seq` 4
reads 3 after one batch moves out. rekordbox does not show a removed row, so
nobody sees it. The behaviour predates U1119.

**Closes when:** the move sets the parent and position itself, or the brief's
"removed rows keep their Seq" is read as the renumbering's alone.

---

## R-2691. A rotation a pass left waiting and approved after local midnight is refused decision-stale

**Found:** at the review of #1521, U1119, 2026-12-12.

**The mechanism.** The pass dispatches `inbox rotate --if-writes` with no
`--as-of`, so the run ages batches against the day it runs; an answer resumed
the next day plans against another day, every age one more, and the digest
moves.

**Measured cost.** Driven by the review with the date patched a day on: exit
11, `decision-stale`, nothing written. The next pass plans it again in place.

**Closes when:** the pass names the day in the run's command line and plans it
again in place under that day, or the refusal is accepted as the cost.

---

## R-2692. A waiting rotation run again by hand without `--if-writes` keeps an empty gate waiting

**Found:** at the review of #1521, U1119, 2026-12-12.

**The mechanism.** `inbox rotate` withdraws a gate it left waiting only under
`--if-writes` (`rotate_cli.inbox_rotate`); without the flag an empty plan
still asks, as the verb always has, so `crate --run RUN inbox rotate` over a
run whose rotation was applied another way exits `decision-required` and
leaves the run waiting with nothing to write. `sync mark` withdraws on any
rerun.

**Measured cost.** Driven by the review's round two on a fixture. The pass,
`--continue` and the crate-sync skill all carry `--if-writes`, so only an
undocumented hand command reaches it, and answering it writes nothing.

**Closes when:** the verb withdraws on any rerun under a run that showed its
gate, or the empty question is kept as the verb's rule.

---

## R-2693. A gap or a removed row in INBOX makes the landing's plan name a playlist the write never moves

**Found:** at the review of #1521, U1119, 2026-12-12.

**The mechanism.** `native_plan.inbox_moves` reads every count of new
playlists from none to all the plan could make, and names a row any of them
moves; with a gap or a removed row the count the write makes can leave that
row's `Seq` where it was. The wider net is deliberate, since a narrower one
would let a marked handle refuse its own renumbering.

**Measured cost.** Driven by the review's round two on three INBOX shapes:
one rehearsal the landing did not need, or for a set's part the refusal of
the set residual above. The producer of the gap, a person removing an INBOX
playlist in rekordbox, was not driven.

**Closes when:** the plan knows how many playlists the write makes, or the
cost is accepted.

---

## R-2694. The Bandcamp verb's printed landing command names no rehearsal, and nearly every native landing now needs one

**Found:** at the review of #1521, U1119, 2026-12-12.

**The mechanism.** `acquire/bandcamp_cli.py`'s `land_command` prints `crate
intake land FOLDER --label-from-tags`. Since U1119 a landing into an INBOX
holding other playlists is a change, so that command is refused
`rehearsal-required` until it is run with `--rehearse` first.

**Measured cost.** Not driven through the Bandcamp warning. The refusal names
its remedy (`--rehearse`), so the cost is one more command, R-2586's class.

**Closes when:** the printed command names the rehearsal, or Bandcamp lands
through `sync bandcamp`'s tail, which rehearses.

---

## R-2695. A set landing's rehearsal walks the live music folder twice, once for each plan

**Found:** at the review of #1528, R-2689, 2026-12-12.

**The mechanism.** Since R-2689 the rehearsal area's set plan builds its
library view on the live library (`set_playlist._LibraryView`, through
`match_cli.library_view`), as the rehearsal's own live plan already does, so a
set landing's rehearsal indexes the whole live music folder twice where it
indexed it once and the area's near empty folder once before.

**Measured cost.** On 3000 synthetic files a walk took 0.38 to 0.41 seconds
over three runs with a warm cache, about 0.13 ms a file; the cost on Phillip's
library and disk was not measured. Only a landing with `--set` pays it, and
only when rehearsed.

**Closes when:** the two plans share one library view, built once per
rehearsal, or a timing on the real library shows the second walk is cheap.
Ledger only.

---

## R-2696. An active taxonomy copy still declaring [intake_old] display "Old" is read as Archive with no line saying so

**Found:** at the build of #1523, U1120, 2026-12-12.

**The mechanism.** `inbox_order.archive_display` reads a declared display of
`Old` as `Archive`, so a library whose active taxonomy was copied before U1120
(the live one carries `[intake_old]` written on 2026-10-07) archives into
`INBOX / Archive` while its copy still says Old. Nothing on the rotation's
screen or in `crate doctor` names the difference; doctor's origin check only
says the copy differs from the shipped template.

**Measured cost.** None to the library: every INBOX reader (the rotation, the
mirror, the landing's order) goes through the one helper, so they agree. A
person reading the copy reads a name the tree no longer carries. Not driven
on the live copy, which a cloud session never reads.

**Closes when:** the live copy's display is edited to `Archive` by hand, or
doctor's taxonomy check names a declared `Old` once. Ledger only.

---

## R-2697. A folder named Old under INBOX is read as the Archive's old name whatever [intake_old] declares

**Found:** at the review of #1523, U1120, 2026-12-12.

**The mechanism.** `rotate.archive_kinds` and `inbox_order.child` read a
folder named `Old` directly under INBOX as the folder Archive replaced
whenever the declared display is not `Old`. With a custom display (`Attic`),
a person's own `Old` is renamed to it when no `Attic` is there, and beside
one its playlists are filed into the years and it reads just above Attic.

**Measured cost.** Driven at round one's review with `display = "Attic"`: the
person's `Old` playlist was planned to be filed. Everything is shown at the
explicit gate and rehearsed, nothing is removed. Reachable only with a custom
display; Phillip's library uses the shipped one, and no other library is
known.

**Closes when:** the legacy name is honoured only when the declared display
is the shipped `Archive`, or a person's taxonomy can name its own legacy
folder. Ledger only.

---

## R-2698. The intake aging report fails every batch kept in INBOX / Archive past intake_expired_days, with a remedy that no longer exists

**Found:** at the review of #1523, U1120, 2026-12-12.

**The mechanism.** U1120 kept `reports.intake_expired_days` for the intake
aging report alone (`modules/reports/aging.py`), which bands every grouping
under the intake display at any depth, `INBOX / Archive / <year>` included.
An archived batch now stays there for good, so every one past 90 days is
banded expired, a band that meant the rotation would remove it.
`config_validate` also still refuses an `intake_expired_days` below
`intake_stale_days`, a pair the rotation no longer reads.

**Measured cost.** Driven at round one's review on an export of rekordbox's
shape (INBOX holding a batch, `Archive / 2026` holding one landed in January):
`crate report intake-aging EXPORT --as-of 2026-12-12` exits 0 with the check
`fail expired.INBOX/Archive/2026/2026-01-05 Tidal playlists`, remedy
`complete-pending-action`, though no action remains. The live `Archive / 2026`
of 49 playlists would fill the band at once and it only grows. The export
itself is rekordbox's, so the input was built by hand rather than produced.

**Closes when:** the aging report reads Archive and its years as kept rather
than expired, or drops its expired band, and the key and its pair check are
retired by a removal card (METHOD's Retired code goes). It earns an issue on
(b): the report says something false.

---

## R-2699. A removed track of a landing that made no playlist of its own is never offered to delete review, since nothing left shows the landing stood

**Found:** at the review of #1524, U1121, 2026-12-12.

**The mechanism.** `deletion.library`'s `_landing_stands` offers a landed row's
file once rekordbox deletes the row outright, but only while the landing still
stands. It stands when some landed row is held under the UUID the landing
recorded, or when every playlist the landing made is held. Before U1121 every
native landing made a batch playlist, so the second proof was always there. A
landing whose rows all went to their own homes makes no batch. When All
Favorites, its month or the label's year were already there, it makes no
playlist at all, and its record's `collection_landed` `playlists` is empty.
Once every row of such a landing is removed outright (rekordbox's Remove from
Collection), nothing tells the removal from a restore. Its files are kept, and
U1121's fix round counts the landing on the gate under `landings with no
playlist of their own, files kept` rather than as rolled back.

**Measured cost.** Driven at the review (a hearts pass into a month already
there, the row removed with the suite's outright removal, `delete review`):
`offered 0` on the branch, where the base offered the file. Each night sync
lands a few hearts into a month that is already there, so this is the common
path for favourites, and for label releases into years already held. The
files stay on the volume and the person trashes them by hand. No file is lost
and the gate no longer says rolled back.

**Closes when:** a landing that makes no playlist leaves a fact no older
database holds that survives its rows' removal, or Phillip chooses one, such
as a playlist per landing kept outside INBOX. Earns an issue (a workflow a DJ needs,
trashing a removed favourite's file, cannot finish through the tool).

---

## R-2700. The set landing guards of U1121's homed batch, and its unsupported heart clause in the name swap, kill no test

**Found:** at the review of #1524, U1121, 2026-12-12.

**The mechanism.** Three guards survive a mutation in the review's driver and
in the unit's own table: `homed = () if set_plan is not None else ...` in
`native_plan.plan_rows`, which keeps a set landing's batch whole (U135); the
set half of `apply_rows`'s batch write, `plan.set_playlist is not None and not
accounts`, with `_record_landing_commit`'s `elif plan.set_playlist is None`;
and the `str(item.target) in writable and` clause of the name swap in
`plan_rows`, which keeps `Favorites` in the name of a batch holding an
unplaced heart left in staging (a held sample rate, U1077).

**Measured cost.** None driven. No fixture lands a set with hearts or a label
plan beside it, so whether that input can be produced is unmeasured. The
unsupported heart case changes only the batch's name.

**Closes when:** a test lands a set with a heart beside it and a pass whose
only unplaced heart stays in staging. Ledger only.

**Closed 2026-12-22, U1189 (issue #1678).** `tests/test_u135_set_inbox_join.py` lands a set with a heart beside it through `intake land` (row A7) and a set whose every file an account playlist claims (A10), and `tests/test_intake_land_homed_native.py` a pass whose only unplaced heart stays in staging (A8). The set half of the batch write (A9) is driven at `native.apply_rows` directly, since no verb produces a set plan with every row homed (two candidates driven, neither does). A7 to A9 are in `docs/mutation/u1189.md`, A10 past its cap, all killed.

---

## R-2701. A restore of a landing that made no playlist is counted with the landings whose tracks were removed, not as rolled back

**Found:** at the review of #1524, U1121, 2026-12-12.

**The mechanism.** `deletion.library.landed_absences` puts a landing whose
record names no playlist made, and whose every row is gone, under `unproven`.
The gate counts those landings as `landings with no playlist of their own,
files kept`. A clean `crate restore run` of such a landing leaves exactly that
signature, so it is counted there rather than as `landings read as rolled
back`, the line it took before the fix round.

**Measured cost.** Driven at round two: a restore of a landing that made no
playlist shows the new line and not the rolled back one. Its files are kept
either way, and the line is true (it made no playlist of its own). Only the
gate's grouping changed.

**Closes when:** the session record a `crate restore run` leaves is read to
tell a restored landing apart, and counted as rolled back. Ledger only.

---

## R-2702. A landing that made no playlist of its own still keeps a removed track's file, until Phillip chooses between keeping the files and a marker

**Found:** at the build of #1533, R-2699, 2026-12-13.

**The mechanism.** Since U1121 a landing whose every row goes to a home already there (All Favorites and its month, a label's year) makes no batch playlist. `deletion.library.landed_absences` offers a landing's absent rows only while `_landing_stands`: one of its rows held under its recorded UUID, or every playlist it made. Driven on the fixture at #1533 (a homes only and a label only landing), such a landing writes the content row, its memberships (All Favorites and the month, or the year, and INBOX / Analyze), an artist, album or genre row only when it mints one, INBOX / Analyze only when the library has none, and the update count; it updates no playlist row it joins. rekordbox's Remove from Collection deletes the content row and every row naming it (A178, A185, A252) and the album only it named, and orphan genres go at the next launch. The minted artist is the one exception and depends on the version: 7.2.19 deleted it (A178, A185), 7.2.20 kept it (A252), why unmeasured. So no fact that holds on every measured version tells the removal from a restore to before the landing once every row is gone, and the files are kept and counted as `landings with no playlist of their own, files kept`.

**Measured cost.** A track removed that way keeps its file on the volume until it is trashed by hand; nothing is lost and the review says so on its gate. A restore to before the same landing reads the same and keeps its file too, pinned by `tests/test_intake_land_homed_native.py`.

**Closes when:** Phillip answers the question on #1533. Keeping the files (recommended, taken) closes it as it stands. A marker playlist per such landing kept outside INBOX, a later landing recording which earlier landings it found standing, or the landing recording the UUIDs of the artist rows it mints (a partial proof, sound only while rekordbox keeps an orphan artist as 7.2.20 did) is a new card. Ledger only: the files are kept, so no data is at risk.

---

## R-2703. With no [intake_old] declared, the intake aging report still fails a batch left in INBOX / Archive

**Found:** at the review of #1531, R-2698, 2026-12-13.

**The mechanism.** `report intake-aging` names the kept folders from the
active taxonomy's `[intake_old]` (`inbox_order.archive_display`). An active
copy with that section deleted names none, so a batch already filed in
`INBOX / Archive / <year>` is aged again and, past
`reports.intake_expired_days`, reads expired with the remedy
`complete-pending-action`.

**Measured cost.** Driven by the review on a fixture export with the section
removed: the Archive batch reads expired. The producer, a person deleting the
section after a rotation has run, was not driven; the rotation itself refuses
to run without it, so reachability is unmeasured.

**Closes when:** the report reads the shipped `Archive` as kept even with no
`[intake_old]`, or the taxonomy refuses removing the section while its folder
holds playlists. Ledger only.

---

## R-2704. crate master refuses a split set holding a part with no samples, as an encoder failure

**Found:** at the round two review of #1536, U1122, 2026-12-14.

**The mechanism.** A WAV, AIFF or FLAC holding no samples probes with no
length, and the decode `_length` falls back to ends at `time=N/A` ("Output
file is empty"), so the run refuses `encoder-failed`, "reported no usable
length, and decoding it gave none", before anything is written. The left out
branch for a part of zero length in `scan_span` is reached only by a stand-in.

**Measured cost.** Driven by the reviewer on five files ffmpeg wrote with
`-frames:a 0`, through the verb: the whole set is refused until the empty
part is taken off the command line, and the reason names the encoder. Whether
a DJ recorder leaves a header only file is not measured; an unfinished
recording with samples probes fine and is left out when silent.

**Closes when:** an empty part is told apart from an unreadable one (packet
count and size), left out and named with its own warning, an unreadable one
still refused. Ledger only.

---

## R-2705. crate master reads a file system the mount table does not name as having no file size cap

**Found:** at the build of #1536, U1122, 2026-12-14.

**The mechanism.** `mastering.filesystem_type` reads `/proc/self/mountinfo`
on Linux and the `mount` listing on macOS. When neither can be read, or the
path's mount is not listed, it returns an empty type, which
`FILE_SIZE_CAPS` treats as uncapped, so the 4 GiB check is skipped and only
the free space check runs.

**Measured cost.** Not driven: every reader driven (ext4, tmpfs, an msdos
volume named with a space and brackets in the macOS listing) named its type.
A FAT32 destination whose type could not be read would fail at the encode, as
before this unit.

**Closes when:** the type is also read from `statfs` itself (`f_fstypename`
on macOS), or an unreadable type is said in the report. Ledger only.

---

## R-2706. crate job show reports a finished master with counts only, not its cuts, lengths or notices

**Found:** at the round two review of #1536, U1122, 2026-12-14.

**The mechanism.** The master report is kept per item under the queue root
and read back only by `crate master ... --job ID`. A job driven by `crate job
resume ID` and read with `crate job show ID` (`cli/jobs.py`) shows its state
and counts, the pattern every verb keeping per item reports shares.

**Measured cost.** Driven by the reviewer: `job show` said succeeded with no
cuts, parts left out or lengths. Rerunning `crate master ... --job ID` on the
finished job shows them.

**Closes when:** `job show` reads a verb's kept reports. Ledger only.

---

## R-2707. crate master's loudness range notice suggests a longer drift window, which the verb does not take

**Found:** at the build of #1536, U1122, 2026-12-14.

**The mechanism.** `mastering.notices` prints `loudness-range-dropped` when
the range falls by more than 2 LU, suggesting a longer drift window, as the
card asks. The window is `Settings.drift_window`, which `crate master` does
not expose; the card puts the drift settings out of scope. `docs/GUIDE.md`
says so.

**Measured cost.** A person told to raise the window cannot from the verb.

**Closes when:** the verb takes a drift window, or the notice names what the
person can do instead. Ledger only.

---

## R-2708. crate master's room check does not credit the master an overwrite replaces

**Found:** at the build of #1536, U1122, 2026-12-14.

**The mechanism.** `mastering.check_room` counts the master's estimated size
against the destination's free space, but under `--overwrite` the existing
master at the same path is replaced, so its bytes come back. A destination
with room for one master but not two refuses `destination-too-small` on a
rerun with `--overwrite`.

**Measured cost.** Not driven. The refusal is the conservative error, before
any work, and names `--output-dir`; moving the old master aside works too.

**Closes when:** the check subtracts the size of a file it will replace.
Ledger only.

---

## R-2709. A mastered night with no stored length cuts its last set short by the progress time's rounding

**Found:** at the review of #1537, U1123, 2026-12-14.

**The mechanism.** `master split` reads the master's length from its container, or else from the last `time=` a decode prints (`mastering._length`), which ffmpeg rounds to a hundredth and reads late. A FLAC written to a pipe carries no length, so the last set ends early: driven by the reviewer on a 3605.000 s piped FLAC read as 3604.97 s, the last set 1323 samples short and its fade out ending at about 3 percent gain rather than silence.

**Measured cost.** About 30 ms off the end of the night and a fade that does not reach silence. Reachability not measured: `crate master` writes to a seekable file, so its masters carry a length.

**Closes when:** a master with no stored length is measured by counting its decoded samples, or refused. Ledger only.

---

## R-2710. The renames that put a split's files in place can stop partway and leave partial files

**Found:** at the review of #1537, U1123, 2026-12-14.

**The mechanism.** Once every file of a split is whole, each hidden partial is renamed over its final name in turn (`master_split.split`). A rename that fails, as when a final path is a directory under `--overwrite`, stops the loop: the files before it are in place, the partials after it stay on disk.

**Measured cost.** Not driven past the reviewer's reading; the only route found is contrived.

**Closes when:** a final path that is not a regular file is refused before any write, and a failed rename removes the partials left. Ledger only.

---

## R-2711. A split says nothing of the audio before its first cue, takes a lowercase cut as a DJ, and calls a float master bit identical

**Found:** at the review of #1537, U1123, 2026-12-14.

**The mechanism.** Three edges of `master split` read and left: a first cue later than `0:00:00` drops the head of the master with no line in the report; a row named `cut` in lower case is a DJ of that name with a set of its own, since only `CUT` drops a span; and a WAV master in float or 32 bit integer samples is written as 24 bit FLAC with no note, so the guide's "bit identical" and "at the master's bit depth" do not hold for it. A name whose title fits a file name but whose hidden partial name passes 255 bytes fails at the encode rather than before it.

**Measured cost.** Read, not driven. `crate master` writes 16 or 24 bit FLAC, so the last needs a master made elsewhere.

**Closes when:** the report names the audio before the first cue, `cut` in any case is a cut or refused, and a master outside 16 and 24 bit integer and a name too long for its partial are refused before any write. Ledger only.

---

## R-2712. A split's stray file check compares names exactly, so a volume that changes their case or Unicode form can refuse a rerun

**Found:** at the review of #1537, U1123, 2026-12-14.

**The mechanism.** Before any write, `master split` refuses a format folder holding a visible file it would not write, comparing each entry's path with its planned outputs exactly. An HFS+ volume stores names decomposed, and a case insensitive volume keeps a file under its old case, so the split's own earlier files can read as strays. Simulated on Linux by the reviewer: DJs with accented names, their outputs renamed to the decomposed form, a rerun under `--overwrite` refused naming its own files.

**Measured cost.** Not driven on a real HFS+ or case insensitive volume; the refusal names the files and nothing is written, so the cost is a rerun into another folder.

**Closes when:** an entry is planned when it is the same file as a planned output (`os.path.samefile`) or its name matches after normalising case and Unicode form. Ledger only.

---

## R-2713. A database path written with a dot dot segment passes the backup exclude guard for the share and the database

**Found:** at the review of #1541, U1124, 2026-12-16.

**The mechanism.** `_backup_exclude_refusal` takes the database path relative
to the root with `Path.relative_to`, without normalizing it, while the
containment check reads it through `is_inside`, which does. With `db_path =
<root>/x/../db/master.db` and `exclude = ["db/share"]`, the config loads and the
walk leaves out `db/share`. `_library_excludes` has the same gap, emitting
`/x/../db/master.db`, which matches nothing, which predates U1124.

**Measured cost.** Driven by round two's review on a fixture config. The
producer is a hand edited database path; the wizard writes a plain one, so how
reachable it is was not measured.

**Closes when:** the database path is normalized once where the config is
loaded, or refused when it is not plain. Ledger only: the producer is a hand
edited non standard spelling, as with the state folder's.

---

## R-2714. A backup exclude entry differing from the folder only by case or Unicode form leaves nothing out while doctor names it

**Found:** at the review of #1541, U1124, 2026-12-16.

**The mechanism.** The files walk matches names exactly, and rclone's filters
are case sensitive by default, so `exclude = ["recorded things"]` against a
folder named `Recorded Things`, or a composed name against a decomposed one,
leaves nothing out on either side. Doctor's files portion age still names the
entry as left out. The validator folds case and Unicode form only to refuse
more, never to match the folder on disk.

**Measured cost.** Reasoned from the walk's regex and rclone's documented
default; not driven on macOS or with a real rclone, which the container lacks.
What a person pays is a backup slower than expected, never a file lost: the
folder is sent as before.

**Closes when:** doctor checks each entry against the folder on disk and says
when it names nothing there, or the walk and rclone match case insensitively
on a case insensitive volume. Ledger only: the cost is time, and nothing is
lost or unsent.

---

## R-2715. A restore into a target that already holds a left out folder copies the mirror's older copies over it

**Found:** at the review of #1541, U1124, 2026-12-16.

**The mechanism.** U1124 decided that the restore mirror keeps the library's
own excludes, so `crate restore run --from-backup` brings back whatever the
mirror holds of a folder `backup.exclude` names. That copy can be months old,
since the backup stopped sending the folder. Into a target that already holds
the folder, `rclone copy` replaces a newer file whose size or time differ with
the mirror's older one, and brings back files deleted since.

**Measured cost.** Not driven: the container has no rclone. The GUIDE's
restore examples restore into an empty target, where nothing newer exists to
replace; whether a restore into a full target is reachable was not measured.

**Closes when:** the restore mirror leaves out a folder the target already
holds and `backup.exclude` names, or says so in its plan. Ledger only: the
documented use restores into an empty target.

---

## R-2716. A state folder spelled with a leading dot segment passes the backup exclude guard

**Found:** at the review of #1541, U1124, 2026-12-16.

**The mechanism.** `_validate_backup_exclude` compares each entry with
`library.state_dirname` as written. With `state_dirname = "./.cratekit"` and
`exclude = [".cratekit"]`, `validate()` returns nothing, the mirror's excludes
gain `/.cratekit/**`, and the files backup leaves the state folder out.
`state_dirname` itself is not validated at all, which predates U1124.

**Measured cost.** Driven by the review on a fixture config: the state folder
is left out of the files mirror. No config is known to spell the state folder
this way, and the wizard writes `.cratekit`, so how reachable it is was not
measured.

**Closes when:** `state_dirname` is validated as plain names joined by single
slashes, or the exclude guard normalizes it before comparing. Ledger only: the
producer is a hand edited non standard spelling.

---

## R-2717. A quick run sends a renamed file whole, since only a full check moves it on the remote

**Found:** at the build of #1544, U1127, 2026-12-17.

**The mechanism.** U1127 gave the full mirror `--track-renames` on the hash strategy, so a file renamed or moved in the library whose content is the same is moved on the remote. The quick run, which is every daily backup between the weekly full checks, cannot: it is `rclone copy` over a list of paths with `--no-traverse`, and rclone tracks renames only in a `sync` that lists the destination. So a resort or a filing that moves a hundred files sends each whole, and the old names go to the dated archive.

**Measured cost.** Not measured, which is why it is not built: how many of the files a quick run sends are a removed file under another name was unknown at the sitting of 2026-12-16 (38.5 GB in 923 audio files, reasons unread). U1127 counts it from now on: a quick run's outcome carries `rename_candidates`, the added files that are a removed one's size and modification time, and their bytes.

**Closes when:** the count over a few sittings says the bytes are worth it, and the quick run gains a step ahead of its sends that, for each candidate pair, reads the remote's hash of the old name and the local hash of the new one and moves the file on the remote only when they match, leaving the send and the archive after it unchanged so a move that fails costs nothing. Or the count says it is not worth it. Ledger only: a slower backup, nothing lost.

---

## R-2718. A verb run days after a pass joins that pass's timing record

**Found:** at the build of #1544, U1127, 2026-12-17.

**The mechanism.** The pass's timing record holds the latest pass and stays open until another pass replaces it. A named verb run on its own appends to it whenever it runs: `crate organize` or `crate sync removed` a week after the last pass is a row on that pass's record, with its own start and end, and so is a verb run before the sitting's pass but after the one before it. Nothing ties a verb to a pass but the order they ran in.

**Measured cost.** None driven on a real sitting. A reader of `crate sync land --timings` sees each row's own instants, so a stray row is visible by its date, and the record is bounded at 400 rows with what is past it counted. The crate-sync skill reads the record right after its last verb.

**Closes when:** the record closes itself to verbs after a stated quiet time, or a sitting shows the stray rows never mislead. Ledger only.

---

## R-2719. The bytes a backup says it sent count what rclone moved on the remote

**Found:** at the build of #1544, U1127, 2026-12-17.

**The mechanism.** `comparison_report` reads `sent_bytes` off rclone's `bytes` total, and doctor's backup age line and the menu bar app say it as what the run sent (U1102). On rclone 1.60.1 driving a local folder remote, that total also counts every file rclone moved server side: the old copy of a changed file going into the dated archive, a removed file archived, a rename under `--track-renames`. A 5 KB file replaced read as 10 KB sent.

**Measured cost.** Driven on rclone 1.60.1 against a local remote only. On the Mac's rclone and Google Drive it is unmeasured: later rclone versions count server side moves apart, and whether the total there is inflated is not known. Where it is, the line overstates an upload by the size of what was archived, up to double for a run of rewrites. U1127's `uploaded_bytes`, the walk's own sizes of the files logged as copied, does not depend on it.

**Closes when:** a sitting reads one files backup's `comparison.sent_bytes` against its `measures.uploaded_bytes`; if they differ, the line and the app say `uploaded_bytes` where it was read. Ledger only until that reading: the producer on the live setup was not driven.

---

## R-2720. The retry of a failed quick run has no test over a real rclone

**Found:** at the build of #1544, U1127, 2026-12-17.

**The mechanism.** U1127 changed what a quick run that fails leaves: the last good record with its fed paths marked unknown, where before it left none. `tests/test_backup_quick.py` held the old rule over a real rclone (`test_a_quick_run_that_fails_midway_resets_no_age_and_leaves_no_record`). A test that needs a real rclone fails in the cloud container for the machine's reason, and a new or renamed one reads there as the branch's own failure, so the old test was removed and the new rule is held over a stand in at the runner seam (`tests/test_backup_measures.py`): the record kept, its entries, the token, and the next plan's kind and fed paths. What no committed test shows is the remote itself after the retry.

**Measured cost.** Driven once by hand in the container, with rclone 1.60.1 on a local folder remote, before the test was removed: for a failure in the send and in the archive, the retry was a quick run that listed nothing, the mirror then equalled the library, and the run after it was a skip. Nothing a person pays today; a later change to the retry is not caught by the Mac's battery.

**Closes when:** a session on the Mac, where a real rclone is installed, adds that test to `tests/test_backup_quick.py` under a name that says the new rule: an added and a removed file, a `Counting` runner failing `quick-send` and then `quick-archive`, the record read back with both paths unknown, the retry quick with no mirror command, the mirror equal to the library after it, and the plan after that a skip. Ledger only.

---

## R-2721. The write snapshot store holds thirty days of whole database copies on the volume

**Found:** at the build of #1544, U1127, 2026-12-17.

**The mechanism.** Every guarded write session keeps a whole copy of the database in the store under the state folder's history, and U1101's rule keeps the newest five and every one under thirty days. A sync sitting makes about ten such writes (the landing, the adopt, the clear, the pairs, the marks, each resort), so the rule's floor is the thirty days, never the five.

**Measured cost.** 82 GB on the volume at the sitting of 2026-12-16, about 50 captures of 0.29 GB in the five days before it; at that rate about 300 captures and 85 GB held at any time, growing with the database. U1127 stopped the files backup sending them (15 GB of that sitting's 66 GB); the disk is still used. Captures older than the rule and made before 2026-12-11 are `crate restore prune`'s to remove at its gate.

**Closes when:** Phillip decides whether thirty days of rollback points per write is what he wants on the volume, or a rule by count or by size; a change to retention is a guard's change and its own card. Ledger only: disk, nothing lost.

---

## R-2722. A marked track given another genre and then a band answer sits in the old folder's Peak playlist and the new one until adopt move runs

**Found:** at the review of #1542, U1125, round two, 2026-12-17.

**The mechanism.** A mark, and a band chosen on the phone for a marked file, act only in the genre folders that file the track now (`organize.mirror_edits._peak_memberships`). After `tag set` gives a marked track another genre, the phone's band answer makes or joins the new folder's Peak playlist and leaves the old folder's, since leaving a genre folder is `adopt move`'s (U339), which takes a marked track out with its genre. A clear, by contrast, leaves every Peak playlist the track holds (round two's fix).

**Measured cost.** Driven by the reviewer: `tag peak`, `tag set "Afro House"`, a phone `high` answer, and the track is in Afro House / Peak and Deep House / Peak. `tag set`'s own closing line names `adopt move` as the next step, which settles it; `tests/test_peak_adopt.py` holds the planner's half. The whole walk through `adopt move`'s worker was not driven here.

**Closes when:** the walk is driven end to end with `adopt move` applied, or the band answer leaves a Peak playlist of a folder the genre no longer files. Ledger only.

**Closed 2026-12-17, U1126 (#1543).** A phone's Low, Med or High answer on a marked track now takes the mark off and refiles the track by the resort's rule, which leaves every Peak playlist it holds, the old folder's included; `tests/test_peak_swipe.py` drives a track marked in one genre, given another, then answered High, ending in the new folder's band alone.

---

## R-2723. A track dragged into a Peak playlist in rekordbox without the mark is kept by adopt move, and still moved by a phone's band answer or an account edit and given its level's band by the next resort

**Found:** at the review of #1542, U1125, round one, 2026-12-17.

**The mechanism.** A track is Peak when its file carries the mark. One a person drags into a Peak playlist in rekordbox carries none. `adopt move` lists it as left, `in-peak-without-the-mark`, and never moves it out (`adopt.move.unmarked_in_peak`). Two things a person does still move it: a phone's Low, Med or High answer (`swipe apply`, the general refile) and an edit on the account that puts it in a band, each of which takes it out of the Peak playlist for the band named. And `route resort`, which adds and never removes, adds it to the band its level names, so it then sits in both.

**Measured cost.** Driven by the reviewer on U1024's fixture: a hand made Deep House / Peak holding unmarked row 1, then a phone `high` answer, and row 1 leaves Peak and joins High. The answer is the person's own, so what is lost is a placement they made by hand and then answered over. `docs/GUIDE.md` says so and names `crate tag peak` as how to keep it.

**Closes when:** Phillip says a hand placed, unmarked Peak track should be treated as marked (the phone's answer then asks, or `adopt move` offers to mark it), or confirms the mark is the only thing that makes a track Peak. Ledger only.

---

## R-2724. Every adopt move plan's digest changed once with U1125, an unmarked library's too, by the zero count for the new left reason

**Found:** at the review of #1542, U1125, round one, 2026-12-17.

**The mechanism.** `adopt.move.LEFT_REASONS` gained `in-peak-without-the-mark`, and a move plan counts every reason, zeroes included, inside what it digests. So a plan built on this build differs from the same plan on the build before, whether or not any track is marked.

**Measured cost.** Measured by the reviewer, `origin/main` against the branch over seven unmarked cases: adoption plan digests equal 7 of 7, move plan digests different 7 of 7, empty plans included. A move plan approved or rehearsed on the old build reads stale once on the new one and is planned again; nothing is written wrongly.

**Closes when:** it has happened once on the live library, at the first `adopt move` after this lands. Ledger only.

---

## R-2725. A peak move finds the genre folders and band playlists by their declared names, so a band renamed in rekordbox is not left and a band of the declared name is made beside it

**Found:** at the build of #1542, U1125, 2026-12-17.

**The mechanism.** `organize.mirror_edits._peak_memberships` reads the tree as `read_tree` does, every playlist by its folder's name and its own, as the account mirror's edits and U1024's band move do. `route resort`, `rebuild` and `adopt apply` instead resolve a destination through the node map a write recorded (`rebuild.resolve_destinations`), so they follow a folder or a band a person renamed in rekordbox. A peak move does not: under a renamed genre folder the row is left whole, named `place-unreachable`; under a renamed band playlist the track is not taken out of it (its name is no band's), and a clear makes a playlist of the band's declared name beside the renamed one. A Peak playlist the move makes is not recorded in the node map either, until the next resort files into it.

**Measured cost.** Not driven: read from the two readers. No fixture renames a band playlist, and whether the live library holds one renamed in rekordbox, rather than labelled in the taxonomy copy, was not read. Where it does, a marked track sits in its renamed band and Peak both, and `converge` would say so.

**Closes when:** the peak move resolves its places through `rebuild.resolve_destinations` with the tree's convergence record, and records the node of a playlist it makes; or an attended read of the live tree shows no band or genre folder is renamed. Ledger only until driven.

---

## R-2726. U1125's peak moves were not driven through restore from a backup, adopt move's worker making a Peak playlist, or a phone showing a marked track

**Found:** at the review of #1542, U1125, rounds one and two, 2026-12-17.

**The mechanism.** Three paths were read and not driven. (1) `crate restore run` of a `tag peak` session was driven by the reviewer and puts the memberships and each file's mark back; `restore --from-backup` over such a session was not. (2) `adopt move` moving a marked track into a Peak playlist its folder does not hold yet: the plan is tested (`tests/test_peak_adopt.py`), and the worker's `trees.move_tree_membership` makes a missing target for any band, but the Peak case was not run through the worker. (3) Sift deals a card's band from the file's level (`swipe.deal_cli.energy_of`), so a marked track is shown as its level's band on the phone until U1126 adds the Peak answer.

**Measured cost.** Not driven, each of the three. The third is what a person sees today: a Peak track reads High on the phone.

**Closes when:** U1126 lands for the third; the first two are driven at an attended sitting on a copy, or in a test. Ledger only.

**The third closed 2026-12-17, U1126 (#1543).** The deal carries `hand_energy` `peak` for a track whose file carries the mark and no answer waits, and Sift shows it chosen by hand on its Peak button. The first two stay open.

---

## R-2727. A band answer on a marked track filed in two genre folders leaves the second folder's Peak playlist where that folder lacks the band chosen

**Found:** at the review of #1543, U1126, round two, 2026-12-17.

**The mechanism.** A Low, Med or High answer on a track that carries the Peak mark takes the mark off and refiles the track by `route resort`'s rule (`organize.mirror_edits._refile`), which leaves every routed playlist routing does not name. `swipe.energies._unreached` makes the answer wait only where the band chosen in the genre's own folder is missing, so where a second genre's folder holds the Peak playlist and not the band, the track leaves that folder's Peak playlist and joins nothing there; the gate says it, "not in the tree yet: Afro House / Med". `crate tag peak --clear` from the same state makes the missing band (`_peak_memberships`) and files the track in it, so the two ways of taking the mark off disagree on that folder.

**Measured cost.** Driven by the reviewer on a fixture: Deep House and Afro House both file the track, Afro House holding only High; `tag peak`, then a phone Med answer, and the track ends in Deep House / Med alone. An unmarked track does the same since U1024. The session record keeps the mark for a restore, and the next `route resort` making the band was not driven.

**Closes when:** the band answer makes a missing band place in a folder that already exists, as the peak move does, or leaves that folder's Peak playlist alone. Ledger only.

---

## R-2728. U1126's Peak answer was not driven from a real phone, through restore from a backup, or in the Mac app's gate summary

**Found:** at the build of #1543, U1126, 2026-12-17.

**The mechanism.** Three paths were not run in the cloud container. (1) Peak answered from a real phone and applied with `crate swipe apply` on the live library, read in rekordbox. (2) `restore --from-backup` over a `swipe apply` session that set or took off a Peak mark; `crate restore run` of one was driven by the reviewer and puts the memberships and each mark back. (3) The Mac app's gate summary (`app/Sources/CrateEngine/GateSummary.swift`) reading a Peak row, which by its text says "peak energy, moves from ... to ...", read and not compiled here.

**Measured cost.** Not driven, each of the three. The first is the card's own verification, owed at an attended sitting.

**Closes when:** an attended sitting answers Peak on two tracks from the phone, runs `crate swipe apply`, and reads both in their genre's Peak playlist and out of High; the other two are driven in a test or on a copy. Ledger only.

---

## R-2729. The unproven root test after a failed quick run never plans over the record it kept, so a kept record relaxing the root proof would go unseen

**Found:** at the review of #1558, U1134, 2026-12-17.

**The mechanism.** `test_an_empty_root_after_a_failed_quick_run_kept_its_record_unsettled_still_refuses` in `tests/test_backup_unproven_root.py` unmounts the library after the failed run. The files fact lives in the library's state folder, so it leaves with the volume, and the plan at the empty root is a full check that never reads the kept record: the census alone refuses it. The review made the refusal skip any plan holding an unsettled record and the test still passed.

**Measured cost.** None today: with the fact on the volume, as on the machine, no input reaches a plan that reads an unsettled record over an empty root. A later change letting a kept record bypass the root proof would pass this test.

**Closes when:** a case drives a plan that reads an unsettled record over a root it cannot prove and asserts the refusal. Ledger only.

---

## R-2730. A shared ISRC's reason names the code as given, not the folded code the provider was asked

**Found:** at the review of #1554, U1130, 2026-12-17.

**The mechanism.** `Reads.match_track` passes the row's code as given (hyphens and case kept) to `_among`, which uses it only in the reason line "the ISRC X names N provider tracks", while `_isrc_tracks` now asks the provider the folded code (U1130).

**Measured cost.** Cosmetic: the reason names a spelling the provider was not asked in. Driven by reading the one use; no decision reads it.

**Closes when:** `match_track` folds the code once and passes the fold to both. Ledger only.

---

## R-2731. The provider client's warnings no longer reach the terminal, and only its errors are named on the envelope

**Found:** at the review of #1554, U1130, 2026-12-17.

**The mechanism.** U1130 gives the `tidalapi` logger one handler of Cratekit's with propagation off (`core/client_log.py`, installed in `cli.run`). It keeps records at error level or above, which the envelope names as `provider-client-log`; a warning is dropped. The client logs a few warnings that are not about a lookup, an expired refresh token among them (its `session.py`, near line 746), which used to reach the terminal through the last resort handler.

**Measured cost.** Not driven. Whether Cratekit's own cause for a session that cannot be refreshed says as much as the dropped warning did was not measured; the login path raises its own refusal when the session is unusable.

**Closes when:** a run that meets such a warning is driven against a fake that logs it and the envelope is read; if it says less than the warning did, warnings naming the session are kept too. Ledger only.

---

## R-2732. A verb a request thread dispatches inside swipe serve is read outside any record of the serving dispatch

**Found:** at the review of #1555, U1131, 2026-12-17.

**The mechanism.** U1131 keeps, in a context variable, what a continued verb's dispatch already reported, so `run decide --continue` says each boundary line once. A new thread starts with that variable empty, so a dispatch made on another thread, such as `swipe serve`'s request threads calling the dispatcher, is never a continuation of the serving dispatch, and the serving verb's own boundary still counts the process totals those requests moved. This is origin/main's behaviour unchanged, and only a continuation subtracts.

**Measured cost.** Not driven. The verbs the swipe server dispatches make no provider calls that the review knew of, so no spend line is known to be doubled.

**Closes when:** a request thread's dispatch is shown to reach the provider or the keychain, and the serving verb's line is then read against it. Ledger only.

---

## R-2733. A playlist owned whole left by three passes is named under owned_left on every later pass, not once

**Found:** at the build of #1564, U1139, 2026-12-17.

**The mechanism.** The card asks that a playlist listed and left by three passes in a row be named once as left. `owned_left.split` names it, with no command, under `summary.owned_left` and one info row on every pass from the fourth until something about it changes, the conservative reading, so it never drops out of sight.

**Measured cost.** One line per pass in the report for each such playlist. Nothing is offered or planned for it.

**Closes when:** Phillip says whether "named once" means one report only; if so, the record keeps that it was named and the pass says nothing more until it changes. Ledger only.

---

## R-2734. A run an earlier pass left waiting for a playlist now named as left stays waiting and shown

**Found:** at the review of #1564, U1139, 2026-12-17.

**The mechanism.** A playlist three passes in a row listed and left moves to `summary.owned_left` and the pass plans no new mark or twin run for it. A `sync mark --job` or `sync twins --job` run an earlier `--pairs` pass planned for it stays waiting at its gate: `sync_owned_step.plan_owned` plans it again in place (R-2669), so `owned_gates` and the menu bar app's approval window still show it.

**Measured cost.** Driven by the review over five `--pairs` passes: passes four and five named the playlist under `owned_left` while `owned_gates` showed its mark run waiting. One Approve does what the earlier pass offered, which is still a mark or twin the playlist owes; a set export's or an export's twin run is refused by `kept`.

**Closes when:** the owned step withdraws a waiting run whose job the pass names under `owned_left`, or the app hides it. Ledger only.

---

## R-2735. A set copy in Exports that neither ledger records is still listed as owed its twin

**Found:** at the review of #1564, U1139, 2026-12-17.

**The mechanism.** `crate sync land`'s owned in full list (`sync_land._owned`) leaves out what `twins_cli.kept` names: a label's, a set's or the mirror's playlist, one `crate export` recorded in the export ledger, and one the set archive's record took. A set copy filed in the account's Exports folder that neither ledger nor the mark record holds (U1110 found such copies) is swept as intake, and once every track is owned it is listed with `sync mark --job` and `sync twins --job`, as before this unit.

**Measured cost.** Not driven against the real account; whether the two set copies sitting 131 listed are recorded is unread from the cloud. If unrecorded, they stay listed, and after three passes are named under `owned_left` with no command.

**Closes when:** the pass reads the Exports folder by `kinds.decide(cfg, kinds.EXPORTS, ...)` and leaves its playlists out, or the copies are recorded in the export ledger. Ledger only.

---

## R-2736. A set landing whose by_target gives two held members one row writes fewer than its gate counted

**Found:** at the review of #1561, U1136, 2026-12-17.

**The mechanism.** `SetPlaylistPlan.held` keys an owned member by its content id and a landed member by the target the landing makes a row of (`src/cratekit/intake/set_playlist.py`). The gate's `set tracks` and `write_members` both read it, and `write_members` still takes `dict.fromkeys` over the rows it resolves. When the native landing's `by_target` maps a landed member's target to a row an owned member already holds (a PRESENT row), or maps two targets to one row, the write holds one membership where the gate counted two, the symptom U1136 fixed for repeats a plan can see. `label_filing` has the same shape on the same `by_target`: its gate counts distinct targets and its `write` takes `dict.fromkeys` over the ids it resolves (read at the round two review, not driven, older than U1136).

**Measured cost.** Driven at the unit level with the real `facts` and `write_members` and stubbed row helpers: gate 2, written 1, left 0, in both shapes. Not reached through the real landing: three candidates were driven (`intake land --set` with an owned row at the target path the landing would choose, its file kept, its file removed, its file and folder removed) and none produces it, since the landing moved the batch to a fresh folder and nothing read as already present. Reachability is unmeasured.

**Closes when:** the native plan passes the content ids it already knows for PRESENT targets into `plan_for_landing`, so a landed member on a present row is keyed by that row, with a driven landing that reaches it. Ledger only: no driven input reaches it.

---

## R-2737. The missing arm of a set playlist's read back check kills no test on its own

**Found:** at the mutation table of #1561, U1136, 2026-12-18.

**The mechanism.** `assert_read_back` in `src/cratekit/intake/set_playlist.py` refuses a commit whose read back lacks a member the plan named, and, on a playlist this commit filled, one out of set order. Row S2 of `docs/mutation/u1136.md` empties the missing list and kills nothing across the full suite: on a filled playlist the order arm refuses the same read back, and no test reads back a playlist found by name and added to with a member absent. Its composite, C2 in `docs/mutation/u1136-composites.md`, drops both arms and is killed (1).

**Measured cost.** Not driven against a database: with the arm gone, a set playlist found by name and added to whose commit lost a member would be reported written and read back with the member missing, the product saying something false. The arm is in the code today; what is absent is a test that would notice it going.

**Closes when:** a test drives `assert_read_back` with a playlist found and added to (`added` below the members) whose read back lacks a member, and asserts `session-committed-unverified` naming it missing. Earns an issue by the board bar's (d): a guard on a path that writes kills nothing on its own.

**Closed 2026-12-18, R-2737 (#1580).** `tests/test_set_inspiration_playlist.py` drives `assert_read_back` with a playlist found by name and added to whose read back lacks a member, refused and the member named missing, and the same read back whole in rekordbox's own order, not refused; row S2 measured again in `docs/mutation/r2737.md` is killed.

---

## R-2738. A set job with no frozen name is looked up by its page's cleaned name, so a playlist made from a symbol title before U1128 is not found by it

**Found:** at the review of the branch for #1552, U1128, 2026-12-17.

**The mechanism.** U1128 cleans a page's title and uploader before they name a set (`set_common.plain_words`, called by `set_playlist.words_from_page`). A job carries a frozen name since U129, and the frozen name wins everywhere. A job queued before that freeze, or one whose set could not be named when it was queued, has none, so `names_for_job`, `set_playlist.name_found` and the redate readers recompute its name from the page. For a page whose title or uploader holds a pictograph, emoji or box drawing character, that name now differs from the one a playlist made before U1128 carries. `playlist_names` keeps the form made before U1091 as a second spelling; nothing keeps the form made before U1128.

**Measured cost.** Not driven: no job queued before this unit was read. A miss would show as a backfill planning a playlist already made, or a rename or redate not finding one, each at its own gate.

**Closes when:** a reader that recomputes a set's name tries the uncleaned spelling after the cleaned one, as `playlist_names` tries the form made before U1091, or a read of a real job store shows no unfrozen set job whose page carries a symbol. Ledger only: it needs a job older than U129 and a symbol in its page.

---

## R-2739. A night retry started before its window's last hour is not cut at the window's end

**Found:** at the plan of #1565, U1140, 2026-12-17.

**The mechanism.** A retry starts only at or before an hour before its budget window ends (`night_retry.MARGIN`), and a firing of the agent after that runs nothing. A pass that starts in time runs to its gate however long it takes, as every firing of the night does, and nothing stops it at noon.

**Measured cost.** Not driven. A pass longer than an hour started at the last slot spends past noon from the night that began the day before, within that night's call budget.

**Closes when:** the night's provider line stops a pass at its window's end, for every firing. Ledger only.

---

## R-2740. A night retry that finds the internet but cannot record its run runs no pass and says so only on its own output

**Found:** at the review of #1565, U1140, 2026-12-17.

**The mechanism.** `crate sync night --retry` writes the retry as `ran` under the staging lock before its pass, and runs no pass when that write fails (`cli/sync_night.py`), so a later slot never runs a second pass. It then answers a no op with the write's reason and writes nothing else, so `crate sync night --last` and `crate schedule show` still name the same retry as pending at its next slot.

**Measured cost.** Driven with the write stood in to fail: no pass, a no op, and `--last` unchanged. The producer, a state file that reads but cannot be written, was not driven. Each later slot repeats the same no op until the window's last hour, and the night's pass waits for the next night.

**Closes when:** the record line says the slot found the internet and could not record its run. Ledger only.

---

## R-2741. The menu bar app does not show a night retry pending

**Found:** at the plan of #1565, U1140, 2026-12-17.

**The mechanism.** `crate schedule show` gained a `schedule.retry` row and `retry` in its summary (U1140), and the app's schedule fixtures carry them, but the app's Sync and night pass section reads only the rows it already knew, so a retry pending at 04:17 shows nowhere in the menu.

**Measured cost.** Read, not driven: the app was not changed. The night's line, as `crate sync night --last` and doctor print it, ends with the retry's hour.

**Closes when:** the app shows the retry row, a Swift card. Ledger only.

---

## R-2742. A pass whose tail runs over download staging may walk into a set's own folder waiting at its gate

**Found:** at the review of the U1135 branch, #1560, 2026-12-17.

**The mechanism.** `intake land-set` keeps each set's files in `set-JOB`
inside download staging until its landing is applied. `sync land` and `label
sync --go` run their tail over staging itself; a real `tag folder
--queue-only` over staging queued a waiting set's files beside the pass's own,
and `name apply` walks the folder tree too. The landing of staging takes its
top level only, so no set file is landed by the pass. Bandcamp batch folders
inside staging had this shape before this unit.

**Measured cost.** Not driven past the queue (the tag job would search the
catalogues): a set's files may be tagged or renamed by another pass, which at
worst moves its waiting gate's digest, read `decision-stale` at its apply and
planned again by running `intake land-set` again. Unmeasured.

**Closes when:** the tail's walks over staging leave its subfolders out, or a
pass refuses beside a set folder holding files. Ledger only until a cost is
driven.

---

## R-2743. A set's track refused for good is asked of the provider again once after each landing of the set

**Found:** at the review of the U1135 branch, #1560, 2026-12-17.

**The mechanism.** `intake land-set` gives each landing of a set a missing list
and a download of its own, numbered by the landings recorded, so the part
after a landing asks afresh. A track the provider refused for good (lossy only,
unavailable) is still missing, so it is listed and asked once more in that
part; refused again, the set reads `landed`, and later runs reuse that part's
download and ask nothing.

**Measured cost.** Driven in `tests/test_intake_land_set.py`: one provider
request per such track after each landing, refused again; nothing downloaded
or misreported.

**Closes when:** a part's missing list leaves out a track an earlier part's
download refused for good, unless a person asks for it again. Ledger only.

---

## R-2744. A track two sets miss is downloaded twice when the first set stops on a refusal before its landing

**Found:** at the review of the U1135 branch, #1560, 2026-12-17.

**The mechanism.** `intake land-set` reads each set's missing list against the
library and the set's own folder only. When the first set stops on a refusal
(two files `name apply` would give one name, a failed rehearsal), the run goes
on to the next, whose missing list still lacks the shared track, so it is
downloaded again into the second set's folder. A set that waits at its gate
ends the run, so this does not happen then.

**Measured cost.** Driven at review: the fake adapter fetched the shared track
twice and both set folders held a copy. Whether the first set's later landing
files a second copy into the library was not driven (the native landing was
stood in), so that cost is unmeasured. Two uploads of one mix share most
tracks, so the shape is reachable.

**Closes when:** a set's missing list counts a file another set's folder holds
as staged and names it, or the later landing is shown to refuse or skip a copy
the library already holds. Ledger only until the landing's cost is measured.

---

## R-2745. A sweep at the 24 hour bound can remove a kept mix a pass in another process has just judged reusable

**Found:** at the review of #1553, U1129, 2026-12-17. Argued from the source, not driven.

**The mechanism.** `fetch.fetched` judges a kept recording with `_reusable`
and then unlinks its record, so no sweep reads it as waiting. Between the two
there is a window. A pass over another address in another process, sweeping
at that same moment with the download just past `fetch.KEPT_HOURS`, removes
the folder, and the reusing pass meets a missing file in the carver or the
identifier, a refusal over a recording that is gone.

**Measured cost.** Unmeasured: it needs two passes in two processes within
the same instant, at the 24 hour boundary. The reusing pass refuses loudly
and nothing in the library is touched; a rerun fetches again.

**Closes when:** the record is claimed by an atomic rename before it is
judged, so a sweep and a reuse cannot both hold it. Ledger only.

---

## R-2746. An abort recorded at a set's account gate without continuing leaves its kept mix until the day's bound and another fetch

**Found:** at the build of #1553, U1129, 2026-12-17.

**The mechanism.** `intake set` over a mix URL whose page names the set
keeps the fetched recording when it stops at `intake.set.account.confirm`
(U1129), for the run that answers the gate. An `abort` answered with
`--continue`, or followed by the verb rerun with `--run`, ends a pass that
removes it. An `abort` recorded by `crate run decide` alone, or by `crate run
retire`, reaches no code of the intake verb, so the folder stays until a later
fetch of any mix finds its download past `fetch.KEPT_HOURS` (24) and sweeps
it, or the same address is fetched again. No verb sweeps it on a schedule.

**Measured cost.** Disk space under the installation state root, a few
hundred megabytes per abandoned set, never library state. Read from the
source, not driven: `run decide` without `--continue` runs no intake code.

**Closes when:** `run decide` and `run retire` tell the owning verb an abort
was recorded (a hook in `cli/verbs/runs.py`, outside U1129's area), or doctor
reports and offers to clear `mix_scratch`. Ledger only: disk space alone
meets none of the board bar's four costs.

---

## R-2747. intake identify over the address of a set stopped at its account gate uses up the kept mix, so the set's answer downloads again

**Found:** at the review of #1553, U1129, 2026-12-17.

**The mechanism.** The kept recording is one per address, and
`fetch.fetched` lends it to whichever pass over that address comes next.
`intake identify` over the same URL reuses it, consumes its record and
removes the folder when it ends, so the run that answers the set's gate finds
nothing kept and fetches again, as it did before U1129. The reuse itself is
sound: the recording is provably the same one.

**Measured cost.** One more download of the mix. Driven by the round one
review on fixtures: stop, `intake identify URL` (reused, one download), then
`run decide ... --continue` (two downloads). `docs/GUIDE.md` says a missing
kept copy is fetched again.

**Closes when:** a lend that will not keep (identify) leaves a kept folder
for the verb that kept it, or the record names the verb it waits for. Ledger
only: a download is none of the board bar's four costs.

---

## R-2748. With the answers store unreadable, sync pair knows Sift's playlists only by their names, and its check reads the store again

**Found:** at the review of #1556, U1132, 2026-12-17.

**The mechanism.** `pair_discover.sift_marks` reads the rows `crate swipe apply` recorded for Liked and Disliked through a connection that cannot write. When the store file exists and cannot be read (a schema this build does not read, a file that is not a database, a missing table), it falls back to every live playlist named as a role (`swipe.marks.NAMES`): a Sift playlist renamed in rekordbox is then offered to the account, and a person's own playlist named Liked or Disliked is listed, or, already paired, named under `left out`, until the store reads again. The pair check before the write reads the store again rather than the plan's reading, so a store readable at the plan and unreadable at the answer would read a planned playlist of a person's own named Disliked as moved, and stop the run `decision-stale`.

**Measured cost.** Driven by the review on a copy with the store's schema set to 0 and with a file that is not a database: `Playlists Nope` (a renamed recorded Disliked) was made on the account, and a person's own paired Liked was named under `left out`. No producer of an unreadable store in ordinary use was found: two candidates were driven (a writer holding the store's lock, which a read through WAL passes at once, and a schema change, which has never moved off 1), and neither produces it. The conservative reading of the card (leave out only Sift's playlists by their role) was kept, so the fallback guesses by name rather than holding every new playlist.

**Closes when:** a producer of an unreadable store is found and the fallback is chosen for it, by name, every new playlist held, or the plan refused; and the check reuses the plan's reading. Ledger only: no producer reached.

---

## R-2749. A review export does not carry the pass that raised an item, so an imported item lists with no pass

**Found:** at the review of #1566, U1141, 2026-12-17.

**The mechanism.** U1141 records the sync pass that first raised a review
item in the additive `review_raised` table. `review export` writes the
`review_set/1` item fields and `core/review_exchange.py` inserts an imported
item directly, so neither carries that row. An item exported from one machine
and imported on another lists as `pass: null`, and `review list --pass` on
the second machine leaves it out.

**Measured cost.** Not driven. Export and import move queues between
machines rarely, and an imported item is still listed by `--since` and by a
plain `review list`; the sync pass's step 5 still answers it as a question no
pass raised.

**Closes when:** the export carries the pass and the import writes it only
when it inserts the item, or a pass is never needed across machines. Ledger
only.

---

## R-2750. A library wide adopt rehearsal copies every analysed row's analysis folder, with its size named but no ceiling

**Found:** at the build of #1563, U1138, 2026-12-17.

**The mechanism.** `crate analyze adopt --library --rehearse` scopes every
active row of the collection, and `rehearsal_scoped.carry_analysis` copies
each analysed row's folder under `share/PIONEER/USBANLZ` into the area beside
the database copy, so the copy grows with the library. The screen names what
was copied and its size, and the area is removed after, but nothing refuses a
copy larger than the volume can spare before it is made.

**Measured cost.** Not driven on a real library: the fixtures hold a handful
of rows. The visit's own adopt scopes INBOX / Analyze, a landing's rows, so
the cost lands only on the whole library audit Phillip asks for by name.

**Closes when:** the area measures the folders it would copy first and
refuses, naming the size and the room, when they would not fit, or the
library scope rehearses on its database alone with a refusal for rows whose
reading the copy would lack. Ledger only.

---

## R-2751. Rehearsal records are timed to the second, so the newest of two kept in one second is not told apart

**Found:** at the build of #1563, U1138, 2026-12-17.

**The mechanism.** `rehearsal.record` writes `at` to the second, and
`rehearsal.latest` takes the maximum `at`, so of two rehearsals of one key kept
in the same second either may be read as the newest. U1138's verdict reads
every record of its scope and takes an equal one of this digest and today's
write code first, so the three visit verbs are not affected; the landing's
`land_cli.rehearsal_verdict` still reads `latest` by its folder and batch key.

**Measured cost.** Driven for `route resort` before the fix: a second
rehearsal in the same second read as differing and refused the apply. Not
driven for the landing, whose rehearsals take seconds each; a person would be
refused and rehearse again, never shown a write that was not rehearsed.

**Closes when:** `at` keeps microseconds, or `latest` breaks a tie by the
record file's modification time. Ledger only.

---

## R-2752. No test tells the adopt's rehearsal reading its copy from one reading the live database

**Found:** at the review of #1563, U1138, 2026-12-17.

**The mechanism.** `analyze adopt --rehearse` plans with a config whose
`db_path` names the area's copy, beside the copied analysis folders, and
records the digest of that plan with the copy's share spelled as the live
one. On the fixtures the copy and the live library hold the same rows and the
same files, so a rehearsal that planned on the live database (review round
one's M13) or recorded the live plan's digest (M15) passes every test.

**Measured cost.** None to a person: both mutations still read nothing but
the live library, and the short copy refusal and the share mapping are each
killed. What is unprotected is the claim that the copy was read.

**Closes when:** a test drives a copy whose plan differs from the live one
(for instance a row's analysis changed between the copy and the plan) and
reads the rehearsal's own digest and lines. Ledger only.

---

## R-2753. The rehearsal area carries only the rekordbox version record of the installation state, not the rest a hand copy took

**Found:** at the build of #1563, U1138, 2026-12-17.

**The mechanism.** A session's hand copy for the visit took the whole
installation state less `swipe_clips` and `jobs`. The shared area U1138
reuses carries only `rekordbox_versions` (U1099) into a fresh installation
state, since nothing else there is read by a write intent open, and the
three verbs plan and write with what the area holds. A verb that someday
reads another installation entry under the area would read it absent.

**Measured cost.** None driven: the three verbs' rehearsals equal their live
plans on the fixtures, and the adopt's plan reads the live library state read
only. The next attended visit's rehearsals, compared with the live digests in
the sitting record, are the live measure.

**Closes when:** a visit rehearsal by flag equals its live plan at a sitting,
or a verb found reading another installation entry carries it into the area
as `INSTALLATION_CARRIED` does the version record. Ledger only.

---

## R-2754. The clear's and the resort's rehearsals carry the whole session log, which no test shows either needs

**Found:** at the review of #1563, U1138, 2026-12-17.

**The mechanism.** `inbox analyzed --rehearse` and `route resort --rehearse`
open the area with `history=True`, copying the library's `sessions` folder,
since the hand copies a sitting built carried the library state with its
history (sitting 116). Review round one's M4 and M5, `history=False`, passed
every test: on the fixtures neither verb reads a session record.

**Measured cost.** A copy of the session log on every such rehearsal, its
size on the real library unmeasured; the screen names it under the library
state's size.

**Closes when:** a sitting's rehearsal by flag reads the library state's size,
and either a verb is shown to read the log (a test then pins it) or the two
verbs drop `history`. Ledger only.

---

## R-2755. The shared rehearsal engine, the landing and the swipe apply say their area was removed without reading it

**Found:** at the review of #1563, U1138, round two, 2026-12-17.

**The mechanism.** `rehearsal.remove` is `shutil.rmtree(..., ignore_errors=True)`.
`rehearsal_verbs.rehearse` (behind `sync pair`, `inbox rotate` and the other
verbs on the rule), `land_cli`'s native rehearsal and `swipe/apply.py`'s
rehearsal each record `"area removed": True` straight after it, unread. U1138
reads it for its three verbs (`rehearsal_scoped._removed`) and names where an
area was left; these three still do not.

**Measured cost.** Found by reading, not driven: a removal that fails on the
library volume leaves an area on disk that the screen calls removed, and the
next backup mirrors it until a person finds it.

**Closes when:** the three read `area_removed` after the removal, as
`rehearsal_scoped` does, and say where an area was left. Ledger only.

---

## R-2756. A new playlist crate playlist add makes is numbered after its folder's count, not after its last sibling

**Found:** at the review of #1571, U1142, 2026-12-18.

**The mechanism.** `crate playlist add --new NAME --beside PLAYLIST` makes the
playlist through the binding's `create_playlist` with no sequence given, so no
sibling is renumbered. The binding numbers it the count of the folder's rows
plus one, removed rows included. When the siblings' own numbers have a gap
(one at 5 in a folder of two), the new playlist sorts between them rather than
last. The gate and the guide say only "in the folder of", since the U1142
review round one, so nothing it says is false.

**Measured cost.** Driven at review round one with a sibling's `Seq` set to 5
on a disposable database: the new playlist took 3, between the two. Whether
rekordbox itself leaves such gaps was not measured; every creator in the
codebase shares the binding's numbering.

**Closes when:** a creation with no renumbering can be put past the highest
sibling number (a sequence given that shifts nothing), proven on a disposable
copy and at an attended sitting that rekordbox shows it last. Ledger only: the
playlist is made whole and in order, only its place among siblings differs.

---

## R-2757. An answers store this build cannot read refuses every crate playlist add, swipe playlist or not

**Found:** at the review of #1571, U1142, 2026-12-18.

**The mechanism.** `crate playlist add` reads the swipe app's answers store on
every run (`intake/playlist_add_cli.elsewhere`), to refuse Liked and Disliked
by the ids it records. A store that exists and cannot be read, such as one a
later build wrote at another schema, refuses `swipe-store-unusable` before any
plan, so a hand made playlist nobody's verb keeps cannot be added to either.

**Measured cost.** Driven at review round two with the store's schema version
set to 999 by hand: `crate playlist add "Sets / Warmup" 4` refused with the
swipe message and wrote nothing. Nothing real was driven to produce such a
store; the refusal is the conservative reading, since which playlists swipe
apply keeps is not known while it cannot be read.

**Closes when:** an unreadable store refuses only a playlist the store could
name (one at the top named Liked or Disliked, or any if its ids cannot be
read), and the guide says which. Ledger only: nothing is lost or written.

---

## R-2758. crate playlist add --new beside the swipe app's Liked or Disliked refuses, though the new playlist is no one's

**Found:** at the review of #1571, U1142, 2026-12-18.

**The mechanism.** `assert_writable` walks the chain of the playlist `--beside`
names, so a playlist another verb keeps by id refuses a sibling made beside
it, although the new playlist would sit at the top of the tree outside
anything swipe apply keeps. A copy of Liked with tracks worked in, the card's
own use applied to Liked, cannot be made in one command.

**Measured cost.** Driven at review round two: `--new "Liked Plus" --beside
Liked 4` with Liked made by swipe's own writer refused `playlist-add-refused`
and wrote nothing. The refusal is pinned by a test; nothing is lost.

**Closes when:** a playlist kept by id refuses as the target of an append
only, and a `--new` beside it checks the folder the new playlist lands in.
Ledger only.

---

## R-2759. A twin in its home keeps the account playlist's whole name, its folder's prefix included

**Found:** at the build of #1557, U1133, 2026-12-17.

**The mechanism.** `twins.twin_name` drops only the old `DOWNLOADED ` prefix,
so an account playlist titled `TOOLBOX Quiet Tools` in the account folder
`TOOLBOX` has its twin at `TOOLBOX / TOOLBOX Quiet Tools`, while
`sync pair`'s discovery names a rekordbox playlist in TOOLBOX by the title
less its folder (`pair_discover.name_of`). The landing and the move keep the
name as it was, since the brief asks for a move and no rename, and a rename
of a twin already landed would be a second change on the rehearsal rule.

**Measured cost.** Not driven against a library: the name reads twice in
rekordbox's tree. Nothing is lost and the pair holds.

**Closes when:** Phillip says whether a homed twin drops its folder's prefix;
if so, the landing names it by `name_of` and `sync twins` renames those
already homed, gated as a change. Ledger only.

---

## R-2760. A twin moved to its home leaves the numbers repair's default scope

**Found:** at the build of #1557, U1133, 2026-12-17.

**The mechanism.** `write/numbers.py` renumbers every playlist under each
`Custom Playlists <year>` folder among the product's nodes (U958). A twin a
landing puts in its home, or `sync twins` moves there, sits under a person's
folder, so `crate repair numbers` with no names passes it over.

**Measured cost.** Not driven: a removal the product makes closes its
playlist up at the commit, so only gaps left by another writer remain, and
naming the playlist repairs it.

**Closes when:** the numbers repair also reads every playlist a pair store
marks as a twin, wherever it sits. Ledger only.

---

## R-2761. An offline landing reads the account's folders before it plans its twins, through the provider's retries

**Found:** at the build of #1557, U1133, 2026-12-17.

**The mechanism.** `twins.read_places` resolves the account and lists its
root folders inside the landing's plan, whenever an unpaired account
playlist will get a twin. A refusal lands every twin in its year folder and
says so (`custom-playlist-twins-homes-unread`), but a provider not reached
is first retried on the adapter's own ladder.

**Measured cost.** Not measured: the container has no provider. A night pass
landing with no internet would wait through those retries before landing.

**Closes when:** the landing reads the folders once before it opens the
write handle and skips the read when the pass already knows the account is
not reached (beside #1565's retry window). Ledger only.

---

## R-2762. An account playlist in a folder nested inside an account root folder gets no home

**Found:** at the build of #1557, U1133, 2026-12-17.

**The mechanism.** `twins.places` lists only the playlists a root folder
holds directly (`folder_playlists` of each root folder), so a playlist in
`TOOLBOX / Sub` on the account has no account folder read and its twin goes
to `Custom Playlists <year>`, said nowhere.

**Measured cost.** Not driven: the brief names root folders only. The twin
lands where it did before U1133.

**Closes when:** a card decides whether a nested folder homes in the root
folder of its name or in a matching subfolder (`pair_discover.home_of`'s
descent), and reads `folder_folders`. Ledger only.

---

## R-2763. setbuild --from-playlist orders greedily, so it can name a broken key step or a vocal clash another order of the same pool would avoid

**Found:** at the build of #1572, U1143, 2026-12-18.

**The mechanism.** `setbuilder.order.order` places one track at a time, the
best that fits by key step and tempo toward the shape, and never searches the
orders of the pool. A pool whose only unbroken path starts with a track the
tempo score ranks lower can reach a track with no neighbour one place on the
wheel, and the step after it is then named broken although another order
holds none. The vocal lookahead parts strong vocals while more strong vocals
are left than clean tracks to part them, which covers a pool placed whole,
but a pool far larger than the set is judged by every track left, not by the
ones the length will place.

**Measured cost.** Not driven on a real pool. Every broken step and every
clash is named in the answer, so nothing is hidden, but an order can carry
one more named step than the pool needs.

**Closes when:** a bounded search over the next few places, or a repair pass
that swaps two placed tracks to remove a named step, is measured on a pool a
session built, if Phillip's listening of an order asks for it. Ledger only:
the answer names every step it could not keep.

---

## R-2764. setbuild --from-playlist reads the database on a copy, so it refuses while rekordbox or its agent is running

**Found:** at the build of #1572, U1143, 2026-12-18.

**The mechanism.** The playlists are read through `rb_writer.read_only_copy`,
the conservative read that never hands the live path to the binding, and that
copy refuses while `rekordbox` or `rekordboxAgent` runs, since the copy could
be torn. A DJ with rekordbox open, building the set they are about to play,
is told to quit it first.

**Measured cost.** A refusal that names rekordbox, never a wrong order. Not
driven on the machine.

**Closes when:** a read handle on the live file, as `crate playlist add`
plans on, is judged safe for this verb at an attended sitting, or left as is.
Ledger only.

---

## R-2765. setbuild --from-playlist with a margin at or over --minutes answers an empty order as landing

**Found:** at review round two of #1572, U1143, 2026-12-18.

**The mechanism.** The order runs until the music reaches the target less the
margin. With `--minutes 5` and the default margin of 5, or `--minutes 10
--margin 10`, that floor is zero, so nothing is placed and the answer says
`lands: true` with no items; with `--rows-out` it says no file was written.

**Measured cost.** Driven at review round two. Nothing false is said, since
zero minutes is within the margin asked, but the person gets an empty set
for a request they likely meant otherwise.

**Closes when:** a margin at or over the minutes is refused at the parser,
or the floor is held above zero. Ledger only.

---

## R-2766. The gate screen kept from the evening does not say the day a waiting landing's names carry

**Found:** at the review of #1595, U1146, 2026-12-18.

**The mechanism.** U1146 adds the `names dated` line to `intake land`'s gate screen when the pass's day is not today, but the screen a person or the app reads before answering is the one kept on the run when the gate refused (`gates.py`, read by `run show` and `waiting()`), made on the evening, when the day was today. The line shows only on a fresh plan of the run or the pass the next morning.

**Measured cost.** Driven by the round one review: asked on the evening, the calendar turned, `run show RUN` holds no `names dated`. The names shown are true, so nobody is told anything false; only the note that they are yesterday's is missing.

**Closes when:** `run show` and the waiting read add the line when the run's arguments carry a pass whose day is not today. Ledger only.

---

## R-2767. A label run's landing left at its gate overnight is still named by the day it is answered

**Found:** at U1146's build, #1595, 2026-12-18.

**The mechanism.** U1146 dates a landing by its pass's day only for a sync pass, whose `--pass` is `<run>_synced`. `label sync --go` hands `intake land` its bare run as `--pass` (`label/go.py`), which `batch_name.pass_started` reads as no pass, so its batch `<date> <Label>` is named by today.

**Measured cost.** Not driven. A label landing asked on the evening and answered the next morning plans another name, reads `decision-stale` and is rehearsed and asked again, as before U1146.

**Closes when:** a label run's landing reads the day its run began too, or the card says it should not. Ledger only.

---

## R-2768. A pass's day is read in the zone the machine has when its landing plans, not the zone it began in

**Found:** at the review of #1595, U1146, 2026-12-18.

**The mechanism.** `batch_name.pass_day` turns the UTC instant a pass's name carries into a local day with `astimezone()` when the landing plans, so a machine whose zone changes between the pass's start and its gate's answer (travel) reads another day for the same pass.

**Measured cost.** Driven by the round one review: a pass begun at 01:08Z reads the 17th in New York and the 18th in Berlin. The landing then plans other names, its gate reads `decision-stale` and the pass rehearses again, as before U1146. Nothing is lost or written wrongly.

**Closes when:** the pass's local day is recorded once when the pass begins and read back by its landing. Ledger only.

---

## R-2769. Two twin home tests hard code 2026 and fail on the real clock from New Year's Day 2027

**Found:** at the review of #1595, U1146, 2026-12-18.

**The mechanism.** `tests/test_twin_homes_move.py` holds `YEAR` at 2026 while the landing it drives makes its twins in the calendar's year, which no fixture of that file pins, so from 2027-01-01 the suite reads another year than it asserts.

**Measured cost.** Driven by U1146's round two review and again by its author, with the date `batch_name` reads moved to 2027-01-02: `test_a_home_holding_a_jobs_twin_name_makes_it_in_the_year_folder_and_says_why` and `test_two_jobs_one_homed_and_one_not_each_land_in_their_own_folder` fail, on origin/main's code as on the branch. No verb's user pays; every battery reads two new failures from New Year.

**Closes when:** the file pins `batch_name.calendar_today` and `batch_name.today` to its year, as U1146 did for the account playlist landing fixture. Ledger only.

**Closed 2026-12-22, U1172 (#1687).** `tests/test_twin_homes_move.py` pins both seams to a day of its `YEAR`. The two tests fail on the base with the clock moved to 2027-01-02 by libfaketime and pass on the branch on either clock.

---

## R-2770. A pair run's account gate answered by run decide without --continue says nothing of the rekordbox half it has not written

**Found:** at the review of #1594, U1145, 2026-12-18.

**The mechanism.** `crate run decide RUN sync.pair.account skip` with no `--continue` records the answer and runs no verb, so nothing is written. Its envelope carries no warning that the approved rekordbox half is still unwritten, the run then has no open gate, and `crate status` and the pass's `sync_pair_step.pair_runs()` no longer list it. The pass's own `OpenRun.clears` command has this form, on purpose, to clear a run.

**Measured cost.** Driven at round one on fixtures: exit 0, no warning, no status line, nothing written. The next pass plans afresh and offers the same adds again, so nothing is lost; a person who expected the half written is told nothing either way. The crate-sync skill and the guide answer with `--continue`.

**Closes when:** `run decide` on `sync.pair.account` without `--continue`, over a run whose rekordbox half is approved, says that nothing was written and names the continue. Ledger only: a wording gap, no false claim.

---

## R-2771. The pass's pair step names a pair run answered in part without saying its approved rekordbox half is unwritten

**Found:** at the review of #1594, U1145, 2026-12-18.

**The mechanism.** `crate sync land --pairs`, which the night pass and the menu bar app's Sync run, finds a pair run waiting at `sync.pair.account` with `sync.pair.rekordbox` answered `apply` and says it waits answered in part and is left as it is (`src/cratekit/cli/sync_pair_step.py`, the `PAIRS_ANSWERED` line). Nothing in that line says the approved half has not been written; U1145 put that on the gate's screen, the stop's warning and `crate status`, and left the pass's step alone since #1593 changes the same file.

**Measured cost.** Driven at round one on fixtures: the pass's summary line reads as a run left for an answer, true, but a reader of the night's report alone is not told the rekordbox half is unwritten.

**Closes when:** the pass's answered in part line names a rekordbox half approved and unwritten, as `crate status` does. Ledger only: a wording gap in a report.

---

## R-2772. The status line's open account gate condition for a pair run's unwritten half kills no test

**Found:** at the review of #1594, U1145, 2026-12-18.

**The mechanism.** `_pair_unwritten` in `src/cratekit/cli/status.py` says the rekordbox half is unwritten only when the run's open gate is `sync.pair.account`. Removed, the suite still passes: the run it keeps out is a pair run listed for a pending action or another gate after both pair answers, which no test drives, and a part way park on the call ceiling was not produced on the fake account at the review.

**Measured cost.** Not driven: no producer of a pair run listed by status with both answers recorded was found among the candidates tried. Maintainer facing.

**Closes when:** a test drives a pair run that status lists after both pair gates are answered and reads no unwritten line on it. Ledger only.

---

## R-2773. A pair plan whose rekordbox half has nothing to write is still said to have it approved and unwritten

**Found:** at the review of #1594, U1145, 2026-12-18.

**The mechanism.** The account gate's `rekordbox half` fact, the `sync-pair-unwritten` warning and the status line are said whenever `sync.pair.rekordbox` is answered `apply` and the account gate waits, whatever the plan holds for rekordbox. A plan with only account changes is told that `skip` writes the rekordbox half alone; skip then writes nothing on rekordbox and ends `sync-pair-nothing`.

**Measured cost.** Driven at round one on fixtures: the words are true of the gate but promise a write of nothing. No row is touched and nothing is lost.

**Closes when:** the line is said only when the approved rekordbox half has something to write, or says when it has none. Ledger only: a wording point.

---

## R-2774. A pair run whose account skip was refused leaves crate status though its approved rekordbox half is unwritten

**Found:** at the review of #1594, U1145, 2026-12-18.

**The mechanism.** When `run decide RUN sync.pair.account skip --continue` is refused, stale because a list moved or `rehearsal-required` because the write code or the threshold changed, the answer is recorded and the run holds rekordbox `apply` and account `skip` with no open gate and nothing written. `crate status` lists only runs with an open gate or a pending action (`src/cratekit/cli/status.py`, `_run_report`), so the run has no line; only the refusal's envelope says nothing was written. Beside it, after a replan makes the rekordbox answer stale, status names `open gate sync.pair.account` while `gates.waiting` names `sync.pair.rekordbox`, which predates U1145 and which `tests/test_sync_pair_unwritten.py` reads as it stands.

**Measured cost.** Driven at round two on fixtures (a moved list, a changed write code, a lowered threshold): nothing written, no status line. The next pass plans afresh and offers the adds again, so nothing is lost.

**Closes when:** status names a pair run whose rekordbox half is approved and whose account answer was refused, and names the gate `gates.waiting` reads. Ledger only.

---

## R-2775. A repair rows test assumes a temporary file's inode is above the renumber bound, which a container does not promise

**Found:** at the battery of #1594, U1145, 2026-12-18.

**The mechanism.** `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random` writes a file and records its own inode as the row's file id, expecting it above the 2,000,000 bound. On a cloud container whose temporary inodes are low it is within the bound, so the plan counts 3 within bound where the test expects 2.

**Measured cost.** Measured on this container: it passed in the baseline at `f0027c5a9` and failed later in the same session, alone, three times, and alone on an export of `origin/main` at `ed55d7afb`, so it moves with the machine, not with any branch. No user facing cost; a cloud battery can read it as a branch's failure.

**Closes when:** the test makes the inode it needs above the bound by construction, or skips the case when the filesystem hands out one below it. Ledger only.

**Closed 2026-12-22, U1173 (issue #1688).** The above the bound test no longer reads the allocator: the inode the plan reads for its file is given through the stat seam `row_defaults._file_inode` reads by, above the bound by construction, with the real file's device and mode, and every other path still meets the real `os.stat`. The real bound test asserts the device, the filesystem and the untouched state directory everywhere, and a fresh inode above an older one only where the filesystem reads `apfs`. Both pass on disk and under `--temp memory`, and the test left `ON_DISK` in `scripts/cloud_battery.py`.

---

## R-2776. A --pairs pass's other ways on, and the duplicate second check row's filter, are unheld

**Found:** at the review of #1598, U1149, round two, 2026-12-18.

**The mechanism.** Round two of U1149 found the stop at `pair` printed `crate sync land --pass-run RUN` without `--pairs`, so continuing it as printed planned no pair; `_ended` now keeps the flag for every stop of a `--pairs` pass. The other ways on `sync_land.py` prints (an intake job that failed, open passes to choose from, a staging folder held by an earlier pass, a refused preflight on `--pass-run`) still call `_continue_command` without it, as before U1149. And `_closed_again` drops an earlier `closed_again` row before adding its own, so a pass whose rehearsal found nothing and then checks again at the pair step carries one row; round two removed that filter and no test failed.

**Measured cost.** Not driven past reading: the menu bar app and `sync night` add `--pairs` themselves, so only a person continuing by hand loses the pair planning, which the next pass with `--pairs` makes. The duplicate row would be a second `sync.land.closed_again` row no reader keys on.

**Closes when:** `_continue_command` takes the pass's own flags at every call, and a test reads one `closed_again` row after a rehearsal that found nothing in a `--pairs` pass. Ledger only: no named cost was driven.

**Amended 2026-12-22, U1189 (issue #1678).** The test half is held: `tests/test_sync_land_rekordbox_open.py::test_a_pairs_pass_whose_rehearsal_found_nothing_carries_one_closed_again_row` reads one `closed_again` row (row B9 of `docs/mutation/u1189.md`, killed). The code half, `_continue_command` keeping a pass's own flags at every call, stays open here.

---

## R-2777. A long pass's tag guess and name apply read the live database in place while rekordbox may be open

**Found:** at the build of #1598, U1149, 2026-12-18.

**The mechanism.** Since U1149 a pass over 30 tracks tells the person rekordbox may be opened for the download and the tail over staging. Two tail steps read the live database in place, read only, with `require_closed=False`, as they always allowed: `tag guess` votes by the library's genres by artist (`tagging/guess_cli.py`, `_library`) and `name apply` refuses to rename a path the collection records (`write/naming_cli.py`, `_recorded`). With rekordbox open those reads may miss what rekordbox holds and has not yet written to the file, so a guess may lack a vote, and a staging file imported by hand into rekordbox during the tail could be renamed under it. Nothing is written to the database by either step, and the rehearsal and the landing read the library again behind the second check.

**Measured cost.** Not driven: no container runs rekordbox, and the producer (a person importing a staging file by hand mid tail) was not reproduced. A missed vote leaves a genre for the person, as a guess with no vote does today.

**Closes when:** the next attended pass over 30 tracks with rekordbox open is read for a guess or a rename that differs from a closed run, or the two reads take a copy behind their own check. Ledger only: unmeasured, and it closes at a sitting.

---

## R-2778. A loose pick reads the provider's declared version over a title tail naming another cut

**Found:** at the review of #1596, U1147, 2026-12-18.

**The mechanism.** `loose.pick` refuses a candidate whose title tail names another cut than its version field, but `match_list.read_row` strips the bracket from the title before the candidate reaches it, a declared version winning. A hit titled `Low Tide (VIP)` declaring `Extended Mix` is offered as the Extended Mix.

**Measured cost.** Driven only with the fake catalogue's hit shape. The pick is shown on the gate before any write, so a person sees it; whether the real provider returns this shape is unmeasured.

**Closes when:** the candidate's title as the provider listed it is compared, or shown on the gate. Ledger only.

---

## R-2779. One saved page that cannot be read or holds no tracklist leaves every saved page unread

**Found:** at the review of #1596, U1147, 2026-12-18.

**The mechanism.** `tracklists1001.read_saved` reads the files in turn and raises on the first that cannot be read or parsed, so the whole 1001tracklists source is one failure.

**Measured cost.** Driven by the review with a stub in a folder of three: every saved set is missing from the report, and the source is named unread with the failing file, never a clean report.

**Closes when:** each file is read on its own, the good ones kept and each bad one named beside them. Ledger only: the report says what was not read.

---

## R-2780. The 1001tracklists saved page reader is written from the site's markup as known, never read against a real saved page

**Found:** at the review of #1596, U1147, 2026-12-18.

**The mechanism.** `setbuilder/tracklists1001.py` reads a saved page by its schema.org markup (`itemprop="tracks"` and its own `meta itemprop="name"`), else by `span.trackValue`. The fixtures are written by hand in the cloud, since nothing may fetch the site. Its depth count drifts on an unclosed tag (`<p>`, `<li>`) or a void tag outside its list (`<embed>`, `<col>`), after which a later `meta itemprop=name` may be read as a track; a `tracks` element without `itemscope` whose name sits in a nested scope is not read at all.

**Measured cost.** Not driven on a real page. Each drift was driven on hand written markup by the review; a page with no track read raises a layout change, named, never a clean report.

**Closes when:** an attended sitting saves one real tracklist page, runs `crate setbuild --from-sets --saved-pages` on it, and the sets and neighbours match a hand count; the page, its names replaced, then becomes a fixture. Ledger only, since it closes at an attended sitting.

---

## R-2781. Small loose pick misses, an Original Mix row, an artist with x in its name, and a saved page in another format

**Found:** at the review of #1596, U1147, 2026-12-18.

**The mechanism.** A row naming `(Original Mix)` never picks the provider's unversioned original (`loose._tier`); the artist splitter's `x` reads an artist named `X Club` as two; a browser's `.mhtml` passed by name is told it holds no tracklist as the page the site gives a reader that is not a signed in browser; a row with a review item still waiting under its tracklist spelling is given no loose pick.

**Measured cost.** Each is a pick not offered, or a wrong reason given, never a wrong write: the gate shows every loose pick before any write.

**Closes when:** each is handled or said. Ledger only.

---

## R-2782. A held pair read whose track the service relinked is trusted until a write refuses it

**Found:** at the review of #1593, U1144, 2026-12-18.

**The mechanism.** A held read in `sync_removed_reads.json` is taken while the account lists the playlist with the count and last updated stamp it was read under (`sync/pair_held.py::PairReads.take`). The service relinks a track to a new release without moving either, so the plan is made from the old read, and only the check before the write, which reads every list afresh, finds it. U1144 lets that read go on the refusal, so the next plan is right; it does not find the swap before the gates, and the plan does not say which pairs it could not vouch for. Nothing the listing serves tells a relink apart at no read.

**Measured cost.** One refused write per pass in which a held list was relinked since its read: in sitting 133, a check of 852 calls and a second plan of about 100, against the hour's line of 3,375. Driven by `tests/test_sync_pair_let_go.py`, which refuses once and then writes.

**Closes when:** a signal of a relink at no read is found on the provider's listing, or a sampled reread before the gates is measured worth its calls at an attended pass. Ledger only.

---

## R-2783. Four of the six proved moved flags on the pair check kill no test

**Found:** at the review of #1593, U1144, 2026-12-18.

**The mechanism.** `sync/pair_check.py::check` flags a moved account list `listed=True` on six branches so its held read is let go. The branch for a list read with other tracks, and the branch for a part written list holding more than its own write, are driven by a test (rows C6 and C9 of `docs/mutation/u1144.md` killed). The withheld and unread branches, on a plain pair (rows C7 and C8, zero) and on one part written by this run (the review's mutants, which survived), are not: the fixture world (`tests/test_sync_pair_discover.py::LivePlaylist`) has no knob for a shortfall or unread tracks at an unchanged stamp, and no test stops a write part way between the gates in the held reads world.

**Measured cost.** None today; the branches behave as designed. A later change that dropped one would leave that list's held read trusted, so the next plan would refuse again at about 850 calls a check.

**Closes when:** the fixture world serves a shortfall and unread tracks at a pinned stamp, and a test drives each branch to a let go. Ledger only.

**Closed 2026-12-22, U1189 (issue #1678).** The fixture world serves unread tracks and a shortfall at a pinned stamp (`World.unreadable`, `World.withheld`), and `tests/test_sync_pair_let_go.py::test_a_list_moved_at_its_stamp_only_in_what_it_cannot_read_is_let_go` drives the withheld and unread branches, plain and part written, to a let go (rows C1 to C3 of `docs/mutation/u1189.md`, C4 past its cap, all killed). The part written cases mark the pair's account step by hand rather than stop a write between its gates.

---

## R-2784. The pair write's check reads every list before a stale refusal, though the card asked it to stop at the first moved one

**Found:** at the build of #1593, U1144, 2026-12-18.

**The mechanism.** `sync/pair_check.py::check` reads every paired account list before it refuses `decision-stale`, as it did before U1144. The card asked it to stop at the first moved list a write cannot survive. U1144 kept the full read: a refusal that named only the first moved list would let go of that list's held read alone, so the next plan would take the other moved lists from their held reads again and refuse again, one refusal, plan, rehearsal and pair of gates per moved list. Stopping early and letting go of every list the check did not reach instead costs the next plan and `sync removed` about what the full check costs (sitting 133: 852 check calls against about 750 to read the unreached lists afresh).

**Measured cost.** A refused write spends the whole check, about 850 calls on the measured account, where an early stop would spend a share of that on the refusal and the rest on the next plan. Not driven against the hour's line; the totals over the two commands are about equal.

**Closes when:** a design that stops the check early and still leaves the next plan reading every list it could not vouch for, with the calls measured at an attended pass, is built, or Phillip decides the full read stands. Ledger only.

---

## R-2785. A tag suggest continue naming the run's own scope in another order or spelling refuses

**Found:** at the review of #1610, U1153, 2026-12-19.

**The mechanism.** `_scoped` in `src/cratekit/tagging/suggest_cli.py` compares
a continue's `--playlist` list with the one kept on the run as given. A run
planned on `--playlist Batch --playlist "Gigs / Late"` and continued with the
two in the other order, or with a row id in place of its path, refuses
`review-selection-invalid`, though it names the same playlists.

**Measured cost.** Driven at review: one refusal whose remedy, continue with no
`--playlist`, is correct and applies the approved plan. Nothing is written
wrongly and the scope is never widened.

**Closes when:** the comparison reads the resolved playlist rows rather than
the words given, or the refusal stays as the documented rule. Ledger only.

---

## R-2786. export set --prune's guard for an unmatched line compares title words, so a numeral or a spelling difference lets the line's own track be taken off

**Found:** at the review of #1608, U1151, 2026-12-19.

**The mechanism.** `sets._resembles` leaves a recorded track on the playlist
when an unmatched line's title words hold the track's or are held by them. A
line typed `Title Three` and an account track titled `Title 3`, or one spelled
another way, share no containment, so when that line matches nothing on a
rerun with `--prune` its own track is planned to leave.

**Measured cost.** Driven at round one with the fake account naming the track
`Title 3`: it is planned under `take off` and named there by artist and title,
so the person answering the gate sees it, and a later run whose line matches
again adds it back. Nothing is lost for good. How often a provider title
differs from a typed line this way is unmeasured.

**Closes when:** the guard compares titles through the matcher's own
normalisation (numerals, accents, version words), or a prune leaves every
recorded track while any line is unmatched. Ledger only: the gate names the
track and the loss is recoverable.

---

## R-2787. A set take off that landed while the account's read back lagged stays recorded, so a corrected list naming the track again never adds it back

**Found:** at the review of #1608, U1151, round two, 2026-12-19.

**The mechanism.** `export set --prune` forgets a track only after
`remove_tracks` answers that it is off. When the removal lands but the
adapter's read back does not catch up, the adapter refuses `read-back-differs`
saying it may have landed, and nothing is forgotten. The track is then off the
playlist and still in the set's `added`, which every later run reads as a
person's removal: a `--prune` rerun says it is left in the record, and a line
naming it again says `taken-off` and does not put it back. Round one's fix
chose this side on purpose: from the account alone it cannot be told from a
track a person took off, which must never be put back.

**Measured cost.** Driven at round two with the fake account's removal wrapped
to land and then raise the adapter's lagged refusal: the track is never
re-added by the verb. The screen says it stays recorded, and adding it by hand
in the player works. How often the read back lags past its rereads is measured
only by the adapter's own lag tests.

**Closes when:** a lagged removal is recorded as possibly landed, and a later
`--prune` run that reads the track off the playlist forgets it as this verb's
own. Ledger only: the screen says it and nothing is lost.

---

## R-2788. export set --prune says a recorded track the account's listing leaves out is already off the playlist while it is still on it

**Found:** at the review of #1608, U1151, round two, 2026-12-19.

**The mechanism.** The provider's playlist listing leaves out a track the
account cannot play (the adapter's `_positions`). `sets._pruned` plans only
recorded tracks the listing names, so a struck line's track that the listing
leaves out is counted under `left in the record` as already off, and is not
taken off. Before round one's fix the settle path sent it through
`remove_tracks`, which refuses `positions-unknown` and says to take the
unplayable track off first.

**Measured cost.** Modelled at round two with `playlist_tracks` and
`track_names` patched to leave a held track out: the screen's line is false for
that track and the struck track stays on the playlist. The producer, an
unplayable track on a set playlist, was not driven against the adapter. A plain
rerun on main reads such a track the same way, as `taken-off`.

**Closes when:** the screen's line says "not on the playlist as the account
lists it", or the prune compares the listing with the playlist's declared count
and names the gap. Ledger only: a wording and a track left, nothing lost.

---

## R-2789. export set takes tracks off a corrected set only with --prune; whether a plain rerun should is Phillip's call

**Found:** at the build of #1608, U1151, 2026-12-19.

**The mechanism.** The brief let the builder choose between a `--keep-extra`
opt out and an opt in. The build made removals the opt in, `--prune`, so a
plain `crate export set TRACKLIST` rerun stays the add only run it was, byte
for byte, and `intake set`'s own gate and the backfill never prune. A plain
rerun's screen says how many tracks a prune would weigh.

**Measured cost.** None driven: the goal's rerun works with one more flag, and
the screen names it. Taken conservatively, as the standing instruction says,
since a default that removes would change a verb every existing script runs as
add only.

**Closes when:** Phillip answers whether a plain rerun should prune by default.
If he says yes, the flag's sense turns round to `--keep-extra` and `intake set`
stays add only. Ledger only.

---

## R-2790. Two guards in export set's prune kill no test, its failure clause's empty case and plan_set's own prunable layer

**Found:** at the review of #1608, U1151, round two, 2026-12-19.

**The mechanism.** `set_cli._set_failed` says "and N track(s) taken off" only
when something was taken off; mutated to say it always, 175 tests pass, so a
failure after the adds alone would say "and 0 track(s) taken off".
`sets.plan_set` asks `prunable` again behind `plan_from_wanted`, its only
caller with `take_off`; deleting that layer kills nothing, and `prune.apply`
asks the ledger again before any removal.

**Measured cost.** Neither has a reachable user cost: the first is cosmetic,
the second is covered by the layer before it and the one after.

**Closes when:** a test drives a removal that fails before any chunk lands and
asserts the clause is absent, and a direct `plan_set(take_off=True)` call on no
set asserts the refusal. Ledger only.

**Closed 2026-12-22, U1189 (issue #1678).** `tests/test_export_set.py` drives a removal that fails before any chunk lands and reads no taken off clause (row D2 of `docs/mutation/u1189.md`), and calls `plan_set(take_off=True)` on no set and reads the refusal (D3, past the cap), both killed.

---

## R-2791. An add or a rename on an account opened with no configuration is sent, since neither asks the ledger or the pairs

**Found:** at the review of #1607, U1150, 2026-12-19.

**The mechanism.** `TidalAccount._vouched`, which U1150 split so a missing configuration is refused `no-configuration`, is asked only by `order_tracks` and `remove_tracks`. `add_tracks`, `add_to_playlist` and `rename_playlist` read no record at all, so on an account opened with `open_account()` and no argument they reach the provider. The review drove `rename_playlist` on such an account and the edit was sent. The base does the same: U1150 changed no write's admission, and routing adds and renames through `_vouched` would change when a write is allowed, which the card kept out of scope. The brief's scenario "an add and a rename take the same branch" was read as the move taking it.

**Measured cost.** Not driven against a real account. Every verb and job opens the account through `account.resolve(cfg)` with a configuration, read rather than driven; only a hand script can open one without, and an add or rename to a playlist id it names goes ahead.

**Closes when:** a unit decides whether an add or a rename asks the ledger or the pairs, and refuses a missing configuration first as `no-configuration`. Ledger only: no verb reaches it.

---

## R-2792. An account opened with no configuration is still told the ledger does not record a playlist by remove_playlist, and the heart and root refusals fold it in too

**Found:** at the build of #1607, U1150, 2026-12-19.

**The mechanism.** U1150 split `TidalAccount._vouched`, so a move or a track removal on an account opened with no configuration is refused `no-configuration`, naming `open_account(config.load())`. `remove_playlist` keeps its own guard, `self._cfg is None or not ledger.product_made(...)`, so the same mistake there still reads "the outbound ledger does not record the playlist ... as one this product created" under `not-product-made`. `remove_heart` folds a missing configuration into `heart-not-reserved`, and `remove_root_playlist` into `ledger-claimed`, whose message does say "or no ledger could be read". The card named `_vouched` alone, and #1608 works in `remove_tracks` beside it, so the others were left as they were. No write is allowed by any of them with no configuration.

**Measured cost.** Not driven. A hand script removing a whole playlist or a heart on an account opened with no argument is told the wrong reason, as the session of 2026-12-18 was for a track removal; nothing is written either way.

**Closes when:** each of the three refuses a missing configuration with `no-configuration` before its own reason, by the same split. Ledger only: a misleading message on a refusal that already writes nothing.

---

## R-2793. The menu bar app lists the intake unland gate with Apply enabled, and an Apply from it always refuses

**Found:** at the review of #1613, U1156, 2026-12-19.

**The mechanism.** The menu bar app lists every waiting gate. `intake.unland.confirm` is shown as "False match removal" with Apply enabled, but the verb refuses any answer recorded as `app` or as a phone, `refused-by-policy`, since only `crate swipe apply` writes the live database with no person at its gate. The Swift side (`GateScreen`) was not changed by this card, whose container has no Swift toolchain.

**Measured cost.** Driven on the Python side: the app's answer refuses with nothing written, and a person's answer on the same run then applies. The tap that always fails was not driven in the app.

**Closes when:** `GateScreen` marks `intake.unland.confirm` unavailable to the app, in a Swift card. Ledger only: nothing is written and the refusal says why.

---

## R-2794. A row landed before landings recorded their rows cannot be taken out by intake unland

**Found:** at the build of #1613, U1156, 2026-12-19.

**The mechanism.** `crate intake unland` takes a row only when a native landing's session record of this database names it under the UUID it holds now (`collection_landed`, R-1037). A row an intake file landing made, or one a native landing made before R-1037 recorded its rows, has no such record and refuses as no Cratekit landing's, the conservative reading of the card.

**Measured cost.** A refusal, never a wrong removal; such a row still needs rekordbox's own Remove from Collection at an attended sitting. How many rows of the live library are of that age was not measured.

**Closes when:** Phillip asks for older landings to be read from another record, or never. Ledger only.

---

## R-2795. A landing a restored database undid reads already removed in intake unland, while delete review reads it rolled back

**Found:** at round two of the review of #1613, U1156, 2026-12-19.

**The mechanism.** `recorded_gone` takes any id a landing's record of this database names as a row this library held, so a gone landed row answers `no effect, already removed`. A landing undone by a database put back (a restore, a bare metal recovery, a hand copy) leaves the same shape, and `crate delete review` reads that landing as rolled back (R-1844) and keeps its file.

**Measured cost.** Driven by the review with a hand copy of the database: unland reports the row already removed and exits OK, and the landed file stays in the processed tree with nothing offering it to the Trash. The row is out of the collection, as asked, and R-1844 decided keeping a rolled back landing's file costs nothing; what is false is the reason given.

**Closes when:** a gone row only a landing names is read through `landed_absences`' standing test, and one whose landing does not stand gets its own no effect reason, its landing undone and its file kept. Ledger only.

---

## R-2796. An intake unland that stops between the removal and the file move leaves its files to delete review

**Found:** at the review of #1613, U1156, 2026-12-19.

**The mechanism.** `crate intake unland` takes the rows out through `commit_removal`, then moves each file through `deletion.run.finish_removed`. A pass that stops between the two, by a kill or by a volume or Trash refusal the check before the gate did not see, says which session removed the rows. A rerun then reads each row as already removed, since this verb's own record names it, and plans nothing. `crate swipe apply` instead finishes such rows on its next pass (`finishing`).

**Measured cost.** Driven by the review with `finish_removed` patched to refuse after the commit: the file stays where it is with no tombstone, and `crate delete review` offers it as any removed row's file (driven), so nothing is lost. If the person then declines the file there, its version is never tombstoned. No real producer was driven.

**Closes when:** a gone row this verb's own removal record names, with no tombstone yet, is answered as finishing and handed to `finish_removed`, as swipe apply does. Ledger only: nothing is lost and the refusal says what to do.

---

## R-2797. The tombstone intake unland writes may keep the track that was wanted from landing again

**Found:** at the review of #1613, U1156, 2026-12-19.

**The mechanism.** The card asks that each row taken out is tombstoned so no sync lands it again, so the verb uses `finish_removed`, which tombstones the row's version by its artist and title. Acquisition suppresses any wanted track under that identity. A false match is a wrong file landed for a wanted track: if its row carries the wanted track's artist and title, the tombstone would keep the right file from ever landing.

**Measured cost.** Unmeasured: no landing whose falsely matched row carries the wanted track's name was driven. The attended live run on a throwaway landed track is where it can be read.

**Closes when:** Phillip's sitting confirms, from a real false match, whether the row carries the file's own tags or the wanted track's; if the wanted track's, the verb records its removal without a tombstone. Ledger only until measured.

---

## R-2798. When the session log cannot be listed, the intake unland refusal says one record could not be read

**Found:** at round two of the review of #1613, U1156, 2026-12-19.

**The mechanism.** `session.scan_log` returns the log directory itself as the one unread entry when the log cannot be listed, and `assert_whole` counts it as "1 session record(s) could not be read".

**Measured cost.** Driven by the review with the listing patched to fail: the plan still refuses, so nothing is written; the wording understates that the whole log went unread. A real producer was not driven, since the container runs as root.

**Closes when:** the refusal says the session log could not be listed when the unread entry is the log directory. Ledger only.

---

## R-2799. rekordbox counts two fewer rows in Electronica / Other / High than the database holds

**Found:** at sitting 134, A268, 2026-12-19.

**The mechanism.** After the live `adopt move`, rekordbox's tree showed `BY GENRE + ENERGY / Electronica / Other / High` as 270 while a copy of the database read moments later holds 272 memberships, 272 distinct rows, none soft deleted and none without a folder path. Which two rows rekordbox leaves uncounted was not found; every other playlist read the same on both sides.

**Measured cost.** None seen: the rows are where the move put them. Not driven further.

**Closes when:** the two rows are named, by listing the playlist in rekordbox against the database, and the difference is shown to be rekordbox's or the move's. Ledger only.

---

## R-2800. A partial playing order file sends a named track to the named places, behind a track it does not name

**Found:** at review round one of #1609, U1152, 2026-12-19.

**The mechanism.** `playlist_add.placement` keeps every track the order file
does not name at its place and fills the places the named tracks hold with the
named tracks in the file's order. So a playlist holding 1, 2, 3, with row 4
added and an order file of 1, 4, 2 (track 3 left out), reads 1, 4, 3, 2: track
2 leaves place 2 for the last named place, behind the unnamed track 3. The
rule is the brief's ("rows FILE2 does not name keep their relative order") and
the gate's `moved` list shows the move before anything is written.

**Measured cost.** Driven by the review on a fixture: a set read in an order
the DJ may not have meant, only when the order file leaves out a track the
playlist holds, shown on the gate first. A full set list, the producer the
card names, is unaffected. No false report.

**Closes when:** Phillip says which a partial order file should mean, the
named places as now, or each unnamed track carried behind the named track it
followed; ledger only, since the gate shows the outcome before the write.

---

## R-2801. analyze check cannot tell a dyn row whose Dynamic run happened from one whose run never did, so it names every dyn row on a constant grid as owed one

**Found:** at the build of #1611, U1154, 2026-12-19.

**The mechanism.** `crate analyze check` names every analysed row marked `dyn`
whose grid reads one tempo (`dyn_constant`, the warning
`analysis-check-dyn-constant`), saying a Dynamic run is owed unless the
visit's record says one ran. Which analysis mode rekordbox used for a row is
not read (the card left it out of scope), and a Dynamic run can find one
tempo, so the check cannot tell the two apart and leaves it to the person
reading the visit's record. `inbox analyzed --leave` keeps no memory either:
a row left for its Dynamic run is told apart from a row left for another
reason only by the warning's words, and the next visit's check names it
again whatever that visit did. The warning's advice, `crate inbox analyzed
--leave`, helps only before the clear: a check run over a landing with
`--session` or `--pass` after its rows left INBOX / Analyze still names them,
and a leave of one is refused `analyzed-leave-unmatched` (review round one,
driven).

**Measured cost.** None on the library: the warning never changes the verdict
or the exit status, and nothing is cleared on it. A person reads the record
to answer it, every visit, for a row Dynamic already read as one tempo.

**Closes when:** the check reads which mode rekordbox analysed a row in (from
the analysis files or the database, if either carries it), or a visit records
its Dynamic run where the check can read it. Ledger only: the cost is a line
to read, never a loss or a false clean report.

---

## R-2802. A row the background route leaves owed a Dynamic run reads analysed at the next visit, whose step 1.5 then skips to the clear

**Found:** at the build of #1612, U1155, 2026-12-19.

**The mechanism.** On the rekordbox visit's background route the Auto Analysis
dialog's OK analyses every waiting row on Normal, and the clear keeps each
`dyn` row in INBOX / Analyze with `--leave` (U1154), owed a Dynamic run. At the
next visit `crate analyze check` reads those rows as analysed, so a batch of
only such rows exits 0, and step 1.5 says to skip to the adopt and the clear;
an Auto Analysis dialog leaves an analysed row alone. The skill's step 1.5 and
step 2 do not say to make the Dynamic run on rows a record names as owed one,
so the next visit follows the steps only if it reads the prior record.
`analyze check`'s `analysis-check-dyn-constant` warning names them, which
U1154's own residual says cannot tell a row owed a run from one that had it.
The same holds for a row the route's dialog analysed on rekordbox's own
fields after a Cancel that did not hold: the record names it owed a run on
the table's fields, and no step of the next visit sends it to the Analyze
Tracks path. Vocal off being the field the dialog is expected to differ on,
such a row would most likely carry no vocal reading, so the adopt gives it no
level and no `vox`.

**Measured cost.** Not driven: no visit has followed the route yet. At worst a
`dyn` row keeps the constant grid a Normal run gave it and leaves INBOX /
Analyze at the next clear. Nothing is lost or written beyond what rekordbox
wrote itself.

**Closes when:** step 1.5 or step 5 of the skill says a row a prior record
names as owed a Dynamic run, or a run on the table's fields, takes it, on the Analyze Tracks path, before the
clear, kept with `--leave` until it has. Ledger only: a wording gap in an
attended skill, closed at a sitting.

---

## R-2803. Doctor has no warn status, so an older or unreadable night copy is a note whose words open warn, not a warn row

**Found:** at the build of #1626, U1157, 2026-12-19.

**The mechanism.** `crate schedule show` reads `schedule.night_version` as `warn` when the night's agent runs an older Cratekit than the copy in use, or one whose version cannot be read. Doctor's findings are only `ok`, `fail` and `info` (`cli/findings.py`). The build first read it as `fail`, and round one of the review drove `crate setup` refusing `doctor-check-failed` over it, since setup refuses on any doctor FAIL while the older night still runs. So doctor carries it as `info` whose detail opens `warn:`, the release check's rule (never a FAIL inside setup).

**Measured cost.** None driven: the words say warn and name the fix, but a reader scanning doctor by status sees a note, not a warning, and a sitting's readiness must read the words.

**Closes when:** doctor gains a warn status that neither fails setup nor reads as a note, or Phillip decides a note is enough. Ledger only: the product says nothing false.

---

## R-2804. The night version read's 200 byte cut kills no test, since keeping the whole flood stays under the test's threshold

**Found:** at the review of #1626, U1157, 2026-12-19.

**The mechanism.** `schedule.crate_version` reads the agent's `crate --version` in chunks and keeps at most `VERSION_READ_LIMIT` bytes. Round two of the review drove the mutant that keeps every chunk: it survives `test_a_crate_that_floods_is_read_in_bounded_memory`, since copying a growing buffer slows the read enough that a half second of `yes` peaks at 6.8 MB, under the test's 50 MB.

**Measured cost.** About 32 MB held once at the real ten second timeout under a crate that floods, driven with a fake; no real crate floods. The communicate path the test does catch is gone.

**Closes when:** the test pins the kept bytes or the threshold is set low enough to kill the mutant without flaking. Ledger only.

---

## R-2805. A resumed mirror folder rename that already landed on the account is planned and sent again

**Found:** at the review of #1632, U1160, 2026-12-19.

**The mechanism.** `mirror.plan` plans a folder rename whenever the ledger record carries an `account_name`, without reading whether the account root already lists the folder under rekordbox's name. An apply stopped after `rename_folder` landed but before `ledger.renamed_mirror` dropped the carried name (the hour's line between the two) leaves a record whose resume plans "rename the root folder 'A' to 'B'" over a folder the account already calls `B`, and sends the rename once more.

**Measured cost.** Driven on the fake at the review: the resume converges, one extra write, and a gate line that names a rename already made. A provider that refused a rename to the name a folder already has was not measured; the attended verification would see it.

**Closes when:** the plan reads `root[folder_id]` and, where it already equals rekordbox's name, plans the ledger's drop alone. Ledger only.

---

## R-2806. A mirrored folder renamed in rekordbox onto a name the library refuses is listed as a folder the library no longer holds

**Found:** at the review of #1632, U1160, 2026-12-19.

**The mechanism.** `read_library` refuses an account name two rekordbox folders take (`_twice`) and drops both folders, so their node ids never reach `mirror_tie.tie`. A folder renamed onto such a name leaves its record untied, and `add_steps` lists it with the leftover line, "the library no longer holds a folder named ...", beside the refusal of the new name.

**Measured cost.** Driven at the review with a library refusing the new name: a false sentence on the gate, nothing written or removed. Renaming one of the two folders clears both.

**Closes when:** the library hands the tie the node ids of the folders it refused, so their records are claimed and not listed. Ledger only.

---

## R-2807. The account folder rename's address, trn:folder and the identifier, is unconfirmed against the live service

**Found:** at the review of #1632, U1160, 2026-12-19.

**The mechanism.** `TidalAccount.rename_folder` builds the client's folder object empty, as `_folder` does, and gives it the address `trn:folder:<id>` for the client's rename. The installed client builds that form for a folder removal (`remove_folders_playlists(type="folder")`) but never for a rename, which reads it off a parsed folder, so the form is inferred, not observed.

**Measured cost.** Not driven against the service; no live call is made from the cloud. If the form is wrong, the root read back refuses the rename honestly and the folder's mirror step fails each run, its playlists unrenamed, until it is fixed.

**Closes when:** a sitting renames a mirrored root folder in rekordbox and the next mirror reads the account folder back renamed, or the read back refuses and the address is corrected. The card's own attended check, a throwaway WIP subfolder, renames playlists only, since WIP's root keeps its name. Closes at a sitting, so ledger only.

---

## R-2808. A mirrored account folder renamed by hand onto a new rekordbox folder's name refuses that folder with a remedy that never comes true

**Found:** at the review of #1632, U1160, round two, 2026-12-19.

**The mechanism.** `mirror.plan` never adopts a root folder another ledger record holds (`_held_elsewhere`), and says the other mirror's rename in rekordbox has not landed. When the holding record carries no `account_name`, no rename is pending: a person renamed that mirror's account folder by hand on Tidal (its rekordbox folder deleted, its record left), then made a rekordbox folder of the same name.

**Measured cost.** Driven at the review: every run refuses the new folder with the false reason, and the remedy "run organize again once the other mirror's rename lands" never comes true, so the folder is not mirrored. On `main` the same input adopted the other record's folder, two records sharing one account folder, so this is a wrong outcome turned into a named refusal, not a new loss.

**Closes when:** the refusal says, where the holding record carries no account name, to rename or remove that folder on the account. Ledger only.

---

## R-2809. The brief of U1159 asked that a library write between the mirror's plan and its answer refuse decision-stale, and the frozen plan applies what the gate showed instead

**Found:** at the build of #1630, U1159, 2026-12-19.

**The mechanism.** Since R-1031 the run that answers `organize.account.apply` rebuilds the mirror from the plan frozen on its run, so a library write between the acts (the rotation answered first, a resort, the visit's clear) applies the plan the gate showed, with no `decision-stale`; `tests/test_organize.py::test_a_library_write_between_the_mirrors_two_acts_applies_the_approved_plan` pins it. U1159's brief named the older behaviour in a test scenario. The build kept R-1031: the answer applies what was shown, and the next pass's mirror plans what moved, so the rotation and the mirror answered in either order leave the account equal to the tree after the next mirror, not at once.

**Measured cost.** None in data: nothing is applied that a gate did not show. The account lags the tree by one pass after a write between the acts, as `docs/solutions/integration-issues/an-account-step-that-reads-the-tree-lags-the-database-areas-writes-of-the-same-organize.md` says; the crate-sync skill plans the waiting run again in place when the visit wrote, before answering.

**Closes when:** ledger only, unless Phillip wants a moved tree to refuse the frozen answer.

---

## R-2810. A mirror run answered at its current offer whose continue never ran is unseen by the pass, which plans a second beside it

**Found:** at the review of #1630, U1159, 2026-12-19.

**The mechanism.** `sync_owned_step.mirror_held` reads a run as waiting by `gates.waiting`, which clears a run once an answer binds its current offer, whether or not the continue that applies it ran; run records keep no outcome, so an applied run and an answered one not yet continued look alike. Such a run is not held, and the pass plans a fresh `organize --only mirror --if-writes` beside it.

**Measured cost.** Driven on a constructed record (`run decide` with the matching digest and no continue): a second run is planned and the row is info. The producer in use, the app's Approve, decides and continues in one command, so the window is a continue that failed or was interrupted; not driven. Answering both would apply the old frozen plan and then a plan read before it, which may make a playlist twice.

**Closes when:** a run record says whether its continue finished, and `mirror_held` holds an answered run until it has.

---

## R-2811. organize --if-writes reads a listed step that could not be read, other than INBOX, as nothing to write

**Found:** at the review of #1630, U1159, 2026-12-19.

**The mechanism.** `organize/cli.py` `_unread_steps` counts refused steps and INBOX listed unread (`mirror:inbox`) as a plan not whole. The mirror lists the Favorites folder (`mirror:favorites`) both when `placement.resolve_home` refuses and when the favourites playlist sits at the root, by a message alone, and `reading_or_step` lists a database area step when edits on the account were not read. Either, under `--if-writes`, reads as nothing to write: no question, and a waiting offer withdrawn.

**Measured cost.** Not driven: the pass runs the mirror alone, where only Favorites applies, and its producer (a Favorites home that cannot be resolved) was not built. A clean row over a folder not read.

**Closes when:** the mirror marks a listing that is a refusal apart from one that is a state, and `_unread_steps` reads that mark.

---

## R-2812. organize's database gate names no calls to continue, though its continue plans the account area again

**Found:** at the review of #1630, U1159, 2026-12-19.

**The mechanism.** U1159 put a `calls to continue` fact on `organize.account.apply`, which the menu bar app reads to continue with `--calls`. A full `organize` stops first at `organize.rekordbox.approve`, whose screen has none, and its continue plans the account area again, mirror included, under the configured ceiling.

**Measured cost.** Driven with a stand in spend of 677 calls a listing: the database gate's screen carries no such fact. No pass leaves that gate; the producer is a person's own full `organize` answered in the app, not driven, and its cost on a real library not measured.

**Closes when:** the database gate names the ceiling its continue needs when the account area is planned beside it.

---

## R-2813. A sync pass's account mirror runs under the pass's own call ceiling, which a whole mirror plan passes at the default of 500

**Found:** at the review of #1630, U1159, 2026-12-19.

**The mechanism.** `sync_owned_step.plan_mirror` dispatches `crate organize --only mirror --if-writes` inside the pass's own command scope, and `provider_gate.command` hands a nested scope the outer one, so the mirror's plan spends what the pass has left of `[provider] calls_per_command`, 500 by default. The card asked for exactly this ("kept under the pass's ceilings"). The cutover records put a whole mirror plan at about 677 to 805 calls (sitting records at `docs/cutover.md` around the Refresh and A56 rows, and a ceiling stop at 500), and the app's Sync and the night pass raise no ceiling.

**Measured cost.** Driven on fakes only: with the pass's scope stopped at its ceiling, the mirror's row is a warn row ("the pass's call ceiling stopped it") and the pass's envelope carries the ceiling's continue line for the whole pass. Not driven on a real library, where a pass at the default ceiling would leave the account's INBOX and tree a pass behind every time, which the card exists to end; a live config with a raised `calls_per_command` does not pay it.

**Closes when:** the pass gives the mirror a ceiling of its own, or `sync land --pairs` raises its own ceiling by what the mirror is expected to cost, or Phillip decides the default; and the next attended pass reads the row. Earns an issue on the board bar's (c): the pass's mirror, the workflow the card exists for, cannot finish at the default.

---

## R-2814. Two waiting rotation runs of the pass's own command are left side by side, one planned again in place and the row info

**Found:** at the review of #1630, U1159, 2026-12-19.

**The mechanism.** `sync_owned_step.plan_rotate` goes through `_plan`, which plans again in place the first unanswered run of `inbox rotate --if-writes` and leaves any other waiting; U1159 closed this shape for the mirror (`mirror_held` holds every run of the pass's own when more than one waits) and left the rotation, which predates it (U1119).

**Measured cost.** Driven: a second rotation run stays waiting beside the one planned again, and the row is info. Low: a rotation keeps no frozen plan, so the stale one's answer refuses as stale.

**Closes when:** `plan_rotate` holds or withdraws every extra waiting run of its own, as the mirror does.

---

## R-2815. The adopt's two guards on a file that is not its row's alone each cover the other, so neither kills a test alone

**Found:** at the review of #1629, U1158, 2026-12-19.

**The mechanism.** `head_vox_filing._tree_places` leaves a place `not-one-row` in two ways: a file the resort's check left unmatched, and a file the check matched to another row (the final branch). Either alone gives the other's answer on every input the suite drives, so removing one kills no test (review round one measured each alone at zero). Likewise `write_filing`'s skip of a playlist the handle no longer holds, and `_unfiled`'s `not-placed` naming it reaches, are not reachable on one write handle that planned under the write lock.

**Measured cost.** None driven: with a second active row for one file, that row is left `not-one-row` and the other placed (review probe), and the unmatched path answers the same reason. A maintainer facing gap.

**Closes when:** a test drives a file matched to another single active row with the unmatched guard removed, or the two branches become one. Ledger only.

**Closed 2026-12-22, U1189 (issue #1678).** `tests/test_adopt_vox_filing.py` holds the unmatched branch and the final branch each alone (rows D4, D5 of `docs/mutation/u1189.md`, killed), by editing the resort check's report, since a second active row in the fixture library reads as ambiguous and never reaches the final branch.

---

## R-2816. The resort rehearsal's record counts the library state's bytes, and a session record's holder pid changes that count with its digits, so two behaviour captures differ

**Found:** at the mutation table of #1629, U1158, 2026-12-19.

**The mechanism.** `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal` failed in the battery's compare at the rows' head, in the mutation driver's null control, and in a run beside two adopt and resort test files under `-n 4`, and passed alone. The one run that kept its output named the difference: the `write_resort/a_resort_planned_queued_and_run_by_its_worker` scenario's rehearsal record, `state/cratekit/rehearsals/...json`, reads `library state bytes` 374580 in one capture and 374578 in the other (and `total bytes` with it). The rehearsal counts the bytes of the library state it copies, and that state holds a session record whose `detail.holder` carries the lock holder's `pid` and `started`: 24450 in the first capture and 527 in the second, after the container's process ids wrapped, so the file is two bytes shorter. Every other file compared equal. This is the difference R-2660 could not name, since its driver kept no output; it is the machine's process numbering, not the code under test.

**Measured cost.** Maintainer facing: an INVALID mutation batch or a battery reading one test newly failing, each costing a full suite run. No verdict a person reads changes.

**Closes when:** the capture normalises the holder's pid and start time in a session record before the rehearsal copies it, or the scenario's rehearsal record leaves out the copied byte counts. Ledger only.

**Closed 2026-12-22, U1173 (issue #1688).** `scripts/behaviour_compare.py` reads a byte count, a number standing as the value of a JSON key ending in `bytes` in what a command prints, a written file or a table's row, as the same in two captures when the two differ by what the process words' lengths account for, the sum of at most four of the words' length changes; two counts off by anything else, a different amount, the other sign or more than four times, still differ. The capture side changed; no rehearsal record loses a figure and nothing in `src/cratekit` changed.

---

## R-2817. A whole account mirror plan still passes one command's ceiling at the default, and a night pass's line still holds the whole pass to one ceiling

**Found:** at the build of R-2813 (#1639), 2026-12-19.

**The mechanism.** R-2813 gave the account mirror a sync pass plans last a call
ceiling scope of its own beside the pass's (`provider_gate.own_scope`), at the
pass's ceiling value, so the pass's download no longer eats the mirror's
allowance. It changed no configured number. A whole mirror plan has cost about
677 to 805 calls at past sittings (`docs/cutover.md`), more than one command's
ceiling of 500 (`[provider] calls_per_command`), so at the default a pass whose
mirror has much to plan still ends its mirror row with a warning that its own
call ceiling stopped it. Under `sync night`, `provider_gate.night` holds the
night's line at open to the lower of what is left of `[provider] night_calls`
and one command's ceiling, so the whole night pass, mirror included, still
has at most 500 calls, and the mirror there has what the pass left of that line.

**Measured cost.** Driven on fakes with a real gate on a fake clock
(`tests/test_sync_land_mirror_ceiling.py`): a mirror plan of 700 calls stops at
500 under its own ceiling, a warn row naming that ceiling; under a night's line
of 600 a pass that spent 450 leaves the mirror 50. Not driven on the live
account. A person pays a mirror that is planned only by hand (`crate --calls
1500 organize --only mirror --if-writes`, as the crate-sync skill says) on a
pass with much to mirror: the goal of #1639, no step to remember, is met only
when the plan fits one ceiling. The review of R-2813 drove the cost it adds:
a default pass that spent 450 and whose mirror plan needs 700 now spends 950
calls and leaves the mirror unplanned, where before R-2813 it spent 500, and
the next pass at the same ceiling spends its 500 again, since a stopped plan
keeps nothing. So each such pass takes up to a further 500 calls of the hour's
read line (1,125 of 1,500 at the default reserve share) for no plan; two
syncs in an hour can reach the line. One remedy beside the options below:
skip the mirror's plan when the last one stopped at the same ceiling.

**Closes when:** Phillip picks the number, since each way changes a configured
number or adds one: (a) a `[provider] mirror_calls` key, say 1000, the
mirror's own ceiling, held under the hour's line (recommended: it widens the
mirror alone); (b) raise `[provider] calls_per_command` for every command;
(c) let the pass raise the mirror's ceiling by `organize`'s own estimate of
its plan, held under the hour's line; and for `sync night`, whether the
night's line keeps its one ceiling cap or the mirror's line joins it. It
earns an issue under the board bar's (c): a workflow the card asked to finish
with no step to remember still needs one.

---

## R-2818. The provider's ISRC lookup answers a lone track without asking whether it plays, so a mirror row is linked to a track whose add is then refused

**Found:** at the review of #1636, U1161, 2026-12-19, round two.

**The mechanism.** `TidalAccount.match_track` (`src/cratekit/modules/outbound/tidal_reads.py`, the `len(tracks) == 1 and not agree` return) hands back the one track an ISRC names before `_among` reads `_streamable`, and `identify` passes `agree=False` for every row with a database ISRC. A new mirror row whose ISRC names only a track the provider will not play is linked to it, its add is refused and recorded refused. U1161 checks every answer it takes on a withdrawn row's rematch, but not a row's first match, which is the matcher's rule and out of the card's scope.

**Measured cost.** Driven by the round two review through the test client: a lone withdrawn track came back from `match_track`. Since U1161 the row heals by itself: the next run reads the refused track withdrawn, matches again and names the row unmatched, so the cost is one refused add and one run of `refused before`. Whether the live provider serves a lone unplayable track for an ISRC is unmeasured.

**Closes when:** a lone ISRC answer the provider will not play is no match, as `_among` already treats one of several. Ledger only: nothing false is kept, and the next run names the row.

---

## R-2819. A withdrawn track linked from two library rows, one of them outside the run, is offered once more to the row the run did not read

**Found:** at the review of #1636, U1161, 2026-12-19, round one.

**The mechanism.** `ledger.record_mirror_withdrawn` (`src/cratekit/modules/outbound/ledger_settle.py`) drops a withdrawn track from the refused record of every mirrored playlist, but drops the link of only the rows this run read. A second row linked to the same track in a folder the run refused (or did not mirror this run) keeps its link, and its next run plans the track's add, since it is no longer recorded refused.

**Measured cost.** Read, not driven. The add is refused by the provider and recorded refused again, so the following run reads it withdrawn and matches that row again: one refused add and one wasted run, nothing written that should not be. Two rows of one provider track in two folders, with one folder refused, is unmeasured on the live library.

**Closes when:** a withdrawn track's link is dropped from every row the ledger links to it. Ledger only.

---

## R-2820. A source word ending in a number can lose it from the INBOX name when a shorter batch landed that day

**Found:** at the build of #1637, U1162, 2026-12-19.

**The mechanism.** `batch_name.date_first_form` reads a last ` N` as the folder's count, the one `free` gave, only when the name without it is a batch's (its folder is there, a record keeps it, or for `playlist redate` INBOX holds it). A label named `Sector 7` landed on a day a label named `Sector` also landed reads `2026-12-18 Sector 7` as `Sector`'s seventh batch, so its INBOX playlist is `Sector dec 26` numbered, not `Sector 7 dec 26`. The folder keeps its right name.

**Measured cost.** Not driven against a real library; the unit test drives both readings. A wrong word in one playlist's name, nothing moved or merged, since the name is still numbered free.

**Closes when:** a landing records the source words it named by, and both readers take them from the record. Ledger only.

---

## R-2821. The intake aging report dates a batch named with the month at the end by the first of its month

**Found:** at the review of #1637, U1162, 2026-12-19.

**The mechanism.** `modules/reports/aging.intake_dating` dates an INBOX grouping by its name: an ISO date anywhere first, then a trailing month word as that month's first day with `month_only`. U1162 names every batch playlist `<source> <mon yy>`, so a batch that was `2026-12-20 Downloads` (dated the 20th) is now `Downloads dec 26` (dated the 1st).

**Measured cost.** Driven by the review on `aging._grouping` with today 2027-01-01: the same batch reads 12 days old and current under its old name, 31 days and stale under its new one. The report says "at most 31 days old, its name giving the month only", so it does not claim a day it cannot read; the band is pessimistic by up to a month. Not driven through `report intake-aging` itself.

**Closes when:** the report dates a batch by its landing record or its playlist's `created_at`, as `inbox rotate` does. Ledger only.

---

## R-2822. An account playlist titled as the batch's source is numbered past the batch's name without hearts even when that name is not used

**Found:** at the review of #1637, U1162, 2026-12-19.

**The mechanism.** To keep a batch and an account playlist of one landing from sharing a name (round one's finding), `land_native._native_split` numbers the account playlists past both names the batch may take, its first and the one without the hearts' word, since which it keeps is decided later in `native_plan.plan_rows`. When the batch keeps its first name, or makes no playlist at all, an account playlist titled exactly as the source words (`Tidal playlists`) still lands as `Tidal playlists oct 26 2` with no `Tidal playlists oct 26` beside it. Separately, the write's check of a name chosen free for the batch runs even when the plan makes no batch playlist, so a landing that took that name in between refuses `decision-stale` needlessly.

**Measured cost.** Driven by the review on fixtures: a number in one playlist's name, carried to the account by the mirror; nothing lost or merged. The needless refusal needs two landings at once and was not driven.

**Closes when:** `plan_rows` decides the batch's name before the account playlists are numbered, and the free check asks only a plan that makes the batch playlist. Ledger only.

---

## R-2823. A batch playlist redate renames is removed and made again on the account by the next mirror

**Found:** at the build of #1637, U1162, 2026-12-19.

**The mechanism.** `organize/account_mirror.py` ties INBOX and its batches to the account by title (U1160), so the first mirror after `crate playlist redate` renames a date first batch removes the account playlist of the old title and creates one of the new, and `organize/mirror_edits.py` skips, with its reason, an edit Phillip made on the account under the old title. The brief accepts this for U1162 and names U1160 (#1632) as where it may become a rename.

**Measured cost.** Not driven here, by the brief's scope: the account playlist's identity and any edit made on it are lost once per renamed batch; its tracks come back from rekordbox at the same run.

**Closes when:** the mirror follows a rename of an INBOX batch by its playlist id rather than its title. Ledger only.

---

## R-2824. A landing on the xml bridge still names its INBOX playlist date first

**Found:** at the build of #1637, U1162, 2026-12-19.

**The mechanism.** U1162 names a batch's INBOX playlist `<source> <mon yy>` on the database native medium only, in `land_native`'s planner. The xml bridge (`landing.apply` with `--export`, taken only while the intake tree is not cut over) still writes `playlist=plan.batch`, the folder's date first name, and its intake file's record names the playlist by name alone, which rotate's `recorded name` and `dated name` rules tie to the batch folder of the same name. A bridge batch is therefore also held `referenced` by `playlist redate` directly under INBOX, since rotate would lose it under a new name.

**Measured cost.** Not driven: every library this product runs is cut over to the native medium, where the change applies. A bridge landing would leave one date first name in INBOX, a name only, no track or row at risk.

The verb's `--name` help says so, naming the database native tree as where a date first name becomes the month at the end (fixed in the review's round).

**Closes when:** the bridge records its playlist's id, or retires, and names its playlist by `batch_name.inbox_base`. Ledger only.

---

## R-2825. The account mirror's recorded stop at its own ceiling holds every later pass back until the ceiling is raised, however the account has changed since

**Found:** at the build of R-2817 (#1643), 2026-12-19.

**The mechanism.** `sync_owned_step.plan_mirror` records a mirror plan its
own ceiling stopped in the installation state entry `mirror_stop`, and every
later pass at a ceiling no higher plans nothing (`mirror-stopped-at-ceiling`).
The record has no age: if the account shrinks so a whole plan would now fit,
the pass still skips it until `[provider] mirror_calls` is raised, a pass is
run with a higher `--calls`, or the mirror is planned by hand and reaches its
gate through a pass. A mirror run by hand with `crate organize --only mirror`
does not clear it, though the ceiling refusal's own row and the crate-sync
skill name a run by hand as a way to plan it, so a person who follows that
advice and applies the plan still sees every later pass skip the mirror
until the key is raised.

**Measured cost.** Driven by the round one review on R-2813's stand: a third
pass whose plan had shrunk to 800 calls was still skipped at a ceiling of
1,000, with no call made. Nothing is lost: the warn row names the stop, when
it was, and the key to raise on every pass it skips, and one pass at a higher
ceiling clears it. Whether a whole plan passes 1,000 calls is unmeasured; the
largest measured is 805.

**Closes when:** the record expires after a set age, or is keyed on more
than the ceiling, or a run of the mirror by hand that reaches its gate clears
it too. Ledger only: the row says what to
do, and nothing is lost.

---

## R-2826. A night pass's line still holds the whole pass, mirror included, to one command's ceiling, so the night pass cannot plan a whole account mirror

**Found:** at the build of R-2817 (#1643), 2026-12-19.

**The mechanism.** `provider_gate.night` holds a `sync night` firing to the
lower of what is left of `[provider] night_calls` (1,200) and one command's
ceiling, `[provider] calls_per_command` (500). R-2817 gave the account mirror
a ceiling of its own, `[provider] mirror_calls` (1,000), but the night's line
is asked before any ceiling, so under `sync night` the mirror still has only
what the pass left of 500. A whole mirror plan has cost about 677 to 805
calls, so the night pass never plans a whole mirror; its row now names that
the cap stopped it (`night_capped`), and the attended pass or the app's Sync
plans it. Widening the night's spend is a configured number's change the card
did not settle, so the cap was kept, decided by the standing rule to take the
conservative option.

**Measured cost.** Driven on a real gate and fake clock under
`crate sync land --pairs` inside a night line of 600 (`tests/test_sync_land_mirror_ceiling.py`):
the line is 500, capped, and the mirror stops at 50 calls after a pass that
spent 450, a warn row naming the cap. A stop by the night's line is not
recorded as a stop at the mirror's ceiling, so every firing plans the mirror
again and spends what it has left of its line on a plan that cannot finish,
as before this unit. No live night was run.

**Closes when:** Phillip decides whether the night's line lets the mirror
reach its own ceiling (for example the line as the lower of the night's
remainder and one command's ceiling plus the mirror's), or keeps the cap.
It earns an issue under the board bar's (c): an unattended night pass cannot
finish the account mirror.

---

## R-2827. The night's skip measures against the last whole plan only, which a night never re-measures, and does nothing before one is recorded

**Found:** at the review of #1646, R-2826, 2026-12-19.

**The mechanism.** `mirror_whole` is written only by a plan that reaches its
gate, has nothing to write or is withdrawn with no folder refused. A night
firing the skip passes over never plans, so one large whole plan (805 calls,
say) skips every night whose line is below it until an attended pass or the
app's Sync records a smaller one. And before any whole plan is recorded,
which is every installation's state when this lands, nothing is skipped: each
night firing plans the mirror and the hour or the night stops it, a stop that
is not recorded, so the next firing plans it again.

**Measured cost.** Round two drove three firings an hour apart with no whole
plan recorded at the shipped hour of 600: 150 calls each after a pass of 450,
nothing recorded. The latch was read, not driven.

**Closes when:** a stop at the hour or the night while the mirror's ceiling
was held to that line is recorded as the plan's floor, or the skip reads a
measure that ages, decided with the night numbers in the residual beside this.

---

## R-2828. At the shipped night numbers no night firing can plan a whole account mirror, since the night's hour holds the mirror's ceiling to 600

**Found:** at the review of #1646, R-2826, 2026-12-19.

**The mechanism.** `crate sync night` lowers the hour's budget to `[provider]
night_calls_per_hour`, 600, and `plan_mirror` holds the mirror's own ceiling
(`[provider] mirror_calls`, 1,000) to the hour's budget, so under a night the
mirror runs under 600 calls. A whole plan has measured 677 to 805 calls, paced
at one a second, so it falls inside one hour's window and cannot finish. R-2826
lets the mirror past one command's ceiling under a night and skips a firing
whose ceiling or remainder is below the last whole plan, so once a whole plan
is recorded a night firing spends nothing on it; the night still never plans
one whole.

**Measured cost.** Driven at round one on the branch's stand with the night
opened from the configuration as `sync night` opens it: before a whole plan is
recorded, each firing spent 150 calls (after a pass of 450) or 600 (after a
pass of none) on a mirror the hour stopped; after one is recorded, 0 calls and
a warn row. The card's goal, a night firing planning the whole mirror to its
gate, is unmet at the shipped numbers; the attended pass and the menu bar
app's Sync still plan it.

**Closes when:** Phillip decides between raising `[provider]
night_calls_per_hour` to at least a whole plan (about 1,000, under the
night's 1,200, an installation already setting 1,800 has it) so a night
firing plans the mirror, and leaving the mirror to the attended pass and the
app's Sync, with the GUIDE saying so. A budget number, so his call (the card
kept every budget number).

---

## R-2829. The night skip's ceiling guard is tested only through the night's hour, never through a raised --calls an inherited environment could carry

**Found:** at the review of #1646, R-2826, 2026-12-19.

**The mechanism.** `_night_short` compares the ceiling `plan_mirror` reads
(`provider_gate.ceiling`, a raised `--calls` first) with the last whole plan.
Comparing the mirror's own configured number instead kills no test, since
`sync night` refuses `--calls` and `--calls-per-hour`, so a raised ceiling
under a night is not reachable through the verb. A `CRATEKIT_PROVIDER_CALLS`
inherited from a parent process is a candidate producer that was not driven.

**Measured cost.** None measured; round two's mutant comparing the own
number failed 0 tests and is equivalent on every input driven.

**Closes when:** a test drives a night firing under an inherited raised
ceiling, or the environment is shown never to carry one into `sync night`.
Ledger only.

---

## R-2830. Under a night at the hour of 1,000 a pass that spent more than about 300 calls leaves the mirror a whole plan the hour then stops, spending the rest of that hour with nothing kept

**Found:** at the review of #1648, R-2828, 2026-12-19.

**The mechanism.** R-2828 raised the default `[provider] night_calls_per_hour`
to 1,000, so the account mirror's own ceiling under `sync night`, held to that
hour, holds a whole plan. `_night_short` in `src/cratekit/cli/sync_owned_step.py`
skips the mirror when that ceiling or the night's remainder is below the last
whole plan's calls, but it never weighs what the hour has left after the
pass's own work. At 600 the ceiling check caught every case; at 1,000 a pass
that spends more than about 300 calls (about 195 for an 805 call plan) leaves
the hour short of a whole plan, and the mirror is planned and stopped by the
hour's line.

**Measured cost.** Driven on R-2826's fake stand with a 700 call whole plan
recorded and a pass that spent 450: the mirror spends 550 calls, stops as
`provider-budget` with nothing kept, and 1,000 of the night's 1,200 are gone,
so the next firing that night skips it as `mirror-night-too-small`. At the
old 600 the same firing spent nothing on it. The warn row names when the hour
frees, which is true, though that night the night's remainder then keeps it
from running. A real night pass spending 300 or more before the mirror was
not driven, so how often it happens is unmeasured; the night passes on
record spent tens of calls on a pass with nothing new.

**Closes when:** `_night_short` also skips the mirror when the hour's room,
read off the gate as the plan would be paced, is below the last whole plan's
calls, said on the row as the hour's line. Ledger only: no data is lost and
the row says what stopped it.

---

## R-2831. A DJ mix or radio show release of one recording is not told apart from the original when export set takes the earliest

**Found:** at the build of #1650, U1163, 2026-12-21.

**The mechanism.** `candidates.one_recording` groups exact releases by one
ISRC, or by the same artists, title, version and length, and `sole_exact`
takes the earliest release, then the lowest provider id. A compilation, DJ mix
or radio show episode that carries the original's ISRC and length is one of
the group, and is taken only when it is dated earlier than every other release
or none is dated. The card's evidence asks that such a release never be the
one picked; the case it named carried two ISRCs and still refuses.

**Measured cost.** Not driven: no fixture or recorded answer shows a mix
release dated before its original under one ISRC. The audio is the same
recording, so the playlist plays the right track under another album's name.

**Closes when:** the provider's album type (a compilation, a mix) is read onto
the candidate and a release of that type is taken only when no other release
of the recording is in the group. Ledger only.

---

## R-2832. A rerun of export set takes a sibling release of one recording once the release it added has left the search

**Found:** at the review of #1650, U1163, 2026-12-21.

**The mechanism.** `match_rows` hands `sole_exact` the set's recorded adds as
`prefer`, so a rerun keeps the release of one recording it took before. The
ledger records added ids, not which row added them, so when the provider stops
serving that release, the rerun groups the releases still served and takes
the earliest of them, a second copy of the recording on the playlist.

**Measured cost.** Driven on fakes by the round one review: run one added
release 200 of 200 and 300; run two, served 300 and 400 with 200 withdrawn,
added 300, leaving both on the playlist. A withdrawn release was only faked.
A one release form of this, a track's id changing, predates the unit.

**Closes when:** the ledger records the row each add was made for, and a row
whose recorded add the search no longer lists refuses rather than takes a
sibling. Ledger only.

---

## R-2833. Several releases of one recording at the page bound still refuse, since the narrowing asks about one exact candidate only

**Found:** at the build of #1650, U1163, 2026-12-21.

**The mechanism.** `candidates.bound_exact` names a candidate only when the
answer that filled its page bound holds one exact identifier, as the brief
says. A row whose bound holds two releases of one recording is left out,
saying the page bound was reached with that many releases of one recording.

**Measured cost.** Driven on fakes
(`test_releases_of_one_recording_at_the_bound_ask_nothing_and_say_so`): the
row is left out and named on the gate. A person answers it through
`intake missing --list` as before.

**Closes when:** the narrowing is widened to a group by asking the ISRC route
with `any_agreeing` and checking the track it names is one of the group, if a
sitting shows such rows. Ledger only.

---

## R-2834. setbuild --from-sets shows no picked words for a row export set's matching chose among releases or narrowed

**Found:** at the review of #1650, U1163, 2026-12-21.

**The mechanism.** `setbuilder/from_sets.py` builds each `Pick` from
`set_match.match_rows`'s rows and carries `how`, so its gate names the row as
`matched: same-recording` or `narrowed`, but not `SetRow.chosen`, so its
`picked` field is empty for those rows.

**Measured cost.** Read, not driven. The gate still names how the row matched;
only the words saying which release and why are missing there.

**Closes when:** `from_sets` carries `chosen` into its pick's `picked` text.
Ledger only.

---

## R-2835. The page bound narrowing rules out other releases under the candidate's own ISRC, not another recording past the cut

**Found:** at the build of #1650, U1163, 2026-12-21.

**The mechanism.** `set_match._narrowed` takes the one exact candidate of a
search that filled its page bound when the account's ISRC route, with
`agree`, names that candidate alone. That proves no other release of the same
code agrees with the row; it cannot see an exact match under another code that
the provider served past the bound, such as a later re-recording billed under
the same title and version. The brief's other narrowing, the search asked
again with the version words quoted, was not built, since the provider's
quoting is not known in the cloud.

**Measured cost.** Driven on fakes by the round one review (one exact match served
alone across the bound, another code's exact match just past it, taken as
`narrowed`); not driven against the provider. Every page bound row in
the card's evidence was the right track on inspection.

**Closes when:** an attended sitting reads, for the rows `export set` now
takes as `narrowed`, whether a quoted search returns a short page; if it does,
the quoted search is added as a second check. Ledger only.

---

## R-2836. An item intake missing closed with a set's track stays accepted after a person takes that track off the playlist

**Found:** at the review of #1653, U1166, 2026-12-21.

**The mechanism.** `set_left_out.close` answers a skipped row's open review item accepted with the track the set holds, as the card asks. If a person later takes that track off the set playlist, the next `intake missing --list` no longer skips the row, reads the acceptance as any answer, and lists the track for download as "accepted in review", while `export set` reports it as taken off and not put back. No person chose it.

**Measured cost.** Driven by the review on fakes: one track listed for download that the person had removed from the set. A row with no item gets the same listing today, so the cost is the wording and the download of a removed track, not a new kind of write.

**Closes when:** a machine closed item is cleared or held when its track leaves the playlist, or the listing names it as the set's answer rather than a person's. Ledger only.

---

## R-2837. A provider search that fails inside intake missing's set match refuses in export set's words

**Found:** at the review of #1653, U1166, 2026-12-21.

**The mechanism.** `set_match._searched` refuses with "so the set could not be matched; nothing was written" and origin `export.set`; reached through `set_left_out.on_set` it says that inside an `intake missing --list` run.

**Measured cost.** Wording only: nothing is written before it, which the refusal says truly. Driven by the review.

**Closes when:** the match takes the caller's origin and wording. Ledger only.

---

## R-2838. intake missing --list finds a set made under export set --name only when told --set

**Found:** at the review of #1653, U1166, 2026-12-21.

**The mechanism.** The ledger records a set by its playlist name, not by the tracklist it was made from, so `intake missing --list` looks the set up by the tracklist's own name, as `export set` names it by default. A set made with `--name` is found only when the same name is given as `--set`; without it the tracklist reads as having no recorded set and every row is offered as before.

**Measured cost.** Not driven live. The safe half holds: an unknown `--set` is refused, and no recorded set means no account call and the old behaviour.

**Closes when:** the ledger records a set's tracklist, or a run of `export set` is found by its list. Ledger only.

---

## R-2839. intake missing --list on a recorded set searches its rows once for the set's match and again for its own offer

**Found:** at the review of #1653, U1166, 2026-12-21.

**The mechanism.** `set_left_out.on_set` matches every missing row through `set_match.match_rows`, a provider search per row with no identifier, so it can tell a row the set holds. A row not passed over is then searched again by `intake missing`'s own offer, which reads one page where the set reads several.

**Measured cost.** Five missing rows cost seven searches in the review's probe; on a long tracklist about twice the provider calls of a run with no recorded set. Not driven against a live rate limit.

**Closes when:** the set's search answer is handed to the offer, or the offer reads pages as the set does and the two share one answer. Ledger only.

---

## R-2840. A download signs in from the own provider session copy alone, with no fallback to the shared item when the provider refuses it

**Found:** at the review of #1652, U1165, 2026-12-21.

**The mechanism.** `provider_session._login` retries from the shared item when the provider refuses this Python's own copy (`_OwnRefused`), but the vendored drive and the streamrip scope call `materialised_session()` and sign in from the file themselves (`acquire/vendored.py`, `acquire/streamrip.py`), so a refused own copy there blocks the job as a rejected session and the shared item is never tried. The next account verb's login falls back and replaces the copy.

**Measured cost.** Driven on the fakes only, with a client that refuses one access token. No realistic producer was found: both copies carry the same refresh token, and with a provider that rotates refresh tokens it is the shared copy that dies, not the own one (1 candidate driven, on a fixture).

**Closes when:** the download scopes retry from `secrets.get_json(name, shared=True)` on a refusal of the own copy, or a sitting sees no refusal of an own copy across a month of passes. Ledger only.

---

## R-2841. An own provider session copy the keychain will not let its Python read or change is never replaced, so the not stored warning repeats until it is deleted by hand

**Found:** at the review of #1652, U1165, 2026-12-21.

**The mechanism.** `secrets._own_keep` reads the own item with interaction not allowed and never changes one that answers anything but OK or absent, attended or not, so an own item this Python cannot read (a binary replaced in place at the same path, say) refuses every refresh, and each run warns `provider-session-not-stored (KeychainApprovalNeeded)`. The refusal names the item and Keychain Access; nothing in Cratekit deletes it, and `crate keychain allow` never reads it.

**Measured cost.** Driven on the Security double: three refreshes over an own item allowed to another program warned three times, the shared item untouched and every login working from it. Whether macOS ever produces such an item is unmeasured.

**Closes when:** a refresh at a terminal may ask for the own item and a person's Always Allow mends it, or `crate keychain allow` reaches this Python's own items too, or a sitting reads the case as never met. Ledger only.

---

## R-2842. An attended login whose own provider session copy the provider refuses reads the shared keychain item three times

**Found:** at the review of #1652, U1165, 2026-12-21.

**The mechanism.** After the provider refuses this Python's own copy, `provider_session._from_own` reads the shared item again to tell the own copy from the shared one, then the fallback login reads it once more, so an attended run asks the shared item three times where it asked twice before U1165. Every `secrets.get` on macOS also reads this Python's own item once, with interaction not allowed; no credential but the provider session is ever saved as a refresh, so no other credential has one.

**Measured cost.** Driven on the Security double: three interactive reads, no dialog counted. An item already answered Always Allow raises none on a Mac; whether a one time Allow raises a second dialog is unmeasured, since the double does not model it.

**Closes when:** the materialised scope carries whether it started from the own copy, read once, or a sitting reads no second dialog. Ledger only.

---

## R-2843. Whether a first keychain add with an access object succeeds unattended under the legacy interaction switch off is unmeasured on a Mac

**Found:** at the review of #1652, U1165, 2026-12-21.

**The mechanism.** U1165 runs every unattended `MacSecurity.add` under `SecKeychainSetUserInteractionAllowed(false)`, so no first add raises the unlock dialog with nobody there (R-2516's mechanism), and `_mac_save` no longer retries a first add refused as interaction not allowed. If the switch off also refuses an add with an access object on an unlocked keychain, an unattended first save that used to succeed now refuses as `keychain-approval-needed`. The add's answer to the authentication UI attribute is not used, being unmeasured.

**Measured cost.** Unmeasured; no container has a keychain. A first add happens at `crate login` or setup, at a terminal, in every flow seen, so the shared item is unaffected there; the own copy's first add is the unattended one.

**Closes when:** the attended sitting that reads this unit's live proof sees the night's first refresh add its own copy with no dialog, or `scripts/keychain_access_probe.py` measures an add with the switch off. Ledger only.

---

## R-2844. An own provider session copy outlives a delete of the shared item and a crate login, and nothing removes it

**Found:** at the review of #1652, U1165, 2026-12-21.

**The mechanism.** `secrets.delete` removes the shared item and its index entry only, and a `crate login` changes the shared value, which makes every own copy stale but leaves it in the keychain with the session it held, refresh token included. `secrets.get` never answers a stale copy or one with no shared item, so it is never read.

**Measured cost.** Driven on the Security double: after a delete the own item still held its session and `get` raised `CredentialMissing`. No verb in `src` calls `secrets.delete`; the copies are removed in Keychain Access only.

**Closes when:** a delete, and a login at a terminal, remove this Python's own copy, or a sitting decides the stale copies may stay. Ledger only.

---

## R-2845. A fallback login whose session did not change, and whose own copy could not be replaced, warns that the refreshed session could not be stored

**Found:** at the review of #1652, U1165, 2026-12-21.

**The mechanism.** After the provider refuses this Python's own copy, `_login` signs in from the shared item and `write_back(replace_own=True)` saves even an unchanged session, so the refused copy is replaced. If that save fails, the login notes it and the verb warns "the provider session this run's login refreshed could not be stored", though nothing was refreshed; the streamrip scope, which passes no tolerance, would raise it.

**Measured cost.** Read from the source, not driven; it needs a provider refusal of the own copy (see the download residual) and a keychain refusal of the replacement at once.

**Closes when:** the replacement's failure is noted apart from a refresh's, or the fallback is shown never met. Ledger only.

---

## R-2846. A one word dash version such as Title - Edit still reads two ways and is never listed without a person

**Found:** at the build of #1651, U1164, 2026-12-21.

**The mechanism.** The brief asks that `Title - Edit`, `Title (Edit)` and
`Title [Edit]` be one title and version. Brackets of either kind, and a dash
tail of two words or more (`Title - Radio Edit`), already are. A one word
dash tail is `match.split_ambiguous`'s reading, kept both ways, and
`candidates.sole_exact` refuses any row with two readings, so the row is
offered for review rather than listed. U1164 left the gate unchanged.

**Measured cost.** Driven on fakes
(`test_a_one_word_dash_version_still_reads_two_ways_and_is_not_listed`): one
review answer per such row; nothing wrong is listed.

**Closes when:** `sole_exact` lists a row with two readings when exactly one
reading has exact candidates under one identifier, or the brief drops the
one word dash case. Ledger only.

---

## R-2847. A row billing more artists than the catalogue credits is still not exact, so the subset rule asked for on #1651 is unbuilt

**Found:** at the build of #1651, U1164, 2026-12-21.

**The mechanism.** `candidates.normal_form` compares artist sets for
equality. A comment on #1651 asks for a looser rule as well: a row whose
artists are a superset of the catalogue entry's, with the first artist the
same, taken only when exactly one catalogue entry passes. It was left out,
since the brief makes each rule exact on the normalised form and the same
comment's near misses show the subset joining a solo album cut to a
collaboration.

**Measured cost.** Driven on fakes: `A & B - T` against a catalogue `A - T`
is not exact and is named as unmatched by `export set` and offered for review
by `intake missing --list`, where a person accepts it once.

**Closes when:** a card decides the subset rule and its refusals, for
example a second test that lists only a single passing entry. Ledger only:
the review queue finishes the workflow.

---

## R-2848. A second release of one recording under the other credit spelling now refuses a row base listed

**Found:** at the review of #1651, U1164, round one, 2026-12-21.

**The mechanism.** `candidates.read_answer` marks a candidate exact by the
fold's test or by `normal_form`. When the provider lists one recording twice,
once credited as the row spells it and once under the other spelling (the
remixer billed, or not), both are exact, and `sole_exact` refuses two
identifiers. On base only the verbatim one was exact and the row was listed.
Letting the fold's test win was tried and refused: it lists a row the brief
says must refuse, two entries that normalise alike under two identifiers.

**Measured cost.** Driven by the review on fakes through `export set`
(`Lumen & Orrin - Cloudy Harbour (Orrin Remix)` against hits credited
`Lumen & Orrin` and `Lumen`): `add` on base, `unmatched` with "several match
it exactly, 2 distinct tracks" on the branch; the reason is true and the
review queue recovers it. A real provider listing a remix under two credits
was not driven.

**Closes when:** `candidates.one_recording`, which U1163 (#1650) landed to take
several exact releases of one recording, compares `normal_form` rather than
the fold's artists, title and version, so the two credit spellings of one
recording group as one. Ledger only.

---

## R-2849. The fold's artist test is kept beside the normal form, so a primary artist alone and a joined credit spelled as one name still read exact

**Found:** at the build of #1651, U1164, 2026-12-21.

**The mechanism.** `candidates.read_answer` marks a candidate exact when the
old fold test holds or the normal forms agree, so no row exact before U1164
stops being exact. The fold test compares the provider row's primary artist
alone, and folds `A & B` and an artist named `A B` alike, so both stay exact
under it though the normal form tells them apart.

**Measured cost.** Not driven against a live catalogue. On fakes a row
`A - T` is exact against a catalogue entry crediting `A` and `B`, which a
person may or may not call the same recording; `sole_exact` still refuses
when two identifiers are exact.

**Closes when:** a card decides whether the normal form replaces the fold
test outright, with the rows that would stop matching measured. Ledger only.

A version naming one of the row's own artists is subtracted as a remixer is:
`Lumen & Orrin - X (Lumen Edit)` is exact against `Orrin - X (Lumen Edit)`,
which the review read as fitting the rule; no table holds the opposite case.

---

## R-2850. A hand job's twin names a track it leaves off as missing, never as refused, rejected or waiting

**Found:** at the review of #1661, U1168, 2026-12-22.

**The mechanism.** `mark_cli._read_now` settles a hand job's track refused for good, waiting on an open question, or answered rejected, and `twin_job` then plans the twin, but it returns only a `Whole`: the reason each track was settled without (`_Playlist.rejected`, `_Playlist.left`) is not carried to `twins_cli`. The gate names the left off tracks through the twin's own misses and its `sync-twins-missing` note, as "the library holds no row for it". And a track is left off only because the twin's matcher finds no row for it: a rejected other version whose row carries the account track's ISRC would be matched into the twin. That case was not driven.

**Measured cost.** Driven: the rejected and refused scenarios of `tests/test_owned_whole_twins.py` name the track on the gate as missing, never as rejected or refused. No false statement was driven; the reason is unsaid. The shared ISRC case is unmeasured.

**Closes when:** the twin's gate says why each left off track was settled, carried from `_read_now`, and a rejected version a row matches by ISRC is kept off the twin, with a test of each. Ledger only.

---

## R-2851. A hand job with no reports still meets the refusal that promises a landing will make its twin

**Found:** at the review of #1661, U1168, 2026-12-22.

**The mechanism.** `mark_cli.twin_job` counts a hand job's reports after reading it against the library; a job of no reports counts nothing and falls to the old refusal, "its playlist gets its twin when what it lacks lands", the sentence U1168 replaced for every other hand job.

**Measured cost.** Driven through the twin suite's job fixture with no tracks: exit 30 with that sentence. One producer was driven and does not make the input: `crate intake playlist` on an empty account playlist exits 0 and queues no job. Reachability by any other producer is unmeasured.

**Closes when:** a job of no tracks is refused by its own sentence, or the fallback is shown unreachable. Ledger only.

---

## R-2852. sync mark --job on a hand job with a damaged report is told to finish a job that already succeeded

**Found:** at the review of #1661, U1168, 2026-12-22.

**The mechanism.** `mark_cli.plan_job` refuses a playlist whose job reports cannot be read (`reports-unreadable`) through `_refuse_unfinished`, whose generic step is "finish the playlist first, the remedy its reason names, then mark it again". The reason text names no remedy, and the job has succeeded. `intake missing --job` gives the real one: queue the playlist again by hand and name the new job. The same step was given on main before U1168.

**Measured cost.** Driven at round two: a hand job's report file deleted under its artifacts folder, then `crate sync mark --job`: exit 30, the generic step. A misleading instruction, nothing written.

**Closes when:** the unreadable case carries its own step, re queue by hand and name that job, with a test. Ledger only.

---

## R-2853. A separator filed into the genre tree before U1169 reads as left behind in converge and the resort

**Found:** at the build of #1662, U1169, 2026-12-22.

**The mechanism.** U1169 makes every derivation place a track the genre tree
leaves alone nowhere (its file under `library.tools_dir`, or its genre
punctuation alone). A separator some earlier resort or adoption already filed,
in Electronica / Other / Unsorted say, is then a membership the declaration no
longer names: the convergence check reads it `unexpected`, the resort's gate
counts it under `left behind`, and the tree reads unconverged until a person
takes it out. Nothing removes it, since every writer here only adds, which is
what the card asked.

**Measured cost.** Not driven on a real library. On the sitting that filed the
card the resort was held, so its three separators were never filed; a library
whose resort was approved before this card would see each named left behind,
which is true, and a tree that waits on a person's removal.

**Closes when:** a later card decides whether a filed track routing now
leaves alone is held apart from `unexpected`, or taken out by a gated verb.
Ledger only: nothing is lost or misreported, the leftover is named.

---

## R-2854. The account mirror, the swipe and tag Peak moves and the bridge era intake do not read the tools folder

**Found:** at the build of #1662, U1169, 2026-12-22, and its review round one.

**The mechanism.** `organize`'s genre and band moves (`mirror_edits._refile`
and the Peak memberships) read no configuration, so they ask
`routing.left_alone` with `tools=None`: a separator's punctuation genre is
left alone and keeps every place it holds, but a track in the tools folder
with a real genre is refiled by that genre as before. The swipe energy moves
(`swipe/energies.py`) and `tag peak` (`tagging/peak.py`) choose a bucket by
`routing.resolve_bucket` alone, as before this card. The bridge era intake,
`intake.ingest.decide_placement`, which records routing intents for a tree
still on the XML bridge, does not ask either: review round one drove `intake
land --export` on a bridge library with a separator staged, and `route
pending` filed it into Electronica / Other, as the base does. A None from
`decide_placement` would refuse the whole landing with a sentence about a
missing sub, so the fix needs its own outcome that records no intent.

**Measured cost.** Each is a person's own move of a track in the tools folder,
or a routing tree still on the bridge; the cut over library this card was
filed from has neither. A misfiled membership, never a removal.

**Closes when:** each asks `left_alone` with `library.tools_folder`, the
bridge intake with a left alone outcome rather than the no sub refusal.
Ledger only.

---

## R-2855. The tag verbs still read a separator as needing a genre and ask about its hyphens

**Found:** at the review of #1662, U1169, round one, 2026-12-22.

**The mechanism.** The tag verbs' walk (`tagging/rows.py`, `confine_to_root`
False) files nothing, so U1169 left it reading every row as it always has: a
separator under the tools folder, its genre ten hyphens, reads `readable` and
`needs-genre`, and `tag backlog` and `tag campaign` list it and may ask a
question about the hyphen word. Adoption and every filer leave it alone, so
nothing is ever filed by an answer.

**Measured cost.** Driven by review round one on `scan_rows`; the base does the
same. A question nobody needs, on every backlog over a library that keeps
separators.

**Closes when:** the backlog leaves out what the genre tree leaves alone, or
names it apart. Ledger only.

---

## R-2856. analyze adopt's vox filing over rows that are all left alone is read but not driven

**Found:** at the review of #1662, U1169, round one, 2026-12-22.

**The mechanism.** `analyze adopt` files the rows gaining the vox My Tag through
the same derivation as `route resort`. Before the fix round, a derivation whose
every reading was left alone refused `rebuild-derivation-empty`; the fix round
made it an answer that places nothing, which `route inbox` is driven through.
The vox filing path's own report of such rows, listed as refused or as nothing
to file, was read in the source and not driven.

**Measured cost.** Not driven: it needs a visit where every row gaining vox is
a separator, which is unmeasured and unlikely.

**Closes when:** a test drives `analyze adopt` with a separator gaining vox
beside none other. Ledger only.

---

## R-2857. intake playlist --job compares a named source only against its own verb's jobs, and no test holds that guard

**Found:** at the review of #1663, U1170, 2026-12-22.

**The mechanism.** `intake/cli.py` `_same_source_or_refuse` returns early for a job whose handler is not `intake.playlist`, so `crate intake playlist X --job SETJOB` passes an `intake.set` job straight to `_resume`, which drives any intake job as before. Removing the early return leaves the suite green: the same command would then compare X with the set's frozen recording and refuse it.

**Measured cost.** Not driven. The only cost of a regression is a refusal on a command that mixes two verbs, which already drives the wrong verb's job; no person was found typing it.

**Closes when:** a test drives `intake playlist URL --job` on a set job and reads that the source is not compared, or the verb refuses another intake verb's job by name. Ledger only.

---

## R-2858. A continued --only pass carries no data.summary.only, so its left list is in the first envelope alone

**Found:** at the review of #1660, U1167, 2026-12-22.

**The mechanism.** `crate sync land --pass-run RUN` continues a pass from its
own jobs and does not list the account again, so an `--only` pass continued
that way (after the backup acknowledgment, or any stop) reports no
`data.summary.only`; `--only` given again beside `--pass-run` is checked
against the pass's jobs and says so in a row, but rebuilds no block either.
The playlists the pass left are named only by the run that started it.

**Measured cost.** Driven by the review: the continued pass's summary holds
`only` of None. A session that reports from the last envelope alone would
leave the left playlists out of its report; the crate-sync skill now says to
keep the first run's list. Nothing is queued or landed wrongly.

**Closes when:** a continued pass rebuilds `only.taken` from its jobs and
records the left names on its land run, or the account is listed again for
them. Ledger only.

---

## R-2859. A named playlist whose pass already landed is told to land it by continuing that pass

**Found:** at the review of #1660, U1167, 2026-12-22.

**The mechanism.** `sync all --only` refuses a playlist an earlier pass took
(its intake job succeeded) and names that pass's `crate sync land --pass-run
RUN` as the way it lands. It reads the job alone, not the pass's land run, so a
pass that already landed and waits only for its mark is told the same.

**Measured cost.** Driven by the round two review with a stand in landing:
following the step ends on "the pass listed nothing to download", nothing
written. The words are false, the step harmless. A real landing was not
driven, so the reachability on a real library is unmeasured.

**Closes when:** the refusal reads the holding pass's land run and, when it
landed, says it landed and waits for its mark (`crate sync mark`). Ledger only.

---

## R-2860. An --only pass still lists and lands what earlier taken playlists owe

**Found:** at the review of #1660, U1167, 2026-12-22.

**The mechanism.** `crate sync land --only` filters the account playlists
`sync all` queues and nothing after it, so its `intake missing --run` listing
joins, as every pass's does (U1113, R-2577), the tracks earlier taken
playlists still owe and the leftovers log's answered questions. Asked to land
just the named playlists, the pass also downloads and lands those tracks,
into their own playlists' INBOX playlists. The review drove it: a held back
earlier playlist owing one track had that track listed beside the named
playlist's.

**Measured cost.** No wrong write: a full pass lands the same tracks, and
they finish an earlier playlist's mark. A person who expected only the named
playlists sees a few more tracks land; the guide and the crate-sync skill now
say so.

**Closes when:** Phillip chooses between keeping it (the recommended reading,
the one seam the card asks for) and an `intake missing --run` flag that leaves
the owed rows out of a filtered pass, a second seam. Ledger only.

---

## R-2861. inbox split finds a batch no landing record ties to its playlist only by a date first name and its folder

**Found:** at the review of #1664, U1171, 2026-12-22.

**The mechanism.** `split.batch_playlist` finds a batch through a committed landing record that names its batch playlist and its folder. Failing that, it takes the one live playlist directly under INBOX of the date first name typed that no record names an account or set playlist, and only while the batch folder of that name is under the music folder (`rotate.batch_folder_there`), as rotate and `playlist redate` prove a batch. A landing between U111 and U164 recorded its batch playlist but not its folder, and the filing after a landing moves the folder away, so such a batch refuses `inbox-split-batch-unfound`; and a playlist made by hand named exactly as a batch folder still on the volume would be taken as that batch.

**Measured cost.** The first was driven by rewriting a landing's record: the split refuses, nothing is written. Such batches have most likely rotated already. The second needs a person to name a playlist exactly as a dated folder; not driven.

**Closes when:** every landing that made a batch is read by its record, its folder recorded or read from its filing record. Ledger only.

---

## R-2862. A landing with --jobs refuses a hand made playlist of a planned name rather than adopting it

**Found:** at the build of #1664, U1171, 2026-12-22.

**The mechanism.** The card asks that a hand made INBOX playlist of the planned name be adopted. `inbox split` adopts it; `intake land --jobs` refuses `inbox-split-name-held` instead (`split.refuse_hand_made`, called from `land_native`), since a landing is on the rehearsal rule as adds only and adopting rewrites a playlist that existed. The refusal names the route: land without `--jobs`, then `inbox split`.

**Measured cost.** Two commands where one would do, at a sitting that made the playlist by hand first. Nothing is doubled or lost.

**Closes when:** the landing classifies an adoption as a change, so its gate asks a rehearsal, and adopts in the same commit. Ledger only.

---

## R-2863. intake land --jobs refuses an intake tree on the xml bridge

**Found:** at the build of #1664, U1171, 2026-12-22.

**The mechanism.** `land_cli._intake_land` refuses `--jobs` when the intake tree is not database native, since a bridge landing writes no database and its playlists are an XML file's. `inbox split` reads and writes the database alone.

**Measured cost.** None on Phillip's library, whose intake tree is native. A bridge library lands hand jobs as one batch, as before.

**Closes when:** a bridge library needs it, by the bridge writing one playlist per claim as a pass's bridge landing does. Ledger only.

---

## R-2864. inbox rotate ages a split's playlists from the day of the split, not the day the batch landed

**Found:** at the review of #1664, U1171, 2026-12-22.

**The mechanism.** `rotate.landings` ages each playlist identifier by the `started` time of the earliest record naming it. A split's playlists are first named by the split's own record, and an adopted playlist is named first there too, so a batch split weeks after it landed rotates into Archive that much later than a pass batch of the same day.

**Measured cost.** Not driven, since it needs the clock moved across the rotation's window. A split playlist sits in INBOX longer than its landing would have kept it; nothing is lost.

**Closes when:** the split records the batch's landing day beside each entry and rotate ages by it. Ledger only.

---

## R-2865. The hand route note in the local memory still points at the catch all batch, out of a cloud session's reach

**Found:** at the build of #1664, U1171, 2026-12-22.

**The mechanism.** The card asks that "the hand route note in memory points here". That note lives in a local session's memory on Phillip's machine, which no cloud session can read or write; GUIDE and the crate-sync skill name both forms (`intake land --jobs`, `inbox split`) and were corrected in the same pull request.

**Measured cost.** Not driven. A local session reading the old note may land hand taken playlists as one batch until it is corrected, which `inbox split` then puts right.

**Closes when:** a local session points the note at GUIDE's two U1171 paragraphs. Ledger only.

---

## R-2866. A pair plan whose rehearsal was of older write code, and which no longer needs one, is never approvable from the app

**Found:** at the review of #1675, U1186, 2026-12-22.

**The mechanism.** The app approves the rekordbox pair gate only over an
`equal` or `skipped` verdict (`RehearsalVerdict.pairMayApply`, U1186). When a
plan's digest was rehearsed under older write code and the verb has since been
proven under today's, `rehearsal_verbs.verdict` reads `differs-in-writes`,
yet the rule requires no rehearsal, so `assert_may_apply` lets any actor apply.
The pass's `sync pair --rehearse --if-required` answers `skipped` and does not
show the gate again (`sync_pair_step.rehearse`), so the screen keeps
`differs-in-writes` and the app withholds Approve. The window's advice now
names a terminal `crate --run RUN sync pair --rehearse`, which does clear it.

**Measured cost.** Read from the code, not driven: it needs a release while
the pair waits and then a proof of the new write code. A person sees no
Approve on a gate the engine would apply, and answers it at the terminal or
rehearses again. Nothing is written wrong; the app is only more conservative
than the engine.

**Closes when:** the pair gate's screen says whether its rehearsal is
required, and the app reads that beside the verdict, as the engine does.
Ledger only: an answer withheld, never one offered that the engine refuses.

---

## R-2867. The check that holds the app's never applies set to the engine finds a refusal only through answered_by_app

**Found:** at the review of #1675, U1186, 2026-12-22.

**The mechanism.** `tests/test_app_never_applies.py` finds the verbs that
refuse an answer the menu bar app records by the modules under `src/cratekit`
that call `answered_by_app(`, and classifies each against one gate. A verb that
refuses the app by another route, such as comparing `approving_actor(ctx,
spec)` (`cli/output.py`) with `session.APP_ACTOR`, is not seen, and neither is
a second refusing gate in a module already classified. The reviewer planted such a
module in a copy of `src/` and the check still passed.

**Measured cost.** None today: each of the eight callers of `approving_actor`
passes the actor to `rehearsal_verbs.assert_may_apply` or into a payload, and
none refuses the app, so no producer exists. A later verb that refuses the
app by that route would leave the app offering an Apply the engine refuses
after the tap, which the engine still refuses with nothing written.

**Closes when:** the refusal of an app answer goes through one named helper
(or a gate declaration carries it), and the check reads that rather than a
call site's text. Ledger only: a maintainer facing gap in a test, with
nothing to produce it yet.

---

## R-2868. The residual overlap warning reads an entry closed in a form other than a Closed line as open, and misses relative module paths

**Found:** at the review of #1680, U1191, 2026-12-22.

**The mechanism.** `shared_identifiers` in `scripts/board.py` reads an entry
as open unless it carries a line opening `**Closed`, the form the card names.
The ledger also closes entries as `**Decided ..., closed without building.**`,
`**How it is closed.**` and a sentence saying one half closed, and those read
as open, so a new file naming their symbols is warned against a dead entry.
`identifiers` follows the card's shapes and no more: a module path relative to
the package, such as `modules/tools/backup.py`, the commonest path form in the
ledger (about 925 spans), is never an identifier, nor a class qualified or
parametrised test, `tests/x.py::TestA::test_y` or `::test_y[a]`; and a
directory span such as `src/cratekit/` or a two letter abbreviation such as
`e.g` counts as one.

**Measured cost.** Driven by the review over 41 spans and today's ledger: a
missed overlap reads as none and a dead entry reads as live. Noise, never a
refusal or a changed number, since the warning changes nothing landed.

**Closes when:** the ledger settles on one closed form, or the reader learns
the others, and the identifier shapes take relative module paths. Ledger only.

---

## R-2869. A Needs line inside a code fence in an attended card's body is read as the card's needs

**Found:** at the review of #1673, U1185, 2026-12-22.

**The mechanism.** `parse_needs` in `scripts/board.py` takes the first line of
the body that starts `**Needs:**`, wherever it sits, so a body that quotes the
line inside a fenced code block, and carries no line of its own, is grouped by
the quoted words. `parse_deps` reads `**Depends on:**` the same way.

**Measured cost.** Driven on `parse_needs` alone: a fenced `**Needs:** account`
reads as `{"account"}`. Reachability not produced: none of the 19 open
attended bodies on the board at build time quotes the line or carries a second
one, each line sits directly under `**Depends on:**`, and a quoted line
(`> **Needs:**`) or a bullet does not match. A card so grouped would sit in
the wrong group of `board.py local`, its body still read whole at the sitting.

**Closes when:** the line is read only where the brief puts it, the line after
`**Depends on:**`, or fenced blocks are skipped before the search. Ledger only.

---

## R-2870. Seven of U1189's guard tests reach their guard through a seam rather than a state a verb produces

**Found:** at the review of #1678, U1189, 2026-12-22.

**The mechanism.** U1189 holds each guard its card names with a test that fails with that guard alone removed, but seven of them hand the guard its input instead of building it. `tests/test_filing_rehearsal.py`'s tests for rows A1, A2 and A4 replace `genre_favorites.refresh_additive` with a fixed adds only refusal and wrap `apply_cli._write_memberships` to report a skipped row, rather than drive the guarded writer's refusal and a tree that cannot place a row on the copy. `tests/test_adopt_vox_filing.py`'s rows D4 and D5 edit the resort check's report (an unmatched file, a missing entry pointed at another row) rather than build a second active row for one file, which the fixture's library reads as ambiguous and so never reaches the final branch. `tests/test_u135_set_inbox_join.py`'s row A9 hands `native.apply_rows` a set plan with every row homed, since no verb produces one (two candidates driven, a set whose only file is held in staging and a set whose files an account playlist claims, and neither does). `tests/test_intake_missing.py`'s row B3 calls `_earlier_copy_kept` with an empty list directly, and `tests/test_sync_pair_let_go.py`'s part written cases mark the pair's account step in the run by hand rather than stop a write between its gates.

**Measured cost.** Maintainer facing: each test is tied to the shape of the seam it patches, so a refactor of that seam can leave the guard unheld with the test still green. No user cost; the guards behave as designed.

**Closes when:** each of those tests builds its input through the fixture library or the verb, or the record of the unit that does so names the seam as the only producer. Ledger only.

---

## R-2871. The guards verb's temporary place check and its baseline place kill no test, and a machine that cannot give the place reads red, not refused

**Found:** at the review of the U1183 branch, U1183, 2026-12-22.

**The mechanism.** `cmd_guards` in `scripts/cloud_battery.py` checks
`refusal_for(place)` and takes the baseline's place, disk or memory, before
it runs the guard files. Removing the check (the run directory then refuses
on its own, with another message) or forcing the place to disk killed no
test in `tests/test_cloud_battery.py`, since every test baseline is on disk.
A machine that cannot give the place prints `guards red` and exits 1, where
`compare` exits 2 for the same condition.

**Measured cost.** None to a person: `guards` is a builder's early check and
never a verdict a merge, a cut or the driver reads, and the full `compare`
refuses the same machine on its own. Driven by the review, two zero kills.

**Closes when:** a test drives `guards` against a memory baseline and a
refused place, and the refusal says `REFUSED` with its own exit code. Ledger
only.

---

## R-2872. Discogs' second question reads one act named with a spaced "&" or a comma as several artists, and a title's "Ft" for feet as a credit

**Found:** at the review of #1700, U1197, 2026-12-22.

**The mechanism.** After a miss `titles.first_credited` splits a credit at a spaced "&" or a comma, and nothing in the text tells the duo "Salt & Harbor", or "Marlow, The Potter", from two artists. The second question asks "Salt", and a release by an artist called exactly "Salt" that carries the same title passes the shared matcher and the whole name guard. In the same way `titles.without_feature_credit` reads the "Ft" of "Ten Ft Tall" as a feature credit, as the shared matcher does, and asks "Ten".

**Measured cost.** Driven with fakes through `tag folder`: the file takes the other recording's genre, where it stayed untagged before U1197. Whether Discogs holds such a release for a real file was not measured, since no container calls it. The file's record says `question: second` and what was asked, so a pass can be read for it.

**Closes when:** a pass's matches with `question` `second` are read at a sitting and either none is wrong this way, or the acts it names are guarded. Ledger only, since the producer is unmeasured.

---

## R-2873. test_an_id_above_the_bound_that_is_the_files_inode_is_not_random assumes a temporary file's inode is above the two million bound, so it fails on a filesystem that hands out lower ones

**Found:** at the battery of #1684, U1182, 2026-12-22.

**The mechanism.** `tests/test_repair_rows.py`'s test writes a row whose file id is its file's own inode and expects the plan to read it as past the bound (`bound=2000000`) and matched. On a cloud container whose temporary filesystem gave inodes near 712,000, the id is within the bound, so the plan counts three within bound and none matched, and the test fails alone and in the suite. It passed at the base's baseline on the same container an hour earlier, and neither the test nor `src` changed between the two runs: the inode numbers moved.

**Measured cost.** None to a DJ: the planner is right, the fixture's premise is the machine's. A cloud battery reads it as newly failing when the container's inodes fall below the bound.

**Closes when:** the test makes a file id above the bound that equals what the planner reads as the file's inode (by faking the stat it reads, or choosing a bound under the fixture's inode), so it no longer depends on where the filesystem is in its inode table. Ledger only.

---

## R-2874. The release cut's README read back in write_version kills no test, since it reruns the regexes the write just used

**Found:** at the review of #1684, U1182, 2026-12-22.

**The mechanism.** `scripts/release.py`'s `write_version` reads the README back after writing it and refuses when `readme_version_problem` finds a pin other than the new version. The read runs the same `README_PIN_RES` the substitution used, so it can disagree only if the file write itself fails without raising. The review replaced the check with `problem = None` and all 49 tests in `tests/test_release.py` still passed.

**Measured cost.** None reached: no input the review built produces a read back that differs, so it is a defensive line, not a guard. A maintainer might read it as a tested guarantee.

**Closes when:** a test drives a write that lands a different text (a fake filesystem whose write is lost), or the line is dropped and the record says the substitution is its own proof. Ledger only.

---

## R-2875. Doctor notes a pre release below its bound as unread rather than outside, and its version readers take any Unicode digit

**Found:** at the review of #1689, U1174, 2026-12-22.

**The mechanism.** `_release_of` in `src/cratekit/cli/doctor_library.py`
returns None for a pre or development release, so `install.dependency_versions`
reads SQLAlchemy `2.1.0b1` against `>=2.1.10,<2.2` as "in a shape this check
cannot read", a note with no `warn:` and no reinstall command, though PEP 440
puts it outside. Both `_release_of` and `doctor_model._parse_release` test
`str.isdigit`, so a fullwidth digit reads as a number and a superscript one
raises, which the report turns into a failed check.

**Measured cost.** Driven by the review: a real `2.1.0b1` installed to a
scratch target reads the unread note, never ok. The Unicode digits come only
from a hand edited dist-info, since pip refuses such versions; reachability
unmeasured. Of 35 valid version shapes driven, none reads ok while outside.

**Closes when:** a pre release is decided exactly (outside when its release
is at or below the lower bound or at or above the upper), and both readers
pair `isascii` with `isdigit`. Ledger only.

---

## R-2876. The favourites split's second reading suspends a flush that no test can reach, so its no_autoflush kills nothing

**Found:** at the review of #1689, U1174, 2026-12-22.

**The mechanism.** U1174 moved the retirements' reading before in
`favorites/split.py` ahead of `_unemptied`, inside `db.session.no_autoflush`.
That point always follows the additions' commit, or, when nothing was added,
`spine.confined`'s own flush, so the session holds no pending work there and
suspending the flush changes nothing today.

**Measured cost.** Maintainer facing: the review instrumented the point over
`tests/test_favorites_split.py` and `tests/test_inbox_split.py`, 17 passes,
and found the session's new and dirty sets empty every time; deleting the
`no_autoflush` alone kills 0 of 35 tests. Moving the reading back after
`_unemptied` is killed by the new retirement test. No producer of work
pending at that point was found.

**Closes when:** a change puts work on the handle between the additions and
the retirements, and a test holds the suspension then; or the block is kept
as the twins' shape on purpose and this is read as an equivalent mutant.
Ledger only.

---

## R-2877. Rehearsing a sync removed run whose apply already landed is refused and leaves its copy in the rehearsal folder

**Found:** at the review of #1681, U1178, 2026-12-22.

**The mechanism.** The frozen rows are gone from the live database once the
apply lands, so a later `crate --run RUN sync removed --rehearse` finds them
missing on the copy and refuses `whitelist-violation`. The shared rehearsal
code keeps a failed area for reading, as it does for every verb.

**Measured cost.** Driven: the live database and state unchanged, a full
database copy left under `rehearsals/` and named in the message.

**Closes when:** a run whose gate was answered and applied refuses its
rehearsal before the copy is made. Ledger only.

---

## R-2878. A sync removed rehearsal names a removed track's folder it cannot find instead of resolving its recorded spelling

**Found:** at the build of #1681, U1178, 2026-12-22.

**The mechanism.** The rehearsal witnesses the parent folder of each frozen
row's file as the plan records it. A file recorded under a spelling not
mounted here is listed under `folders not found` on the rehearsal's facts
rather than resolved through `locations.resolve_recorded_path`, so that
folder is not witnessed.

**Measured cost.** Not driven on a real volume. The removal writes no music
file, so the witness is a second check; the live database and library state
are witnessed on every path.

**Closes when:** the folders are resolved as the deletion pass resolves
them. Ledger only.

---

## R-2879. A sync removed rehearsal calls commit_removal on the frozen rows and never runs apply_removed's replan on the write handle

**Found:** at the review of #1681, U1178, 2026-12-22.

**The mechanism.** The brief asks the rehearsal to call no account, and the
live replan needs the account's reads, which the frozen plan does not hold.
So `rehearse_removed` takes the frozen rows out of the copy with
`commit_removal`, and the apply's replan and its digest check on the write
handle run only at the live apply.

**Measured cost.** Not driven. A defect in that replan would first show at
the live apply after an `equal` verdict; the apply still refuses with
nothing written (`decision-stale`).

**Closes when:** the frozen plan carries what the replan reads, so the
rehearsal runs `apply_removed` itself. Ledger only.

---

## R-2880. An adopt move job interrupted between its additions and removals cannot be resumed once the write code changes, and fails for good

**Found:** at the review of #1681, U1178, 2026-12-22.

**The mechanism.** A job `adopt move` queues carries the rule's key, so its
worker refuses `rehearsal-required` when the job's frozen digest has no equal
rehearsal of today's write code. `crate adopt move --rehearse` rehearses
today's plan, whose digest differs from a half finished job's, so nothing
can clear the job, and its retry is spent.

**Measured cost.** Driven with `rb_writer.remove_memberships` failing, then
the fingerprint changed: the job ended failed and not retryable, nothing
written by the refused resume. A new rehearsed run finished the move, which
is what the refusal names. A dead job and a second run, no data lost.
`adopt apply` behaves the same way (U1096).

**Closes when:** `adopt move --rehearse --job JOB` rehearses a job's frozen
plan, or the refusal of a half finished job names the new run plainly.
Ledger only.

---

## R-2881. The registry declares db_metadata for analyze restamp, whose worker writes no database row

**Found:** at the build of #1681, U1178, 2026-12-22.

**The mechanism.** `analyze.restamp` in `cli/registry_pipeline.py` writes
`files` and `db_metadata`, but its worker writes only the energy level file
tag and every report says `db_written: false` (U58). The coverage guard reads
the registry, so it holds the verb on its exemption list with that reason.

**Measured cost.** None to a person: a declared write never performed, read
by the guard as a verb to account for.

**Closes when:** the registry entry drops `db_metadata`, and the exemption
with it. Ledger only.

---

## R-2882. The rehearsal coverage guard's own path table checks that each named function exists, not that the verb calls it

**Found:** at the review of #1681, U1178, round two, 2026-12-22.

**The mechanism.** `OWN_PATH` in `tests/test_rehearsal_coverage.py` names
the function that rehearses each of `intake land`, `swipe apply` and `intake
unland`, and `resolves` checks only that it is a callable. A verb on the rule
is held to a parsed call of `assert_may_apply`; an own path verb is not held
to a call of its function.

**Measured cost.** Driven by pointing `intake.unland` at an unrelated
callable: the guard stayed green. No producer today: each of the three
modules calls its function on its apply path.

**Closes when:** the guard parses each own path verb's module for a call of
the named function, as it does for `assert_may_apply`. Ledger only.

---

## R-2883. A rehearsed first landing of a year approved after its owned twin is refused to the app until the next pass rehearses it again

**Found:** at the review of #1687, U1172, 2026-12-22.

**The mechanism.** A landing on the rehearsal rule is rehearsed on a copy that holds no `Custom Playlists <year>`. If the pass's owned twin is approved first and makes that folder, the landing refuses `decision-stale`. Planned again, its plan names the folder's row, which its rehearsal did not, so its verdict is `differs-in-writes` (`twins.folder.folder_id`). The app never applies that verdict (`land_cli.assert_app_may_apply`). The next rehearsal makes it equal, and the landing then writes into the one folder.

**Measured cost.** Driven in `tests/test_u1172_year_folder_once.py` with the threshold set to 0. The app's Approve is refused with a message naming the differing field and `crate run decide`, nothing is written, and no second folder is made. A landing that only adds is not on the rule and goes straight through, which is the usual first landing of a year. A DJ answering in the app waits for one more Sync.

**Closes when:** the landing's rehearsal verdict reads a year folder made since the rehearsal, holding none of the landing's twin names, as a path difference. Or Phillip decides one more pass is enough. Ledger only.

---

## R-2884. A landing refused stale because an owned twin made the year folder since its plan does not say the folder is why

**Found:** at the review of #1687, U1172, 2026-12-22.

**The mechanism.** When a pass's owned twin is approved first and makes `Custom Playlists <year>`, the landing approved after it refuses `decision-stale` at its gate. The message is the gate layer's own, "the decision on 'intake.land.native' was made against a plan that has since changed". Its `custom playlist twins` line reads `Custom Playlists <year> / <name>` before and after, since the folder's row is in the plan's identity and not on its screen. So the screen a person approves again looks the same as the one they approved.

**Measured cost.** Driven at U1172's round one on a disposable database: nothing is written, nothing is lost, and the second approval writes into the folder the twin made. A person is shown a refusal and an identical plan, with no reason given.

**Closes when:** the landing's screen says whether it makes the year folder or finds it, so a stale refusal over a folder made since reads differently, or the stale refusal names the folder. Ledger only: a wording gap, no false claim.

---

## R-2885. Two processes answering a landing's gate and its owned twin's gate at the same moment are not driven

**Found:** at the review of #1687, U1172, 2026-12-22.

**The mechanism.** U1172 drives the two gates answered one after the other, in both orders. The second always refuses stale, so one `Custom Playlists <year>` is made. Reading `twins.write` and the landing's write, each rechecks the folder (`twins.recheck`, `twins.recheck_landing`, `_refind`) inside its own guarded transaction before it commits. Two commits racing between one write's recheck and its commit were not driven.

**Measured cost.** Not driven, so neither reachability nor cost is measured. The app answers one gate at a time, and the pass runs one verb at a time.

**Closes when:** a test drives both writes from two processes, each held between its recheck and its commit, and reads one folder. Or a lock shared by the two writers is shown to serialize them. Ledger only.

---

## R-2886. A landing left at its gate turns off the phone's offer of any other landing until it is retired at the Mac

**Found:** at the review of #1676, U1187, 2026-12-22.

**The mechanism.** `swipe.landing.offered` shows a phone a landing only when exactly one run waits at `intake.land.native` and every run record reads. A landing planned twice, or an old one left at its gate, makes two, and the phone is shown neither, its card saying more than one landing waits; an unreadable run record does the same.

**Measured cost.** Driven at the review: two plans of one folder left both runs waiting and the phone read `waiting: false` with that note. The feature is unavailable until the older run is retired with `crate run retire`, which the GUIDE names. Conservative, and said; nothing is written.

**Closes when:** the phone is shown the newest landing of a folder when the older is the same folder's superseded plan, or the menu bar app offers to retire the older. Ledger only.

---

## R-2887. The menu bar app's phone list shows no landing approval switch, so it is turned on only with crate swipe phones

**Found:** building #1676, U1187, 2026-12-22.

**The mechanism.** Landing approval is turned on per phone at the Mac by `crate swipe phones --landing-on PHONE` (U1187). The menu bar app's Phones list reads `crate swipe phones`, whose items now carry `landing`, but its Swift shows no switch for it; this card changed no Swift, by its scope.

**Measured cost.** None to safety: off is the default. A person who manages phones only from the app must use the terminal once per phone.

**Closes when:** the app's phone row shows and toggles `landing`. Ledger only.

---

## R-2888. A landing a phone's Approve answered and the landing then refused keeps the phone's apply on its run and reads as no landing waiting

**Found:** at the review of #1676, U1187, 2026-12-22.

**The mechanism.** A phone's Approve of a landing (U1187) runs the menu bar app's own command, `crate run decide RUN intake.land.native apply --actor PHONE --expect-digest DIGEST --continue`. When the continued landing refuses after the answer is recorded, as a plan that moved (`decision-stale`) or a rehearsal verdict the app may not apply (`rehearsal-verdict-refused`), the run keeps the phone's `apply` and the acknowledgment the phone minted. After a verdict refusal `gates.waiting` reads the gate as answered, so the phone's Approvals card says no landing waits for a landing that never landed. Nothing is moved or written to the library in either case.

**Measured cost.** Driven at the review on the disposable native library: the phone is told the Mac's refusal in its card, then shows nothing; the landing lands once a person rehearses and answers it at the Mac (`run decide ... --actor session --continue`). The app's own Approve through `run decide` leaves the identical state (U964), so this is not new to the phone.

**Closes when:** a refused continuation clears or marks the answer it refused, for the app and the phone alike, so the gate reads as waiting again. Ledger only: no data is lost and the refusal is said.

---

## R-2889. A nightly macOS run that reads no junit report leaves the next night with no comparison

**Found:** at U1175's dispatched runs on the branch, 2026-12-22.

**The mechanism.** `scripts/macos_battery_summary.py` writes a record that says the report was unread when the suite left no junit report, and the workflow saves it as that run's entry. The next run restores that entry, the newest under the prefix, and reads it as no comparison, though an older record with ids may still be in the cache. Run 51077921313 restored the entry of the diagnostic run 51076435810, which stopped before the suite, and said no earlier run's ids were found.

**Measured cost.** One night's line says nothing is compared where it could have compared against the night before that. It never reads as nothing new.

**Closes when:** a run with no report saves no entry, or the restore walks back to the newest entry holding ids. Ledger only.

---

## R-2890. The day pin's entry for the mirror's edits kills no test

**Found:** at the review of #1690, U1175, 2026-12-22.

**The mechanism.** `tests/_today.py` pins the day in `cratekit.swipe.energies`, `cratekit.tagging.peak` and `cratekit.organize.mirror_edits`. Dropping `mirror_edits` from `DAY_READERS` leaves the energy, peak and tag peak files green, since the writes they drive take the day from the other two. The entry is defensive and nothing proves it is needed.

**Measured cost.** None: a test only seam. A write that read the day through `mirror_edits` alone would be pinned, but no test reaches it.

**Closes when:** a test drives a write whose day only `mirror_edits` reads, or the entry is removed. Ledger only.

---

## R-2891. A re-run of the nightly macOS run compares its failing ids against its own first attempt

**Found:** at the review of #1690, U1175, 2026-12-22.

**The mechanism.** `.github/workflows/macos-battery.yml` saves each run's failing ids under `macos-battery-ids-<run id>-<attempt>` and restores the newest entry under the prefix `macos-battery-ids-`. A second attempt of the same run would restore the first attempt's entry, so its line compares a commit against itself and reads "new since" the same sha.

**Measured cost.** Not driven: it rests on GitHub's newest entry rule for a prefix, and the producer is a person pressing Re-run. The line names the earlier sha, so a reader can see it is the same commit.

**Closes when:** the restore skips an entry of the same run id, or a re-run is shown to restore the run before. Ledger only.

---

## R-2892. The guard on a day read at import misses a method alias and a time read through fromtimestamp

**Found:** at the review of #1690, U1175, 2026-12-22.

**The mechanism.** `tests/test_no_day_read_at_import.py` refuses a module level `date.today()`, `datetime.now()`, `datetime.today()` or `datetime.utcnow()` under any import alias. It returns nothing for `today = date.today` followed by `TODAY = today()`, for `date.fromtimestamp(time.time())`, or for `functools.partial(date.today)()`, each of which reads the day at import too.

**Measured cost.** None today: the review grepped `tests/` for module level `time.time`, `fromtimestamp` and `strftime` assignments, and for module or session scoped fixtures that read the day, and found none. The guard flags exactly the four base files the card fixed.

**Closes when:** the guard follows a name bound to one of those methods, and a call of `fromtimestamp` on `time.time()`, or a test shows none can appear. Ledger only.

---

## R-2893. The midnight tests prove the day pin holds, not a write made after midnight

**Found:** at the review of #1690, U1175, 2026-12-22.

**The mechanism.** The midnight tests in `tests/test_swipe_apply_energy.py`, `tests/test_swipe_apply_peak.py` and `tests/test_tag_peak.py` read a stand in clock at 23:59:59 through `tests/_today.py`, which replaces `date` in the modules that stamp a hand mark, so the write can never see 00:00:01. What kills a reader that leaves the pin is the mark asserted at 2026-12-11: the review made `peak.py` and `energies.py` each read `datetime.now()` and the matching tests failed with today's date.

**Measured cost.** None to a user: a test only seam. The guard is lost on a run made on a real 2026-12-11.

**Closes when:** the stamping modules take the day through a seam a test can advance between the read and the write, or the tests pin a day no run can fall on. Ledger only.

---

## R-2894. crate status --owed's read only opener leaves SQLite's two sidecar files beside a closed store

**Found:** at the review of #1677, U1188, 2026-12-22.

**The mechanism.** `core.private_store.read_only` opens the job and review
queues with `mode=ro`. On a store in write ahead log mode whose writer closed
cleanly, SQLite makes the `-wal` and `-shm` files to read it and leaves them
when the read only connection closes: driven, a 32768 byte `-shm` and an empty
`-wal`, both mode 0600. The brief asks for the state folder's files byte for
byte the same; the suite's `_tree` skips the sidecars, as the glance's own test
does for `jobs.read_jobs`, which has the same behaviour.

**Measured cost.** None measured: the store's own bytes are unchanged and the
sidecars are private, and the next writer uses them as its own.

**Closes when:** a reader opens with a mode that makes no sidecar where none
exists (an `immutable` read is unsafe beside a live writer, so it needs care),
or the brief's byte for byte reading is settled as the store's own bytes.
Ledger only.

---

## R-2895. With the labels module off, open label-release review items still show under review-open

**Found:** at the review of #1677, U1188, 2026-12-22.

**The mechanism.** `crate status --owed` leaves out `label-held` while the
labels module is off, but `review-open` counts every declared queue, so an
open item in the `label-release` queue, filed while the module was on, still
shows as `review-open ... crate review list --queue label-release`.

**Measured cost.** None false: `crate review list --queue label-release` runs
with the module off and shows the items, so the count and the command are true.
Whether a module that is off should hide its review queue too is a call the
brief does not make; the conservative reading shows what is open.

**Closes when:** Phillip decides whether a module's review queue follows its
toggle. Ledger only.

---

## R-2896. The guard in missing_cli._answered for a review queue never made kills no test

**Found:** at the review of #1677, U1188, 2026-12-22.

**The mechanism.** `crate status --owed` reads held back rows through
`missing_cli.held_back`, whose `_answered` now takes a reader that yields None
for a review queue never made. The guard `items is not None` keeps an offered
row unanswered there. Reverting it left every test of `test_status_owed.py`,
`test_sync_held_back.py` and `test_sync_mark.py` green: no test reaches an
offered held row while the review queue file is absent.

**Measured cost.** None to a person: without the guard the call raises inside
the held back reader, which is reported as an unreadable `held-back` entry, a
conservative answer and not a false one. The producer, a review queue removed
after a worker offered a row, was not driven, so its reachability is
unmeasured.

**Closes when:** a test offers a held row, removes the review queue and reads
`status --owed`'s `held-back` count. Ledger only, a maintainer facing guard.

---

## R-2897. The cloud reads the backup and restore tests with the distribution's rclone 1.60.1, not the Mac's newer Homebrew one

**Found:** at the build of #1691, U1176, 2026-12-22.

**The mechanism.** `scripts/cloud_session.sh` fetches Ubuntu 24.04's `rclone` package, `v1.60.1-DEV`, while the Mac and the `macos-battery` workflow run Homebrew's current release. On the base at `e7d68eb72` no backup or restore test fails with 1.60.1, so nothing is subtracted for the version. A test that passes with one version and fails with the other is read in only one place: a behaviour newer rclone changes is seen on the Mac alone, and one only 1.60.1 shows is a cloud failure the Mac never has.

**Measured cost.** Not driven against Homebrew's version, which the container cannot fetch without a pinned download the card puts out of scope. Maintainer facing only; no user runs the cloud's rclone.

**Closes when:** the container's rclone and the Mac's are the same version, or a test failing with only one of them is found, driven and named. Ledger only.

---

## R-2898. Whether the hook's extracted rclone survives into a later session's checkout is unmeasured

**Found:** at the review of #1691, U1176, 2026-12-22.

**The mechanism.** `scripts/cloud_session.sh` reuses `.cloud-rclone/usr/bin/rclone` when the checkout already holds it, and fetches once more when that copy cannot say its version. Every cloud session today starts from a fresh clone, so the reuse path runs only within a container whose hook runs twice, such as a resumed session; whether a resumed container keeps the ignored folder, and whether a hook killed partway through `dpkg -x` leaves one, was driven only with stand ins.

**Measured cost.** Not driven on a real resume. At worst a session start fetches about 20 MB again; a copy that cannot run is fetched once more and never put on PATH.

**Closes when:** a resumed cloud session's hook note is read and says the reused version. Ledger only.
