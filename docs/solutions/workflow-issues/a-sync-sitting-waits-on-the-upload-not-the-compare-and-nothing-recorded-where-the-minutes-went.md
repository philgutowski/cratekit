---
title: A sync sitting waits on the backup's upload, not its compare, and nothing recorded where the minutes went
date: 2026-12-17
category: workflow-issues
module: sync
problem_type: performance
component: backup
root_cause: missing_measurement
resolution_type: code_fix
severity: medium
tags: [sync, backup, rclone, timings, track-renames, snapshots, measure-first, u1127]
symptoms:
  - "A sitting that started at 20:57Z had not reached crate sync land by 23:40Z, the backup it waits for still sending"
  - "A files backup after a few days sends tens of gigabytes"
  - "A pass's record cannot say which step its minutes went to"
applies_when:
  - "A sync pass or the backup before it is slow and someone is about to guess why"
  - "Changing what the files mirror sends, or what a failed backup leaves behind"
  - "Reading rclone's log or its totals to say what a backup sent"
---

# A sync sitting waits on the upload, not the compare

## What was measured, and where

The numbers are the attended sitting's of 2026-12-16 on the live volume (U1127's
card), the earlier sittings' in `docs/cutover.md`, and this unit's reading of the
code. Nothing here was timed in the cloud: the rclone lines were read off a real
rclone 1.60.1 driving a local folder remote in a container, never Drive. The
upload ran at 3.5 to 6.5 MB/s, the home connection's ceiling, so a gigabyte is
about three and a half minutes whatever the code does.

| Cost | Measured or estimated | What was done |
|---|---|---|
| 66 GB changed in five days, sent at about 5 MB/s | about 3.7 hours, measured as not finished after 2.7 | split below |
| Audio in the processed tracks folder, 38.5 GB in 923 files | about 2.1 hours | measured, not cut: the backup now says how many files were new, changed or renamed and how many bytes were uploaded, and `crate report tag-writes` (U1103) names the verbs that rewrote them |
| Write snapshots under the state folder's history, 15 GB in about 50 | about 50 minutes, about 10 a day at ten writes a day | the files mirror leaves the store out |
| Long recordings, 10.7 GB | about 36 minutes | U1124's `backup.exclude` |
| A rehearsal copy left in the volume's scratch folder, 0.3 GB | about 1 minute | not a product path: the attended skill now deletes it before the last backup and asks whether `backup.exclude` should name the folder |
| Spotlight's store, 0.58 GB that `find -newer` listed | 0 | already left out at any depth; `find` knows no excludes. A test pins the nested case |
| A full check in place of a quick run | about 3 minutes: 173 s for 102,888 files (A196), 190 s for 91,235 (R-757). The 4,606 s on record was a full check and its sending together | a quick run that fails keeps its record, below |
| A renamed file sent whole | unmeasured: how many renames keep their content is not known | a full check moves it on the remote by its hash; a quick run counts it (`rename_candidates`) |
| `crate sync land`, 18 tracks | 8.5 minutes (sitting 130), 8 minutes for 29 (sitting 120) | every step timed in `data.summary.timings` |
| `sync pair` to its gate | about 5 minutes, 348 pairs | timed as the pair step and as a verb |
| The rekordbox visit | about 6 minutes, 64 rows | rekordbox's own, out of scope |
| `sync removed` | stopped after 447 calls at the hour's read line; cold it needs 2,300 to 2,600 against a line of 3,375 the pass has already drawn on | timed; the cost is R-1716 and R-2004's |
| The rehearsals of one pass | up to 2 x (3 + N) whole copies of a 0.29 GB database, a rehearsal area and its integrity copy each, N the owned playlists with a twin waiting; not timed | timed inside the rehearse and pair steps; the repeat is R-2596 and R-2670's |

## What the code showed that the sitting had not

**The compare was never the cost.** The card's own first line, a failed backup
makes the next one a full compare, costs about three minutes. The hours were the
upload. A fix aimed at the compare would have arrived with a green suite and
saved nothing, the fourth defect pattern in `docs/METHOD.md`.

**A run refused at the listing loses no record.** With the network down from the
start, the plan's first call, the listing of the two destinations, fails and the
portion refuses `backup-destination-unreadable` before any record is touched.
Only a run that started transferring and then failed removed its record. So the
failed run of 2026-12-13 either died mid transfer or the full check of
2026-12-16 had another reason (the weekly check falling due, or more than
10,000 changed paths); the files fact keeps the reason as `why`, which the
next sitting reads.

**`analyze adopt` does not rename.** It writes one tag save per file and never
touches the name; `name apply` renames only staged files; the landing moves
files with no tag write. A landed file is saved four to six times in staging,
before any backup can see it, and once more by the adopt after the visit. So a
track is uploaded twice only when a files backup runs between its landing and
its adopt. The files that keep their content under a new name are the ones a
resort or a filing moves.

**rclone's byte total counts what it moves on the remote.** On 1.60.1 a 5 KB
file replaced read as 10 KB sent: the new copy and the old one moved into the
dated archive. And with a backup directory a changed file is logged `Copied
(new)`, the same words as a new one, after a `Moved (server-side)` line for the
old copy. So what was sent by reason is read as: a `Renamed from` line is a
rename; a copied name the same log moved aside, or the record already held, is
changed; any other copy is new; and the bytes are the walk's own sizes.

**The write snapshot store never shrinks below thirty days.** U1101's rule
keeps the newest five and every capture under thirty days, so at ten guarded
writes a day the store holds about 300 whole copies of the database, 85 GB,
and the mirror sent each new one. Retention is unchanged here.

## What was built

- **Timings.** `tail.Chain.timed` records each step's start, end and seconds.
  A pass's record in the installation state (`core/pass_timings.py`) holds one
  pass: a continued pass appends by its pass run, and the dispatcher appends
  each named verb run on its own or continued by `run decide`. A verb a pass
  dispatched is timed by its step alone.
- **Backup measures.** `modules/tools/backup_measure.py` reads rclone's JSON
  log, which the files portion's sending commands now write at INFO.
- **A failed quick run keeps its record.** A quick run reaches only the paths
  it was fed, so the last good record stands for every other path. Each fed
  path becomes an entry no file can agree with: `MAYBE` (compared with the
  remote again by an ordinary copy, or archived again) or `DOUBT` (sent again
  whatever its time) where the path was racy, moved under the run, or was a
  resend. The library is walked again first, the record takes a new token, and
  nothing is kept unless the library's fact is still the one the run struck.
  A full run that fails keeps nothing, nor does a run its own check refused,
  nor the second failure running.
- **`--track-renames --track-renames-strategy hash`** on the full mirror. The
  strategy is spelled, so no rclone default can make it a match by time.
- **The write snapshot store left out of the files mirror**, on U1124's seam.

## Watch for

- **A record kept after a failure must not be kept after every failure.** The
  first build kept it whenever a quick run failed, and the review drove a
  library file replaced by a symbolic link through six daily backups: the walk
  reads the link as a removal, the check before the archive finds the name
  there and refuses, the record is kept, and the next day plans the same
  refused run, until the weekly full check, with the files age passing five
  days and every live write refused on the way. Before, the full check the
  day after mended it. The cause that made a full check follow a failure was
  not only distrust of the record: the full check was also the retry that
  takes another road. So the record is kept once, never twice running, and
  never after the run's own refusal.

- **A new test that needs a real rclone cannot be added from the cloud**: it
  fails there for the machine's reason and reads as the branch's. The rule a
  quick run keeps its record by is held over a stand in at the runner seam,
  and the test that pinned the old rule over a real rclone was removed, not
  renamed. Read the backup files against a downloaded rclone before a review,
  as the entry on real rclone tests says.
- **`--log-level INFO` puts a line per file in a command's stderr.** Anything
  that reads the tail of stderr to say why a command failed must drop the info
  lines first, as `_said` now does.
- **Excluding a folder changes the exclude set**, so the first backup after
  this lands is a full check, once.
- **A server side move is not an upload and is not archived**: under
  `--track-renames` the old name does not go to the dated archive, since its
  content is still on the mirror under the new one.
