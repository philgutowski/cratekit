# Residual findings

Findings that are accepted but not yet fixed. The Definition of Done requires
this file to be current before each merge, so a known problem is a recorded
decision rather than something a future reader has to rediscover.

Each entry says what was found, why it was not fixed here, and what closes it.

The older findings are archived by number range in `docs/ledger/`, every entry
byte for byte as filed, and `board.py residuals --search WORDS` searches them
all. An amendment to an archived entry is made in its archive file.

---

## R-3163. After a sync pair that left rekordbox's order owed, an old list Tidal serves again from before the last whole sync, or one no sync read, can read as a person's move of a track with no title or artist

**Found:** at review round one of R-3110, #1928, 2026-12-26.

**The mechanism.** `pair_plan._listed_since` tells an old list by the orders Tidal is known to have had since the last whole sync. A whole sync lets go of the ones before it (`pairs.PairStore.record`), and an order no sync read was never kept. A track with no title carries no date, so where the last sync added and took off nothing, nothing else says that such a list is old, and the place it has there leads over the order made in rekordbox. A stop at a removal after a sync that skipped a side is read as that skipped side, since the kept order does not say which it was. R-3101 is the same gap for the track a stopped sync added.

**Measured cost.** Driven on fakes through `sync pair`: 1 served with no title; Tidal put to 2, 1, 3, 4 and synced, put back to 1, 2, 3, 4 and synced; rekordbox put to 2, 3, 4, 1 and rekordbox skipped; a sync served 2, 1, 3, 4 at every read, one side skipped; a sync. Both sides end 1, 2, 3, 4. Before R-3110, and with every track read, they end 2, 3, 4, 1. The same with 4 the untitled one, and with a list no sync read, though there a pair whose tracks all read ends the same way where Tidal was skipped first. And with rekordbox skipped at 2, 3, 4, 1, then 4 taken off rekordbox and a sync stopped at that removal, the same old list ends both sides 1, 2, 3 where `main` ended 2, 3, 1. It needs every read of the playlist, at any offset, to serve the old list, which was never seen: with the start of the list alone old, as measured live (R-2926), 5 of 5 such scripts ended right. No track is lost.

**Closes when:** a try is spent only while it can still matter, for example a drive away taking none and the window's last hour alone ending the retries, if a sitting's record shows nights spent this way. Ledger only.

---

## R-2900. A credit holding brackets of its own is misread in two rare spellings, an unbalanced title beside it and a cut named in a word the version list lacks

**Found:** at the second review of #1704, U1200, 2026-12-22.

**The mechanism.** Two edges of the nested reading. `Tide Line (feat. Mira (Sund)) (Live]` does not balance, so its credits are read flat and none is found, while its head balances alone and yields one; `Wanted.addresses` sees the two differ and composes no other spelling. And a nested credit is kept as a version only when it holds a word of the version list, so `(feat. Mira (Nightwave Dubplate))` is dropped as a credit.

**Measured cost.** Driven through `crate match run` on made up titles. The first is listed as `missing` where a deletion recorded as `(Live)` used to suppress it, so a deleted track is offered for download again. The second reads the plain file as `exact`, where it used to read as `missing`, so that cut would not be fetched. No provider row of either shape was found.

**Closes when:** the credits of a head are read with the balance of the whole spelling, and a nested credit that names an unknown cut asks a question. Ledger only until a real row of either shape is seen.

---

## R-2901. The set builder reads a title whose mix name holds brackets of its own as having no version, so it is not matched to the same track spelled plainly

**Found:** while building #1704, U1200, 2026-12-22.

**The mechanism.** `setbuilder/pairings.py` `split_version` keeps its own pattern, which allows no bracket inside a group, as the matcher's did before U1200. `Tide Line (Orla (Sund) Remix)` answers the whole string and no version. It was left alone because `track_key` is made from that split and `pairing_record` files the playlists already made on the account under it: a changed split would make a second pair of playlists for an anchor of this shape. `loose._FEATURING` has the same limit for a nested credit, and so has `intake/candidates.py` `_GROUP`, which then leaves the guest of a nested credit out of the artists it compares.

**Measured cost.** Read, not driven through a verb. A neighbour with such a name counts apart from its other spellings in the ranking.

**Closes when:** the set builder splits through `acquire/brackets.py` and a record filed under the old key is still found. Ledger only.

---

## R-2902. An answer already given about a file whose mix name holds brackets of its own is asked again or stalls after U1200

**Found:** at the review of #1704, U1200, 2026-12-22.

**The mechanism.** A candidate's identifier and a question's identity are made from the title split, which now reads `Tide Line (Orla (Sund) Remix)` as `Tide Line` and `Orla (Sund) Remix`. A row that spells the mix inside its title asks a new question. A row whose version is its own field asks the same question, but an accepted answer names the file by its old identifier, which `current_option` does not carry forward. A pass frozen by an older build keeps the old split too, so landing it on this one leaves the file out of the account playlist that asked for it.

**Measured cost.** Driven at the review on made up tracks: two accepted answers went from `verdict-accepted` to `candidate-gone` with the warning `verdict-unapplicable`, which `review clear` settles; a rejection held; the frozen pass put the file in the batch playlist and named it in the warning. Nothing is lost or written wrongly, and each happens once. Whether the live store holds such an answer was not measured.

**Closes when:** a stored answer of this shape is found live and carried forward, or none is after a few passes. Ledger only.

---

## R-2903. A sync removed rehearsal that failed keeps its area, so the command its refusal names is refused output-exists with no way past named

**Found:** at the review of #1682, U1179, 2026-12-22.

**The mechanism.** `rehearsal.open_area` names a rehearsal's folder by the
run, and one that fails keeps it. `sync removed` rehearses only under the run
its gate showed, so after a failure (rekordbox opened part way, a full disk)
the same command is refused `output-exists`, which names no step. `tag rows`,
`tag suggest` and `tag set` name the rehearsal under a run of its own
(U1179, `tagging/rehearsed.py`).

**Measured cost.** Read, not driven, for `sync removed`; driven for the tag
verbs at the review. Planning the removal again opens a run of its own.
Nothing is written either way.

**Closes when:** `open_area`'s refusal, or `sync removed`'s, names what to run.
Ledger only.

---

## R-2904. Two behaviour scenarios still apply an adopt move and a sync removed with no rehearsal, so every behaviour capture exits 1

**Found:** at the build of #1682, U1179, 2026-12-22, on the base `16c9af9b3` as well.

**The mechanism.** U1178 made `adopt move` and `sync removed` refuse an
unrehearsed apply. `tests/behaviour/adopt.py::test_move_job_queued_driven_and_reported`
and `tests/behaviour/sync.py::test_collection_removal` still answer the gate
with no `--rehearse` before it. The scenario files are collected by
`scripts/behaviour_compare.py` alone, never by the suite, so U1178's battery
did not name them.

**Measured cost.** Both fail on the base. `behaviour_compare.py capture` exits
1 there, so a restructuring card has no base capture to compare with, and
`tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal`
sits in the Linux baseline as if the machine caused it.

**Closes when:** both scenarios rehearse under their run before the apply, and
that test passes on Linux.

**Beside.** R-1788, R-1942, R-2660 and R-2816 name the same test for its cost
or its intermittence; this is a refusal that fails it every time.

**Closed 2026-12-22, U1173 (issue #1688).** The adopt move and sync removal scenarios rehearse before they apply (`tests/behaviour/adopt.py`, `tests/behaviour/sync.py`), as do the verbs' own suites since U1178, and the version pin scenario rehearses its favorites order since U1193 (`tests/behaviour/core_gates.py`); every scenario is recorded and two captures of one commit compare equal on Linux.

---

## R-2905. A queued resort refused for its backups' age is gated again, not resumed

**Found:** at the review of #1692, U1177, 2026-12-22, round two.

**The mechanism.** A queued `route resort` job whose backups turned five days
old after its gate fails its item with `backup-acknowledgment-backup-too-old`.
The item is FAILED for good: `--job` after a fresh backup and a new mint says
the failed items cannot succeed on resume. Every queued job that meets an ages
refusal at its gates behaves the same way.

**Measured cost.** Driven at review: running `crate route resort` again reuses
the kept rehearsal, its verdict `equal`, and after one more gate answer the new
job writes the tree. One extra gate answer, nothing written by the refused job.

**Closes when:** a job item refused for a remedy the person can act on (run a
backup) is resumable after the remedy, or the refusal says to run the verb
again. Ledger only.

---

## R-2906. A restore's gate shows the ages rule's refusal time, and the app would hold its Approve over old backups, though a recovery reads no age

**Found:** at the review of #1692, U1177, 2026-12-22.

**The mechanism.** `session_ack.gate_ages` knows the acknowledgment's rule
but not the verb's intent, so on `restore run`, which declares database write
surfaces, an ages rule record shows `refuses_from` though a restore enters the
gates as a recovery and reads no age. The app's `GateSession` asks `session
ack --as app` before any screen whose gate writes the database, so over old
backups it would hold Approve on a restore gate, the remedy itself.

**Measured cost.** Not driven: whether a restore gate is ever answered in the
app was not established. A person is shown a refusal time that never comes,
and a restore from the app would wait for a backup; the terminal still answers
it.

**Closes when:** a verb's gate knows whether its write is a recovery (a
declaration beside its write surfaces), `gate_ages` leaves `refuses_from` off
it, and the app asks no backup check before a recovery's Approve. Ledger only.

---

## R-2907. Doctor reports an ages rule acknowledgment valid until its expiry while every write over it refuses on a backup's age

**Found:** at the review of #1692, U1177, 2026-12-22.

**The mechanism.** `doctor_backup._check_backup_acknowledgment` says an
acknowledgment on record is valid until its expiry and which rule minted it.
Since U1177 a write over an ages rule record also needs both backups under
five days at that moment, which the row does not say.

**Measured cost.** Read, not driven. Low: the two backup age rows beside it say
the backup is due, and the write's refusal names the portion and the remedy.

**Closes when:** the row says, for an ages rule record, that writes over it
refuse from the moment the oldest portion turns five days, as the gate's
`backup_ages.acknowledgment.refuses_from` does. Ledger only.

---

## R-2908. A person's terminal acknowledgment still carries a live write over a backup five days old or more, pending Phillip's answer

**Found:** at the build of #1692, U1177, 2026-12-22.

**The mechanism.** U1177 judges an ages rule acknowledgment (the session's, the
app's or a phone's) again at every live write, and leaves one minted at a
terminal judged by its twelve hour window alone, as before, the conservative
reading of the standing rules. The card asked Phillip whether a terminal
acknowledgment may carry a write over a backup five days old or more; the
question is on #1692, and the build took the recommended answer, yes,
unchanged, with both ages now shown on every database writing gate.

**Measured cost.** None driven: it is the shipped behaviour kept. A person at
a terminal can write over an old backup by choice, having been shown its age.

**Closes when:** Phillip answers. Yes closes it as recorded; no files a follow
up card that makes the terminal rule refuse at the write too, recovery still
exempt. Ledger only: the decision is Phillip's.

---

## R-2909. A resort reads the backup ages before the tree's derivation, not at its commit

**Found:** at the review of #1692, U1177, 2026-12-22, round two.

**The mechanism.** `rebuild_governed_tree` reads the ages once, after opening
the database and before deriving the tree; the recovery gates inside the engine
do not read them again. A live tree whose backups turn five days old while its
derivation runs still writes.

**Measured cost.** Not driven: the window is one tree's derivation time, not
measured on a real library. Backups at five days and a few seconds, against a
rule of five days.

**Closes when:** the ages are read again at the engine's commit gate for a
non rebuild workflow, or the window is measured and named as accepted. Ledger
only.

---

## R-2910. The app's backup check before Approve runs when the gate screen opens, not again at the tap

**Found:** at the review of #1692, U1177, 2026-12-22.

**The mechanism.** `GateSession.shown` runs `crate session ack --as app` once,
when it reads a writing gate's screen, and holds Approve over a check that did
not mint; `answer` does not run it again. Since that check mints a fresh
acknowledgment when none is valid, R-2645's case, an acknowledgment expired
before the window opened, now shows Approve over a record minted at the open.
A window left open past twelve hours, or past the moment a backup turns five
days, still offers Approve, and the write then refuses
`backup-acknowledgment-backup-too-old` or `backup-acknowledgment-missing` with
its remedy.

**Measured cost.** Not driven, no Swift toolchain in the container: one refused
answer, with the remedy, nothing written.

**Closes when:** the answer's task runs the check before it sends `run decide`
and shows the held screen instead when it does not mint, the call not counted
as sent. Ledger only.

---

## R-2911. An answer a phone sends while a verb rehearses fails the rehearsal and is named a defect to report

**Found:** at the review of #1683, U1180, 2026-12-22.

**The mechanism.** A rehearsal that witnesses the live state folder
(`rehearsal_verbs.rehearse` with `witness_state`, U1178) lists every live state
file before and after and refuses any difference as its own defect. It leaves out
only what a backup writes. The phone service keeps each answer in the swipe
answers store in that folder, so an answer that arrives while the copy is written
is a difference the rehearsal did not make. The six verbs U1180 put on the rule
witness the folder too, `metadata mytags-vocals` the longest, since it reads the
library's tags inside that window.

**Measured cost.** Driven on a fixture, the phone's write simulated from a second
connection: the rehearsal exits 1 naming `local/swipe/answers.db-wal` and says to
report it, the copy is kept, and nothing live was written. A store only held open
does not trip it. Running the command again succeeds. No real phone was driven.

**Closes when:** the listing leaves the answers store out, or the refusal says
another writer may have made the change and to run the rehearsal again. Ledger
only: it fails safe and a second run clears it.

**Closed 2026-12-23, #1780.** The answers store is read by its content, and an answer that arrives during a rehearsal ends it `rehearsal-library-moved`, saying the store moved and to plan again (`docs/restart/r2961.md`).

---

## R-2912. An approval given over a plan that only adds still applies after a rehearsal of the same digest that moves held rows

**Found:** at the review of #1683, U1180, 2026-12-22.

**The mechanism.** An approval is bound to the gate's digest. `inbox refill`,
`intake inspiration` and `adopt apply` leave a playlist's gaps out of that digest
and keep them in the rehearsal's alone (`rehearsal_ask.rehearsal_digest`,
`adopt.apply_cli.rehearsal_digest`), so a gate shown and approved at no change
answers the same digest as the plan that renumbers a held row once a gap opens.

**Measured cost.** Driven on a fixture with `inbox refill`: approved at 0 changes,
a gap opened, the act refused `rehearsal-required` as it should be, `--rehearse`
run, and the act on the old approval then applied and renumbered one held row. The
change was rehearsed, so the rule held; only the count the person read was old. The
refusal says to answer the gate again, and nothing enforces it. `adopt apply` reads
the same way and was not driven.

**Closes when:** the approval is bound to the count of changes the screen showed, or
the gate asks again when it moved. Ledger only: nothing unrehearsed is written.

---

## R-2913. Two copies damaged alike read as one recording when their headers declare no length

**Found:** at the review of #1701, U1198, 2026-12-22.

**The mechanism.** `decode.pcm_digest` finds a frame ffmpeg dropped without a word by holding the decoded samples to the length the header declares. A FLAC copied by ffmpeg out of a fragmented MP4 declares none, so that check has nothing to read and the damaged file has a digest like any other.

**Measured cost.** Driven at the review on one such file with 2,000 bytes zeroed: a digest and no error, where the same damage in a FLAC with a length is refused. For a sync pass to act on it, two downloads must be damaged to the very same samples, and then one of two equally damaged files is moved aside and none is lost. Whether any real download lacks the length is not measured.

**Closes when:** a real download is found to declare no length and the check reads the frames instead, or the downloads are measured and all declare one. Ledger only.

---

## R-2914. The behaviour compare's byte count rule reads every key ending in bytes, not only the rehearsal's, and never checks the counted files hold the process words

**Found:** at the review of #1688, U1173, 2026-12-22.

**The mechanism.** `scripts/behaviour_compare.py`'s `explained_by_lengths` reads a byte count's change as explained when it is a sum of at most `MOST_TIMES` (four) of the process words' length changes. The rule reads any number under a JSON key ending in `bytes`, in what a command prints, a written file or a table's row, so a count that has nothing to do with the rehearsal's copied state (an export's or a restore's printed `bytes`) may move by up to four times the pid's length change, when the two captures' pids differ in digit count, and read as none. It never checks that the files a count was taken over hold the words at all. `BYTE_COUNT` also accepts a key with one quote escaped and the other not, which only matters where both texts hold the same key.

**Measured cost.** Driven at the review: with pids 1910 and 10002 a printed count moved by 4 reads as the same, by 5 as a difference. A real regression of one to four bytes in a printed or stored count, on a compare whose pids differ in digit count, would be missed. No such regression has been seen. Maintainer facing.

**Closes when:** the capture records, per file, how many times it holds each process word and the rule reads counts by those, or the rule is limited to the rehearsal's own keys. Ledger only.

---

## R-2915. A ledger archive at its 5000 line limit has no room for a closing paragraph, so closing an entry there fails the ledger test

**Found:** at the battery of #1688, U1173, 2026-12-22.

**The mechanism.** `docs/ledger/R-2282-R-2602.md` stood at 4997 lines on main, and closing R-2507 and R-2568 there added four, so `tests/test_restart_and_residual_files.py::test_the_shipped_ledger_holds_every_heading_once_in_files_within_the_limit` failed at 5001. This unit joined two wrapped lines of R-2568's last paragraph to land at 5000, the limit; the next closing paragraph in that file fails the test again, and `board.py` has no step that splits a full archive.

**Measured cost.** A unit that closes an entry in a full archive reads one test newly failing and must find a line to save, as here. Maintainer facing.

**Closes when:** `board.py` splits an archive past its limit into two files named by what they hold, or a closing paragraph is allowed past the limit. Ledger only.

---

## R-2916. An intake shelve rehearsal writes the rows on the copy and never the folder rename they follow

**Found:** at the build of #1696, U1194, 2026-12-22, by the card's own design.

**The mechanism.** `apply(files=False)` in `src/cratekit/intake/shelve.py`
moves the copy's rows to their new paths and renames no folder, since the
folders are the live ones (R-1810, R-1927). A live apply cannot turn its file
half off. The rehearsal's screen and record say the folder half was not
rehearsed.

**Measured cost.** A rename the volume refuses is met first by the live run,
which renames back what it moved and writes no row, as before this unit.

**Closes when:** a rehearsal can prove a rename on the library's own volume
without moving a batch. Ledger only.

---

## R-2917. An account edit to an INBOX batch the same organize run rotates away is neither taken nor named, and the mirror then removes its playlist

**Found:** at review round two of #1696, U1194, 2026-12-22, driven on the branch and on its merge base alike.

**The mechanism.** `crate organize` writes its rotation before its mirror
edits. A track added on the account to an `INBOX <batch>` playlist whose batch
the rotation moves to its archive leaves the edits step stale, so it is refused
`decision-stale` alone. The next `organize` no longer mirrors that batch as an
INBOX one: its mirror edits step plans nothing and names nothing, and the
account side plans the removal of the account playlist that holds the edit.

**Measured cost.** Driven on fixtures: after the rotation landed, the edits
step read `nothing`, no edit named, and a full `organize --report` planned
`remove playlist: 1`. A person's edit is lost with a clean report. Running
`--only mirror-edits` first keeps it, driven by
`test_the_edits_taken_first_are_kept_when_the_batch_is_filed_away`, which the
stale step's words and the guide now say.

**Closes when:** organize takes the edits before it rotates, or carries an
edit to an archived batch, or names it and leaves its account playlist alone.

**Closed 2026-12-22, R-2917 (issue #1745).** `crate organize` writes the account's edits just before the rotation when one is to a batch it moves, live and rehearsed, the rotation planned over the batches as the edits leave them and refused if they do not land (`src/cratekit/organize/rekordbox.py`), and a playlist whose batch left INBOX is removed only when its listing agrees with the mirror's snapshot or the account answers it has none, else left and named (`src/cratekit/modules/outbound/mirror.py`). `tests/test_organize_edits_before_rotation.py` drives both.

---

## R-2918. An equal rehearsal binds neither the memberships an adoption finds already filed nor the folders and playlists a filing makes

**Found:** at review round two of #1696, U1194, 2026-12-22, driven, its inputs made by fixture code.

**The mechanism.** `rehearsed.digest` in `src/cratekit/organize/rehearsed.py`
binds organize's adoption to its plan and its numbering gaps, as `adopt
apply`'s own rehearsal key does, and not to which placements are already held.
`read` in `src/cratekit/write/filing.py` says `a new membership` whether or not
the playlist is there, so a folder or playlist deleted after a rehearsal is
made live by a write the copy never made.

**Measured cost.** Two placements held at the rehearsal and deleted after it
were both written live under `equal`, and one folder and one more playlist
than the copy made were created under `equal` by `route inbox`. Both are adds
the plan names; no membership was wrong. No verb or rekordbox action was driven
as the producer of either state.

**Closes when:** both keys carry each placement as held or new and each folder
and playlist as there or made. Ledger only.

---

## R-2919. An organize rehearsal plans an account edit again on the copy and writes none of it unless it is a peak move alone

**Found:** at the build of #1696, U1194, 2026-12-22, by the card's own design.

**The mechanism.** `_rehearsed` in `src/cratekit/organize/mirror_edits.py`
writes the step on the copy only when every change is a peak move. Any other
edit (another genre, a favourite, an INBOX batch joined) may write its track's
file ahead of its row, and a rehearsal writes no file, so its plan is compared
on the copy and its write is not made. The rehearsal's screen, its record and
the live gate each name the step under `not written by a rehearsal`.

**Measured cost.** The gate reads `equal` over a step whose rows were never
written on a copy. A refusal of the guarded commit in that step is met first by
the live run, which rolls back and refuses the step alone. No account edit
plans a peak move today, so the step is never written by a rehearsal.

**Closes when:** the step's file half can be redirected to copies of the files
it tags, so the whole step is written there. Ledger only.

---

## R-2920. The live organize gate reads equal and does not say its rehearsal refused a step an earlier one left stale

**Found:** at review round two of #1696, U1194, 2026-12-22, driven.

**The mechanism.** `facts` in `src/cratekit/organize/rehearsed.py` shows the
steps a plan leaves unwritten, read off the plan. A step refused on the copy as
stale is known only to the rehearsal, whose answer and record name it
(`LEFT_STALE`), so the gate shows `equal` alone.

**Measured cost.** The approved run then exits 11, `decision-stale`, for that
step, having written the others, which the refusal explains. With the earlier
step made to fail live by a patch, the edit the copy had refused was written
under `equal`; no producer of that was driven.

**Closes when:** the gate shows the kept rehearsal's own list of steps not
written. Ledger only.

---

## R-2921. A release workflow run with nothing landed since the last tag spends the whole macOS battery before the cut refuses

**Found:** at the review of #1693, U1181, 2026-12-22.

**The mechanism.** `release.py plan` says nothing landed and exits 0, since that is a true plan, so the release workflow's battery job starts. With the `cut` input true, `cut` then refuses, as it always has.

**Measured cost.** Up to 90 minutes of a free macOS runner, and nothing written. The plan's exit code was driven on a throwaway repository; the run was not. The release skill says to dispatch nothing when the plan says so.

**Closes when:** the workflow's plan job stops a run whose plan lists nothing. Ledger only.

---

## R-2922. A later sync pair run refuses a stale count's order that a continue of the run that wrote the playlist would send

**Found:** building #1711, U1201, 2026-12-22.

**The mechanism.** An account playlist whose declared count stays low is
ordered only on what the same run's own writes left there, recorded in that
run's ordering step (`LEFT`, `sync/pair_stopped.py`). A new `crate sync pair`
that finishes the stopped order wrote nothing itself, so `order_tracks` has
nothing to hold the reading to and refuses `count-stale`, though the record
carried from the earlier run holds the same list.

**Measured cost.** Driven on the fake provider at the adapter: an order with
no writes of its own refuses after four readings, nothing moved. The pair
waits for the count to come right, or for `crate --run RUN sync pair` of the
run that wrote it. How long the provider's count stays low is not measured
past the hour of the sitting that found it.

**Closes when:** the attended check reads how long the count stays low, and
either that is short enough to wait out or a finish of a stopped order is
handed the carried record of the run it finishes. Ledger only: a continue of
the run does the work.

---

## R-2923. A removal refused over a stale or short count stops the whole sync pair write, where a refused order stops its pair alone

**Found:** building #1711, U1201, 2026-12-22.

**The mechanism.** `_write_account` (`sync/pair_write.py`) catches an order
the account refuses and stops that pair alone. It calls
`remove_tracks` outside that catch, so a playlist whose count is stale, or
short for a track the account cannot play, refuses its removal and every
later pair of the run waits. This was so before U1201, which changed only the
words of the stale case and spares a continue the removal that already landed.

**Measured cost.** Driven on the fake provider with one pair: a continue of a
run recorded before U1201 refuses at the removal with nothing sent. With
later pairs behind it, not driven.

**Closes when:** a refused removal with nothing sent stops its pair alone, as
a refused order does. Ledger only until a sitting meets it.

---

## R-2924. A track or video the reads hide, put on an account playlist by someone else during the run, passes the proof a stale count's order needs

**Found:** at round one of the review of #1711, U1201, 2026-12-22.

**The mechanism.** Over a declared count below what is read, an order goes on
when every reading agrees and holds what the run's own writes left
(`writes_left`). That proves nothing was hidden when the writes began. A track
this account cannot play, or a video with its count stale too, put on by
another client between the writes and the order shifts every later position
and no read shows it.

**Measured cost.** Driven on the fake provider by inserting a hidden track at
position 5 after the writes: the order lands one place off for the tracks
past it, and no track is lost. On main the same state refused. Nothing driven
puts such a track on; it takes another client writing that playlist in the
seconds between the two steps, or before a continue of the run.

**Closes when:** the provider is found to serve something that names a hidden
item, or a sitting meets it. Ledger only: the cost is a place in an order the
settle reading then judges.

---

## R-2925. The paged walk still ends early when a stale declared total falls exactly on the end of a page that hides a track

**Found:** at round one of the review of #1711, U1201, 2026-12-22.

**The mechanism.** `paginate` (`acquire/listing.py`) walks past a declared
total only once it has read more than that. With 100 declared, 158 held and
one of the first hundred hidden, the first page holds 99, which is not above
100, so the walk ends there as it did before U1201.

**Measured cost.** Driven on the fake provider: 99 tracks read and 100
declared, so a write by position refuses as short by one, nothing sent. A
plain listing reads as withholding one track.

**Closes when:** a sitting meets it. Ledger only.

---

## R-2926. A sync pair reading that is stale and short of a right count is called withheld, and its empty plan could record the pair as synced with an order still owed

**Closed 2026-12-23, #1749.** `crate sync pair` asks a short listing again past where it ended and says a stale one is stale, with nothing planned, written or recorded for that pair (`listing.read_is_stale`, `docs/restart/r2926.md`). What is left is R-2939 to R-2943.

**Found:** measured on the live account by an attended session and put on #1711, U1201, 2026-12-22.

**The mechanism.** The provider's count and its tracks go stale separately.
A read from offset 0 can serve the tracks from before a run's additions, for
the window and the unpaged read alike, while the count is right and a read
from a later offset serves the rest. The paged walk ends there, its one page
short and its next offset past the count, and the unpaged walk refuses a page
longer than its first. The plan then reads the shortfall as tracks the
provider withholds, so it removes and reorders nothing and says so.

**Measured cost.** Live, two hours after the write: 58 declared and 8 read,
eight readings running, and on one open playlist a read of 50 from offset 8
served the other 50, five readings running. `crate sync pair` said the account
withheld 50 tracks and planned nothing; its gate was answered `skip`, so what
an approved empty plan records was read from that sitting's note and not
driven. U1201 orders and removes nothing in that state (driven on the fake
provider), but it still calls the tracks unplayable, as before. Related:
R-1431 and R-1331, the other costs of a short listing.

**Closes when:** a short listing is asked again from the offset where it ended.
Tracks served there make it a stale read, said as that, with nothing planned
or recorded for the pair; none served there leaves it withheld, as now.
Earns an issue: the product says something false about tracks that are there.

---

## R-2927. A set playlist deleted from the account by hand makes every sync pass warn about it for good

**Found:** at the build of #1734, U1202, 2026-12-22.

**The mechanism.** The set step reads each recorded set's playlist to compare
it with the library. One a person deleted from the account, never archived,
is still in the outbound ledger, so its listing refuses, the step waits with
that refusal, and the pass's `sync.land.sets` row is a warning each time.
Nothing here tells a playlist deleted from one that could not be read, so the
conservative reading waits, and no verb forgets a set's record.

**Measured cost.** One warn row a pass and one refused listing, not driven on
the live account. Nothing is written.

**Closes when:** the ledger can record that a set's playlist is gone from the
account, or the account answers absent apart from unreadable. Ledger only.

---

## R-2928. A set playlist a person keeps in their own folder costs a listing of every account folder on each pass

**Found:** at the review of #1734, U1202, 2026-12-22.

**The mechanism.** A set whose tracks the library holds is looked for in the
account's folders before it is filed, so one a person put in a folder of
their own is left there. It is never marked, so every pass proves it again and
walks the folders again. The filing step makes the same walk in the same area
of its own accord, and the two do not share it.

**Measured cost.** On a fake account of 41 root folders, 40 folder listings a
pass while one such set stands, and as many again for the nested folders.
Several such sets cost one walk between them.

**Closes when:** the set step and the filing read one walk, or a set left in a
person's folder is remembered as theirs. Ledger only.

---

## R-2929. A track a set's playlist counts and does not list, that Cratekit did not add, keeps the set waiting until it is taken off

**Found:** at the build of #1734, U1202, 2026-12-22.

**The mechanism.** The provider can count a track it withdrew and no longer
list it. Where the outbound ledger records that Cratekit added it, the set
step asks about it by its identifier and files the set without it, named. One
a person added by hand is in no record, so all that is known is a count one
higher than the list, and `set_proof` waits, saying how many it cannot name.
Where a track Cratekit added was withdrawn too, that one is taken to be the one
counted, the plan saying so, and a hand added one behind the same count is not
named.
A set made before U1202 kept no names in the ledger, so a track that has left
its playlist is named there by its identifier alone.

**Measured cost.** Such a set stays at the account root until the track is
taken off the playlist by hand. Not driven on the live account.

**Closes when:** the listing can name what it withholds. Ledger only.

---

## R-2930. An artist or label written where crate tag measure cannot tell a name from other words is kept on both sides, or shared too widely

**Found:** at the review of #1736, U1203, 2026-12-22.

**The mechanism.** `measure.keys_of` reads names from the artist tag, the title and
its version. A guest in brackets ahead of a title, `(Cy) Low Tide`, does not
take that title apart, and a remixer with no credit anywhere cannot be known.
The other way, a label or a mood in a version's brackets, `[Kept Records]` or
`(Sunset Mix)`, reads as a maker, so tracks sharing it are taken out of training.

**Measured cost.** The first is a missed key, driven on `keys_of` alone. The second
costs training tracks and never a fair score: on 1,200 made up tracks with a
label and a mix word on 171 each, every part still learned from over 660. The
report's table of what each part was taught on shows a library where it costs more.

**Closes when:** the attended measurement shows a part taught on few tracks.
Ledger only.

---

## R-2931. A guess the tag write log does not hold, or on a file whose name said nothing, reads as a genre of no known source

**Found:** at the build and review of #1736, U1203, 2026-12-22.

**The mechanism.** `crate tag measure` knows a guess by this machine's tag write
log, whose lines are kept 90 days, and follows its file through a rename by the
recording or the words of its name. A guess older than the log, one written on
another machine, and one on a file named by a number and then renamed leave
nothing to tie, so the file counts as a track with no known source.

**Measured cost.** None in the figures that decide, which use only tracks whose
genre is on record. The second figures, with the tracks of no known source, may
learn from such a guess. The report says the day the log begins and how many
logged guesses no track answers to.

**Closes when:** a genre's writer is kept on the file or in a record that does not
expire. Ledger only.

---

## R-2932. The rule crate tag measure scores beside the model has no playlist votes, where a sync pass gives tag guess some

**Found:** at the review of #1736, U1203, 2026-12-22.

**The mechanism.** `tag guess` weighs an artist's other tracks and, in a sync pass,
the genres of the playlists a track came in with. A landed track keeps no record
of those playlists, so `measure.Rule` gives the planner the artist's tracks alone.

**Measured cost.** On one made up playlist of five tracks of one genre the planner
answers and the measured rule does not, so the rule's share right is a floor.
The report and the guide both say so.

**Closes when:** the attended measurement is read with it in mind, or a pass keeps
which playlists each track came in with. Ledger only.

---

## R-2933. A tag verb's plan that writes nothing is still said to need a rehearsal, and a settled word's is refused without one

**Found:** at the review of #1697, U1195, 2026-12-22.

**The mechanism.** The part the four tag verbs share, `rehearsed.standing`,
asks the rule of every plan, one that writes nothing included. While a verb has
no proof of today's write code the rule requires a rehearsal of it, so the gate
over such a plan reads "a rehearsal is required (0 add(s), 0 change(s))". A plan
of no item stops there: its apply is a no op and is not refused. A campaign
whose one item is a word already settled, its only file outside the library
root, holds an item that writes nothing, so its apply is refused
`rehearsal-required`, and an apply that lands nothing records no proof.

**Measured cost.** Driven on a fixture: one untrue sentence on the gate, and for
the settled word one rehearsal of nothing on each such campaign until another
campaign of today's code lands and is recorded.

**Closes when:** a plan of no change shows no requirement at its gate and is not
refused. Ledger only.

---

## R-2934. The backlog says a settled word's row follows a retag when its file is outside the library root

**Found:** at the review of #1697, U1195, 2026-12-22.

**The mechanism.** `tagging/backlog.py` counts a settled word's rows as reached
when the file carries the word alone, with no look at whether the file is under
the library root, and `taxonomy alias` walks only the root. The campaign's gate
shows those lines beside its own count.

**Measured cost.** Driven on a fixture: the `campaign` line says one row follows
by `crate tag rows`, over a `plan writes` line that counts no change. The row is
never written, on this campaign or a later one, until its file is retagged by
hand.

**Closes when:** the backlog counts a row whose file is outside the root as not
reached. Ledger only.

---

## R-2935. The campaign's digest does not cover what its last step will do to each row that follows a word

**Found:** at the review of #1697, U1195, 2026-12-22.

**The mechanism.** The campaign's plan names the words, their files and the rows
that need a genre, and its last step plans the rows that follow once the files
are retagged. What that step will do to each, read before the gate since U1195,
is shown and not digested. A genre entry made in the library, or a row's last
known word recorded, between the rehearsal and the apply changes the outcome and
leaves the digest equal.

**Measured cost.** Driven on a fixture with the entry added by hand in the
database, rekordbox not driven: the rehearsal said two rows would be left for
want of a genre entry, the entry was made, and the same run's apply wrote both,
with the genre the person had answered.

**Closes when:** each following row's outcome is in the campaign's digest.
Ledger only.

---

## R-2936. The campaign's report does not name the files of rows changed by hand that it wrote

**Found:** at the review of #1697, U1195, 2026-12-22.

**The mechanism.** The last step of `tag campaign` runs the verb `tag rows`
plans by, which copies the word of a row changed by hand to its file. The
step's report carries the rows written and the rows left, and neither the files
copied nor one that did not take its row's word, which only keeps the apply
from being recorded as proof.

**Measured cost.** Driven on a fixture: the file is written, the row is as the
person left it, and the apply says nothing of either. The gate and the
rehearsal name both before the write, since this unit.

**Closes when:** the campaign's report names the files it copied a hand row's
word to and those that did not take it, as `tag rows` does. Ledger only.

---

## R-2937. The twins' gate asks to make and pair twins when its plan only moves them

**Found:** at the review of #1737, U1204, 2026-12-22.

**The mechanism.** The prompt of `sync.twins.approve` is one fixed sentence in
`cli/registry_later.py`, "Make these twins and their folders in rekordbox, and
pair each with its account playlist?". A plan of moves alone, which U1133
allowed and `crate sync twins --moves` always shows, makes no twin and pairs
nothing. The screen's own `moves`, `folders to make` and `not moved` lines are
right, and the digest binds them.

**Measured cost.** Driven on a fixture library: the question reads wrong over
a correct screen, and nothing is written that the screen does not name.
Changing it in U1204 would have changed the screen of an installation that
maps no folder, which that card forbids. R-2669 names the same gate for another
reason, an offer that outlives its playlist, and is not this.

**Closes when:** the prompt covers both plans, or a gate's question can be
chosen by its plan. Ledger only.

---

## R-2938. The docstring of the decoded audio digest says ffmpeg says nothing of a damaged FLAC frame, which ffmpeg 9.0.2 does not hold to

**Found:** at the build and review of #1753, U1207, 2026-12-22.

**The mechanism.** `decode.pcm_digest`'s docstring gives as a general rule that
ffmpeg drops a damaged FLAC frame and says nothing. That is ffmpeg 6.1's
behaviour. ffmpeg 9.0.2 complains and exits 183 over the same damage, so the
file is refused before its length is compared.

**Measured cost.** None to a person: both releases refuse the file. A reader of
the source is told a rule that depends on the release. The card put the module
out of scope, so the line was left.

**Closes when:** the next unit that edits the module names the release in that
line. Ledger only. R-2913, over the same function, is a header that declares no
length, a different finding.

---

## R-2939. The other readers of an account playlist still call a stale, short read withheld, so an intake or a harvest right after a change can take part of the list and say the provider withholds the rest

**Closed 2026-12-23, #1770.** Every reader named here asks `listing.read_is_stale`, refuses or leaves out a playlist served stale, and names its own retry; the account mirror does too (`docs/restart/r2939.md`).

**Found:** while building R-2926, #1749, 2026-12-22.

**The mechanism.** R-2926 asks again past where a short listing ended, for the
reading `crate sync pair` plans and checks a pair from
(`playlist_listing_judged`). Every other reader of a playlist takes
`playlist_listing_or_refuse`, which compares the rows with the declared count and
asks nothing more: `intake playlist`, the label harvest, the inspiration
playlists, `sync removed`, `swipe unlist`, the twins and the mirror's downloads. A
playlist whose start is served from before a recent change reads there as tracks
the provider withholds.

**Measured cost.** Read from the code, not driven through each verb. On the
stand in the listing itself was driven: 58 declared, 8 served from offset 0 and
50 from offset 8 gives those readers 8 rows and a shortfall of 50. The live state
was measured once, two hours after a sync pair's own write. No removal by
position goes by it, since the adapter reads again and refuses.

**Closes when:** those readers ask `listing.read_is_stale` too, and each says the
read is stale and names its own retry. Each costs one or two requests on a short
playlist, so their call estimates change with it. Earns an issue: the product
says something false about tracks that are there.

---

## R-2940. One track new at the very front of an account playlist, served stale, still reads as a withheld track

**Found:** while building R-2926, #1749, 2026-12-22.

**The mechanism.** `listing.read_is_stale` looks for tracks a short listing does
not hold, from offsets after its start. When the one missing track is the first
one, every later offset serves the listing's own tracks in its own order, as it
would past a first track the account cannot play. Only a read from offset 0 could
show it, and that is the read being served stale.

**Measured cost.** Driven on the stand in: 58 declared, the 57 old ones served
from offset 0, one new at the front, read as withheld. Two or more in front, or
one anywhere else, read as stale. `crate sync pair` then says one track is
withheld, removes and orders nothing on the account and leaves the snapshot
where it was, so an order still owed stays owed; it does record the links it
matched and say the pair synced, as for any withheld track. Reachability with
one track is unmeasured live.
Beside R-2939, whose readers do not ask at all.

**Closes when:** a sitting's readings (A297) name something else that differs, such
as the version tag of a read from offset 0 beside one from a later offset. Ledger
only: nothing is lost, and no read known today tells the two apart.

---

## R-2941. An account add whose answer was lost and whose read back is served stale records the pair as synced without the added track

**Closed 2026-12-23, #1794.** What the add's answers named stands beside the read back, and a read back from before the add leaves the other tracks unconfirmed, recorded neither as added nor as refused; the pair stays pending with no snapshot (`TidalAccount.unconfirmed`, `docs/restart/r2941.md`).

**Found:** while building R-2926, #1749, 2026-12-22.

**The mechanism.** `add_tracks` reads the playlist again when the provider's
answer leaves out an asked track, as a retried add does whose first answer was
lost (U270). When that read is served from before the add, the track reads as
refused. With no order to send, `_write_account` takes the same reading as the
playlist after the write, and the pair's snapshot is recorded from it.

**Measured cost.** Driven through the verb on the stand in: two tracks held, one
added and landed, the answer empty and the read back stale. The run said 0 added
on the account and recorded the two old tracks as the account's side, so taking
that track off on Tidal before the next sync would read as one to put back. The
next right read plans no wrong write by itself, since both sides hold the track.
A lost answer and a stale read are each measured live; the two together are not.
Beside R-2939, the readers that do not ask at all.

**Closes when:** the read back after an unconfirmed add is held to the declared
count, by `listing.read_is_stale`, and a stale one leaves the pair pending. Ledger
only: both faults must fall on the same request.

**Since R-2966** (#1783, 2026-12-23) it is known to need no lost answer. One track the provider will
not add makes `add_tracks` read the playlist back, and a read back from before the add calls every
track of that request refused, those the answer named included. Driven on fakes: `export set` asked
for three, two landed, and it said all three were refused and recorded none as added, so a later
`--prune` never takes them off. A collection export of 250 failed 99 that had landed. Holding what the answers
named beside the read back would close both.

---

## R-2942. A stale start as long as the declared count, or longer, is still planned from, so a sync pair can take a track off both sides that was only just added

**Found:** while building R-2926, #1749, by the review's round one, 2026-12-22.

**Closed 2026-12-23, #1771.** For six hours after a pair's sync, `crate sync pair` asks once more about a list as long as its count that is not the one that sync left, and leaves an old one out with nothing written or recorded (`docs/restart/r2942.md`). What is left is R-2962 to R-2964.

**The mechanism.** R-2926 asks again only where a listing is short of its count.
After a sync that adds as many tracks as it removes, the start of the list served
from before the change holds as many tracks as the new count, so the listing
reads as whole and nothing is asked. `crate sync pair` then plans from the old
list: what the pass just added reads as taken off on Tidal, and what it just
removed reads as put back.

**Measured cost.** Driven through the verb on the stand in: a pair of three, one
taken off and one added, synced, then the start served as the old three with
three declared. The next sync took the added track out of the rekordbox playlist
and put the removed one back. The same on the base this unit was built from. The
gate shows both changes, and the pair's two sides still agree, so it is found by
reading the screen alone. Never seen live: the one stale reading measured was
short.

**Closes when:** a whole listing is told from a stale one without a request on
every playlist of every pass, such as by the version tag the write's own answer
carried, or by asking once more only for a pair whose last write is minutes old.
Earns an issue: a playlist loses a track that nobody removed. A297's readings say
first whether the version tag differs. Beside the front track of
R-2940, which the same reading would settle.

---

## R-2943. Two halves of an account playlist served from before and after a change are still joined into one listing where only the unpaged read is stale, or where a stale first page is full

**Closed 2026-12-23, #1772.** The unpaged read joins nothing until its first answer is proven from the second track, and each full page of a listing short of its count is asked again the same way (`listing.playlist_tracks_unpaged`, `listing.read_is_stale`, `docs/restart/r2943.md`). What is left is R-2968 and R-2970.

**Found:** while building R-2926, #1749, by the review's round one, 2026-12-22.

**The mechanism.** The unpaged read of `acquire/listing.py` walks on from the end
of its first answer and joins what it finds. R-2926 stops that walk where the
paged read ended at the same short place. Two shapes are left. One: the paged
read is right and short by its lag, and the unpaged read alone starts stale, so
its old start and the current tail are joined, counted whole and planned from.
Two: past 100 tracks, with a track truly withheld, the old first page is full, so
no short page is there to ask past, and the joined list is called withheld.

**Measured cost.** On made up histories against the stand in, 20,000 of each: the
first planned from a joined list in 416, the same as on the base; the second in
849, against 4,216 on the base. Neither shape was seen live, and the second plans
no removal and no order, as for any withheld track.

**Closes when:** a walk takes the current tail only when it follows the answer it
continues, by asking from one track before the end and finding that track first.
That is a request more on every playlist the account serves by the unpaged read,
so the call estimate moves with it. Earns an issue: the first shape can plan
from a list the account never held. It is the same function as R-2939's other
readers and R-2942's whole listing, and one unit could take all three.

---

## R-2944. A playlist crate organize says it left because it could not be read is removed when the same run's second read answers

**Found:** at review round two of #1745, R-2917, 2026-12-22.

**The mechanism.** `_read_left_behind` in `src/cratekit/organize/account_mirror.py` keeps the
listing of a playlist whose batch left INBOX when the read succeeds and keeps nothing when it
fails. The mirror's own plan then reads it again. A first read that fails and a second that
answers put two lines in one report: `mirror-edits` and the area's fact say the playlist is left
and tell the person to delete it by hand, and the INBOX step plans its removal, which applies.

**Measured cost.** A run that contradicts itself. No edit is lost, since the second read showed
none. Driven with the failure injected at the fake; how often an outage outlasts the adapter's
retries and clears before the second read is not measured.

**Closes when:** the first read's failure is carried into the mirror's plan, so both sides of the
run say and do one thing. Ledger only. Beside it in the same file is the reading that takes an unread
listing for no edit, filed with this one.

---

## R-2945. A playlist whose batch was filed after the same change was made on both sides is kept and named as holding an untaken edit

**Found:** at the review of #1745, R-2917, 2026-12-22.

**The mechanism.** The guard R-2917 added compares a departed batch's playlist with the mirror's
snapshot alone, not with the batch where it now sits. A track put in both the account's playlist
and the rekordbox batch, with the batch then filed before any mirror run took a new snapshot,
reads as a track put in on the account, so the playlist is left and named though nothing is owed.

**Measured cost.** One playlist left on the account until a person deletes it; the line says to
make the change only if the batch does not hold it. Driven by the reviewer; nothing is lost.

**Closes when:** the guard reads the filed batch's own tracks and lets the playlist go when they
already hold every change. Ledger only.

---

## R-2946. crate organize says no mirrored playlist was changed when a playlist's listing could not be read, and files its batch

**Found:** at the review of #1745, R-2917, 2026-12-22.

**The mechanism.** The account mirror's edit reading (`src/cratekit/organize/account_mirror.py`)
reads a playlist whose listing fails as its snapshot, carrying no edit, and names no failure on
the `mirror-edits` step, whose line then reads that no mirrored playlist was changed. When that
playlist is an INBOX batch due to rotate, the same run files the batch with the edit untaken. The
same holds when the whole account cannot be read: that step is refused by name and the rotation
goes ahead. Since R-2917 neither loses the edit: the next run that reads the playlist keeps it on
the account and names it.

**Measured cost.** One edit made again by hand per failed read, and one untrue line. Read in the
code and by the reviewer's drive; how often one listing alone fails is not measured.

**Since R-2939** (#1770, 2026-12-23) a playlist served stale is read the same way, and its mirror row
says so beside the same untrue line. A track taken off another genre playlist waits while either kind
is unread, so it is not unfiled, and a playlist whose listing failed is not written that run. A Favorites month whose listing fails, unlike a stale one, still lets
an unfavourite through, so a track moved into that month in the same moment loses its favourite.

**Closes when:** the step names each playlist it could not read, and a rotation that would move
such a batch waits for the next run. Ledger only: the edit is kept and named on the next run.

---

## R-2947. Two behaviour captures of one commit differed once more after U1173, in a full Linux battery that kept no output

**Found:** at the battery of #1745, R-2917, 2026-12-22.

**The mechanism.** Not known. `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal`
was the one test newly failing in `scripts/cloud_battery.py compare` at a commit that changes no
scenario and no capture code, on a base that holds U1173's fix. The battery runs with `--tb=no`,
so what differed was not kept. It passed twice alone, once under `-n 4` beside the mutation
driver's, the resort and the adopt move suites, and in two further full runs of the same commit.

**Measured cost.** Maintainer facing: one full suite run spent again, and a mutation batch refused
over a baseline read as red.

**Closes when:** a failing run names the file that differed, which the battery would keep if it
printed the short failure of each newly failing test, and that difference is read past or cured.
Ledger only. R-2816 is the earlier instance; R-1788 and R-1942 name the same test for its cost.

**Amended 2026-12-23, U1212: one cause named.** The same test failed in U1212's battery at
`ed6a1c2dc`, a branch that changes no file under `src`, and in one of three runs alone side by
side. That run kept its output: in `adopt/revert_after_an_apply_that_wrote_tags` the two captures
of `state/cratekit/tag_writes.jsonl` held the same lines in another order. A revert takes its
records in the order of `_key` in `src/cratekit/adopt/revert_record.py`, whose first part is the
text `dev-ino:<device>:<inode>`, so the order follows the inode numbers the disk gave out, as text:
two records at inodes 998 and 999 sort first then second, at 999 and 1000 second then first,
measured. The failing run's own inodes were not read, and twelve captures of that scenario alone on
the base were equal. A person pays nothing, since every record is restored in any order. It also
closes when a revert takes its records in an order the disk does not decide, such as by path, and
no other file is seen to differ.

---

## R-2948. A copy's own keyword rule for a style does not hold back the later Discogs row for it

**Found:** at the review of #1754, U1208, 2026-12-23.

**The mechanism.** `crate taxonomy upgrade` leaves a later row out when a row,
an alias or a tagging rule of the copy answers the word. A keyword rule,
`[[fuzzy]]`, is routing's and never tagging's, so it is not asked, and the
shipped ones already match three of the six words.

**Measured cost.** Driven with a hand written rule sending "neo soul" to R&B: a
file tagged Neo Soul routes to R&B, and after the upgrade Discogs writes Soul.
Before it Discogs wrote nothing for the word. The gate lists the row first.

**Closes when:** the planner compares a copy's keyword rule with the shipped
one for the word and leaves the row out where a person changed it. Ledger only.

---

## R-2949. A later vocabulary row a person deletes is offered again at every upgrade, and doctor names it until then

**Found:** at the build of #1754, U1208, 2026-12-22.

**The mechanism.** `crate taxonomy upgrade` adds the rows named in
`LATER_ROWS` to a `[vocabulary.discogs]` table a copy already holds. A copy
that never had such a row and a copy whose person deleted it read alike, so
the deleted row is planned again, and doctor names it. R-980 is the same cost for
a whole class or bucket.

**Measured cost.** Driven by the planner: a row deleted after the upgrade is
back in the next plan. Nothing is written without the gate's answer, and
editing the row's tag to another folder keeps it for good, which
`docs/GUIDE.md` says. What a person cannot say is that the word is to stay
unmapped. A first row deleted from the table is not affected, and neither is
an emptied table.

**Closes when:** a row can say its word is left unmapped on purpose, a change
to the loader's rule that every tag names a folder. Ledger only.

---

## R-2950. crate taxonomy alias accepts a word a Discogs row answers, and Discogs goes on writing the row's folder

**Found:** at the review of #1754, U1208, 2026-12-23.

**The mechanism.** `taxonomy_word.off_taxonomy` asks the resolver with no
source, so it cannot see a source's vocabulary table, and a table is asked
before the aliases. A word with a `[vocabulary.discogs]` row reads as unplaced,
the alias is saved, and a Discogs style of that word still files by the row.
True of the table's first rows since U244; U1208 adds six more words.

**Measured cost.** Driven through the planner, not the whole verb: with the
row Neo Soul to Soul in the copy, an alias of Neo Soul to R&B is accepted and
Discogs writes Soul. The files already carrying the word are retagged as asked.
Editing the row's tag is what moves the style. An alias saved before the
upgrade is respected: the row is then not added.

**Closes when:** the verb names each source's row for the word, or refuses with
the row to edit. Ledger only.

---

## R-2951. A job that recorded no name and has already landed is refilled only while the account lists its playlist

**Found:** at round one of the review of #1751, U1205, 2026-12-23.

**The mechanism.** `crate inbox refill --jobs` reads the name of a job that recorded none from the account, as the landing did, though the job's own landing record already names its INBOX playlist.

**Measured cost.** Driven at the review: the playlist gone from the account, the refill is refused `intake-jobs-unusable` and writes nothing. Before U1205 every such job was refused. A job that recorded its name is not touched.

**Closes when:** the refill takes an unnamed job's name from its standing landing record. Ledger only, since only a job that recorded no name meets it, one queued before U1205 or with the warning `intake-playlist-unnamed`.

---

## R-2952. One account playlist taken by hand in two jobs lands as two INBOX playlists of the same tracks

**Found:** at round one of the review of #1751, U1205, 2026-12-23.

**The mechanism.** Two jobs of one account playlist, named together or one after the other, are two claims, so the second is numbered past the first.

**Measured cost.** Driven at the review: both jobs named, the gate shows both playlists and both are written, `Sunset Warmup oct 26` and `Sunset Warmup oct 26 2`, under one account identifier. Nothing is lost, and the person who named both sees both before answering.

**Closes when:** a landing or a split refuses two named jobs of one account playlist, naming both. Ledger only.

---

## R-2953. On an xml bridge intake tree, a job with no recorded name is asked for before the landing says --jobs needs a native tree

**Found:** at round one of the review of #1751, U1205, 2026-12-23.

**The mechanism.** `intake land --jobs` judges its jobs, and so reads a missing name from the account, before it reads the intake tree's medium.

**Measured cost.** Driven at the review on a bridge fixture with the playlist gone: the refusal names the missing playlist and not the bridge, after one listing of the account. Nothing moves either way.

**Closes when:** the medium is judged before the jobs. Ledger only, since `--jobs` never lands on the bridge.

---

## R-2954. inbox refill reads a job's missing name from the account while its database handle is open to read

**Found:** at round one of the review of #1751, U1205, 2026-12-23.

**The mechanism.** The refill reads its jobs inside the plan, on the handle opened to read, where the landing and the split read theirs before any handle opens.

**Measured cost.** Driven at the review with a spy on both calls: a read handle, never one opened to write, since the apply takes the names the plan read. A slow account holds that handle longer.

**Closes when:** the refill reads its names before it opens the database. Ledger only.

---

## R-2955. A twin planned from a listing the account served short leaves out a track its job owns, without naming it

**Found:** at the review of #1752, U1206, 2026-12-23.

**The mechanism.** `twins_cli.refuse_unplaced` reads the misses of the planned twin, and a track the account withheld from the listing is in no miss, so the plan and the job are never compared on it.

**Measured cost.** Driven on the fake account alone: a job owning two tracks, the account serving one and saying it withheld one, reaches the gate as a twin of 1 track. The gate's note says the account withheld tracks and the first `crate sync pair` adds what it lists then. A withheld track and one taken off the playlist read alike here, so refusing would stop a twin a person asked for. Whether the real service does it for such a playlist was not driven. Older than U1206.

**Closes when:** the note names each track the job owns that the short listing does not hold. Ledger only: nothing is lost and the note says the listing was short.

---

## R-2956. With the library volume away, one track to look for in the files refuses the whole twins backfill, its moves included

**Found:** at the review of #1752, U1206, 2026-12-23.

**The mechanism.** `track_rows.TrackRows` refuses `library-volume-unmounted` for the first track the database names nowhere, and the refusal ends the run, so a twin that only moves to its home, which reads no file, is not offered either. `sync twins --moves` (U1204) plans the moves alone and opens no file, so it still offers them.

**Measured cost.** Driven on a fixture with the music folder removed: a move planned beside a playlist of one unfound track is not shown. Mounting the volume and running again shows both. The same walk is made twice for one job by hand, once by the job's check and once by the plan, the second served from what the process remembers of each unchanged file; its time on a large volume was not measured.

**Closes when:** a playlist whose tracks could not be looked for is left by name and the rest of the plan stands. Ledger only: the cure is to mount the drive, and nothing is written meanwhile.

---

## R-2957. crate sync mark --job planned again under a waiting run and refused leaves the run's earlier offer waiting

**Found:** hunting the class of a finding at the review of #1752, U1206, 2026-12-23.

**The mechanism.** What R-2669 left, beside R-2675's fresh run that plans nothing: `mark_cli.sync_mark` withdraws its offer when it plans nothing, but a refusal of the job it names is raised first, so a run that waited at `sync.mark.confirm` keeps the offer its earlier reading made. U1206 closed the same shape in `sync twins --job`, whose dispatcher now saves an offer withdrawn before a refusal.

**Measured cost.** Driven at round two: a job by hand waits at `sync.mark.confirm`, its landed file is removed and the run is planned again; it refuses `sync-marks-blocked` and still waits. Its Approve is accepted and the continue refused, nothing marked, so what a person pays is an offer that cannot be taken. Older than U1206.

**Closes when:** the refusal of a named job withdraws the mark's offer as the twin's does. Ledger only.

---

## R-2958. A job whose verb was removed is refused as a defect to report, and two other verbs still send a person to that refusal

**Found:** at the review of #1367, U1073, 2026-12-23.

**The mechanism.** U1073 removed `crate sync labels`, so `crate job resume` on
a sweep it queued refuses with `internal-error`, "which this build does not
register", and the default remedy, report a defect. The removal was on purpose,
so that advice is wrong, and the way out, `crate job cancel JOB_ID`, is not
named. Two messages lead there: `crate account rebind`, held by a queued one,
offers `crate job resume` or `crate job cancel`, and `crate label import NAME
--job` on one says to resume it with `crate job resume`.

**Measured cost.** Driven on a queued and a failed job: one dead end step and a
wrong remedy, with nothing changed or spawned. Nobody is blocked, since the
cancel works, and a rebind got past its open work check after it. The two jobs
known to exist were dropped by Phillip, who was offered this refusal.

**Closes when:** the resume of a job this build does not register says its verb
may have been removed and names the cancel for an open one. Ledger only.

---

## R-2959. The label worker still shares its reads across a job's items and reads a run id from the payload, which only a queued sweep needed

**Found:** at the review of #1367, U1073, 2026-12-23.

**The mechanism.** The one job the label worker in `src/cratekit/label/cli.py`
now serves is `label.import`, always one item and no run id in its payload. The
per job caches it keeps across items, and the payload's half of the run id it
passes on, were for a sweep of every label. The worker's tests still queue
several labels under the import's key, a shape no verb queues.
R-884, on the same resume, closed when U1073 removed the retired verb.

**Measured cost.** None to a person. The card kept the worker as it stands.

**Closes when:** the worker is cut to one item, with its tests, or a verb
queues several labels again. Ledger only.

---

## R-2960. A genre `tag suggest --catalogue` offers from Discogs does not say it was the release's genre and not a style.

**Found:** at the review of #1756, U1210, 2026-12-23.

**The mechanism.** A file's `tag folder` record says under `word_kind` whether Discogs' word was the release's style or, for a release with none, its lone genre Hip Hop or Jazz. The suggestions keep each catalogue's answer as a source and a word alone (`_asked_from` in `src/cratekit/tagging/suggest.py`), so the kind is dropped there, and `tag backlog` and `tag campaign` read the same answer. `tag retag` has never recorded a source's word.

**Measured cost.** Driven through the lookup with a fake: Hip Hop with no style comes back as the genre Hip-Hop from the word Hip Hop, with nothing naming it a genre. A missing detail, never a false statement. The `tag backlog` and `tag campaign` halves were read and not driven.

**Closes when:** those answers carry the kind, kept out of the plan's digest as the answers' words are. Ledger only.

---

## R-2961. A phone's request beside a rehearsal is still said to be the rehearsal's own write, through the library state listing

**Found:** building #1755, U1209, 2026-12-23.

**The mechanism.** `rehearsal_scoped.state_listing` lists every file under the
live library state folder by size and time, before and after a rehearsal that
witnesses it. The phones' answers store, `swipe/answers.db`, is under that
folder in write ahead log mode, and the swipe service opens it for each
request. A request in progress at either listing shows the store's log and
shared memory files, and an answer sent during the rehearsal changes the store
itself, so the two listings differ with nothing written by the rehearsal.
U1209 corrected the same false alarm for the rekordbox database alone, as its
card asks, and left this listing as strict as it was.

**Measured cost.** Driven on a disposable library: the store opened while
`rehearsal_scoped.rehearse` ran, with no answer written, ended the rehearsal
`internal-error`, "a rehearsal changed the live library state
(local/swipe/answers.db-shm, local/swipe/answers.db-wal), which rehearsal code
must never touch; this is a defect, report it". The person is told something
false and rehearses again. Nothing is written or lost. How often the service's
requests meet a rehearsal on the Mac is unmeasured.

**Closes when:** the listing reads that store as it reads the other state
another process writes, without letting a rehearsal that wrote an answer pass
unseen, and the refusal for state another process wrote does not name the
rehearsal as its writer. It meets the board bar by (b), something false is
said.

**Closed 2026-12-23, #1780.** A request that only opens and reads the store moves nothing; one that writes it ends the rehearsal as the store having moved, with plan again (`docs/restart/r2961.md`). What is left is in the residuals that record names.

---

## R-2962. An account list served as the last sync left it hides an edit made on the account since, and a sync that writes the pair puts back the track a person took off

**Found:** while building R-2942, #1771, 2026-12-23.

**The mechanism.** A listing equal to what the pair's last sync recorded is taken
with no further question, since nearly every pair of a pass reads so and asking
of each would cost a request a pair. When a person has since swapped a track on
the account and the provider still serves the list from before it, the sync
plans as if the account had not changed.

**Measured cost.** Driven on the stand in: a pair of three, one track swapped on
the account, the old three served, and one track added in rekordbox. The sync
wrote its addition; the next sync, read right, brought the person's new track
into rekordbox and put the track they had taken off back on the account. With
nothing changed in rekordbox nothing is written and the edit syncs later. No
track is lost. The same before R-2942, and never seen live.

**Closes when:** the check before the write also asks once more of each pair it
is about to write, a request a written pair, or the version tag tells a stale
read (A297). Ledger only: the removal is made again by hand.

---

## R-2963. A person's edit of an account playlist waits, called an old read, while the paged read lags it and the unpaged read is current

**Found:** at the review of R-2942, #1771, 2026-12-23.

**The mechanism.** Where the paged and unpaged reads differ and the unpaged one
holds the count, it is the listing (U226). For six hours after a pair's sync a
listing unlike what that sync left is asked about once more by an offset
(`listing.start_is_stale`). If reads by offset lag as the paged read does, the
answer is the old list and disagrees, and nothing says which of the two is old.

**Measured cost.** Driven at the review: a pair of three, then a swap, an
addition and a reorder on the account, every paged read old and the unpaged one
right. Each was left out until the lag ended, where before R-2942 each synced,
and the message calls the served list the older one. Nothing is written or lost,
and the retry is named. The one paged lag measured was 13 minutes; whether a read
from offset 1 lags with it is unmeasured.

**Closes when:** A297's readings (#1748) say which read is current after a change.
Ledger only: an edit syncs some minutes later than it could.

---

## R-2964. An old account list as long as its count is still planned from where only its first track was swapped, where the read from its second track is old too, or more than six hours after the pair's last sync

**Closed 2026-12-23, #1781.** For six hours after a pair's sync, `crate sync pair` leaves the pair out where the account list is what that sync left but for its first track (`pair_held.Left.opening_alone`), says it cannot tell an old read from a change made by hand, and names the retry (`docs/restart/r2964.md`). What is left is R-2975.

**Found:** while building R-2942, #1771, 2026-12-23.

**The mechanism.** `listing.start_is_stale` asks one read from offset 1, or
from where a long list first differs, of a listing as long as its count, for a pair synced under `LATELY` ago whose listing
is not what that sync left. Three shapes pass it. A swap of the first track
alone, since every later offset serves the tracks the old list holds too, as
R-2940 records of a short listing. A read from offset 1 as stale as the one from
the start. And a stale read more than six hours after the write, which is not
asked about at all; the longest one measured was two hours.

**Measured cost.** The first driven through the verb on the stand in: a pair of
three whose opening track was swapped in rekordbox, synced, then the old three
served. The next sync took the new opening track out of the rekordbox playlist and
put the old one back; the account kept the new list. The gate shows the change. The
same before R-2942. None was seen live.

**Closes when:** A297's readings (#1748) show that the version tag of a stale read
differs from the playlist's current one, which would tell all three. Without that,
the first closes by holding a pair whose list differs from what its last sync left
in the first track alone, for the same six hours, which also holds a person's own
swap of that one track on the account until then. Earns an issue: a playlist loses
a track nobody removed.

---

## R-2965. A set79 row whose mix name holds a spaced dash is split inside its bracket, so its artist and title are both garbled

**Found:** at sitting 136's run of A277, #1603, 2026-12-23.

**The mechanism.** `setbuilder/set79.py` `named` hands a row's name to `tracklists.played`, which divides it at the first spaced dash. In `Chase the Sun (Makebo Remix - Extended Mix) - Planet Funk & Makebo` that dash sits inside the open bracket, so the row reads as the artist `Extended Mix) - Planet Funk & Makebo` and the title `Chase the Sun (Makebo Remix`.

**Measured cost.** Read live: 2 of 96 neighbours of one anchor, the other being Three 'N One, Reflect (Three 'N One Re - Edit). Neither was found on the account, so each was named on the gate as left out and no wrong track was picked. Driven again on the two names alone, with the same answer.

**Closes when:** a dash inside an open bracket is never the divider, `acquire/brackets.py` telling which are open. Ledger only.

---

## R-2966. export set, the set builder and label playlists read a playlist's tracks without asking whether the read is stale, so right after a change export set says a person took off tracks that are still there

**Found:** at the review of R-2939, #1770, 2026-12-23.

**The mechanism.** The adapter's `playlist_tracks` compares nothing with the declared count, so a
playlist served from before a recent change reads as holding fewer tracks. `export set`
(`src/cratekit/modules/outbound/sets.py`) and the set builder
(`src/cratekit/setbuilder/from_sets.py`) call a track they added and do not see there one a person
took off. `label playlists` (a year or a dated playlist), a collection export and an INBOX batch
plan their adds from the same read. `label heard` read the same way and removed a dated playlist
with tracks it had not seen; R-2939 fixed that one, since it lost tracks. `organize`'s root step
checks a debris playlist against the declared count when it plans, and its recheck before the
removal (`_still_planned` in `src/cratekit/organize/root.py`) does not, so a track put on it between
the gate and the removal is missed when that read is stale.

**Measured cost.** `export set` driven by the reviewer over a stale read: it reported tracks taken
off that were on the playlist, and wrote nothing wrong. The others are read in the code: a track
not served can be sent again, and the client asks the provider to skip one it holds.

**Closes when:** each reads through a listing that says it is stale, as `label heard` does
(`_whole` in `src/cratekit/label/heard.py`), and refuses naming its own retry.

**Closed 2026-12-23, #1783.** Each reads through `src/cratekit/modules/outbound/whole.py`, where `_whole` moved, and refuses a playlist served stale naming its own retry; the debris recheck keeps a playlist that lists short. An INBOX batch was already left by R-2939 (`docs/restart/r2966.md`).

---

## R-2967. label heard removes a dated playlist that holds a track the provider withholds, and names no track it left behind

**Closed 2026-12-23, #1784.** A dated playlist the provider does not list whole has its listed tracks merged and is kept, and the gate and the report say how many it counts and does not list (`docs/restart/r2967.md`).

**Found:** at the second review of R-2939, #1770, 2026-12-23.

**The mechanism.** `label heard` (`src/cratekit/label/heard.py`) merges the tracks the dated playlist
lists into the year and removes the playlist. A track the provider counts and does not list is in
neither, and nothing says so. It read this way before R-2939, whose card leaves a playlist with
tracks truly withheld as it was. A different finding from the one filed beside it on `export set`,
which is about a stale read.

**Measured cost.** Driven over the adapter's listing: a playlist that counts 5 and lists 4 was
removed, the verb ended ok, and the fifth track was not named. How often a dated playlist holds a
withheld track is not measured.

**Closes when:** a dated playlist listed short is kept, or the short count is said at the gate and
in the report (`PlaylistListing.short` is already in hand in `_whole`).

---

## R-2968. An account playlist whose first track alone was replaced, both reads starting stale, is still joined to its current tail and planned from

**Found:** at the review of R-2943, #1772, 2026-12-23.

**The mechanism.** The walk now proves the first answer from its second track, so a
start from before a change is caught wherever it differs but at the first place.
When the window and the unpaged read both serve the old first track, and every
other place stands as it did, no later offset shows it. Beside a right count and
new tracks past the first page, the listing reads as whole. It is the front track of
R-2940 without a withheld one beside it, and of R-2964 past the first page.

**Measured cost.** Driven on the stand in: 150 tracks, the first replaced and one
put on the end, 151 declared, both reads from offset 0 stale. The listing is the old
first track and the current rest, and `crate sync pair` would plan from it: 140 of
20,000 made up histories with both starts stale, the same before R-2943. Not seen
live, and only a read from offset 0 could show it, which is the read served stale.

**Closes when:** a sitting finds another read of the first place that is current
while the listing is stale, as R-2940 waits on. Ledger only until then.

---

## R-2969. The call estimate of a sync pair falls short where a playlist's count is stale and low, and for a left out pair with withheld tracks

**Found:** at the review of R-2943, #1772, 2026-12-23.

**The mechanism.** `pair_calls.unpaged_calls` counts by the tracks declared, and a
read that goes on past a low count takes more. `unread_pairs` is given each left out
playlist's count alone, so the requests a withheld track costs are not in it, and
since R-2943 those grow with the playlist, one for each full page.

**Measured cost.** On made up playlists: 130 tracks at a count of 100 ask 7 calls
with 6 expected (6 and 5 before R-2943), and 543 tracks with 3 withheld ask 21 with
14 expected (15 and 13 before). A `--calls` ceiling named from the estimate may then
stop a run part way, which its continue finishes. The check's own estimate of a
playlist read right at a right count is never short.

**Closes when:** `unread_pairs` is given what the last read of each playlist
withheld. Ledger only: a forecast, and nothing is lost when it is short.

---

## R-2970. More than six hours after a sync, an account playlist's old start is still planned from beside a stale low count, where it carries its own old version tag or both reads are longer than the count

**Found:** at the review of R-2943, #1772, round two, 2026-12-23.

**The mechanism.** The unpaged read of `acquire/listing.py` proves its first answer
by a request from the second track. Two refusals of that proof still leave the
old list planned from, each only beside a count that is stale and low. One: a later
page on another version tag refuses the proof, and the answer is kept whole, since
the later page may be the old one, so an old start as long as the count reads as the
playlist. Two: both reads serve the same old start, longer than the count, and the
two agree. Both are the whole stale list of R-2942 rather than a join, and its
`listing.start_is_stale` holds them for six hours after the pair's last write.

**Measured cost.** Driven through `crate sync pair` on the stand in before R-2942
landed: each took one track off the rekordbox playlist that the account still holds.
With it merged in, both are left out as served stale. The first is the same
as before R-2943, 770 of 9,000 made up histories with a tag per moment. The second
was held before R-2943 where the walk happened to join a tail, 17 of 2,500, while
581 that were planned from are now held. A low count and a stale start were each
measured live, two hours apart, never together.

**Closes when:** a listing that does not match what the pair's last write left is
asked for again however long ago that was, as R-2964 waits on, or the version tag is read live and told
to show the moment. A shorter answer for every refused proof was tried and holds 44
of 2,500 right reads with a withheld track. Ledger only: a playlist served stale
that long after a write was not seen.

---

## R-2971. A dislike the swipe service applies beside a rehearsal that watches the music folders is said to be the rehearsal's own write

**Closed 2026-12-23, #1788.** A watched folder a disliked file left while the rehearsal ran is still refused, as `rehearsal-library-moved`, named beside the live database and saying to plan again, where the removal's own record names the file; any other movement is still the defect (`docs/restart/r2971.md`). A genre or energy written at an Approve, and a row that left before the rehearsal began, are R-2987.

**Found:** at the review of #1780, R-2961, 2026-12-23.

**The mechanism.** `rehearsal.assert_untouched` refuses a live folder that moved
as `internal-error`, saying a rehearsal changed it. `rehearsal_verbs.rehearse`
is given the music folders by the verbs that ask through
`rehearsal_ask.music_folders`, `crate metadata mytags-vocals` and `crate repair
numbers` among them. With `swipe.auto_apply` on, the service applies a phone's
dislike by moving the track's file to the volume's Trash, so a watched folder
moves with nothing done by the rehearsal.

**Measured cost.** Driven at the review on a disposable library, the real
service applying a dislike beside `rehearsal_verbs.rehearse` with a made up verb
and one watched folder: "a rehearsal changed the live folder, which rehearsal
code must never touch; this is a defect, report it; the live database moved
while the rehearsal ran too". The person is told something false and rehearses
again. Nothing is written or lost beyond the dislike itself. No shipped verb was
driven over it, and how often it happens on the Mac is unmeasured.

R-2911, closed by #1780, was this false alarm over the answers store; R-2755 is
another gap of the same engine.

**Closes when:** a watched folder that moved together with the live database is
still refused, in words that do not claim the rehearsal moved it, and one that
moved alone keeps the defect. It meets the board bar by (b), something false is
said.

---

## R-2972. A rehearsal that fails for a reason of its own while the library or the answers store moves is refused for the move alone, and the reason is not said

**Found:** at the review of #1780, R-2961, 2026-12-23.

**The mechanism.** Both rehearsal homes prove the live library unmoved before
they say why a rehearsal failed, and that refusal is raised in its place. The
order is right for a rehearsal that wrote something live. Since U1209 and #1780
the refusal can be another process's doing, and its message and detail do not
carry the failure underneath.

**Measured cost.** Driven at the review: `crate inbox analyzed --rehearse` with
a phone's deal beside it and the clear made to fail on the copy ended
`rehearsal-library-moved`, plan again, with the fault in neither the message nor
the detail. The person rehearses once more and reads it then. Nothing is
written or lost.

**Closes when:** the refusal for a library that moved names the failure it
stands in front of. Ledger only: it costs one more rehearsal.

**Amended 2026-12-23, at the review of #1818, R-3000.** The same order stands in
front of a state file the rehearsal's own body wrote: driven with such a write
planted in `repair numbers --rehearse` and a `tag set` beside it, the refusal
is `rehearsal-library-moved` and names no state file, where before R-3000 the
music folder was called the defect. No shipped body writes one, and a move of
the live database already hid it.

---

## R-2973. A backup acknowledgment another process mints beside a rehearsal, with no answer from a phone, is still said to be the rehearsal's own write

**Found:** at the review of #1780, R-2961, 2026-12-23.

**The mechanism.** `rehearsal_scoped.assert_state_untouched` names the live
library state a rehearsal changed. The backup acknowledgment is one file of it,
and other processes write it: the swipe service before a phone's landing
approval (`swipe/landing.py`, `_approve`), the menu bar app and a session at a
terminal. #1780 says it moved, and never that the rehearsal wrote it, only
where the phones' answers store moved too, since the service mints it before it
applies answers. Alone it keeps the refusal it had, because the witness of a file that
lets a live write through is not loosened by a card about the answers store.

**Measured cost.** Driven at the review on disposable libraries, through the
real service and both homes: a phone's `POST /land` over a landing that had
changed since the phone read it was answered `landing-stale`, and the rehearsal
beside it ended `internal-error`, "a rehearsal changed the live
library state (local/backup_ack.json), which rehearsal code must never touch;
this is a defect, report it". The person is told something false and rehearses
again; nothing is written or lost. A run of the service's own still under way when the rehearsal ends says
the same, since it mints first and writes the store last, driven with its timing
held. A landing approval that goes on to write is said as the live database
moving instead. How often any of them meets a rehearsal on the Mac is unmeasured.

**Closes when:** an acknowledgment that moved alone is still refused, in words
that do not claim the rehearsal wrote it. It meets the board bar by (b),
something false is said.

**Closed 2026-12-23, #1789.** An acknowledgment that moved is still refused, as `rehearsal-library-moved`, saying it moved while the rehearsal ran, to plan again, and to report it if nothing else was minting one; one the rehearsal minted itself is still the defect (`docs/restart/r2973.md`).

---

## R-2974. label prune, export prune and organize's debris plan read a playlist served stale without saying so, so a prune's gate counts a track still there as already off

**Closed 2026-12-23, #1793.** Both read through `src/cratekit/modules/outbound/whole.py`: the prunes refuse before the gate naming their own retry, and organize leaves that debris row said as served stale (`docs/restart/r2974.md`). The debris half was driven first and did say it. A stale read as long as its count is the residual that unit filed: there the removal's own read is stale too, so "nothing is lost" below holds only for a short one.

**Found:** at the build of R-2966, #1783, 2026-12-23.

**The mechanism.** `_step` in `src/cratekit/modules/outbound/prune.py`, which `label prune` and
`export prune` plan through, reads `track_names` and `playlist_tracks` and never asks whether the
read is stale, so right after a change a track it should take off and was not served reads as already
off. `downloaded` in `src/cratekit/organize/root.py` reads a label folder's downloaded playlists the
same way, so a debris playlist can be left as holding tracks "in no downloaded playlist" that are in
one.

**Measured cost.** The prune was driven over a playlist declaring 58 and serving 8, two tracks to take
off: the one served was planned to come off and the other, still there, read as already off. Nothing
is lost, since the removal reads the positions again and refuses a stale read before it sends or
records anything. The debris half was read in the code, not driven; that playlist is kept.

R-2788 is the same line said of a track truly withheld, for `export set --prune`.

**Closes when:** both read through `src/cratekit/modules/outbound/whole.py`, the prune naming its own
retry and organize leaving that debris row said as served stale. It earns an issue because a gate
says something false.

---

## R-2975. An old account list is still planned from where the read asked past its first track is as old, where a track is withheld since beside a swapped first one, or more than six hours after the pair's last sync

**Found:** while building R-2964, #1781, 2026-12-23.

**The mechanism.** R-2964 holds a pair for six hours after its sync where the
listing is what that sync left but for its first track. What still
passes: where more than the first track differs, `listing.start_is_stale` asks one
read from offset 1 or later, and one as old as the read from the start agrees with
it. Where a track that sync left is withheld since, the old list is one short, so it
is not that sync's list but for its first track. A track the account lists twice is
recorded once, so an opening track listed again further on is not looked for there,
and a repeat before a change past the first page is taken for the change. And past `LATELY` nothing is asked or held; the longest
old read measured was two hours. No version tag is compared, since A297 (#1748)
closed at Sitting 136 with none recorded.

**Measured cost.** Driven at the review on the stand in: with a track withheld since,
the old first track came back into rekordbox beside the new one, and the next sync
put it back on the account. With the opening track, or a track before the change,
listed twice, the next sync undid the last one on the rekordbox side and the account
kept it. The other two were not driven and would do the same. The gate shows each change.
None was seen live.

**What the hold costs instead.** Driven: a person's own swap of the first track
on the account within six hours of a sync waits until they are over, and so does
a first track the service relinked, and a pair of one track whose own write to the
account landed and could not be read back, so was not recorded. Sitting 136 saw one
track asked for under one id and served under another, though not whether it was a
first one. The message says when the wait ends.

**Closes when:** a sitting's readings show whether an old read carries another version
tag than the playlist's current one. If it does, comparing the tags tells both,
and lets a person's own swap of the first track sync at once. Ledger only until
then: nothing in the container can settle it.

---

## R-2976. A one word account playlist name that starts with a dash cannot be given to sync land --only

**Found:** at the review of #1686, U1184, 2026-12-23.

**The mechanism.** `crate sync land --only=-Minus` hands its `sync all` step the two words `--only` and `-Minus`, which argparse reads as an option, so the step ends at status 2 and the pass stops saying the step's answer is unknown. A name with a space in it is read as a value and lands. `crate intake playlist --as-pass` runs the same pass, so it stops the same way.

**Measured cost.** Driven by the round two review: nothing is queued, and the playlist's URL or id works.

**Closes when:** the step and every way on a pass prints write `--only=NAME` for a name that starts with a dash. Ledger only.

---

## R-2977. intake set --job drives a job crate intake playlist queued

**Found:** at the build of #1686, U1184, 2026-12-23.

**The mechanism.** The two verbs share one worker. `crate intake playlist --job` now refuses another intake verb's job by name (R-2857), and `intake_set` in `src/cratekit/intake/cli.py` still hands any intake job to `_resume` with no such check, so `crate intake set --job PLAYLISTJOB` drives the playlist's job.

**Measured cost.** Read in the source, not driven. The job is driven as its own source, so its result is the one its own verb gives; only the verb recorded on the run differs. No person was found typing it.

**Closes when:** `intake set --job` takes the same check, `_own_job_or_refuse`, naming the verb it is told to compare. Ledger only.

---

## R-2978. A playlist typed both before and twice after --as-pass, or after --job, ends at the parser's usage error

**Found:** at the review of #1686, U1184, 2026-12-23.

**The mechanism.** `crate intake playlist REF --as-pass SECOND` is refused by name, since the flag reads one word after it. `REF --as-pass SECOND THIRD` and `REF --job JOB SECOND` leave a word no argument takes once the first positional is read, so argparse ends at status 2 with `unrecognized arguments`.

**Measured cost.** Driven by the round two review: nothing is queued. The words say what was not read and not what to run instead.

**Closes when:** the verb parses its positionals after its options (`parse_intermixed_args`), for this verb alone or the whole tree. Ledger only.

---

## R-2979. label prune and export prune read a stale playlist as long as its count as whole, so an approved prune records a track still on it as taken off and never plans it again

**Closed 2026-12-23, #1801.** Both prunes ask once more from past the start before they call a track already off, and the removal's own first reading is asked the same way when a track it was asked for is missing from it; a stale answer refuses with nothing sent or recorded (`docs/restart/r2979.md`).

**Found:** at the review of #1793, R-2974, 2026-12-23.

**The mechanism.** R-2974 made both prunes refuse a playlist served stale, judged by
`listing.read_is_stale`, which asks again only where a listing is short of its count. After a
change that adds as many tracks as it removes, the old tracks are as many as the new count, so the
listing reads as whole. A track to take off that is missing from it is planned as already off, and
the removal's own read, stale the same way, vouches for it. This is the shape R-2942 closed for
`crate sync pair` alone; R-2964 and R-2970 are what is left of it there, never of a prune.

**Measured cost.** Driven through both acts of `label prune` on the adapter over a fake provider,
two tracks swapped and four declared: the gate said two tracks were already off, the approval ended
clean, both stayed on the playlist, and the record moved them to pruned, so the next prune planned
nothing. The branch and its base do the same. The provider serving this state was set on the fake,
never seen live.

**Closes when:** a prune about to call a track already off asks once more from past the start
(`listing.start_is_stale`) and refuses a stale answer, a plan with nothing already off asking
nothing more. It earns an issue because the record then says a removal that never happened.

---

## R-2980. crate organize --report in text counts the rows the root step leaves and gives no reason for any, so a debris row left over a stale read is not said there

**Found:** at the review of #1793, R-2974, 2026-12-23.

**The mechanism.** The text report of `crate organize --only root --report` prints "leave 1, each
with its reason" and no reason. The gate's screen and the JSON carry each row's sentence, a stale
read's included.

**Measured cost.** Driven at the review over a debris playlist beside a stale one: the text report
does not say why the row was left. Every left row of the step has read this way since before R-2974.

**Closes when:** the text report prints each left row's reason, or stops saying it does. Ledger
only: nothing is removed, and the gate says it.

---

## R-2981. A track an unconfirmed add did land is found on the playlist by the rerun and never recorded as one the verb added, so a prune leaves it

**Found:** while building R-2941, #1794, 2026-12-23.

**The mechanism.** An unconfirmed track is recorded neither as added nor as refused.
The rerun reads it on the playlist and has nothing to add, and nothing says who put
it there, so `export set` and `export playlist` leave it unrecorded, as they leave
one a person added by hand.

**Measured cost.** Driven through `export set` on the stand in: the rerun writes
nothing, the set holds all three tracks and its record names two. A later
`--prune` never takes the third off; it is named as left, to be taken off by hand.
Before R-2941 the same track was recorded as refused, with the same end.

**Closes when:** the ledger keeps what an add left unconfirmed, and the next read of
that playlist that shows it records it as the verb's own. Ledger only.

---

## R-2982. An add whose read back fails, rather than being served stale, still drops the tracks the provider's answer named

**Found:** round one's review of R-2941, #1794, 2026-12-23.

**The mechanism.** `TidalAccount.add_tracks` reads the playlist back when an answer
left a track out. A read back that raises, a connection lost or a budget spent, ends
the call, and with it what the answers had named, which no caller then records.

**Measured cost.** Driven by the reviewer through `export set` on the stand in: three
asked, two landed and named, the third not addable, the read back refused by a
connection error. The verb says no track was added and its ledger holds nothing. The
rerun records the third refused and never records the other two as added, so a prune
leaves them. By reading, not driven: `sync pair` stops there with no snapshot moved
and nothing kept of what the write left, so a new sync would trust a list from before it.

**Closes when:** a read back that fails leaves what the answers named landed and the
rest unconfirmed, still raising a stop the caller must see, driven through
`export set` and `sync pair`.

**Closed 2026-12-23, #1802.** The tracks the answers named are recorded and the rest left unconfirmed before the read back's own failure is raised, by every verb that adds; a pair keeps its links, what its write left and the order it owes, and no snapshot (`adds.add`, `docs/restart/r2982.md`).

---

## R-2983. A track an unconfirmed add did land, taken off by a person before the next sync of its pair, is put back on both sides

**Found:** round two's review of R-2941, #1794, 2026-12-23.

**The mechanism.** A pair left pending records no snapshot, so the next sync reads an
unconfirmed track as added since the last one, on whichever side still holds it. A
person's removal from the other side has no time the merge knows, and an addition
beside a removal of unknown time is kept (U202).

**Measured cost.** Driven by the reviewer on the stand in, with and without an order
owed: the track landed with no name, then was taken out of rekordbox, or off the
account, before the next sync, which put it back. The person takes it off once more.
It was so before R-2941. A removal made after the next sync is kept.

**Closes when:** the pair keeps its unconfirmed tracks beside what the write left, and
the next plan reads one missing from a side as taken off there where it is known to
have landed. Ledger only: it needs a lost answer, a stale read and an edit in minutes.

---

## R-2984. An add the provider lands and does not name is still called refused when both the count and the tracks it reads back are from before the add

**Found:** while building R-2941, #1794, 2026-12-23.

**The mechanism.** A read back is judged by its length against its declared count,
by whether it holds what the answers named, and by whether it still holds a track
this run took off just before. When nothing was named, nothing taken off, and the
count is as old as the tracks, all three say the read back is right, so each asked
track reads as refused.

**Measured cost.** Driven on the stand in: eight tracks held, one added and landed
with nothing named, eight declared and the old eight served. The add answers it
refused, so a set or a label year records it as one never to ask for again, though
it is on the playlist. Never seen live. It needs a lost answer beside a count that
has not moved; one named track in the same call is enough to show the staleness.

**Closes when:** a read back after an add that named nothing is asked once more from
one track past its start, as `listing.start_is_stale` asks for a pair. Ledger only:
both faults must fall on the same call. Beside R-2964, the same old list as long as
its count.

---

## R-2985. A second write of one process to a playlist with an unconfirmed track goes on from a list that may lack it

**Found:** round one's review of R-2941, #1794, 2026-12-23.

**The mechanism.** After a stale read back the adapter goes on from what it knows
landed, so the later requests of one export are not refused over its own adds. A
track that landed with no name is not in that list, and a later `sync pair` in the
same process records what the adapter remembers as the account's side.

**Measured cost.** Driven on the stand in, two syncs on one adapter: the pair left
pending, then a fourth track added. The snapshot lacks the third track, and that
track taken off on the account is put back. No producer: a command is a process, and
neither `sync land` nor the phone's service applies the pair write twice in one.

**Closes when:** `sync pair` records its account side from a reading made in its own
run, or a process is found that writes one playlist twice. Ledger only.

---

## R-2986. The account mirror records what a playlist agreed on without a track its add left unconfirmed, so the product's own add later reads as a person's

**Closed 2026-12-23, #1803.** The ledger keeps an unconfirmed add beside `agreed`, with when it was asked for; one the account lists is read as agreed and one it does not is asked for again (`mirror_edits.agreed_with`, `docs/restart/r2986.md`).

**Found:** round one's review of R-2941, #1794, 2026-12-23.

**The mechanism.** `mirror.apply` hands `ledger.record_mirror_agreed` the tracks known
to have landed and nothing about the rest. The next plan reads the account against
that record, and a track the product put there which the record lacks is one a person
put there on the account. It was so before R-2941, which called the track refused.

**Measured cost.** Driven by the reviewer on the stand in: a row moved to another
genre in rekordbox, its add landed with no name and the read back stale, the row then
unfiled in rekordbox. The next `crate organize` plans a move, says the person put it
there on the account, writes the genre back and refiles the track. Filed elsewhere
instead, rekordbox wins and the step still says so.

**Closes when:** the agreed record keeps an unconfirmed track apart, so the next plan
that finds it on the account reads it as the product's, driven through organize.

---

## R-2987. A watched folder another process moved with no dislike's record naming the file is still said to be the rehearsal's own write

**Closed 2026-12-23, #1805.** A swipe pass notes each file it rewrites or trashes as it stood just before and just after, in the write's own session record, and a watched folder those notes account for in full is refused as `rehearsal-library-moved`, saying to plan again (`docs/restart/r2987.md`). That covers a genre, an energy and the file of a dislike whose row left before the rehearsal began; any other movement is still the defect. A file another verb writes or a person moves is R-3000.

**Found:** building #1788, R-2971, 2026-12-23.

**The mechanism.** `rehearsal.assert_untouched` tells a folder another process
moved from one the rehearsal moved by a `swipe apply` removal recorded
while the rehearsal ran, which names the file that is gone. Four movements
beside a rehearsal have no such record: a genre or an energy band chosen on the
phone and written at an Approve, which rewrites the file under another
workflow; the file of a dislike whose row left before the rehearsal began, by
seconds or in a pass that stopped; a file another verb moves; and a file moved
by hand. Nothing kept there separates them from a rehearsal that wrote the live
folder itself, so each is refused as the defect, as before R-2971.

**Measured cost.** On a disposable library, a genre chosen on the phone and
applied beside a witness of the music folder: "a rehearsal changed the live
folder, which rehearsal code must never touch; this is a defect, report it; the
live database moved while the rehearsal ran too". A witness taken inside the
service's own pass, once the row had left and before its file did, said the
same. Nothing is lost; the person is told something false and rehearses again.
The other two were not driven, and how often any happens on the Mac is
unmeasured.

**Closes when:** the genre and energy writes of a swipe pass vouch for the files
they name as its removals do, and a pass that finishes an earlier removal does
too, a rehearsal's own live write still refused as the defect. On the board
bar: the product says something false.

---

## R-2988. A prune still records a track as taken off where it is the playlist's first and the old list differs in that track alone, or where the read from past the start is as old

**Found:** while building R-2979, #1801, 2026-12-23.

**The mechanism.** Before a prune calls a track already off, the adapter asks for the playlist from
its second track on and refuses where the answer is not the rest of the list. Where the old list and
the playlist differ in the first track alone, every later place agrees, as R-2975 records of
`crate sync pair`; and a second read as old as the first agrees with it too. A track withheld as well
makes the list short, which is judged as before.

**Measured cost.** The first driven through both acts of `label prune` over a stand in for the
provider, at the review: a year of three whose first track was swapped for the one to take off, the
old three served. The prune ended clean and recorded it as pruned, and it stayed on. The product adds
to the end of a playlist, so the track is first only where a person moved it there or the playlist
holds one track. Never seen live.

**Closes when:** a live reading shows something other than its tracks tells a stale read, such as the
version tag. A refusal here would hold every track a person truly took off. Ledger only: it closes at
an attended sitting alone.

---

## R-2989. A prune about to call a track already off says a playlist whose first item is a video was served stale, every time

**Found:** at the review of #1801, R-2979, 2026-12-23.

**The mechanism.** The read from past the start compares places in the track listing. Were a video to
hold a place there and be left out of the page, as a withheld track is, one at the very start moves
every later place, so the answer never matches.

**Measured cost.** Driven at the review on the adapter over a stand in where a video holds a place:
the plan says to wait a few minutes each time. Whether Tidal's track listing gives a video a place is
unmeasured. The removal already refuses any playlist holding a video, so nothing that worked stops.

**Amended 2026-12-23, #1807.** R-2991 asks the same question in readers no removal guarded, so nothing
that worked stops is no longer so. Driven at its review on the same stand in: `label heard` over such a
dated playlist or year refuses every time, a debris copy is left, and the mirror leaves a playlist a
person took a track off, each of which went through before. Still nothing is lost, and still unmeasured
on Tidal.

**Amended 2026-12-23, #1823.** Not only a first item. Driven at the review of R-3007 on the same stand in: a
whole list over a hundred long with a video at its twentieth place is called stale where it is doubted, since
the second hundred is asked by the list's own places. One short of its count is read on whatever its videos.

**Closes when:** a playlist declaring a video is not asked, or is refused as the removal refuses it.
Ledger only.

---

## R-2990. A removal planned on an old list that holds every asked track at other places takes the wrong tracks off, where the old list carries the playlist's current version tag

**Closed 2026-12-23, #1806.** Every removal asks for the playlist from its second track on before it sends a place, whether or not an asked track is missing, of the unpaged read its places come from; a stale answer refuses as `read-stale` with nothing sent or recorded (`docs/restart/r2990.md`). A swap of the first track alone still shows on no later read.

**Found:** at the review of #1801, R-2979, 2026-12-23.

**The mechanism.** `remove_tracks` in `src/cratekit/modules/outbound/tidal_account.py` sends places,
read once. R-2979 asks from past the start only where an asked track is missing from that reading. An
old list as long as the count that holds them all, at other places, is asked nothing more, and its
places are sent.

**Measured cost.** Driven at the review through both acts of `label prune` over a stand in for the
provider: a year of four, the old four holding both tracks to take off at its first two places. Two
other tracks came off, and the read back refused as `read-back-differs`, saying to check by hand. With
the old list carrying its own old tag the provider refuses the removal and nothing is lost. Which tag
a stale read carries was never measured live. The same before R-2979.

**Closes when:** every removal asks from past the start before it sends places, one request more for
each, or a live reading shows a stale read never carries the current tag. It earns an issue because
tracks nobody named leave a playlist.

---

## R-2991. label heard, label playlists, export set and the other readers of an account playlist still take an old list as long as its count as whole, so label heard can remove a dated playlist holding a track it never saw

**Closed 2026-12-23, #1807.** `label heard` asks once more before it removes a dated playlist, `organize` before it removes a debris playlist, and `export set`, the set builder and the mirror's edits before they say a person took a track off (`docs/restart/r2991.md`). `label playlists`, dated playlists and a collection export only add, and ask what they asked. What is left is a residual of that card.

**Found:** while building R-2979, #1801, 2026-12-23.

**The mechanism.** `src/cratekit/modules/outbound/whole.py` refuses a playlist served stale, and for
every reader but the two prunes that is judged only where the list is short of its count. After a
change that adds as many tracks as it takes off, the old list is as long as the new count. R-2979 asks
once more where a prune would call a track off, and in the adapter's removal; `label heard`, the year
and dated playlists of `label playlists`, `export set`, a collection export, the set builder and
`organize`'s debris step ask nothing.

**Measured cost.** Driven through both acts of `label heard` on the adapter over a stand in for the
provider: a dated playlist of four with one track taken off and one put on by hand, the old four
served. The plan said every release on it was heard, and the approval removed the playlist with the
track put on by hand still on it. The others were read in the code: `export set` says a person took
off a track that is there, and an add can be sent again, which the client skips. The provider serving
this state was set on the stand in, never seen live.

**Closes when:** `label heard` asks from past the start before it removes a dated playlist, and each
reader that says a track was taken off does the same before it says so (`playlist_listing`'s
`leaving`). It earns an issue because a playlist leaves the account with a track nobody was shown.

---

## R-2992. A mirror add that landed before a later write of the same folder failed is read next as a person's

**Closed 2026-12-23, #1810.** Each track is recorded as asked for before its add is sent, by that ask's own time, and read as the unconfirmed ones are (`mirror.apply`, `docs/restart/r2992.md`).

**Found:** at round one of the review of R-2986, #1803, 2026-12-23.

**The mechanism.** `mirror.apply` records what each playlist agreed on once every
write of the folder landed. An add that landed on one playlist, followed by a
write to the next that raises, is in no snapshot; and an add whose request landed
and whose call then raised is recorded nowhere. R-2986 records only the adds that
answered and were left unconfirmed.

**Measured cost.** Driven by the reviewer on the stand in, the same on `main`: the
row is then unfiled in rekordbox, and the next `crate organize` plans "put in on the
account", writes the genre back and refiles the track, an edit nobody made. The
raise came from a patched fake, not from the shipped adapter. A track asked for hours
ago and lost, then asked again and landed before such a stop, keeps the older ask's
time and reads the same.

**Closes when:** each track the mirror asks for is recorded as asked for before its
add is sent, or as it lands, and read as the unconfirmed ones are, driven through
organize with a raise on the folder's next playlist and with one after a landed add.
It earns an issue, since the product then writes the library for an edit it made itself.

---

## R-2993. A whole listing from before the mirror took a track off reads that track as a person's add, and files it back

**Found:** at round two of the review of R-2986, #1803, 2026-12-23.

**The mechanism.** The mirror's removal leaves the track out of the snapshot. A later
listing from before that removal, as long as its count, is not told stale by
`listing.read_is_stale`, so the track it still shows is on the account and in no
snapshot. The pairs hold a listing to what their last write left (R-2942); the mirror
does not.

**Measured cost.** Driven by the reviewer on the stand in with the old listing
simulated: the next organize plans "put in on the account" and files the row back. A
confirmed add the mirror removed does the same on `main` before this. The provider
serving such a list after a mirror removal was not driven.

**Closes when:** a removal by the mirror is remembered with its time, and a track
listed again with an added time before it is not read as an edit. Ledger only.

**Amended 2026-12-23, #1822 (R-3004).** The same old list also drops the mirror's word on
a removal whose own call raised after it landed. Driven by the reviewer over the shipped
adapter's reads and removal on a stand in provider: the next organize meets the list from
before, its removal is refused with nothing sent, and the folder's snapshot takes the
track as still there. Once the provider catches up, a row filed back is read as taken off
by a person. After a stop on a later write, what came off is out of the snapshot at once,
so the old list can read it as put there one run sooner than before; not driven.

---

## R-2994. On a mirrored playlist that always lists short, an unconfirmed add is never forgotten, so a person's later add with no time is read as the mirror's

**Found:** at round one of the review of R-2986, #1803, 2026-12-23.

**The mechanism.** `PlaylistPlan.unlisted` holds an unconfirmed add while the listing
is short, since a short listing may be leaving it out, and a track the provider counts
and never lists keeps the playlist short for good. The six hours after which a whole
listing forgets it never apply. Near it: on any playlist, a person who puts the track
there within an hour of an ask that never landed is read as the mirror.

**Measured cost.** Driven by the reviewer on the stand in: asked for thirty days before,
rekordbox no longer files it, one other track hidden, and a person's add of it with no
added time is taken off again with nothing said. With a time, the hour's rule tells it
apart. No provider was driven that gives no time. Amended by R-2992, #1810: an add that
raised with nothing sent leaves the word too, so the hour's case above no longer needs
an unconfirmed add, only one that failed.

**Closes when:** an ask older than the window needs a known added time to be read as the
mirror's. Ledger only.

---

## R-2995. A sync pair run continued over a list from before its own write, as long as its count, takes a right track off both sides, since the check never reads what the write left

**Found:** round one's review of R-2982, #1802, 2026-12-23.

**The mechanism.** A stopped write keeps on its pair what it left on the account
(`PairStore.leave`), and a new plan holds a listing to it. The check a continue makes before
it writes, `_as_planned` and `_beyond` in `src/cratekit/sync/pair_check.py`, takes a listing
the plan itself read as the playlist not yet written, and never looks at that record.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-2982. One track off
and two on, one of the two not addable, the read back lost: the account held t2 and t3 and
the pair kept that. Continued while the provider served t1 and t2 under a count of two, the
run took t1 off by position, which was t2, and stopped saying the read back differed. The
next sync took row 2 out of the rekordbox playlist. A park on the call ceiling prints that
continue command, so a person may give it within minutes. The old list as long as its count
was set on the fake; R-2942 and R-2979 say that state was not seen live.

**Closes when:** a continue whose listing is not what the pair's own stopped write left asks
again or refuses, as a new plan does, driven through `sync pair`. An issue: a right track
can leave both sides.

**Closed 2026-12-23, #1811.** The check before the write holds a listing to what the pair's stopped write left, or its order began from, by its tracks and for six hours: an old one is asked about once more and stops on a wait and a continue, and one whose first track alone differs refuses naming a new run (`_left_there` in `src/cratekit/sync/pair_check.py`, `docs/restart/r2995.md`).

---

## R-2996. An account write whose add request fails after a removal or an earlier request landed keeps nothing of it, so a sync pair can take a right track off both sides

**Closed 2026-12-23, #1812.** What a write of several requests landed before one raised, a removal, part of a removal or part of an add, is left on the pair with the rest not known and no snapshot, and the request's own failure is raised, so a new plan and a continue (R-2995) both hold a list to it (`docs/restart/r2996.md`).

**Found:** at the build of R-2982, #1802, 2026-12-23, and widened by its review.

**The mechanism.** `_write_account` keeps what a write left only when some track of the add
is `unconfirmed`. A request that itself raises leaves none, so the pair keeps nothing: not a
removal that landed just before it, and not what an earlier request of the same add landed,
a request carrying `ADD_CHUNK` tracks. R-2982 covers only the read back that fails after
the last request. The callers other than `sync pair` ask for one request's worth at a time.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-2982. One track off
and one on at the shipped request size: the removal landed, the add request landed and
raised, and the pair kept no record. The provider then served the list from before the
write, as long as its count: a fresh sync and a continue each took a right track off the
account, and the sync after took its row out of the rekordbox playlist. The same with an
add of several requests whose second failed. Through `adds.add`, 150 asked: 100 landed and
none were kept. The old list as long as its count was set on the fake; R-2942 and R-2979
say that state was not seen live.

**Closes when:** whatever a pair's write is known to have landed before any request of it
raised, removals included, is left on the pair, driven through `sync pair`. An issue:
tracks can leave both sides.

---

## R-2997. An add whose read back listed the playlist and then failed asking whether it is stale calls a track it showed not known

**Found:** round one's review of R-2982, #1802, 2026-12-23.

**The mechanism.** `_added_read_back` lists the playlist and, where it is short of its count,
asks past its end. When that question raises, `add_tracks` leaves every asked track no
answer named unconfirmed, one the listing did show included.

**Measured cost.** Driven through the adapter on fakes: a hidden track keeps the listing under
its count, a track lands unnamed and is listed, and the question loses its connection. The
track is unconfirmed, so it is never recorded as the product's own, which is R-2981's cost.
Nothing is lost or added twice.

**Closes when:** a track the listing showed counts as landed there too. Ledger only: it needs
an unnamed track, a withheld one and a failure on the last request together.

---

## R-2998. An old list as long as its count still vouches for a debris playlist's tracks, lets the mirror retire or misname an INBOX batch, and has `sync removed` and the set proof say a person took a track off

**Closed 2026-12-23, #1817.** Each asks once more as written below, and a read `sync removed` holds that lacks a recorded track is used only where that one was asked about (`docs/restart/r2998.md`). An old list that lacks nothing recorded, and one ending in a withheld track, are residuals of that card.

**Found:** while building R-2991, #1807, 2026-12-23, and at its review.

**The mechanism.** After a change that adds as many tracks as it takes off, the provider can serve the
old list, which reads as whole. R-2991 asks once more where `label heard` or `organize`'s debris step
would remove a playlist on its own list, and where `export set`, the set builder and the mirror's edits
say a person took a track off. These still ask nothing:

- The debris step takes a track as filed from the downloaded playlists of its label's folder
  (`_LabelFolders.downloaded` in `src/cratekit/organize/root.py`). Asking costs a request for each of
  them, read before it is known whether anything goes.
- The mirror's read of a batch that left INBOX (`_read_left_behind` in
  `src/cratekit/organize/account_mirror.py`): one whose old list is what the last run agreed is retired,
  and one whose old list is not is said to have been edited by a person.
- `sync removed`, and the set proof (`src/cratekit/export/set_proof.py`), which read through
  `intake.cli.list_playlist_readable` with no doubt given.

**Measured cost.** Each driven at the review over a stand in for the provider. The year playlist lost a
track and the old one was served: the debris copy holding that track was removed. A batch of two with one
track swapped by hand, the old two served: its playlist was removed with the track put on by hand, and
the other way round the step said one track was put in and one taken off, neither made, and told the
person to delete the playlist. `sync removed` offered a track still on its playlist. The set proof said a
track was taken off the playlist since it was made, and `export archive` recorded the set as taken though
the library lacks that track. The provider serving this state was never seen live.

**Closes when:** each asks once more from past the start before it relies on the list: the folder's
playlists once every track of a debris copy reads as filed; the batch with `leaving` its agreed tracks
and `removes` where every track listed is agreed, from `account_mirror.py` alone; and the last two where
a recorded track is missing, for which `list_playlist_readable` must read `doubt` without `current`,
which it does not today. It earns an issue because a playlist can leave the account with a track nobody
was shown.

R-2944 names the same reader, for a listing that failed and then answered, and is another finding.

---

## R-2999. A removal asked to take off what an old list holds first takes off whatever track stands first now, where the two differ in that track alone

**Found:** while building R-2990, #1806, 2026-12-23.

**The mechanism.** Before a removal sends places, `unpaged_start_is_stale` asks for the playlist from
its second track on and refuses where the answer is not the rest of the list. Where the old list and
the playlist differ in the first track alone, or each holds one track, every later place agrees, so
the first place is sent. It is the shape R-2988 records of a prune calling a track off, with a
removal's cost. A read from past the start as old as the first is the same.

**Measured cost.** Driven on the adapter over a stand in for the provider, the old list carrying the
current version tag: three tracks with the first swapped, and one track swapped for another. The
other track came off, and the read back refused as `read-back-differs`, saying to check by hand. The
product adds to the end of a playlist, so the first track is another one only where a person moved
it there or the playlist holds one track. With the old list's own tag the provider refuses it and
nothing is lost. Never seen live.

**Closes when:** as R-2988, a live reading shows which tag a stale read carries, or something else
that tells one. Ledger only: it closes at an attended sitting alone.

---

## R-3000. A music file another verb writes, or a person moves by hand, beside a rehearsal that watches its folder is still said to be the rehearsal's own write

**Closed 2026-12-23, #1818.** `tag set`, `mirror-edits`, `tag peak`, `intake unland`, `tag rows`, `tag suggest` and `analyze adopt` note each music file they write in their own session record, and a watched folder those notes account for in full is refused as `rehearsal-library-moved`, saying to plan again (`docs/restart/r3000.md`). The verbs left are R-3013. A file a person moves by hand has no note and stays the defect.

**Found:** building #1805, R-2987, 2026-12-23.

**The mechanism.** What R-2987 left out of its scope. `rehearsal.assert_untouched` tells a folder a swipe pass
moved from one the rehearsal moved by the notes the pass keeps in its session
records, each file as it was and as it left it. Only `crate swipe apply` keeps
them. Any other verb that writes a music file's tags or moves the file, run
while a rehearsal watches the folder, and a file a person moves or renames in
the Finder, leave no such note, so the folder is refused as the defect, as
before R-2971.

**Measured cost.** On a disposable library, `crate tag set` giving one track
another genre beside a witness of the music folder: "a rehearsal changed the
live folder, which rehearsal code must never touch; this is a defect, report
it". Nothing is lost; the person is told something false and rehearses again. A
move by hand reads the same, driven as a file taken away. How often either
happens on the Mac is unmeasured, and a person or a session running two verbs
at once is what it takes.

**Closes when:** a verb that writes or moves music files notes them as the
swipe pass does, through the same hook in its writer, and the check reads its
notes; a move by hand may stay the defect, since nothing records it. It meets
the board bar by (b), something false is said of what happened.

---

## R-3001. A file a swipe pass writes in a folder a rehearsal does not watch, the database unmoved, is still said to be the rehearsal's own write of the library state

**Closed 2026-12-23, #1819.** The state files a hand mark rewrites are noted in the session record as its music files are, beside what its snapshot held and the captures its close pruned, and a rehearsal that lists the library state refuses what such a record accounts for as `rehearsal-library-moved`, saying to plan again (`docs/restart/r3001.md`). A pass the rehearsal meets part way is R-3014, and a stopped dislike's tombstone R-3015.

**Found:** at the review of #1805, R-2987, 2026-12-23.

**The mechanism.** A rehearsal that lists the library state,
`rehearsal_scoped.assert_state_untouched`, refuses any file of it that changed
as the defect, the phones' answers store and the backup acknowledgment apart. A
swipe pass writes others: its session record, the snapshot it takes, the tag
write log. Where the pass moved the database, or a folder the rehearsal
watches, that is said first and truthfully. Where it wrote a hand mark alone,
so the database is as it was, on a file in a folder the rehearsal does not
watch, only the state is left to speak.

**Measured cost.** Driven at the review on a disposable library, `crate tag set
--rehearse` on a row in one folder beside a hand mark the swipe pass wrote on a
row in another: `internal-error`, "a rehearsal changed the live library state",
naming the session's record. The base says the same. Nothing is lost; the
person is told something false and rehearses again. How often it happens on the
Mac is unmeasured.

**Closes when:** a state file another process's recorded session accounts for is
refused as having moved, never as the rehearsal's write, and any other keeps the
defect. It meets the board bar by (b), something false is said of what happened.

---

## R-3002. A rehearsal that begins or ends in the instant between a swipe pass's save of a file and its note of it still calls the file its own write

**Found:** building #1805, R-2987, 2026-12-23.

**The mechanism.** A swipe pass reads a file, saves its tags and then notes the
file as it was and as it is in its session record. A check that lists the
folder while the file is half saved, or before the note is on disk, finds a
file no note leads to, and a witness taken while it is half saved holds a file
no note starts from. Either is refused as the defect.

**Measured cost.** Driven by asking the check at the moment before the note is
written: `internal-error`, the rehearsal's own write, and
`rehearsal-library-moved` as soon as it is. On this container a save took 0.8
milliseconds and a note 0.6 to 0.9, one of each for a file; on the Mac's
library volume neither is measured. Nothing is lost: the refusal is the one the
check gave before the notes, and the rehearsal is run again. Excusing a write
still under way would excuse a rehearsal's own write to the same file, so it
stays the defect.

**Closes when:** the check can read that a pass is part way through a file and
wait for its note, or it is decided the instant is not worth it. Ledger only: a
false alarm for a moment too short to have been seen.

---

## R-3003. Each note of a file a swipe pass trashes rewrites the whole removal record, so the notes' cost grows with the square of the pass

**Found:** at the review of #1805, R-2987, 2026-12-23.

**The mechanism.** `file_steps.noted` writes the session record as soon as a file
is done, so a rehearsal that ends part way through a pass can read it. A
removal's record holds every row it took out, so a pass of many dislikes writes
all of them again for each file.

**Measured cost.** At the review, on this container, one removal record grown to
as many rows as files noted: 50 files 0.08 seconds, 300 files 1.6, 1000 files
15.5. No pass of that size was driven, and nothing is measured on the Mac, where
each file's own checks and its move to the Trash are the larger part.

**Closes when:** a pass of many hundred dislikes is slow enough to notice and the
notes are kept apart from the removal's rows. Ledger only: a cost in time no
measured pass pays.

**Amended 2026-12-23, building #1818, R-3000.** `tag set`, `tag rows`, `tag suggest`,
`mirror-edits` and `analyze adopt` note their files in their own records now, each
of which holds every file's old value, so they pay it too. The notes alone, on this
container with the test suite running beside them: 300 files 1.3 seconds, 1000
files 10.6, 3000 files 77. No run of that size was driven.

---

## R-3004. A mirror removal that landed before a later write of the same folder failed is read next as a person's

**Closed 2026-12-23, #1822.** What came off leaves the playlist's snapshot as the removal lands, and each track is named before its removal is sent, so one whose own call raised is read as the mirror's once a whole listing lacks it (`mirror.apply`, `docs/restart/r3004.md`).

**Found:** while building R-2992, #1810, 2026-12-23.

**The mechanism.** The mirror's removals run after its adds and before the folder's
snapshot. One that landed on a playlist, followed by a removal on the next that
raises, leaves the track in the first playlist's `agreed` though the account no
longer lists it. R-2992 records what the mirror asks to add, never what it takes off.

**Measured cost.** Driven through organize on the disposable library and the strict
fake, the raise a patched fake's: two rows are unfiled in rekordbox, the first
playlist's track comes off, the second removal raises, and the first row is then
filed back where it was. The next `crate organize` plans "taken off on the account"
and unfiles the row, an edit nobody made. The code is the same without R-2992.

The opposite cost, driven by the reviewer with and without R-2992: a row moved from Low
to High of one genre in rekordbox, its add and its removal both landed, the removal's
own call then raised or the next one did, and the row was then unfiled. The next
organize plans "taken off Low on the account, left in High" and files it back.

**Closes when:** a track the mirror took off leaves the playlist's snapshot as the
removal lands, or is recorded before it is sent, driven through organize with a raise
on the folder's next removal and with one after a landed removal. It earns an issue,
since the product then takes a row out of a playlist a person filed it in.

---

## R-3005. The mirror's word on an add outlives a person's move of it that organize carried, so moving it back within the hour is undone

**Found:** at round one of the review of R-2992, #1810, 2026-12-23.

**The mechanism.** A settled edit drops the word on the playlist a track was put on and
keeps it on the one it left, since a listing from before the add would lack it too. The
word stays for six hours, so a track put back there within an hour of the ask is read as
the mirror's.

**Measured cost.** Driven by the reviewer on the stand in: an add landed before a stop,
a person moved it to another playlist on the account and organize took that, then moved
it back within the hour. Nothing is taken and the track goes to the other playlist
again. Past the hour it is taken. An add left unconfirmed did the same before R-2992,
which widens it to any stop.

**Closes when:** a carried edit that takes a listed track off a playlist drops the word
there, and one a stale listing lacks keeps it. Ledger only: it needs a stop, an organize
and two moves in one hour, and the person's second move can be made again.

---

## R-3006. A pair whose stopped write left nothing known on the account is left out for six hours where the one track there now is right

**Found:** round two's review of R-2995, #1811, 2026-12-23.

**The mechanism.** Where a stopped write is known to have left nothing on the
account and the playlist now lists one track the last sync recorded there, that
track is either an old read or right: put back by a person, or added by the pair
and never named by the provider. No later read tells them apart, so a new
`crate sync pair` leaves the pair out, as it does for the shapes R-2975 records.

**Measured cost.** Driven on fakes through `sync pair`. A playlist emptied by a
stopped write, its first row put back in rekordbox, the add landed unnamed and its
read back lost: two new syncs left the pair out, where before R-2995 the next one
finished it. The other pairs sync, the message says why, and the pair syncs once six
hours have passed.

**Closes when:** the version tag A297 (#1748) reads tells an old list from the
current one, as R-2975 says. Ledger only: a wait on one pair, said, and nothing lost.

---

## R-3007. An old list one short of its count because the playlist's last track is withheld is not asked about, so it still retires a playlist, vouches for a debris copy and proves a set

**Closed 2026-12-23, #1823.** A doubted list short of its count is read on from its second place to the playlist's end, and the answers joined must be the list without its first track, or the whole of it where the first place is the withheld one (`short_start_is_stale` in `src/cratekit/acquire/listing.py`, `docs/restart/r3007.md`). An old list that is the playlist without its first place still reads as right, as a swap of the first track alone does (R-2988).

**Found:** at the review of R-2998, #1817, 2026-12-23.

**The mechanism.** Every reader that doubts a list asks past its start only where the list is not short
of its count: `_listed` in `src/cratekit/label/cli.py` where there is no shortfall, `playlist_listing` in
`src/cratekit/modules/outbound/tidal_reads.py` where the ids are as many as the count. A list short by a
withheld track is asked by `read_is_stale` alone, from where its page ended. Where the withheld track
is the last on the playlist that place is empty, which reads as withheld, so an old list ending there
is taken as the playlist. A withheld track elsewhere moves every later place, which is why the
question from past the start is not asked of a short list today.

**Measured cost.** Driven at the review over a stand in for the provider, on three readers. The year
playlist had lost a track and its old list was served, a withheld track last on both: the debris copy
holding that track was removed. A batch that left INBOX with one track swapped by hand was retired with
the track put on by hand. A set was planned as taken though the library lacks a track still on it.
`sync removed` reads any short list as not whole and offers nothing, by reading. The readers of R-2979
and R-2991 ask by the same rule and were not driven. The provider serving this state was never seen
live, and it needs a withheld track in the last place as well.

**Closes when:** a doubted list short of its count is asked past its start too, by an answer that
allows for the places withheld tracks hold. It earns an issue because a playlist can leave the
account with a track nobody was shown.

---

## R-3008. `sync removed` takes another synced playlist's old list as lacking a track that is on it, and the set proof and a batch that left INBOX an old list that lacks nothing recorded

**Closed 2026-12-23, #1824.** Each is asked as written above, every synced playlist where a row would be offered: 5,248 requests in place of 2,269 on a stand in of 717 playlists (`docs/restart/r3008.md`).

**Found:** while building R-2998, #1817, and at its review, 2026-12-23.

**The mechanism.** R-2998 asks once more where a recorded track is missing. Three claims rest on a
list where none is, and ask nothing:

- "On no other synced playlist" is read off every other one. A track taken off its downloaded
  playlist and put on another, one taken off that other in the same while, is missing from the
  other's old list, which is as long as its count, and nothing recorded says it should be there.
- A set whose recorded tracks are all on the old list is filed as taken though a track put on it by
  hand since, one taken off for it, is on neither that list nor in the library.
- A batch that left INBOX whose old list holds every agreed track and one more is said to have had that
  one put in it (`_read_left_behind` in `src/cratekit/organize/account_mirror.py`).

**Measured cost.** Each driven on the branch over a stand in for the provider. New1 taken off its
playlist and put on Deep Cuts, Deep Cuts' old list served: `sync removed` offered its row for removal,
and kept it, naming Deep Cuts, once the list caught up. A set of four with its last track swapped by
hand for one the library lacks, the old four served: `organize` planned to file it as taken, and
listed it as waiting for that track once caught up. A batch agreed on two, holding a third put on by
hand and swapped since for another, was said to hold the one no longer there, and the person told to
make that change in rekordbox and delete the playlist, which holds the other. Asking costs a request for each other synced
playlist on every run that finds a removal, hundreds on a large account, and one for each set proven or batch edited.
The provider serving this state was never seen live.

**Closes when:** each is asked where the claim is about to be used: the other playlists only once a row
would be offered, the set only once it is proven, and the batch wherever a snapshot says what was agreed on it. It earns an issue because a
collection row can go at a gate that says no other synced playlist holds it.

---

## R-3009. A sync pair emptied by a stopped removal whose last request landed is left out for six hours when one other track is alone there

**Found:** round two's review of R-2996, #1812, 2026-12-23.

**The mechanism.** Where a removal of every track stopped part way, the pair keeps the ones
not known to be off (`PairStore.leave`). If that is one track and it did come off, any other
single track on the playlist reads as that list but for its first track
(`pair_held.opening_alone`), so a new sync leaves the pair out while the write is under six
hours old.

**Measured cost.** Driven on fakes through `sync pair`, a request size of one: two tracks
taken off, the second removal landed and raised, then a person added one track on the
account. Each new sync left that pair out with `sync-pair-left-out` and exit 0, and finished
it once six hours had passed. Before R-2996 it finished at once. Nothing is lost.

**Closes when:** what is known to be off is kept on the pair apart from what is only asked
for. Ledger only: at the shipped size it takes 51 or 101 tracks all removed, a last request
that landed and raised, and a second change after.

---

## R-3010. A track a stopped sync pair write added, taken off by a person before the next sync, is put back

**Found:** round one's review of R-2996, #1812, 2026-12-23.

**The mechanism.** A stopped write moves no snapshot, and `PairStore.leave` is read only to
doubt a list, never to merge from. A track that write landed and a person then takes off one
side reads as an addition on the other.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-2996: 3 and 4 added,
the second request failed, 3 taken off in rekordbox, and the next sync put it back. Taking it
off again after a whole sync holds.

**Closes when:** the merge reads what a stopped write is known to have landed. Ledger only:
it needs a stop and a person's own change to the same track before the next sync, and nothing
is lost.

---

## R-3011. A sync pair whose only add request landed and raised loses the order a person gave its rekordbox playlist

**Found:** round one's review of R-2996, #1812, 2026-12-23.

**The mechanism.** Where the first request of a write raises, `_write_account` keeps nothing,
so the order it owed is not recorded as begun either. The add may have landed all the same,
and the next new sync then reads its track as placed last on the account.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-2996. Three tracks
put in the order 1, 3, 2 in rekordbox, 3 newly added; the add landed and raised. The next
sync put the rekordbox playlist back to 1, 2, 3. A continue of the stopped run keeps the
order. No track is lost.

**Closes when:** an order owed beside an add whose request failed is recorded as begun with
no move sent, as one beside an add not known is, driven through `sync pair`. An issue: the
order a person made in rekordbox is undone.

**Closed 2026-12-23, #1828.** The order owed is recorded as begun with no move sent and nothing else is kept, so the next new sync that is served the playlist as it stands leaves rekordbox's order as it is and sends it (`pair_write._write_account`, `docs/restart/r3011.md`). `tests/test_sync_pair_failed_add_request.py` drives it. An old list served then still loses it, and so can a second stop over an earlier one; both are filed apart.

---

## R-3012. After a mirror removal whose own call raised, what a person does to that track on the account before the next organize can be read as the mirror's

**Found:** while building R-3004, #1822, 2026-12-23.

**The mechanism.** A removal that raised leaves its tracks named on the playlist. The
account dates no removal, so a named track gone from the listing is read as the mirror's
whether the mirror or a person took it off, and one listed again is read as never taken
off, though its added time could say it was put back since.

**Measured cost.** Driven through organize on the disposable library and the strict fake.
The removal raised and never landed, the row was filed back in rekordbox, and a person took
the track off on the account: the mirror puts it back once, and a second removal is read as
theirs. A track put back after one that landed is taken off again, as it was before R-3004.

**Closes when:** a named track listed with an added time later than the removal was sent is
read as put there by a person. The removal half cannot be told from the account. Ledger only.

---

## R-3013. A music file written by a verb that keeps no session record, or brought to a new name by any verb, beside a rehearsal that watches its folder is still said to be the rehearsal's own write

**Closed 2026-12-23, #1830.** A verb with no session record notes its files in a journal in the installation's state, which `crate restore list` never shows, and a rename or a landing notes the old name and the new. The verbs and arrivals still unnoted are R-3018.

**Found:** building #1818, R-3000, 2026-12-23.

**The mechanism.** What R-3000 left. A verb notes a music file in the session
record its write already keeps, and these keep none: `crate delete review`,
`tag second`, `tag remap`, `tag retag`, `tag folder`, `tag guess`, `analyze run`,
`analyze vocals`, `adopt apply` with its revert, `name apply`, and
`taxonomy alias`, the words step of `tag campaign` with it. `acquire bandcamp-fetch`
and `acquire fallback` tag files in staging, which `intake land --rehearse` watches. A restore's file half keeps one and is
core's, which may not reach the notes. A record opened for the note alone would
stand in `crate restore`'s list with nothing to restore. And a file that arrives
at a name the witness did not list is nobody's, whoever brought it: `intake
land`, `intake shelve`, `name apply`, `repair paths` and the keeping of one
recording of two.
`tests/test_music_file_writers.py` names each writer of a tag, of cover art or of a Trash move,
as one that notes or one left; it reads no rename.

**Measured cost.** Driven with `tag second`'s writer beside a witness of the
music folder, with `tag campaign` retagging a word's files, and with a tag
written in a staging folder a landing's rehearsal watches: `internal-error`, "a
rehearsal changed the live folder". The others were read and not driven. Nothing is lost; the person is told something
false and rehearses again. How often it happens on the Mac is unmeasured.

**Closes when:** a verb with no record has somewhere to note a file that
`crate restore` does not list, and a file's arrival is noted as its leaving is.
It meets the board bar by (b), something false is said of what happened; the
tag writers a sitting runs most are the ones taken.

---

## R-3014. A rehearsal that begins or ends while a swipe pass is part way through still calls the state the pass writes its own write

**Found:** building #1819, R-3001, 2026-12-23.

**The mechanism.** R-3001 lets a swipe pass's session record vouch for the
library state the pass wrote only where the record is new since the rehearsal
began and holds a step. A pass opens its record, takes its snapshot, and notes
its first step at its first file, so a rehearsal that ends before that finds a
record with no step and a snapshot no record names yet. One that begins after
the record was opened finds the record there already, and changed. Both keep
the defect. So does a pass that raised, whose record is abandoned, since any
process may abandon a dead one's, and a library's very first gated session,
which also writes `local/volume.json` before its record opens. It is the wider
form of R-3002, which is the instant between one file and its note.

Two writes of a pass are named by no record, found at the review of #1819: a
prune that fails part way, which names none of the captures it had taken, and
the flag a pass raises in `coupled/tree_convergence.json` before its session
opens, where it finds the database restored outside Cratekit. And a record the
rehearsal's body rewrote other than through `session.write_record`, as no code
here does, is still read as the pass's.

**Measured cost.** Driven by asking the check over a record with no step, over
one the library held before, over an abandoned one, over a prune made to fail at
its second capture, and beside a database whose update count was put back: `internal-error`, the
rehearsal's own write. Nothing is lost, and the refusal is the one given before
R-3001. How long a pass spends before its first step on the library's volume,
which is the copy of the database, is unmeasured.

**Closes when:** the holder a record names, another process still running, is
read as evidence for a pass under way, with the snapshot tied to it before it is
attached. Ledger only until it is seen: it needs the two to overlap by an edge.

---

## R-3015. The tombstone a later swipe pass writes for a stopped dislike, in a folder a rehearsal does not watch, is still said to be the rehearsal's own write

**Closed 2026-12-23, #1833.** The tombstones are noted in the removal's record beside the file they are written for, and each step keeps that record as it stood and the time it was then given, so a rehearsal follows a record it listed and refuses what the pass wrote as `rehearsal-library-moved`, saying to plan again (`docs/restart/r3015.md`).

**Found:** building #1819, R-3001, 2026-12-23.

**The mechanism.** A pass that stopped after a disliked row left the collection
leaves its file to a later pass, which trashes it with the database as it was.
That pass opens no session of its own: it adds its step to the record of the
removal, which the library held before the rehearsal began, and it writes the
version's tombstone, `coupled/tombstones.json`. `rehearsal_scoped.assert_state_untouched`
excuses a record only where it is new, and no step names the tombstones, so
both files are said to be the rehearsal's own write where it watches no folder
that moved. The music file itself is told apart by R-2987.

**Measured cost.** Driven on a disposable library through the real service, a
dislike stopped before its file and finished beside the check: `internal-error`,
"a rehearsal changed the live library state", naming the record and the
tombstones. Nothing is lost; the person is told something false and rehearses
again. It takes a pass that stopped part way, so it is rare, and how often it
happens on the Mac is unmeasured.

**Closes when:** the tombstones are noted beside the file they are written for,
and each step also keeps its record as it stood before it, so a record the
witness listed is followed as any other file is. It meets the board bar by (b),
something false is said of what happened.

---

## R-3016. `sync removed` offers a row on the hearts' list alone, which is never asked about past its start

**Found:** at the review of #1824, R-3008, 2026-12-23.

**The mechanism.** A heart keeps a track, so an offer rests on the hearts as on every synced
playlist. `read_hearts` in `src/cratekit/sync/removed.py` reads them once and asks nothing, so a
list from before a heart was put on, as long as the count, lacks it.

**Measured cost.** Driven on a stand in, before R-3008 and after: a track taken off its playlist and
hearted was offered on the old hearts. No provider was seen serving hearts so.

**Closes when:** the hearts are asked past their start where a row would be offered, as the playlists
are. Ledger only: the state was never seen, and the row still stops at its gate.

---

## R-3017. A `sync removed` with a row to offer reads each playlist the store cannot hold twice on every run, so over a hundred of them never pass the default ceiling

**Found:** at the review of #1824, R-3008, 2026-12-23.

**The mechanism.** A playlist listed with no stamp, written in the last half hour, or holding a track
twice (R-2005) is never held, so every run reads it, and since R-3008 reads it once more to ask about
it where a row would be offered.

**Measured cost.** On a stand in at three calls a playlist, 110 with no stamp stopped at the 500 call
ceiling on four runs in a row, the stop saying a rerun reads only the rest; before, 337 calls reached
the gate, and about 160 would have stopped the same. A raised `--calls`, which the stop's next command
names, passes it. Sitting 112 read 42 such playlists on the measured account.

**Closes when:** the stop says how many cannot be held, or the ask of one read in the same run needs no
second listing. Ledger only: a raised ceiling passes it, and no account was seen holding that many.

---

## R-3018. A music file taken away by `crate delete review`, written by `crate adopt apply` or a restore, tagged or downloaded into staging, or moved with its whole folder by `crate intake shelve`, beside a rehearsal that watches its folder is still said to be the rehearsal's own write

**Found:** building #1830, R-3013, 2026-12-23.

**The mechanism.** What R-3013 left. The journal (`file_steps.jsonl`) takes any step
a verb hands it, so each of these is a call not yet made: the files `crate delete
review` trashes; `adopt apply` and its revert, in `adopt/revert.py`; `acquire
bandcamp-fetch` and `acquire fallback`, which tag and rename in staging, and every
download that lands a file there, which `intake land --rehearse` watches; a staged
file converted or set aside as the second copy of one recording; and the parts `master
split` writes. A restore's file half is core's, which may not reach the notes.
`intake shelve` renames a whole folder, and a step names one file.
`tests/test_music_file_writers.py` lists each of them as left, with why, but the
files copied or encoded into place, which it does not read.

A new folder a verb brought files to is that verb's only where every entry in it is a
file the verb brought, so one holding a further new folder stays the defect. So does a folder under the
watched one that ends with the names it began with, a file brought to it and taken out
again or one put where another was, each step noted.

**Measured cost.** `tag second` and `name apply` were driven before the change and
answered `internal-error`, "a rehearsal changed the live folder"; those left take the
same path and were read, not driven. Nothing is lost: the person is told something
false and rehearses again.

**Closes when:** each writer in `LEFT` and `RENAMES_LEFT` whose folder a rehearsal
watches notes its files, driven beside one. Ledger only until a sitting meets it, since
the verbs a sitting runs most are taken.

---

## R-3019. A sync pair of one track whose only add landed and raised is left out for up to six hours when a person then takes the other track off the account

**Found:** round one's review of R-3011, #1828, 2026-12-23.

**The mechanism.** The order kept beside a failed add gives the pair a write under six hours
old, begun from its one track. If the added track is then alone on the account, the list
reads as that one but for its first track, the shape of R-3009 by another producer.

**Measured cost.** Driven on fakes through `sync pair`: 1 synced two days before, 3 added in
front of it, the add landed and raised, then 1 taken off on the account. The next sync left
the pair out with exit 0, where before R-3011 it synced; seven hours on it finished right.
Before R-3011 it was held the same way when the last sync was under six hours old.

**Closes when:** R-3009 does. Ledger only: nothing is lost and the pair finishes by itself.

---

## R-3020. A row put among a pair's tracks between two stopped syncs goes last when its add landed and raised and the first stop's record has to stand

**Found:** both rounds of the review of R-3011, #1828, 2026-12-23.

**The mechanism.** A plan reads one stopped write of a pair. Two kinds of earlier one are
never hidden by a later run's record, so the order that run owes beside a failed add is not
read: one whose moves were sent, since only it says how far they got (R-1394,
`pair_stopped.stopped_writes`), and one that committed rekordbox where the later run skipped
it, since only it says what it put there (`pair_write._said_by_the_stopped`).

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3011. Order 1, 3, 2
owed at a first stop, then 4 put second and the second sync, rekordbox skipped at its gate,
stopped at an add that landed: the next sync said the pair synced and left both sides 1, 3, 2,
4. The same for a row put second over a pending order the account led. An add that did not
land keeps the order. Keeping the later record instead brings back a track a person took off,
in 4 of 4 drives. No track is lost.

**Closes when:** the two records are read together, the earlier one's moves and fold beside
the later one's order, driven through `sync pair`. An issue: the pair is said to be synced
and the order a person made is undone.

**Closed 2026-12-23, #1836.** A later stop says which stopped write it was finishing, and one that skipped the rekordbox that write committed is only ever read beside it. The write that stands keeps its moves, bases and links, and the order finished is the latest stop's (`pair_stopped.Owed`, `docs/restart/r3020.md`). `tests/test_sync_pair_two_stops.py` drives it.

---

## R-3021. A sync pair, new or continued, planned from the list as it was before an add that landed and raised records the pair without that track and loses the order owed

**Found:** a fuzz of the stopped write at the build of R-3011, #1828, 2026-12-23.

**The mechanism.** Where a write's only add request raises, nothing is kept but the order
owed, begun from the list as it was before the write. If the account then serves that
same list with a count that agrees, `pair_held.Left` cannot doubt it, since an add that did
not land leaves exactly it. The new sync asks for the add again, the provider names nothing
because it holds the track, and the read back, as old and as long as its count, reads the
track as refused. The order then has nothing to move, so the pair is recorded as synced
without the track, and that snapshot passes the order R-3011 kept.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3011. Three tracks
in the order 1, 3, 2 in rekordbox, 3 newly added; the add landed and raised, then one sync
was served the old list and said the pair synced with nothing to write. The next sync, served
right, put rekordbox back to 1, 2, 3. No track is lost. It needs the failure and then an old
list under an old count, for one sync.

**Closes when:** a track asked for again after its add raised, which the provider's answer does
not name, is left not known rather than refused while the stopped write is under six hours
old, driven through `sync pair`. An issue: the pair is said to be synced and the order a
person made is undone.

**Closed 2026-12-23, #1837.** What an add request that failed may have landed is kept with when, order owed or not, and a later refusal of it within six hours leaves the pair pending with its order owed (`pair_write._write_account`, `docs/restart/r3021.md`). `tests/test_sync_pair_failed_add_request.py` drives it. An add that was answered and left not known is filed apart.

---

## R-3022. An order of newly added tracks alone, made in rekordbox after a sync pair whose only add landed and raised, is undone where no record places them

**Found:** a fuzz of the stopped write at the build of R-3011, #1828, 2026-12-23.

**The mechanism.** A first add request that fails with no order owed keeps nothing, as #1828
asks, and a second stop whose rows stand last leaves the first one's record, which does not name
them. A track of it that landed is then new on both sides, so where a person moves only such
tracks in rekordbox before the next sync, the tracks both bases hold stand as they did and the
account leads.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3011: 6 added last
beside 2, 4 and 1, the add landed and raised, 6 then moved to second in rekordbox, and the
next sync put it back last. The same with 1, 3, 2 owed at a first stop, 4 added last at a
second, and 4 then moved to second. Any other move of the playlist's tracks holds, and moving it again
after a whole sync holds. Since #1837 a sync served the old list in between leaves the pair
pending rather than said to be synced, so such a move made after that sync, and before one
served right, is undone too: driven, 3 added last, then moved to second.

**Closes when:** what a stopped write sent is kept whatever order it owes, so its tracks are
read as that write's. Ledger only: it needs a request that landed and raised, and a person's
move of those tracks alone before the next sync, and no track is lost.

---

## R-3023. On a volume that keeps a file's time in whole seconds, a removal's record rewritten by something else in the two seconds after a later pass's last step is still said to be that pass's

**Found:** at the review of #1833, R-3015, 2026-12-23.

**The mechanism.** A record cannot name its own size, so a step names the time the
record is given instead, and `file_steps.since` reads a record that holds any other
time as written by something else. The time given is a whole two seconds. On APFS a
later write takes a time to the nanosecond and is always told apart; on a volume that
keeps whole or two second times, a write in the same tick takes the same time.

**Measured cost.** Driven with a coarse volume simulated, the record changed and its
time set back: the rehearsal is refused as `rehearsal-library-moved` where it should be
the defect. It is still refused and nothing is lost. Nothing in Cratekit was found that
rewrites a finished removal's record in that time, and no real coarse volume was driven.

**Closes when:** a step also names what the record holds apart from the step itself.
Ledger only: the refusal stands, and only who wrote is misnamed.

---

## R-3024. A row a stopped sync pair write added, moved on Tidal since past a reissued track or below one a person added, is put back where a second stop was taking it

**Found:** at round two of the review of R-3020, #1836, 2026-12-23.

**The mechanism.** The later stop's order is read only while each track new since the first
stop stands where that stop left it (`StoppedWrite.ordered`), compared by Tidal's own ids over
the tracks that stop knew. A track the service reissued since is not one of them, nor is one a
person added, so a move past that track alone is not seen.

**Measured cost.** Driven on fakes through `sync pair`, right on `main`. A first stop among its
moves, 4 put second, the second add landed and raised. With 4 then dragged above 2, and 2
reissued under another id before the next sync, 4 went back to second; no producer of a
reissue in that window was driven. With 6 added on Tidal and 4 dragged below it, 4 went to
second and 6 last. That listing is also what putting 6 above an untouched 4 leaves, where
`main` sends 4 last, so the order alone cannot tell the two apart. No track is lost.

**Closes when:** the comparison is made by the plan's own key for each track, which settles the
reissued one; the other needs Tidal's added dates. Ledger only: it needs two stops, an add that
landed and raised, and then both changes before the next sync.

---

## R-3025. A sync pair write that skipped rekordbox and stopped at its order, or after part of it landed, hides an earlier stopped one that wrote it, so a track taken off since comes back

**Found:** at the build of R-3020, #1836, 2026-12-23.

**The mechanism.** A plan reads one stopped write for its moves and its bases alike. A later
write that came to its order stands, since only it says what it left there and how far its
moves got (`pair_stopped.stopped_writes`), and where its rekordbox side was skipped it folds nothing,
so what the earlier write put in rekordbox reads as a person's addition again.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3020. A first stop
brought 5 into rekordbox; a second sync, rekordbox skipped at its gate, landed its add and
stopped at its last move; 5 was then taken off, on either side, and the next sync put it
back on both. The same where the second write came to its order and stopped before a move, and where
its removal, or the first of its add requests, was known to land before the next raised. A
second stop with nothing known to have landed no longer does this (R-3020). Reading each of
these beside the first write was built and taken back at R-3020's review: the first write's
bases do not know a removal the second made, so a track put back on Tidal was taken off.

**Closes when:** the bases are folded from the latest stopped write that wrote rekordbox while
the moves, and what a write is known to have taken off or added, are read from the later one, driven through `sync pair` with the held
listing's own check (`pair_held.Left`, which R-3021 names for another cause), which reads
that same write. An issue: a removal
a person made is undone and the pair said synced.

**Closed 2026-12-24, #1841.** With the write that stands go the latest stopped write that wrote rekordbox and every stop since, each moving a track in what both sides held only where it is known to have added it to both or taken it off both; the moves are read as before (`pair_stopped.left_on_both`, `docs/restart/r3025.md`). `tests/test_sync_pair_hidden_stop.py` drives it.

---

## R-3026. A track whose own add to a sync pair landed and raised, taken off in rekordbox before the next sync, comes back on both sides

**Found:** at the build of R-3020, #1836, 2026-12-23.

**The mechanism.** A stopped write whose only add request raises says nothing of that track
landed, since it does not know (R-3011). Taken off in rekordbox before the next sync, the
track is on Tidal, in no base of the account's, and reads as added there by a person, so
the merge puts it back in rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3011 and R-3020.
Order 1, 3, 2 made in rekordbox with 3 newly added, the add landed and raised, then 3 taken
off in rekordbox: the next sync left both sides 1, 3, 2. The same for a track added at a
second stop over an earlier one. Taken off once more after that sync, it stays off. An add
that did not land stays off at once. Taken off on Tidal instead it comes back too, which
nothing tells from an add that did not land.

**Closes when:** a track the stopped write asked for, held in rekordbox when it stopped, gone
from there now and on the account under a date no later than that write, is read as that
write's own and so as taken off. One with no date, or a later one, stays kept, since a person
may have added it. An issue: a removal a person made is undone and the pair said synced.

**Closed 2026-12-24, #1842.** A write keeps each track it asked for and never knew to have landed with its row and when, an order owed or not, and the next plan reads one whose row is gone, dated on Tidal no later than that, as taken off (`pair_plan._own_adds_taken_off`, `docs/restart/r3026.md`). `tests/test_sync_pair_own_add_taken_off.py` drives it. A sync served the old list between is filed apart.

---

## R-3027. A row put among a pair's tracks between two stopped syncs still goes last where a person's reorder on Tidal was settled between them

**Found:** at the build of R-3020, #1836, 2026-12-23.

**The mechanism.** Where the first stop's moves were sent and a person has since reordered the
playlist on Tidal, settled over several syncs (U234), the second sync takes that order and
finishes nothing, so its record names no write it finishes and is not read beside the first.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3020: the second
stop put 4 fourth of five in rekordbox, its add landed and raised, and the sync after the
next put it last on both sides. The person's order of the other tracks holds, and no track
is lost.

**Closes when:** a later stop that read the reorder as the person's is read for its order
too, while the account still stands in the order it read. Ledger only: it needs a stop among
the moves, a reorder on Tidal settled over at least three syncs, and then an add that landed and raised.

---

## R-3028. The test of a rehearsed landing refused to the app after its twin failed once in a full battery and passes alone

**Found:** at the final battery of R-3020, #1836, 2026-12-24.

**The mechanism.** Not known. `tests/test_u1172_year_folder_once.py::test_a_rehearsed_landing_after_the_twin_is_refused_to_the_app_until_rehearsed_again`
was the one newly failing test of `cloud_battery.py compare` at `e2f94a541`, the branch with
`main` at `afb587afd` merged in. It passed alone, with its file under `-n 4`, and 32 times
over eight processes at once on four cores. It runs no `sync pair`, which is all R-3020
changed, and `main` had just brought in R-3015's change to
`src/cratekit/intake/rehearsal_scoped.py`, which a rehearsal's verdict is read through, so that
is the first place to look; nothing shows it is the cause.

**Seen again, and measured,** at the build of R-3067, #1881, 2026-12-25: in two of seven `compare` runs,
at `231c2d982` and `096b292f5`, and then, run alone many times over, 10 of 69 on `main` at `0cb144a70` and 14 of 70
on that branch, the same error each time. The verb exits 42 at the test's line 223, and the one
field its rehearsal and its live plan differ in is `twins.folder.folder_id`, the id of the
folder the twin makes. Why the two sometimes differ was not looked for.

**Measured cost.** One battery run again. `compare` keeps no traceback of a newly failing test,
so the run that failed cannot say why.

**Closes when:** the test, or the plan it reads, no longer turns on the id of a folder that is
yet to be made. Ledger only: seen three times in batteries, no user facing effect shown.

**Amended 2026-12-25, R-3051, #1867: the cause.** Seen again in a battery, and alone in 2 of 20
runs on `main` at `0cb144a70`. The test rehearses twice, and a kept rehearsal's time is to the second:
two in one second tie, and `rehearsal_scoped.verdict` takes the first read, which may be the
older, and refuses the landing. With both times forced equal, all 9 runs that read the older first
failed and all 8 that read the newer first passed. Only two rehearsals in one second meet it, and
it refuses, never applies. Closes when the later of two such is known, driven with the times equal.

---

## R-3029. A sync pair served its old list after an add that was answered and left not known records the pair without that track and loses the order owed

**Found:** the build of R-3021, #1837, 2026-12-23.

**The mechanism.** R-3021 doubts a later refusal only of a track whose add request failed and may
have landed it. Three adds were answered, leave a track not known and are not doubted: one that
did not name it, its read back from before the add (R-2941); one whose read back failed
(R-2982); and one that landed, raised and was answered on its retry, which names nothing. Where
the old list is then served under its old count, the read back reads the track as refused.

**Measured cost.** The first was driven on fakes through `sync pair`, the same before R-3021.
Three tracks in the order 1, 3, 2 in rekordbox, 3 newly added; Tidal added it, left it out of its
answer and served the list from before. The next sync, served that list again, said the pair
synced; the one after, served right, put rekordbox back to 1, 2, 3. No track is lost. The other
two were not driven.

**Closes when:** such a track is held as one whose add failed is. That also holds for
up to six hours a pair whose track Tidal really refused, which the next right reading settles
today and the suites on R-2982 pin, so the card says which is wanted. An issue: the pair is said
to be synced and the order a person made is undone.

**Closed 2026-12-24, #1843.** What an answered add left not known is kept beside what its request asked for with it, for six hours after the first such add since the pair's snapshot. A list showing one of those, or a track the new sync's own answer named, settles a refusal at once; one that shows none leaves the pair pending with its order owed (`pair_write._in_doubt`, `docs/restart/r3029.md`). `tests/test_sync_pair_answered_add.py` drives it.

---

## R-3030. An order a stopped sync pair kept past its run is not read once that run's steps file is lost and the run is continued

**Found:** round two's review of R-3021, #1837, 2026-12-23.

**The mechanism.** `_Reader.stopped` takes a run's own steps over what the run carried under the same
plan. Where the steps file is deleted or does not read and the plan is still held, a continue
begins fresh steps, which lack the order the carried record holds, and they are the ones read.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3021: 1, 3, 2 owed, the
steps file gone, the run continued and its add landed and raised. The next sync put rekordbox
back to 1, 2, 3. No track is lost. The lost file was planted; nothing found loses it alone.

**Closes when:** a run's fresh steps are read beside what it carried, not in its place. Ledger
only: it needs a state file lost from under a held plan.

---

## R-3031. A track Tidal refuses, asked for by one sync pair run that was answered, failed and was answered again, holds the pair for six hours from the last of the three

**Found:** at round two's review of R-3029, #1843, 2026-12-24.

**The mechanism.** A run's step keeps one record a track. `mark_asked` writes a failed request's bare
time over what the run's earlier answered add left there, so where the run is then continued and
answered, that add reads as the first and takes its own time, not the failure's.

**Measured cost.** Driven on fakes through `sync pair`: 3 refused, its run answered at 0 hours with
the read back failed, failed at 5 and answered at 10. The pair is pending until 16 hours, where the
guide's six hours after the failure end at 11. Before R-3029 the first right reading after 10
settled it. Nothing is lost, and it needs a new failure and two continues of one run.

**Closes when:** a failed request's time is kept beside what an answered add left, not in its place.
Ledger only.

---

## R-3032. A track Tidal adds without naming, its list read back as old as its count and no request having raised, is still read as refused and its sync pair recorded without it

**Found:** at the build of R-3029, #1843, 2026-12-24.

**The mechanism.** `_added_read_back` knows a list from before the add by its count, by a track the
answers named, or by one just taken off. Where the add asked for one track, no answer named it, and
the list and its count are both from before the add, none of these speaks, and a track Tidal really
refused gives the same answer, count and list. R-3029 holds a track only where an earlier add, or an
earlier sending of the same request, may have landed it. R-2997 names the same reader for another cause, a read that fails.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3029: 1, 3, 2 in
rekordbox, 3 newly added, added by Tidal and not named. That sync said the pair synced without 3 and
sent no order; the next, served right, put rekordbox back to 1, 2, 3. No track is lost. Whether
Tidal serves an old count beside an old list there is not measured.

**Closes when:** something tells the two apart, a second reading after a wait for one. Ledger only:
#1843 asks that a refused track with no earlier stop is read as refused, as before.

---

## R-3033. A sync pair served its old list more than six hours after the first answered add that left a track not known records the pair without it though a later add landed it since

**Found:** at round one's review of R-3029, #1843, 2026-12-24.

**The mechanism.** `doubted_since` keeps the time of the first answered add that left a track out
since the pair's snapshot, and a later answered add that leaves it out again does not start it anew.
Otherwise a track Tidal refuses would hold the pair for as long as syncs leave it not known, which
#1843 forbids. So a later add that does land it is doubted only for what is left of the first's six
hours, and not at all once they are past.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3029: 3 refused at one
add whose read back failed, landed by a second three or seven hours later whose answer left it out,
and the old list served past the first's six hours. The pair is said to be synced without 3 and the
order owed is undone. No track is lost. It needs two adds of one track left not known and an old
list.

**Closes when:** a refusal is told from a landing by more than time. Ledger only: the two
requirements of #1843 meet here, and the bound was the one kept.

---

## R-3034. A track whose own add landed and raised on a pair's first sync, taken off in rekordbox before the next one, comes back on both sides

**Found:** round one's review of R-3026, #1842, 2026-12-24.

**The mechanism.** What the write asked for is kept on a first sync as on any other, but a pair that
has never synced whole has no base, and a first sync only adds (`sync/pair_merge.py`), so it takes off
nothing it is told was. The same holds for any track taken off after a first sync that stopped.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3026. A playlist of three
tracks, its Tidal side made and its add landed and raised, one taken off in rekordbox: the next sync
put it back. Taken off once more after that sync, it stays off.

**Closes when:** it is decided whether a first sync that stopped may take off what it asked for
itself. Ledger only: the rule that a first sync only adds is meant, and the guide says so.

---

## R-3035. A track whose own add to a sync pair landed and raised, taken off in rekordbox, still comes back where the next sync is served the list from before that add

**Found:** at the build of R-3026, #1842, 2026-12-24.

**The mechanism.** R-3026 reads such a track as the stopped write's own while the pair has no
later snapshot. Where the next sync is served the list from before the add, under its old count,
both sides read alike without the track, so there is nothing to write and the pair is recorded as
synced. That snapshot ends what the stopped write said, and the sync after it, served right, reads
the track on Tidal in no base and so as a person's addition. R-3021's doubt does not hold the pair,
since it is asked only of a track an add was refused for, and here no add is asked.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3026. Order 1, 3, 2 made
in rekordbox with 3 newly added, the add landed and raised, 3 taken off in rekordbox, then one sync
served the old list: it said the pair synced, and the next put 3 back in rekordbox. Taken off once
more it stays off. It needs the failure, the removal and then an old list under an old count.

**Closes when:** a pair with such a track, under six hours after its write, is not recorded as
synced from a list that lacks it, or what the write said outlives a snapshot taken without it,
driven through `sync pair`. An issue: a removal a person made is undone and the pair said synced.

**Closed 2026-12-24, #1846.** While such a track is not listed and its write is under six hours old, a pair standing as its last snapshot holds it is left pending with no new one (`pair_plan._own_adds_awaited`, `pair_plan._stands_as_synced`, `docs/restart/r3035.md`). Beside any other change it is recorded as before, a residual of that unit. `tests/test_sync_pair_own_add_taken_off.py` drives it.

---

## R-3036. A track whose own add landed and raised, taken off in rekordbox, comes back later where Tidal lists it with no title at the next sync

**Found:** round one's review of R-3026, #1842, 2026-12-24.

**The mechanism.** A track Tidal lists with no title or artist is never read as taken off (R-1264), so
the sync that would take it off leaves it there and records the pair as synced with it on the
account's side. Once it reads again it is in the account's base and missing from rekordbox, whose base
never held it, so it is added there.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3026: 3 asked for, landed and
raised, taken off in rekordbox, listed with no title for one sync, then whole. The sync after put 3
back in rekordbox. It needs the failure, the removal and the unread listing at that one sync.

**Closes when:** a pair with such a track unread is not recorded as synced, or what the write said
outlives that snapshot. Ledger only: three rare things in a row, and taking it off again holds.

---

## R-3037. A track a stopped sync pair write left on both sides, taken off both since and put back on Tidal before the next sync, is taken off Tidal again

**Found:** at the build of R-3025, #1841, 2026-12-24.

**The mechanism.** The bases a stopped write that wrote rekordbox leaves hold the track on both
sides. Put back on Tidal it is held there still, and gone from rekordbox, so it reads as taken off
in rekordbox alone. Tidal's date for it, later than that write, is not asked: a track no snapshot
dated is never read as put back (`plan_pair`, R-990's rule). R-3025 reads that date where a later
stop's record stands with the first's; one stop alone, or a second only read beside it, is as it was.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3025 where one stop alone, or
a second only read beside it, is read. A first stop brought 5 into rekordbox; 5 was taken off both sides and put back on Tidal, dated then or not:
the next sync took it off Tidal. The same after a second stop with nothing known to have landed.
Added once more after that sync, it stays. NEW WITH R-3025: over a second stop that landed part of its
write the track is kept by its date, but where Tidal gives none it is taken off, which was kept
before; no producer of a track Tidal does not date was driven. With no date from Tidal nothing tells this from a track
taken off in rekordbox alone.

**Closes when:** the date is read over one stop's bases as it is over several. Earns an issue by the
board bar's (a): a track a person added is taken off their playlist.

**Closed 2026-12-24, #1848.** A write that begins an order keeps the date Tidal gave each track it read, and over a stop's bases a later one is a person's, one stop alone as over several; a sync forgets the date kept of each track it asks Tidal for itself (`pair_stopped.with_dates`, `pair_write._forget_dates`, `docs/restart/r3037.md`). `tests/test_sync_pair_hidden_stop.py` drives it. The write's own add put back is filed apart.

---

## R-3038. An order a person made is undone by the next sync pair where a sync or a stop since the snapshot skipped rekordbox

**Found:** at the mutation table of R-3025, #1841, 2026-12-24.

**The mechanism.** Who changed the order is told by holding each side against the pair's snapshot
(`pair_merge.merge`), and a sync that skipped rekordbox moves no snapshot, though it wrote its order
to the account. So the account's order, which that sync sent, reads as a person's and leads over one
made in rekordbox since. The other way about, a stop that skipped rekordbox stands over an earlier
one that wrote it, so an order made on Tidal that leaves the snapshot's own tracks in their order
reads as no change, and the order the first stop wrote to rekordbox leads.
Not R-1414 or R-1415, which are pairs whose account order is never written.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3025. With no failure at
all: rekordbox put to 1, 3, 2 and synced with rekordbox skipped at its gate, then to 3, 2, 1: the next sync
said the pair synced and left both sides 1, 3, 2. After two stops: 2, 4, 3, 1, 5 in rekordbox, then
Tidal put to 5, 1, 2, 3, 4: the next sync left both sides 2, 4, 3, 1, 5, where after the first stop alone
the Tidal order holds. No track is lost.

**Closes when:** the order each side is judged against is what the last sync or stop is known to have
left there, whichever side it skipped, driven through `sync pair`. The first stop's order alone is
not it: `test_an_order_made_in_rekordbox_after_a_sync_past_the_first_stops_own_order_leads` pins
where that is wrong. An issue: the pair is said to be synced and the order a person made is undone.

**Closed 2026-12-24, #1849.** A sync that finished with a side skipped keeps the order it left on each side and the side that led it, beside the snapshot (`pairs.OrderLeft`), and every write after says it again until the snapshot moves; a stop later than that, or one that skipped rekordbox after one that wrote it, is read from its own record. The order rule alone reads either, and which tracks each side held is told as before (`docs/restart/r3038.md`). `tests/test_sync_pair_order_since.py` drives it. One stop alone, and a stop among moves it sent that a later skipped sync finished, are filed apart.

---

## R-3039. A run stopped at another pair's order is not continued once a pair waiting for its own earlier add is served its right list

**Found:** at round two's review of R-3035, #1846, 2026-12-24.

**The mechanism.** A pair left waiting by R-3035 is not marked done in its run, since a continue of
the write that asked for the track reads what it asked for from there. Where another pair's order
stops that run and the waiting pair's list changes before the continue, the continue finds the plan
stale (`decision-stale`), names the waiting pair, and does not finish the other pair's order.

**Measured cost.** One more command, driven through `sync pair`: a new `crate sync pair` settles both
pairs. Served the old list still, the continue finishes. Nothing is written over or lost.

**Closes when:** a pair left waiting by a run that asked for nothing itself is not planned again by
that run's continue. Ledger only: the refusal is true and names the way on.

---

## R-3040. A track whose own add landed and raised, taken off in rekordbox, still comes back where the sync served the old list also has another change to write or record

**Found:** at round one's review of R-3035, #1846, 2026-12-24.

**The mechanism.** R-3035 leaves such a pair pending with no snapshot, so what the stopped write
said lives until the track is listed. That is done only where the pair stands exactly as its last
snapshot holds it (`pair_plan._stands_as_synced`). Beside anything else, a track added or taken off
on either side, an order sent, or a track the stopped sync itself brought into rekordbox, the pair
is recorded as it was before R-3035, and the next list to show the track puts it back in rekordbox.

**Why not wait there too.** Driven through `sync pair`: a pair left pending keeps a base from before
that other change, so what a person takes off next came back, an order they made on Tidal was
written over, and a track they put back on Tidal was taken off again. Each is right today.

**Measured cost.** It needs the failed add, the removal in rekordbox, an old list at the next sync
and another change in that same sync. The track comes back once; taken off once more it stays off.

**Closes when:** a snapshot can be recorded that still says which of its tracks may be on the
account unlisted, dropped once one is listed, back in rekordbox or six hours past, driven through
`sync pair` beside an add, a removal and an order. An issue: a removal a person made is undone and
the pair said synced.

**Closed 2026-12-24, #1851.** That snapshot keeps each such track beside it with its rekordbox row and when its write learned no more (`pairs.Pair.asked`), read with what a stopped write carries (`pair_read.asked_rows`), so the next right list takes it off both sides by its date. It is dropped once a plan lists it, once its row is back, or by the first sync six hours past whose list lacks it. The wait is not widened. `docs/restart/r3040.md`.

---

## R-3041. After a sync pair stopped among the moves it sent, and a later sync that skipped rekordbox finished its order, a Tidal order a person made since is still undone

**Found:** at review round one of R-3038, #1849, 2026-12-24.

**The mechanism.** A stop that sent moves is retired only by a run that recorded both sides, so a sync that skipped rekordbox and finished its order leaves the stop standing. The next plan reads the account against that stop, where an order off its path is a provider still moving and not a person's until readings agree, and its own order is finished again (`plan_pair`, `_moved_since_stop`). R-3038 ends a stopped order a later sync took over only where the stop sent no move, since a stale order must never be read as a person's (`stop_passed`).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and the sync stopped at its first move; a sync that skipped rekordbox finished it, Tidal at 4, 3, 2, 1; Tidal put to 1, 4, 2, 3, to 3, 1, 2, 4 or to 2, 1, 3, 4: the next sync left both sides 4, 3, 2, 1. No track is lost. One shape is worse than on `main`: with Tidal put to 2, 1, 4, 3, a sync skipping rekordbox, rekordbox put to 2, 3, 1, 4 and a stop at its first move, then Tidal put to 4, 1, 2, 3, the branch leaves both sides 2, 3, 1, 4, where `main` never sent that rekordbox order, so it stopped at none and keeps the Tidal one.

**Closes when:** a sync that finished a stopped order's moves and read them back ends that stop's order whichever side it skipped, driven through `sync pair`, and an old order the provider serves again is still never read as a person's. An issue: an order a person made is undone and the sync says it is done.

**Closed 2026-12-24, #1853.** Once a sync that skipped a side finished such an order and read the account back in it, that order is over: another order on Tidal is a person's when two readings at least five minutes apart agree on it, unless Tidal is known to have stood in it since the snapshot (`pairs.Pair.order_ways`, `pair_plan._since_finished`, `docs/restart/r3041.md`). `tests/test_sync_pair_order_after_stop.py` drives it. An order a person makes that Tidal stood in before is still undone, filed as a residual of that unit. The last shape above, where nothing finished the stop, is as it was.

---

## R-3042. After a sync pair that skipped a side while a track Tidal did not name or list may have moved, an order a person made since is still judged against the snapshot

**Found:** at review round two of R-3038, #1849, 2026-12-24.

**The mechanism.** A sync that skips a side keeps the order it left on each, and a track it could not read may stand on Tidal where a person put it, a move nobody took. Kept as it stands that move would never lead, so where an unread track changed sides with any other, or the tracks listed beside a withheld one were reordered, no order is kept and the pair is judged against its snapshot, as before R-3038 (`pair_write.order_left`). A pair with a track withheld for good can stay there.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 3 served with no title and moved first on Tidal, rekordbox put to 2, 1, 3, 4 and synced with rekordbox skipped, then to 4, 2, 1, 3 while 3 still does not read: the next sync puts rekordbox back to 2, 1, 3, 4 and leaves Tidal at 3, 2, 1, 4. No track is lost.

**Closes when:** the kept order says for each such track where it was last known to stand and whether it was moved since, so a move of it leads once it reads and an order made on the other side leads otherwise, driven through `sync pair`. An issue: the pair is said to be synced and the order a person made is undone.

**Closed 2026-12-24, #1854.** The order is always kept, and beside it each track Tidal did not name or list, with the order it was last known to stand in and whether it had been moved (`pairs.Unseen`). The rest are judged by the kept order without it, and once it reads Tidal's order leads if it was moved and nobody put it back (`docs/restart/r3042.md`). `tests/test_sync_pair_order_since.py` drives it. A stop after the skipped sync, whose own order is finished first, is filed apart.

---

## R-3043. A sync pair that takes Tidal's order while one track there has no title or artist leaves that track where rekordbox had it, and once it reads both sides are put in rekordbox's order

**Found:** at the fuzz of R-3038, #1849, 2026-12-24.

**The mechanism.** A track Tidal lists with no title or artist takes no part in the order brought into rekordbox, so its row stays after the row before it there. The sync records both sides whole all the same, since such a track does not hold the snapshot back (R-1264). Once it reads, the two orders differ and neither changed since the snapshot, so rekordbox leads, and the place the track had on Tidal is undone (`pair_merge.merge`, `pair_write._record`).

**Measured cost.** Driven on fakes through `sync pair` with no side skipped, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 and Tidal to 1, 4, 3, 2: the sync left rekordbox at 4, 3, 2, 1 and Tidal at 1, 4, 3, 2. With 1 read again the next put Tidal to 4, 3, 2, 1. No track is lost.

**Closes when:** an unread track with a row in the pair is placed in rekordbox where Tidal lists it when Tidal's order leads, or its place is kept as owed until it reads, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

**Closed 2026-12-24, #1855.** Where Tidal's order leads, the row a past sync linked to such a track goes in rekordbox where Tidal lists it (`pair_merge.Side.listed`, `pair_plan._unread_followed`), unless rekordbox gave it a place Tidal is still owed. The snapshot moves as it did (`docs/restart/r3043.md`). `tests/test_sync_pair_unread_place.py` drives it. A first sync, a stop that skipped rekordbox, and both sides reordered before a skipped sync are filed apart.

---

## R-3044. After one stopped sync pair alone, an order a person made since is still judged against the snapshot where that stop skipped rekordbox or owed no order

**Found:** at the build of R-3038, #1849, 2026-12-24.

**The mechanism.** R-3038 measures a change of order from what the last sync or stop left, and leaves one stop alone, with no sync that skipped a side since the snapshot, judged as it was, which its card asks. Where that stop skipped rekordbox its record folds nothing, and a Tidal order it did not leave is known to be a person's, but who leads is then told from the snapshot (`plan_pair`, `_order_stopped`). A stop that wrote rekordbox and owed Tidal no order keeps no order at all.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`. A pair synced as 1, 2; 3 added and rekordbox put to 2, 3, 1, the sync skipped rekordbox and stopped before a move; Tidal put to 1, 3, 2: the next sync left both sides 2, 3, 1. A pair synced as 1, 2, 3; Tidal put to 1, 3, 2 and 4 added last in rekordbox, that sync wrote rekordbox and stopped at its add; rekordbox put to 4, 3, 2, 1: the next left both sides 4, 1, 3, 2. No track is lost.

**Closes when:** a stop alone keeps the order it left on each side as a sync that skipped a side does, and each is judged against it, driven through `sync pair`. An issue: the pair is said to be synced and the order a person made is undone.

**Closed 2026-12-24, #1856.** A stop alone keeps the order it left on each side (`pair_write.apply_pair`, `Pair.order_left`) and each side is judged against it (`pair_plan._order_stopped`, `docs/restart/r3044.md`). `tests/test_sync_pair_order_since.py` drives it. Where it owed Tidal an order, a move of the track it was adding alone is filed apart.

---

## R-3045. A track a stopped sync pair write itself added to Tidal, taken off both sides since and put back there, is taken off Tidal again

**Found:** at the build of R-3037, #1848, 2026-12-24.

**The mechanism.** R-3037 tells a track put back from one taken off in rekordbox alone by a Tidal
date later than the one the stopped write read. The write's own add was not listed when it read, so
it has no date to hold the later one to, and the time of this machine's clock is no stand in: Tidal's
can run ahead of it, and the add's own date would then read as a person's. So over one stop it reads
as taken off in rekordbox alone (`plan_pair`). Over a second stop that landed part of its write
the date is held to that stop's time instead (R-3025), so there the track is kept, and one the
second stop added itself, taken off in rekordbox alone, comes back where Tidal's clock is ahead by more than
the seconds between the add and that stop.

The same holds, over one stop, for a track Tidal listed with no title as it stopped, which the write
could not read, and for one a later sync asked for, whose date that sync forgets (`_forget_dates`).

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3037. A stop whose add of 3 landed, 3 taken off
both sides and put back on Tidal nine minutes later: the next sync took it off Tidal. Added once more
after that sync, it stays. A second stop that added 4, dated 30 seconds ahead of this clock, 4 then taken off in
rekordbox alone: the next sync put it back there. A track the stop had read, then asked for
by a later sync and put back on Tidal after that: taken off, that request landed or not. How far Tidal's clock runs from a Mac's was not measured.

**Closes when:** the date Tidal gives a write's own add is kept too, read back after it where that costs
no request, and both cases are held to it. Earns an issue by the
board bar's (a): a track a person added is taken off their playlist.

**Closed 2026-12-24, #1858.** A write that reads the playlist back after its own add, as every one does before its order's first move, keeps the date Tidal gave the add there, and both cases are held to it, no request added (`TidalAccount.added_dates`, `pair_write._write_account`, `docs/restart/r3045.md`). `tests/test_sync_pair_hidden_stop.py` drives it. An add never read back is filed apart; a track Tidal listed with no title, and one a later sync asked for and did not read back, are as they were.

---

## R-3046. A track a sync with rekordbox skipped put on Tidal itself, taken off in rekordbox since, comes back, read as added on Tidal by a person

**Found:** at the review of R-3037, #1848, 2026-12-24.

**The mechanism.** The snapshot dates each track Tidal listed. A track taken off both sides and put
back in rekordbox is added to Tidal by the next sync. With rekordbox skipped at its gate that sync moves no
snapshot, so the older date still stands, and the add's own, later, reads as a person putting it back
(`plan_pair`, R-990's rule). R-3037 forgets the date a stopped write kept of a track a later sync asks
for; the snapshot's own is not touched.

**Measured cost.** Driven on fakes through `sync pair`, with no stop at all, the same before R-3037. 5 synced
whole and dated, taken off both sides, put back in rekordbox, a sync with rekordbox skipped, then 5
taken off in rekordbox: the next sync puts it back there and leaves it on Tidal, and says it was added
on the account. Four of four, the row flagged or gone outright, clocks level or a minute apart. Taken off once more
after that, it stays off.

**Closes when:** the date the snapshot holds of a track such a sync asks Tidal for is forgotten too.
Earns an issue by the board bar's (b): the gate names as a person's an add Cratekit made.

**Closed 2026-12-24, #1859.** A sync about to ask Tidal for a track moves the date the snapshot holds of it to ten minutes from then by this machine's clock, rather than forget it, so its own add is no person's and a later date still is (`pairs.PairStore.redate`, `pair_write.OWN_ADD_WITHIN`, `docs/restart/r3046.md`). `tests/test_sync_pair_own_add_skipped.py` drives it. A put back inside those minutes, a clock further out, and a track the snapshot never held are filed apart.

---

## R-3047. A sync pair whose stopped write's own add a person then took off on both sides is called pending for six hours, where another change was synced since

**Found:** round one's review of R-3040, #1851, 2026-12-24.

**The mechanism.** A track a stopped write asked for, taken off in rekordbox since, is kept beside the
pair's snapshot while no list shows it (R-3040). A person who then takes it off Tidal too leaves a list
that lacks it, which nothing tells from one from before that add, so with nothing else to write the pair
waits as R-3035 has it wait.

**Measured cost.** Driven on fakes through `sync pair`: every sync with nothing to write says the pair is
pending, that whether the track is on Tidal is not known, until six hours after that write. Before
R-3040 it said every pair is the same list. No edit is lost, no gate is asked and what it says is true.

**Closes when:** a list known to be from after that write, by another track it shows, ends the wait.
Ledger only: nothing is undone and nothing false is said.

---

## R-3048. A sync pair served short asks its gates with nothing to write when the track Tidal leaves out is not the one it left out last

**Found:** at review round one of R-3042, #1854, 2026-12-24.

**The mechanism.** R-3042 keeps which tracks Tidal did not list beside the order a skipped sync left. Where Tidal leaves out another one next, what would be kept differs, so the pair is not settled and is recorded again, which asks its gates (`pair_screen._settled`).

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4, a side skipped with 3 withheld, then 4 withheld, then 3: each change asks the gates and says the pair synced with 0 added, where before it said no gate was asked. Nothing is written on either side. Whether Tidal changes which track it leaves out is not measured.

**Closes when:** what is kept of a track not listed is recorded without a gate where neither side is written. Ledger only: a gate more, no false order and no write.

---

## R-3049. Where a sync pair stopped after one that skipped a side, a move made on Tidal before both of a track it did not name does not lead once the track reads

**Found:** at the fuzz of R-3042, #1854, 2026-12-24.

**The mechanism.** R-3042 keeps, beside the order a skipped sync left, that a track Tidal did not name had been moved there. A later stop's own order is finished before that is read (`plan_pair`, where `stopped` is made from the stopped write alone), so who leads is told from what that stop left, which never knew of the move.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal, that sync's rekordbox side skipped; rekordbox put to 1, 3, 2, 4, that sync stopped before a move; rekordbox put to 1, 4, 3, 2 and 4 read again: the next sync left both sides 1, 4, 3, 2, and the move made on Tidal was undone. No track is lost.

**Closes when:** a stopped order a later sync finishes also reads what the skipped sync before it kept of a track not read, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

**Closed 2026-12-24, #1865.** The plan finishing a stopped order asks whether a track the skipped sync kept, and that reads now, stood moved where the stopped write began, and Tidal leads if it did and still stands there (`pair_plan._unseen_at_stop`); the order is finished all the same. The stopped write's own moves are not read as a person's (`StoppedWrite.ways`). `docs/restart/r3049.md` has the rest, `tests/test_sync_pair_order_since.py` drives it. A stop with no skipped sync before it, a skipped sync after a lone or continued stop, and a track put back where a move that never landed would have left it are filed apart.

---

## R-3050. Where Tidal does not name another track at each of three sync pairs in a row that skipped a side, a move on Tidal can read as one already taken

**Found:** at the fuzz of R-3042's second fix round, #1854, 2026-12-24.

**The mechanism.** R-3042 tells whether a track not read was moved from the tracks beside it, by the fewest moves that explain where it stands. Where those beside it were themselves not read a sync earlier, they are placed where they were last known to stand, and a move of one past the track can then be explained by an earlier one a sync took (`pair_write._unseen`).

**Measured cost.** Driven on fakes through `sync pair`, two of 60 random sequences where the track not read changed at nearly every sync, none of 60 where whole syncs came between, and `main` kept Tidal's order in both. A pair synced as 1, 2, 3, 4; 3 unread and 4 put before it on Tidal, rekordbox skipped; 1 and 4 unread, rekordbox put to 1, 4, 2, 3 and 2 put last on Tidal, Tidal skipped; 2 unread and 3 put last on Tidal, rekordbox skipped; rekordbox put to 4, 3, 2, 1 and all read again: the next sync left both sides 4, 3, 2, 1, where 3's own move was to lead. The order it leaves is the last one made in rekordbox. No track is lost. Whether Tidal changes which track it does not name from one sync to the next is not measured.

**Closes when:** what is kept says of each two tracks whether a sync read both since either was moved. Ledger only while no such change of the tracks Tidal does not name is seen.

---

## R-3051. A pair's first sync that takes Tidal's order leaves the row of a track Tidal lists with no title or artist where rekordbox had it, and once it reads both sides are put in rekordbox's order

**Found:** at the build of R-3043, #1855, 2026-12-24.

**The mechanism.** R-3043 places such a row where Tidal lists it only where a past sync's link already names it, as its card asks. A first sync has no link: the row is matched by its ISRC in the same plan, takes no part in the order Tidal leads, and stays behind its neighbour in rekordbox (`plan_pair`, `_unread_followed`). The snapshot then holds the two orders apart on it, which reads as a place rekordbox gave it. A row relinked to an unread release the service swapped in is left the same way at the sync that relinks it, and followed from the next.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: rekordbox at 1, 2, 3, 4 paired by hand with a Tidal playlist at 4, 2, 1, 3, track 4 served with no title. The first sync left rekordbox at 2, 1, 3, 4. With 4 read again the next put Tidal to 2, 1, 3, 4. No track is lost.

**Closes when:** a first sync Tidal's order leads places a row it matched by ISRC to such a track where Tidal lists it, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

**Closed 2026-12-25, #1867.** A first sync places such a row where Tidal lists it, where one track listed there and one row of the playlist carry its ISRC, and so does a later sync for a row it matches or relinks (`pair_plan._unread_followed`, `_certain`, `docs/restart/r3051.md`). What it leaves is R-3069 to R-3072.

---

## R-3052. A sync pair that finishes a stop which skipped rekordbox, Tidal's order leading, leaves the row of a track Tidal lists with no title or artist where rekordbox had it, and once it reads both sides are put in rekordbox's order

**Found:** at the build of R-3043, #1855, 2026-12-24.

**The mechanism.** R-3043 places nothing beside a stopped write not yet settled, whose order is finished as it was: where the interrupted moves left such a track is not always where the stopped order was taking it (R-1432, R-1446). A stop that wrote rekordbox had placed the row already. One that skipped rekordbox had not, and the sync that finishes it brings Tidal's order in without it (`plan_pair`).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, rekordbox skipped at its gate and the sync stopped at its add. The next left rekordbox at 4, 3, 5, 2, 1 and Tidal at 1, 4, 3, 5, 2, and with 1 read again the one after put Tidal to 4, 3, 5, 2, 1. No track is lost.

**Closes when:** a finish Tidal's order leads places such a row where the finished order has it on Tidal, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

**Closed 2026-12-24, #1868.** A stop that skipped rekordbox, Tidal's order leading, records the order it owed rekordbox's rows (`pair_stopped.ROW_ORDER`), without a track not read whose place rekordbox gave it, and the sync that finishes it puts each such row there (`pair_plan._finish_followed`). A stop that wrote rekordbox, one rekordbox led and one an earlier version recorded are finished as they were (`docs/restart/r3052.md`).

---

## R-3053. After a sync pair that skipped a side with rekordbox's order changed since the snapshot, a track Tidal lists with no title or artist keeps rekordbox's place though Tidal's order led, and once it reads both sides are put in rekordbox's order

**Found:** at the review of R-3043, #1855, 2026-12-24.

**The mechanism.** The order a skipped sync keeps (R-3038) says how each side stood and which led, never whose place an unread track stands in where the two differ on it. A place rekordbox gave it, still owed to Tidal, must not be undone, so where rekordbox's order had changed by then R-3043 takes every such difference for one, and the row stays where it is (`_unread_followed`), unless that sync saw the track itself moved on Tidal (R-3042). Where Tidal's order led both sides' changes, the place was Tidal's.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 4, 3, 1 and Tidal to 1, 4, 3, 2, the sync skipped rekordbox. The next left rekordbox at 4, 3, 1, 2 and Tidal at 1, 4, 3, 2, and with 1 read again the one after put Tidal to 4, 3, 1, 2. No track is lost.

**Closes when:** the kept order says which unread tracks rekordbox's place is still owed for, and each write after says it again, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced. Not the one of a pair's first sync filed beside this, which has no link to go by.

**Closed 2026-12-24, #1869.** The order a skipped sync keeps says which rows Tidal is still owed rekordbox's place for (`OrderLeft.owed`), each write after says it again, and a row known not to be owed follows Tidal where its order leads (`docs/restart/r3053.md`). `tests/test_sync_pair_unread_place.py` drives it. A stop not yet passed, and two unread tracks owed to different sides, are filed apart.

---

## R-3054. Where only a track Tidal lists with no title or artist was moved on Tidal and rekordbox was reordered too, rekordbox's order leads, and once the track reads the move made on Tidal is undone

**Found:** at the last fuzz of R-3043, #1855, 2026-12-24.

**The mechanism.** Which side changed its order is told from the tracks that read, so a move of one that does not alone is no change of Tidal's order, and one made in rekordbox leads (`pair_merge.merge`). Were it seen, both sides would have changed and Tidal's would lead, as it does where another track moved as well. The snapshot then moves with the sides apart on that track, which reads as a place rekordbox gave it. R-3043 changes only what Tidal's order does where it leads, as its card asks, and what R-3042 keeps of such a move is kept only where a side was skipped. Not R-1404, R-1414 or R-1415, which are pairs whose account order is never written.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, no side skipped: a pair synced as 1, 2, 3, 4; 1 served with no title and put last on Tidal, at 2, 3, 4, 1, and rekordbox put to 1, 2, 4, 3. The sync left rekordbox at 1, 2, 4, 3 and Tidal at 2, 4, 1, 3, and with 1 read again the next put Tidal to 1, 2, 4, 3. No track is lost.

**Closes when:** a move on Tidal of a track with a row in the pair that does not read counts as a change of Tidal's order, driven through `sync pair`, and one the sync's own order made does not. An issue: an order a person made on Tidal is undone and the pair said synced.

**Closed 2026-12-24, #1870.** The plan tells the merge of such a move (`pair_merge.Side.reordered`, `pair_plan._unread_reordered`), measured against what the last sync left, and it outranks an order made in rekordbox since. The snapshot moves as it did (`docs/restart/r3054.md`). `tests/test_sync_pair_unread_place.py` drives it. A move beside an order of rekordbox's still owed after a skipped side, and one made while a plan waits at its gate, are filed apart.

---

## R-3055. The ten minutes a sync pair allows its own add are counted from this machine's clock, so one more than that behind Tidal's still brings a track back, and one ahead takes a person's put back for its own for longer

**Found:** at the build of R-3046, #1859, 2026-12-24, asked by the orchestrator.

**The mechanism.** A sync about to ask Tidal for a track holds its date to ten minutes past the time this machine
reads then (R-3046, `OWN_ADD_WITHIN`), and Tidal dates the add by its own clock. Nothing compares the two. The
moment of the last whole sync, which a put back must also be later than, is this machine's as well, as before.

**Measured cost.** Driven on fakes through `sync pair`, an answered add with rekordbox skipped, branch beside the `main` it was
built from. Tidal 15 or 60 minutes ahead of this machine: its own add, taken off in rekordbox since, comes back on both sides and the
gate names it added on Tidal, as before R-3046. Five minutes ahead it stays off, where it came back. Tidal 15 minutes behind: a track a
person put back 20 minutes after that sync is taken off Tidal, where it was kept; put back 80 minutes after, it is
kept. Behind by an hour, one put back 20 minutes after was taken off before R-3046 too. How far Tidal's clock runs from a Mac's was not measured.

**Closes when:** the ask is timed by a date Tidal itself gives, a response's own or the add's (R-3045), so no clock
of this machine is read. Ledger only: it needs a Mac whose clock is set by hand and wrong by minutes.

---

## R-3056. A sync pair whose removal landed and whose pairs document then cannot be written keeps a record of an add it never sent

**Found:** at the review of R-3046, #1859, 2026-12-24.

**The mechanism.** The date R-3046 moves is written in the step that asks for the add, so a pairs document that
cannot be written there stops the write as a failed request does. Beside a removal that landed, that keeps each
track asked for as not known to have landed (R-2996), its row too (R-3026), though none was sent.

**Measured cost.** None found. Driven on fakes through `sync pair`, the disk full at that write: the next sync put the track on Tidal and the pair
settled in 8 of 8 cases.

**Closes when:** a failure before the request is told from one of the request. Ledger only.

---

## R-3057. A track new since the last whole sync, put on Tidal by a sync with rekordbox skipped and taken off in rekordbox since, comes back on both sides

**Found:** at the build of R-3046, #1859, 2026-12-24.

**The mechanism.** The snapshot never held the track, so no date of it decides anything (R-3046). With
rekordbox skipped no snapshot is recorded, and the next plan reads a track Tidal lists, neither base holds
and rekordbox lacks as one added on Tidal since. An add that raised, or was left not known, is
told by the row it asked for (R-3026); one that was answered keeps no such row. The gate lists it as
an addition to rekordbox and names no conflict, so it does not say who added it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3046. 6 added in rekordbox, a sync with
rekordbox skipped, 6 taken off in rekordbox, its row flagged or gone: the next sync puts it back there and
leaves it on Tidal. Taken off once more after that, it stays off. Where that sync's add landed and
raised it stays off at once if Tidal dates it no later than that write, and comes back if later.

**Closes when:** a sync that records no snapshot keeps the row of each track its own answered add put on Tidal,
as R-3026 keeps one not known to have landed, or the sides it left agreeing move that track's base as
R-3025 moves one over a stop. Earns an issue by the board bar's (c): a removal has to be made twice.

**Closed 2026-12-24, #1872.** Once Tidal answers a sync's own add, the pair keeps each track with its rekordbox row and that moment beside its snapshot, which the next snapshot replaces (`Pair.asked`, `pair_stopped.LANDED`, `docs/restart/r3057.md`), and R-3026's rule reads it. `tests/test_sync_pair_own_add_new_skipped.py` drives it. A clock ahead, and the same track taken off on Tidal instead, are filed apart.

---

## R-3058. A track put back in rekordbox among others, whose own add landed and raised as a sync of both sides, comes back once taken off in rekordbox where Tidal dates it later than that stop

**Found:** at the review of R-3046, #1859, 2026-12-24.

**The mechanism.** With an order owed, the stopped write keeps its own record of what each side held (R-3011), which is
read in place of the snapshot. The track was not on Tidal as it read, so nothing there dates it, and only the
time that write asked says whose add it is (R-3026): a later date reads as a person's. The date the
snapshot holds (R-3046) is not asked. R-3045's, for a track the snapshot also held.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3046. 5 off both sides, back in rekordbox placed second, a
sync of both sides whose add landed and raised, 5 off in rekordbox: with Tidal's clock 60 seconds ahead it came back
on both sides; dated five seconds before the stop it stayed off.

**Closes when:** that write's own time is held to the same ten minutes. Ledger only, beside R-3045: it needs a
clock ahead, and taking the track off once more holds.

---

## R-3059. A track a sync asked Tidal for itself, taken off both sides and put back on Tidal within ten minutes of that, is taken off there again

**Found:** at the review of R-3046, #1859, 2026-12-24.

**The mechanism.** A sync about to ask Tidal for a track moves the date the snapshot holds of it to ten minutes from
then (R-3046, `OWN_ADD_WITHIN`), since its own add's date would read as a person's. Where that sync skipped
rekordbox, or its add raised, no snapshot is recorded, so a track a person takes off both sides and puts back on Tidal with
a date inside those ten minutes reads as taken off in rekordbox alone. The same where the add is
known not to have landed, or was refused, since the date is moved before the request and not put back: there two
acts are enough, the row dropped in rekordbox and the track added on Tidal by hand after the sync that failed. An answered
add makes no read back, so what Tidal dated it is not known without a request more.

**Measured cost.** Driven on fakes through `sync pair`: the next sync takes it off Tidal, where before
R-3046 it was kept. Added once more after that, it stays. Dated past the ten minutes it is kept, where the last whole sync had a Tidal date for it; with none it was taken off before R-3046 too. How far
Tidal's clock runs from a Mac's was not measured, so the ten minutes are a choice.

**Closes when:** the date Tidal gives such an add is read where that costs no request (R-3045), or the ten
minutes are cut to a measured spread. Earns an issue by the board
bar's (a): a track a person added is taken off their playlist.

**Closed 2026-12-25, #1873.** The date Tidal's own answer to the add carries, and a minute over it, is held in place of the ten minutes, with no request more, and the old date goes back where Tidal refused the track or the add's first request put nothing there (`tidal_account.answered`, `pairs.PairStore.redate`, `pair_write.OWN_ADD_OVER`, `docs/restart/r3059.md`). `tests/test_sync_pair_own_add_dated.py` drives it. An add whose date could not be read keeps the ten minutes, filed apart.

---

## R-3060. A track the finished moves of a stopped sync pair carried while Tidal gave it no title is read as moved by a person, and an order made in rekordbox since is undone

**Found:** at the merge of R-3042 into R-3041, #1853, 2026-12-24.

**The mechanism.** A sync that skips a side judges a track it could not read by where Tidal lists it against the order kept before (R-3042, `pair_write._unseen`). Where that sync finishes a stopped write's order, the moves between the two were our own, the stop's or that sync's, and nothing there says so: a track they carried is kept as moved by a person. Once it reads, Tidal's order leads for it. R-3050 is of the same function, by another path: tracks not read at several skipped syncs, and no stop.

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3, 4; rekordbox put to 2, 4, 1, 3, the sync stopped at its first move, and track 4 served with no title while a sync that skipped rekordbox finished it; then 4 reads and rekordbox is put to 2, 1, 4, 3: the next sync leaves both sides 2, 4, 1, 3. Over 56 such histories with the order made in rekordbox, 32 end so with #1853, and the same 32 on `main` before it, whether or not Tidal served an older list between. With the order made on Tidal instead, all 56 end right with #1853 and none did before. No track is lost.

**Closes when:** a track not read at the sync that finishes a stopped order is kept as moved only where it stands off the way those moves went, driven through `sync pair`, and a move a person made of it off that way still leads. An issue: the order a person made is undone and the pair said synced.

**Closed 2026-12-24, #1874.** At a sync that finishes a stopped order, tracks not read are asked together whether the stops' own moves, no more than may have been sent, put them beside the ones that read where they stand; if so each is judged where those moves began too. One off that way is judged as before, and what that leaves is a residual of its own.

---

## R-3061. After a sync finished a stopped sync pair's moves with a side skipped, a Tidal order a person makes that Tidal stood in earlier is still undone

**Found:** at the build of R-3041, #1853, 2026-12-24.

**The mechanism.** Once such a sync finished the order, another order on Tidal is a person's, except one Tidal is known to have stood in since the last whole sync: the snapshot's, where any stop's moves or a later sync's began, went and passed through, or one a sync read there before a later one wrote or took another. Tidal can serve any of those again, and nothing in a list says which it is (`pair_plan._since_finished`).

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its first move and a sync that skipped rekordbox finished it; Tidal put to 2, 1, 3, 4 or 3, 2, 1, 4: the next sync that writes leaves both sides 4, 3, 2, 1, as before #1853. Put to 1, 2, 3, 4 the pair is left out and nothing is written, as before. New with #1853: finished as 1, 3, 4, 2 instead, which passes 4, 2, 1, 3 and 3, 4, 2, 1, Tidal put to either was taken once syncs that skipped Tidal had read it settled, and is now undone. No track is lost, and an order Tidal is not known to have stood in leads.

**Closes when:** a list says when it is from, or six hours past the finishing sync such an order is read as a person's, driven through `sync pair`. An issue: the order a person made is undone and the pair said synced. Until then an old order is never read as a person's, which #1853 asked for.

**Closed 2026-12-24, #1875.** Past six hours from the moves that finished the order, sent and read back, two readings from after them make an order Tidal is known to have stood in a person's (`pairs.OrderLeft.finished_at`, `pair_plan._since_finished`, `docs/restart/r3061.md`). Within them it is nobody's, as before. `tests/test_sync_pair_order_after_stop.py` drives it. An order from before the moves the stop sent is still held, and one put back where the finishing sync sent no move, or while a track is not listed, is still undone, each filed as a residual of that unit.

---

## R-3062. An add a stopped sync pair never read back, taken off both sides since and put back on Tidal, is taken off Tidal again

**Found:** at the build of R-3045, #1858, 2026-12-24.

**The mechanism.** R-3045 holds a stopped write's own add to the date Tidal gave it in the list
that write read back after it. Where Tidal's answer named the add and the connection was lost as the
order began, before any such read, there is no such date, so over one stop the track
reads as taken off in rekordbox alone, and over a second stop its date is held to that stop's time
(R-3025). The same holds where Tidal gave the add no date there, where that list may be from before
it, and for a track a later sync asked for that it did not read back either. An add whose request
raised is told by R-3026's rule instead.

**Measured cost.** Driven on fakes through `sync pair`: the next sync takes the track off Tidal, and
added once more after that it stays. Over two stops, one taken off in rekordbox alone comes back
where Tidal's clock runs ahead by more than the seconds between the add and that stop.

**The same gap, by an older list.** The write tells a list from before its add by the latest date
known there before it. A first date no record held, of an add answered and never read back or of a
person's add no sync listed, is not known: with the track off both sides and added again, a list
older than that, served to the order's reading, gives the first date, which is then kept. Taken off
in rekordbox alone after that, the track comes back where Tidal's clock runs ahead. The older list
was injected; no provider was driven serving one after a newer. The same where a continue added the
track again and was lost before its reading, since the order it began dropped the date it
had forgotten, and where a sync that recorded nothing had asked for it since the snapshot, since the
date the snapshot held of it was moved on then (R-3046).

**A continue that asks again.** Where one of a stop's adds was taken off Tidal, its continue asks for
all of them again and forgets the date read of each, so another of them, never off, is as one never
read back until a later reading of that run's dates it.

**Closes when:** a write reads the playlist back after an add it could not otherwise date, which costs
a request on a connection that has just failed. Ledger only: the card for R-3045 ruled that no
request is added for this.

---

## R-3063. A track new since the last whole sync, put on Tidal by a sync with rekordbox skipped and taken off in rekordbox since, still comes back where Tidal dates that add later than its answer reached this machine

**Found:** at the build of R-3057, #1872, 2026-12-24.

**The mechanism.** The pair keeps when that add was answered by this machine's clock, and Tidal dates it by its own. A
date past that answer reads as a person's, with no minutes over it: ten, as R-3046 allows, take a track a person put
back inside them off Tidal (R-3059), where it is kept now.

**Measured cost.** Driven on fakes through `sync pair`, as before R-3057: dated 1 or 60 seconds past the answer, the track came back on
both sides, and taken off once more it stayed off. How far Tidal's clock runs from a Mac's was not measured, nor how long its answer takes.

**Closes when:** the answer is held to a date Tidal itself gives, as R-3059's card reads one off the add's own answer
and R-3045's off a list read back after it. Ledger only, beside R-3055: it needs a clock ahead, and a second removal holds.

---

## R-3064. A track a person puts on Tidal in the moment between a sync pair's check and its own add of it reads as that sync's own

**Found:** at the review of R-3057, #1872, 2026-12-24.

**The mechanism.** The add answers each asked track the playlist holds, one that was already there among them (`outbound/adds.py`), and
each is kept as put there by that sync (R-3057). Dated before the answer, it is no person's by that rule.

**Measured cost.** Driven on fakes by a hook on the add, which stands for a person's two acts inside one command: 6 taken off in rekordbox and put on
Tidal after the check, with rekordbox skipped. The next sync takes 6 off Tidal, where it was kept before. No producer but the hook was driven.

**Closes when:** the adapter says which of the tracks it answers it found there before it asked. Ledger only: it needs both acts within
the seconds of one write.

---

## R-3065. A track the last whole sync held, taken off Tidal by a sync pair that then stopped and put back there by a person, is taken off again where that run is continued

**Found:** at the review of R-3057, #1872, 2026-12-24.

**The mechanism.** A continued run writes the plan its gates showed. The check before the write (`sync/pair_check.check`) reads what the
playlist holds, and a track the plan takes off may be there or not, so one put back since is asked off
again. Since R-3057 a track a sync itself put there is told by Tidal dating it other than the plan read (`own_adds_off`), and the run is refused. No other removal is.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3057: a track the snapshot held, off in rekordbox, the next
sync's removal landed and the run stopped after it, the track put back on Tidal, the run continued. It is taken off Tidal and
is on neither side. The same where that sync's next add failed instead. A new sync in place of the continue keeps it, where the snapshot held a Tidal date
for it; with none it goes either way, as R-3059 says.

**Closes when:** the check reads the date of every track the plan takes off, as it does of those. Earns an issue by the board bar's
(a): a track a person added is taken off their playlist.

**Closed 2026-12-25, #1880.** The check before the write asks the date of every track the plan takes off, and one still listed that Tidal dates later than the plan read refuses the run as stale with nothing written (`pair_check._put_back`, `docs/restart/r3065.md`). With no date on either side it reads as before, and a sync's own add keeps R-3057's rule. `tests/test_sync_pair_put_back_before_a_continue.py` drives it.

---

## R-3066. A track a person put on both sides of a pair since the last whole sync, read there by a sync with rekordbox skipped and taken off in rekordbox since, comes back

**Found:** at the build of R-3057, #1872, 2026-12-24.

**The mechanism.** That sync asked Tidal for nothing, so nothing is kept of the track (R-3057 keeps its own adds), and it recorded no
snapshot. The next plan finds it on Tidal alone and reads it as added there since. With no sync between the two acts it is the same.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3057: 6 put on both sides by hand, a sync with rekordbox
skipped that added 7, 6 taken off in rekordbox. The next sync put it back; taken off once more, it stayed off.

**Closes when:** a sync that records no snapshot says which tracks it read on both sides, as R-3025 moves the bases over a stop. Ledger
only: the person put it on Tidal themselves, and a second removal holds.

---

## R-3067. A track new since the last whole sync, put on Tidal by a sync with rekordbox skipped and taken off on Tidal since, is put back there

**Found:** at the build of R-3057, #1872, 2026-12-24.

**The mechanism.** The snapshot never held the track, so the next plan finds it in rekordbox alone and reads it as added
there. Since R-3057 the pair keeps that Tidal answered that sync's add (`Pair.asked`, `pair_stopped.LANDED`), and that is not
asked of a track the list does not show. R-3057 is the other way round, a removal made in rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3057. 6 added in rekordbox, a sync with rekordbox skipped, 6
taken off on Tidal: the next sync adds it on Tidal again and keeps it in rekordbox, the gate listing an addition.
Taken off there once more, it stays off both sides.

**Closes when:** a track that sync's add is known to have put on Tidal, gone from a list known to be from after it and its
row still in rekordbox, is read as taken off. Earns an issue by the board bar's (c): a removal has to be made twice.

**Closed 2026-12-25, #1881.** The pair also keeps which membership of the rekordbox playlist that add was for (`pair_stopped.MEMBER`), and the next plan reads the track as taken off where that membership is still there and the list is known to be from after the add (`pair_plan._own_adds_off_there`, `pair_held.known_gone`, `docs/restart/r3067.md`). `tests/test_sync_pair_own_add_off_on_tidal.py` drives it. Where the list cannot be told from an old one it goes back on Tidal as before, filed apart.

---

## R-3068. A pair left empty on Tidal by a second sync with rekordbox skipped waits up to six hours for a track a person then puts back there alone

**Found:** at the review of R-3057, #1872, 2026-12-24.

**The mechanism.** The second sync took off a track the first had put there, the only one on the list. A list of that track alone is
then the list from before the removal as well, so the plan leaves the pair out for six hours (`pair_held.left_by`, R-3026), as it does where
that first add raised.

**Measured cost.** Driven on fakes through `sync pair`: the pair is named as not synced, the message is true, nothing is written, and past the six hours both sides hold
the track. Before R-3057 the next sync added it at once, since the removal had not been made.

**Closes when:** such a list is told by Tidal's date of the track, later than the removal. Ledger only: nothing is lost, and it ends by itself.

---

## R-3069. A row matched to a track Tidal lists with no title or artist, whose ISRC another row carries too, is put where Tidal lists it at the sync after one that skipped rekordbox

**Found:** at the review of R-3051, #1867, 2026-12-24.

**The mechanism.** R-3051 places a row no past sync linked only where its match is certain. A sync that skips rekordbox records the match as a link whatever it rests on, and a later sync of a synced pair places a row a past sync linked (R-3043) without asking again. A first sync asks again.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: 5 added on both sides of a synced pair while it does not read, row 3 carrying its ISRC as well, rekordbox skipped once; the next sync put 5 where Tidal lists it.

**Closes when:** a link says whether its match was certain. Ledger only: the place taken is the one Tidal has for the track the pair holds the row to be.

---

## R-3070. Where a track Tidal lists with no title or artist has its row replaced by another of the same recording, the place rekordbox gave it can be undone a sync later

**Found:** at the build and review of R-3051, #1867, 2026-12-24.

**The mechanism.** A place rekordbox gave such a track is owed to Tidal until it reads, and is told from the snapshot, which names the row that held it (`_unread_followed`). R-3051 leaves a row matched since where it is while one the snapshot held is gone. Two ways past that are as they were: a sync that skips a side records the new row's link over the old one's and moves no snapshot, so at the next the row is one a past sync linked and nothing is owed for it; and a row put in while the old one stays in the collection, whose link still names the track. R-3053 is the opposite fault, a place Tidal gave kept from its row after a skipped side.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced. Row 4 removed from the collection and imported again as 9 in the same place, with either side skipped at the next sync, the one after left rekordbox at 1, 2, 3, 9, and with 4 read again both sides stayed so. With 9 put in place of 4 and 4 left in the collection, the first sync kept the place and the second left 1, 2, 3, 9. No track is lost.

**Closes when:** the place stands in both, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.

**Closed 2026-12-25, #1883.** A pair's record says which tracks its last whole sync left owed their place in rekordbox (`pairs.Pair.owed`), and one matched for certain to a new row since is still owed it, unless a sync that skipped a side left that row where Tidal has it or Tidal moved it alone (`docs/restart/r3070.md`). `tests/test_sync_pair_unread_replaced.py` drives it.

---

## R-3071. A match to a track Tidal lists with no title or artist counts as certain though another row of the playlist has an ISRC that could not be read

**Found:** at the review of R-3051, #1867, 2026-12-24.

**The mechanism.** `_certain` holds a match certain where no other row carries the ISRC. A row with none in rekordbox is asked of its file, and `pair_read.file_identity` answers the same empty string for a file with no ISRC and for one that is gone or on a volume not mounted, so such a row is read as carrying none. Placing nothing beside any row with no ISRC would leave the rule idle in most playlists that hold an older file.

**Measured cost.** Driven on fakes through `sync pair`: a first sync at 1, 2, 3, 4 with Tidal at 4, 2, 3, 1, 4 with no title and row 3's file gone, put rekordbox at 4, 2, 3, 1, as Tidal; `main` left 2, 3, 4, 1. The match of the row itself has always had the same blindness, and the place taken is Tidal's own, so no order made by a person was driven lost by it.

**Closes when:** the file's reader says a file it could not read apart from one with no ISRC. Ledger only.

---

## R-3072. A track Tidal withdrew that is back at the end of the playlist, with no title or artist, moves its row to the end in rekordbox though nobody moved it

**Found:** at the review of R-3051, #1867, 2026-12-24.

**The mechanism.** A row kept while its track is withdrawn (U1112) stands last in the record's order, where no list held it. A track back at the end stands where the record has it, so once it reads rekordbox's order leads. While it does not read, R-3043 leaves what was withdrawn out of the last sync's order, finds no place owed and puts the row where Tidal lists it. R-3051 holds a new release of it to the record's place and leaves the same release as it was: held the same way, a new track put first on Tidal beside it ended second.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t3` withdrawn and synced, then listed last with no title. The sync left rekordbox at 1, 2, 4, 3; with every track read it stays 1, 2, 3, 4. No track is lost.

**Closes when:** a track back at the end moves no row while nothing else on Tidal has moved, and one put on Tidal beside it keeps its place, driven through `sync pair`. An issue: an order in rekordbox is undone and the pair said synced.

**Closed 2026-12-25, #1884.** One back last moves no row where nothing the record holds has moved on Tidal, at every sync while it does not read, and a track put on Tidal beside it, then or since, keeps its place (`pair_plan._returned_unmoved`, `_with_rows_left`, `pairs.Pair.returned`, `docs/restart/r3072.md`). What it leaves is the one filed with it: a side skipped just before it reads.
---

## R-3073. Where a sync pair stops with no skipped sync before it, a move made on Tidal of a track it did not name does not lead once the track reads

**Found:** at the build of R-3049, #1865, 2026-12-24.

**The mechanism.** R-3049 has a stopped order that a later sync finishes also read the move a skipped sync before it kept. With no such sync nothing is kept, and the stop's own record does not say that a track it could not read stood elsewhere than at the snapshot. A sync with nothing to write asks no gate, so it skips nothing and keeps nothing either, whatever was answered: this is R-3049's own measured sequence, where the only change was the move of the track not read.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 1, 3, 2, 4, that sync stopped before a move; rekordbox put to 1, 4, 3, 2 and 4 read again: the next sync left both sides 1, 4, 3, 2, and the move made on Tidal was undone. No track is lost.

**Since R-3054, #1870:** that script reaches no stop, because the move of 4 now lets Tidal's order lead at that sync, and it ends as it does with every track read. What a stop from before R-3054 kept is still read as above.

**Closes when:** a stop keeps, as a sync that skipped a side does, which tracks it could not read had been moved, and the sync that finishes its order reads it, driven through `sync pair`. It builds on R-3044, #1856, which keeps the order each stop leaves. An issue: an order a person made on Tidal is undone and the pair said synced.

**Closed 2026-12-25, #1891.** Since R-3044 a stop keeps, before it sends a move, which tracks it could not read and which of them had been moved, and the sync that finishes its order now reads that where it is the only stop since the snapshot (`pair_plan._unseen_at_lone_stop`): the order is finished and the track leads where it still stands moved, unless rekordbox was put in Tidal's order since or no longer holds the track or any it passed. `docs/restart/r3073.md` has the rest, `tests/test_sync_pair_order_since.py` drives it. Two or more stops in a row with no skipped sync before them are as they were, and so is a stop after a skipped sync where the sides agree again, each filed apart.

---

## R-3074. Where a sync pair stops among its moves and one after it skips a side, a track nobody moved can lead once it reads, unless a sync had skipped a side before the stop

**Found:** at the review of R-3049, #1865, 2026-12-24.

**The mechanism.** A skipped sync after a stop compares a track it cannot read with the order from before the stop, and the stop's own moves of the other tracks past it read as a person's move of it. R-3049 judges such a track where the stopped write found it, but only where an earlier sync had skipped a side, since a lone stop was to behave as before (`pair_write._unseen`, `held.side_skipped`). Where the stopped run was continued, the continue keeps an order later than the stop, so the orders its moves can have left are not asked there either.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 2 served with no title and never moved; rekordbox put to 3, 4, 2, 1, that sync stopped at its second move; rekordbox put to 1, 3, 2, 4 and Tidal skipped; rekordbox put to 4, 3, 2, 1 and 2 read again: the next sync left both sides 3, 4, 1, 2, and the last order made in rekordbox was undone. No track is lost.

R-3050 names the same function for another cause, three skipped syncs in a row with no stop among them. R-3060 is the nearest neighbour: there the skipped sync finishes the stopped order itself, here it leaves Tidal where the stop did or a continue finished it. One change may close both.

**Narrowed by #1874, R-3060, 2026-12-25.** The case measured above ends 4, 3, 2, 1 now: after stops alone, the moves that put every track not read where it stands are asked of whether that sync finished the order or left it. The continued run is as it was, and so is a list where a person moved any one of those tracks or of the ones beside them.

**Closes when:** a skipped sync after any stop, continued or not, judges a track it could not read where the stopped write found it, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.

**Closed 2026-12-25, #1892.** R-3060 has the case measured above and the continued one right. Where a person moved other tracks on Tidal since, and none of those not read had to be moved from any order the last stop's moves can have left (`StoppedWrite.ways`), R-3060's question is asked of that order and not of the list (`pair_write._unseen`, `docs/restart/r3074.md`). `tests/test_sync_pair_order_since.py` drives it. A move a person made of one not read leads as it did, unless they moved others past it after (a residual of its own), and with two of them, one moved, both are judged as with no stop.

---

## R-3075. A track put back on Tidal exactly where a stopped sync's move, sent and never landed, would have left it still leads once it reads

**Found:** at the review of R-3049, #1865, 2026-12-24.

**The mechanism.** A stopped write whose last move was sent and never read back may or may not have landed it (`StoppedWrite.ways` holds both orders). Tidal standing in the order that move would have left reads as the write's own doing, so a track known moved before the stop is still moved. A person who put it back by hand to that same order looks the same.

**Measured cost.** Driven on fakes through `sync pair` by the review: the stopped order is finished and an order made in rekordbox since is undone, where before R-3049 it led. It needs the move not to have landed and the person to have made the same change by hand. No track is lost.

**Amended 2026-12-25, #1892.** Since R-3060 the same listing is read as the stop's own doing after a stop with no skipped sync before it too, and since R-3074 also where a person moved other tracks: a person who makes by hand the very move that was sent and never landed no longer leads there. The track nobody moved, whose move did land, leaves the same listing. Nor can a list be told apart where the stop's last move is not known to have landed and another track moved since reads, from the order before that move, as a move of the one not read: that one still leads, though nobody moved it.

**Closes when:** never by what Tidal lists, since the two histories leave the same listing. Not an issue: rare, and the order is one move to put right.

---

## R-3076. After a sync pair stopped at its add with an order still owed to Tidal, a person's move there of the added track alone is undone by the next sync

**Found:** at review round one of R-3044, #1856, 2026-12-24.

**The mechanism.** Whether a stop's add landed is not known, so where it owed Tidal an order the next plan sets that track aside when it asks whether Tidal still stands as the stop left it. A Tidal order that moves only that track then reads as no change, and the owed order is sent. An add lands at the end of a Tidal playlist, so one found anywhere else, with no move sent, was put there by a person, which nothing asks. A stop that owed no order keeps where each side was left (R-3044), so the same move leads there.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3044. A pair synced as 1, 2, 3; 4 added and rekordbox put to 3, 4, 2, 1; the add of 4 landed and the sync stopped there, rekordbox applied or skipped; Tidal put to 1, 4, 2, 3 or to 4, 1, 2, 3: the next sync left both sides 3, 4, 2, 1. No track is lost.

**Closes when:** a track a stopped sync was adding, listed on Tidal anywhere but after every track that sync read there, reads as moved by a person where that sync sent no move, driven through `sync pair` beside an add that never landed and two adds of which one did. An issue: the pair is said to be synced and the order a person made is undone.

**Closed 2026-12-25, #1894.** Where a stop sent no move, a track it asked Tidal for that stands there before one that stop read was put there by a person, and Tidal's order leads (`pair_stopped.adds_moved`, `docs/restart/r3076.md`). Tidal's dates must show the add to be that stop's and the other there before it, or a list from before the last whole sync, served again, would lead. `tests/test_sync_pair_stopped_add_moved.py` drives it. One moved only past tracks a sync added since that whole one, and a pair's first sync, are filed apart.

---

## R-3077. A track taken off Tidal and added back there since the last sync pair reads as a Tidal reorder, and leads over an order made in rekordbox

**Found:** at review round one of R-3044, #1856, 2026-12-24.

**The mechanism.** Tidal puts an added track last, so one taken off and added back has changed place among the others. The order rule reads places alone, so Tidal counts as reordered, and where rekordbox was reordered as well Tidal leads. After a whole sync, or one with a side skipped, that is as it was; R-3044 judges a stop alone by the same rule, where the snapshot, which that track was not in, judged before. Beside a stopped write still standing the track is left out (`plan_pair`), told by the date Tidal gives it and by standing last, but only where the snapshot held it: one brought in since has no date there to be read against.

**Measured cost.** Driven on fakes through `sync pair`. 4 added second on Tidal, the sync stopped at its add of 5, then 4 taken off Tidal and added back last, and rekordbox put to 3, 2, 1, 4, 5: the next sync left both sides 1, 2, 3, 4, 5, and before R-3044 3, 2, 1, 4, 5. It needs the same track off and on again and a rekordbox reorder between two syncs. No track is lost, and rekordbox put in the order again leads.

**Closes when:** a track added back on Tidal since the last sync, told by the date Tidal gives it and by standing last, is left out of what says Tidal was reordered, driven through `sync pair` after a whole sync, one that skipped a side and one that stopped which first brought it in. Ledger only: the rule is the one the guide states, a person who put a track elsewhere on Tidal moved it.

---

## R-3078. Where several tracks were moved on Tidal between skipped sync pairs, a track Tidal lists with no title or artist can be read as moved there by a person when its neighbours were, and a place rekordbox gave it that Tidal never took is then undone

**Found:** at the review of R-3053, #1869, 2026-12-24.

**The mechanism.** Which of the unread tracks a person moved on Tidal is read as the fewest moves that make one order of the other (R-3042), and where two answers are as short, one is taken. A track so read as moved follows Tidal, so rekordbox's place for it is no longer owed (R-3053). Where a person moved its neighbours instead, the place rekordbox gave it goes.

**Measured cost.** Seen by a random model of the planner in 13 of 256,000 scripts, and two of those driven on fakes through `sync pair`. In one, 1 and 2 served with no title, seven moves over three syncs that each skipped a side, then both read. The end was Tidal's own order, 4, 1, 3, 2, where before R-3053 it was 2, 4, 1, 3. The two orders cannot tell the cases apart, and no track is lost.

**Closes when:** a real pair shows it, or the moves are known from something other than the two orders. Ledger only.

---

## R-3079. After a stopped sync pair whose order a later sync that skipped a side has passed, a track Tidal lists with no title or artist still keeps rekordbox's place though Tidal's order led that sync, and once it reads both sides are put in rekordbox's order

**Found:** at the review of R-3053, #1869, 2026-12-24.

**The mechanism.** R-3053 has the order a skipped sync keeps say whose place each row stands in, and says nothing where a stopped write is on record, since a plan beside one places no such row (R-3043, R-3052). A stop stays on record until a whole sync passes it, so a skipped sync that took another order than the stopped one, and was finishing nothing, says nothing either (`rekordbox_owed` stays None in `plan_pair`), and the next sync judges by how the sides stood, as before R-3053.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped before its first move with rekordbox skipped; then rekordbox put to 2, 4, 3, 1 and Tidal to 1, 4, 3, 2, and a sync skipped rekordbox. The next left rekordbox at 4, 3, 1, 2 and Tidal at 1, 4, 3, 2, and with 1 read again the one after put Tidal to 4, 3, 1, 2. No track is lost.

**Closes when:** a sync that skips a side and finishes no stopped order says what is owed though a stop is on record, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced. Not the finish of a stop that skipped rekordbox (R-3052).

**Closed 2026-12-25, #1896.** Beside a stop with nothing left to finish, what is owed is read off the order a sync since it kept, or the one the stop kept before it asked Tidal anything, where no stop sent a move (`_says_owed`, `docs/restart/r3079.md`). `tests/test_sync_pair_unread_passed_stop.py` drives it. A whole sync straight after the stop, a stop that sent moves and one tried again are filed apart.

---

## R-3080. Where Tidal's order leads a sync pair and one of two tracks Tidal lists with no title or artist follows Tidal while the other keeps its place behind its rekordbox neighbour, rekordbox is put in an order neither side had, and once they read Tidal is put in it too

**Found:** at the review of R-3053, #1869, 2026-12-24.

**The mechanism.** Where Tidal's order leads, an unread track's row either follows Tidal (R-3043, R-3053) or keeps its place behind its neighbour in rekordbox, because rekordbox's place for it is still owed. With one row of each kind the merge places one by Tidal and the other by a neighbour that has itself moved, so the finished order can be one that nobody made. Nothing says so at the gate beyond the rows that move.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4 with 1 and 3 served with no title, rekordbox put to 1, 2, 4, 3, a whole sync, then 4 put to the head on Tidal (4, 1, 2, 3). The next sync wrote rekordbox 4, 3, 1, 2, and with both read again the one after wrote Tidal the same. This is so before R-3053 too. With the first sync skipping rekordbox the end is the same since R-3053, and was 1, 4, 3, 2 before it, which nobody had made either. No track is lost.

**Closes when:** a row whose place is still owed to rekordbox is placed so that the order written is the one Tidal has with that row alone moved, or the plan says which rows it could not place, driven through `sync pair` with two unread tracks. An issue: an order a person made on Tidal is undone and the pair said synced.

**Closed 2026-12-25, #1897.** Beside a row that follows Tidal, one kept in rekordbox's place goes in Tidal's order where every other track stands on the side of it rekordbox has it on (`pair_merge.standing_as`), and one with no such place is named at the gate and in the warning (`docs/restart/r3080.md`). `tests/test_sync_pair_two_unread.py` drives it. One such track alone, and the finish of a stopped order, are filed apart.

---

## R-3081. Where Tidal's order leads and a sync that skipped rekordbox added a row last on Tidal, the row a person put in rekordbox just before a track Tidal lists with no title or artist goes behind it on both sides

**Found:** at the review of R-3052, #1868, 2026-12-24.

**The mechanism.** Tidal adds a track last, behind a track it lists last with no title, and a sync that reads no other order owed sends none, so nothing on Tidal says the row was put before it. R-3043 then places the unread track's row where Tidal lists it, ahead of the new one (`pair_plan`, where the merge is handed `listed_order`). R-3052 keeps such a row before it where a stopped order is finished, and nowhere else.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title and Tidal put to 4, 3, 2, 1, synced; 6 added in rekordbox between 2 and 1, rekordbox skipped, then a whole sync: both sides end 4, 3, 2, 1, 6. With every track read they end 4, 3, 2, 6, 1. No track is lost.

**Closes when:** a row put just before such a track in rekordbox since Tidal's order was taken stays before it, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.

**Closed 2026-12-25, #1900.** A row a sync Tidal's order led added last there, rekordbox skipped, that its kept order says is owed rekordbox's place and that nobody moved since, is put before that track on both sides by the next sync Tidal's order leads (`pair_plan._added_last`, `pair_plan._put_before`). Where the track reads again first, and where that sync also moved the row up Tidal's list, it still goes behind (`docs/restart/r3081.md`).

---

## R-3082. Where Tidal was reordered after a stopped sync pair that skipped rekordbox, the row of a track Tidal lists with no title or artist stays where rekordbox had it, and once it reads both sides are put in rekordbox's order

**Found:** at the build of R-3052, #1868, 2026-12-24.

**The mechanism.** R-3043 places such a row where no stop is unsettled, and R-3052 where a sync finishes a stopped order. Where a person moved a track that reads on Tidal since the stop, nothing is finished and Tidal's order leads as theirs, but neither rule is asked, so the row stays behind its neighbour in rekordbox (`plan_pair`, the branch that asks `_unread_followed` only with no stopped write). R-3053 is the same loss after a skipped sync, and R-3051 on a first sync, neither after a stop.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, rekordbox skipped at its gate and the sync stopped at its add; then Tidal put to 1, 3, 4, 2, 5. The next left rekordbox at 3, 4, 2, 1, 5, and with 1 read again the one after put Tidal there too. No track is lost.

**Closes when:** a sync Tidal's order leads after such a stop places the row where Tidal lists it, unless rekordbox's place is still owed to Tidal, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

**Closed 2026-12-25, #1901.** Where the account was reordered since a stop that says the order it owed rekordbox's rows and sent no move, each row that order holds goes where Tidal lists its track, if the release that placed it is still its first there, and one it leaves out keeps rekordbox's place unless its track surely moved on Tidal since (`pair_plan._since_followed`). After a stop that sent moves only a track surely moved since the settled reading is placed (`docs/restart/r3082.md`).

---

## R-3083. A track Tidal lists twice is dated by its first copy alone, so a sync pair about to take it off refuses where that copy went first, and misses a second copy a person added

**Found:** at the build of R-3065, #1880, 2026-12-25.

**The mechanism.** The listing gives each track one date, its first copy's (`intake/cli._added_dates`). Once that copy is off, the
copy left gives its own, which the check before the write (`pair_check._put_back`) reads as a put back where it is later. A removal goes by
fifty places a request, so a stop parts the two copies where a request boundary falls between them and the second request fails. A person who
takes the first copy off on Tidal between the gates and the write parts them as well. The other way round, a second copy a person adds while the
first is still listed is not told, since the date given is the first one's, and both are taken off, as before R-3065.

**Measured cost.** Driven on fakes through `sync pair` with one place a request: the continue is refused with nothing written, where before
R-3065 it finished. A new sync then takes the copy left off where Tidal dates it before the last whole sync. Where it was added since, the new sync
keeps it and puts the track back in rekordbox. The refusal loses nothing. The copy missed was driven too, and ends as it did before.

**Closes when:** the plan keeps each copy's date. Ledger only: it costs a new sync, and a removal made again.

---

## R-3084. Where a sync only found a stopped sync pair's order finished, sending Tidal no move, a Tidal order a person makes that Tidal stood in earlier is still undone

**Found:** at the build of R-3061, #1875, 2026-12-24.

**The mechanism.** The six hours past which an earlier order is a person's count from `OrderLeft.finished_at`, which only moves sent and read back say (`pair_write.order_left`). Where every move the stop sent had landed, the finishing sync sends none and has a list alone, which may be an old one while Tidal stands half way through those moves. So it says no time, and such an order is nobody's until a whole sync, which puts the owed one back. A sync since that found Tidal in another order it had left ends the time the same way.

A rule that took such a list where Tidal was not known to have stood in its order was built and taken out: a snapshot lets go of every order from before it, and the review drove a half done order into rekordbox through that.

**Measured cost.** Driven on fakes through `sync pair`: Tidal put to 2, 1, 4, 3 and synced with rekordbox skipped, rekordbox to 4, 3, 2, 1, the sync stopped at its last move, which landed; a sync that skips a side; seven hours on Tidal put to 1, 2, 3, 4: both sides end 4, 3, 2, 1 and are said synced, as before R-3061. No track is lost.

**Closes when:** the time is also said by a list read in the owed order six hours past the last move any stop sent, which no list from before them can be, counted from that reading and not again at each sync after it; driven through `sync pair`, with a half done order still never leading. An issue: the order a person made is undone and the pair said synced.

**Closed 2026-12-25, #1905.** A whole list asked for six hours or more after the last move any sync since the snapshot sent says when Tidal came to stand in the order kept, counted from that sync and not again at each one after (`pair_write.order_left`, `pairs.OrderLeft.sent_at`, `docs/restart/r3084.md`). So does one that takes another order past those hours. `tests/test_sync_pair_order_found_finished.py` drives it. Within the hours, and where no sync that skipped a side or stopped read the order kept past them, it is as before, the second filed by its record.

---

## R-3085. A whole sync pair after a stop, served an old list in the order the stop was moving Tidal to, records it as synced, and the half done order then goes into rekordbox

**Found:** at the review of R-3061, #1875, 2026-12-24.

**The mechanism.** A list in the order a stop's moves end in is taken as their landing, since no lag can serve it before every move did (`pair_plan._pending`). An order Tidal had stood in before, and was put back from, is served by a lag. The sync records it as the snapshot, which ends the stop, and Tidal's half done order then reads as a person's.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3061 and after: a pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and the sync stopped at its first move, Tidal at 2, 1, 3, 4; the next sync served 4, 3, 2, 1 from the list's start; the one after writes 2, 1, 3, 4, an order nobody made, into rekordbox. No track is lost.

**Closes when:** such a list, within six hours of the last move sent, waits for a second reading or for a read that is not paged to agree, driven through `sync pair`, with an order that did land still finished by the next sync. An issue: an order a person made is undone and the pair said synced.

**Closed 2026-12-25, #1906.** Where Tidal is known to have stood in that order before the stop, such a list within six hours of the last move sent waits for a second reading, and one that a read from further on does not agree with is told as old (`pair_held.maybe_old_end`, `pair_stopped.may_be_from_before`, `docs/restart/r3085.md`). An order that did land is finished by the next sync that agrees, and past the six hours it is as before. `tests/test_sync_pair_order_after_stop.py` drives it. A list from before a track added since, one old at every offset twice, and an order the moves passed through put back while that wait stands, are each filed as a residual of that unit.

---

## R-3086. A sync pair that adds a track to Tidal over an old list keeps that list's order as where Tidal stands, and Tidal's true order then undoes one made in rekordbox

**Found:** at the review of R-3061, #1875, 2026-12-24.

**The mechanism.** A sync that skips rekordbox and only adds a track sends no move, and is answered with the list its plan read, the track after it. Served an old one, `pair_write.order_left` keeps that order, the track in it, as where Tidal stands. Tidal's own order, the track now in it too, is then none Tidal is known to have stood in, since every order kept lacks that track (`pair_plan._since_finished`), so two readings make it a person's.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3061 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its first move and a sync that skipped rekordbox finished it; rekordbox put to 2, 1, 3, 4, 5 with 5 new, and one sync that skipped rekordbox served 2, 1, 3, 4 until its add landed: the next two syncs leave both sides 4, 3, 2, 1, 5. After a second stop, its half done order goes into rekordbox so. No track is lost. It needs the old list served at every offset, not from its start alone.

**Closes when:** the order kept after an add with no move sent is read back from Tidal, or a list that differs from what is known only by a track that sync added itself is judged with that track left out; driven through `sync pair`, with a track the finishing sync added and a person moved since still leading. An issue: an order made in rekordbox is undone and the pair said synced.

**Closed 2026-12-25, #1904.** A sync that finishes a stopped order and only adds a track keeps, beside the list's order, the others Tidal may stand in with the track last, and none of them is read as a person's until a list holding that track shows none of them (`pairs.OrderLeft.may_stand` and `added`, `pair_stopped.told_since`, `docs/restart/r3086.md`). Tidal is asked for nothing more. After a second stop its half done order stays out of rekordbox, and a track a person moved since still leads. `tests/test_sync_pair_order_after_stop.py` drives it. The same with no stop at all, with moves sent beside the add, or with an old list kept before the add after a second stop is not covered, each filed as a residual of that unit.

---

## R-3087. After a sync finished a stopped sync pair's moves with a side skipped, putting Tidal back to an order from before the moves the stop sent leaves the pair out however long you wait

**Found:** at the build of R-3061, #1875, 2026-12-24.

**The mechanism.** `pair_plan._pending` runs before the order is judged and knows the stopped write alone, not that a sync since finished it. A list on that write's way short of the moves it sent may be from before a move that landed, so the pair is held, for as long as it reads so. Past six hours from the finishing sync an older list is no longer the likely reason (R-3061), but the hold does not ask. Letting it through takes a pair refused today, which the card forbade.

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its first move and a sync that skipped rekordbox finished it; seven hours on Tidal put to 1, 2, 3, 4, or, the stop having come at its third move, to 2, 1, 3, 4: every sync leaves the pair out, writes nothing, and says the ways out, moving the playlist off that order in Tidal or releasing the pair. No track is lost and nothing false is said.

**Closes when:** the hold is let go past the same six hours where the stop's moves are known finished, two readings from after them agreeing, driven through `sync pair`. Ledger only: the pair says it was not synced and how to go on.

---

## R-3088. An earlier Tidal order put back while Tidal serves the playlist without one of its tracks is still undone six hours after a stopped sync pair's moves were finished

**Found:** at the review of R-3061, #1875, 2026-12-24.

**The mechanism.** A list served short of a track does not say where the rest stands, so past the six hours it is judged as it was (`pair_plan._since_finished`). A sync that skips a side while it is short keeps an order pieced together from the list and what was known, and the hours end there, so the whole list, once served, is not read as a person's either.

**Measured cost.** Driven on fakes through `sync pair`: finished as 4, 3, 2, 1, seven hours on, Tidal put to 2, 1, 3, 4 with 2 not listed for three syncs that skipped rekordbox, then listed again: both sides end 4, 3, 2, 1, as before R-3061. No track is lost.

**Closes when:** a sync served short, one side skipped, keeps the order it knew and its hours, and the first whole lists after it are judged against that. Ledger only: it needs a short list at the syncs beside the reorder.

---

## R-3089. A pair whose Tidal playlist holds a place no listing shows is left out of every sync while a track a skipped sync put there is gone from it

**Found:** at the review of R-3067, #1881, 2026-12-25.

**The mechanism.** `pair_held._doubted` has a list without such a track read again on every page past the first track, however
long ago the pair was written. A video at a place the count and the listing leave out moves every later place by one, so that
read never agrees and the pair is left out as served stale. Before R-3067 it was asked for six hours alone.

**Measured cost.** Driven by the review on a fake with a hidden first place: the pair was still left out 31 hours on, a track
added since not synced either. Nothing is written. Whether Tidal gives a video such a place is not measured (R-2989).
Taking the row out of rekordbox ends it.

**Closes when:** R-2989 is measured, or six hours on such a list is read as before. Ledger only: its input is not known to exist.

---

## R-3090. A track taken off on Tidal and then out of rekordbox by a sync with Tidal skipped comes back to rekordbox over an old list

**Found:** at the build of R-3067, #1881, 2026-12-25.

**The mechanism.** With Tidal skipped no snapshot is recorded, and what the pair keeps as last left there (`Pair.left`) still
holds the track, so a list from before the removal is what is expected and is asked about no more. What was kept of the
add went with the row, so the track reads as added on Tidal. Keeping it was tried and is worse: a row taken out wrongly
then took the track off Tidal too.

**Measured cost.** Driven on fakes through `sync pair`: the row is back in rekordbox, the track not on Tidal, until taken off once more.

**Closes when:** a sync that takes such a row out says so in what the pair keeps as left. Ledger only: nothing is lost.

---

## R-3091. A track new since the last whole sync, put first or second on Tidal by a sync with rekordbox skipped and taken off on Tidal since, is still put back there for six hours

**Found:** at the build of R-3067, #1881, 2026-12-25.

**The mechanism.** A list read again past its first track says nothing of that place (R-2964). Where no track that sync
left ahead of this one is listed past the first place, the list from before the add and a right one can look alike to that
read, so `pair_held.known_gone` answers no and the plan reads the track as added in rekordbox, as before. So also where
one track or none is left on Tidal, whatever the hours since, since a person may have put the track back alone and be
served the list from between (`sync pair` took its row out over one, found in the second review round), and where the list shows a track the last write did not leave and Tidal does not date since
(another release Tidal swapped in, a stopped sync undone by hand), and while a stopped order stands on the pair.

**Measured cost.** Driven on fakes through `sync pair`. 6 put first by that sync and taken off on Tidal: the next sync
puts it back there and keeps its row. Taken off once more, it stays off both sides. Six hours after the pair's last sync
it is read as taken off, except beside a stopped order or with one track or none left there, where taking it off once
more holds.

**Closes when:** a read of the first place that no old list answers is found. Ledger only: nothing is lost, the other way
would take a row out of rekordbox for a track Tidal holds, and it ends by itself or on a second removal.

---

## R-3092. Six clauses beside the rule on a track taken off on Tidal are reached by no test, each reverted alone with no failure

**Found:** at the second review round of R-3067, #1881, 2026-12-25.

**The mechanism.** In `pair_check._as_planned`, `not steps.has(STEP_ACCOUNT)` and the `+ 1` on the pages read; in
`pair_check`, the comparison with the list the plan read, which chooses a sentence; in `pair_held.known_gone`, a time that does
not read; in `pair_write.rows_of`, `landed and`; and in `pair_plan`, `listed_order` before `account_now`.

**Measured cost.** None found. Each was reverted alone against the four pair test files nearest it with no failure, and no input driven
changed what is written. The fake serves its live pages past the first, so the `+ 1` cannot be reached by it.

**Closes when:** each has a test that fails without it, or is taken out. Ledger only: no user facing effect shown.

---

## R-3093. A track a skipped sync put on Tidal is taken out of rekordbox where a person moves it first there, takes the first track off, and the list from before the add is then served

**Found:** at the build of R-3067, #1881, 2026-12-25.

**The mechanism.** The rule that keeps a track that stood first or second (`r3067-first-or-second-goes-back.md`) says a track cannot stand at the first place unseen while one left ahead of it is
listed further on, which holds unless a person moved it. With the first track taken off as well, the old list and the
right one differ in the first place alone, which the read from the second track agrees with (R-2964).

**Measured cost.** Driven on fakes through `sync pair`: 6 put on Tidal last, moved first there and 1 taken off, then the list
from before the add served. 6 leaves the rekordbox playlist, listed at the gate as a removal, and stays on Tidal. The pair is
held while the list differs from the record in its first track alone, and six hours on the next sync brings 6 back and
takes 1 out. Before R-3067 the row stayed.

**Closes when:** R-2964's first place can be read. It takes a move, a removal and an old list, from before
the add within six hours of it or from between a person's own edits at any time, and the track comes back by itself, with a side skipped or a write failed beside it too.
Earns an issue, #1907: a row a person keeps leaves their rekordbox playlist, which it did not before R-3067.

**Closed 2026-12-25, #1907.** For six hours after the add, a list without the track is not taken as saying it was taken off: the pair is left out, nothing is written, and the warning says why (`pair_plan.plan_pair`, `docs/restart/r3093.md`). A track a person did take off reads the same, so it leaves rekordbox once those hours are over. The list from between two edits of a person's own, past those hours, is filed apart.

---

## R-3094. The check before the write says a pair was synced lately, and to continue, where a person added on Tidal more than six hours after that sync

**Closed 2026-12-25, #1908.** Past six hours the sentence says how many hours ago the last sync on record was, and a list that shows a track Tidal dates after the plan names a new run (`docs/restart/r3094.md`).

**Found:** at the second review round of R-3067, #1881, 2026-12-25.

**The mechanism.** A plan that takes a row out for a track gone from Tidal has its list read again before the write,
however long ago the pair was written. Where that read says the list is old and it is not the plan's own, `pair_check` uses
the sentence for a pair synced lately and advises to continue the run.

**Measured cost.** Driven on fakes through `sync pair`: seven hours after a sync, 6 taken off on Tidal, then 7 and 6 added there while the
gate waited, the list with 7 alone served. Refused with nothing written, as it must be, but the sentence is wrong and the
continue it advises is refused in turn, since the list has gained tracks. `main` says so at once and names a new run.

**Closes when:** the sentence reads the hours, and the advice whether the list gained tracks. Its issue is #1908, since the refusal said something false and advised a step that cannot finish.

---

## R-3095. A track Tidal withdrew, kept by a sync that skipped rekordbox and offered again since, is read as taken off by a person

**Found:** at the review of R-3067, #1881, 2026-12-25.

**The mechanism.** A sync that skips a side records no snapshot, so not that the track was kept for Tidal withdrawing it
(`kept_off`, U1112). Offered again and not back on the playlist, the next plan asks and is told yes.

**Measured cost.** Driven by the review on fakes: the row is taken out of rekordbox, listed at the gate as a removal. Before
R-3067 a track no snapshot held went back on Tidal instead; one a snapshot holds has always been taken out so. That Tidal
offers a withdrawn track again is not measured.

**Closes when:** a sync that skips a side keeps what it kept off beside the snapshot. Ledger only: the input is not known to exist.

---

## R-3096. A move a person makes of a track Tidal gives no title, between a stopped sync pair and the sync that finishes it, is not kept where it reads as unmoved against the older order

**Found:** at the build of R-3060, #1874, 2026-12-24.

**The mechanism.** At the sync that finishes a stopped order with a side skipped, a track not read is kept as
moved only where it stands elsewhere than in the order last kept, by the fewest moves (`pair_write._unseen`,
R-3042). R-3060 takes a move away from a person where the stop's own moves explain it, and never adds one. So a
move made off the way those moves went, to a place that reads as unmoved against that older order, is still not
kept, though the stopped moves say that a person made it. R-3050 is of the same function by another path, a
track not read at several skipped syncs and no stop.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3060. A pair synced as 1, 2,
3, 4; rekordbox put to 3, 1, 4, 2 and the sync stopped once every move had landed; track 2 served with no title
and Tidal put to 2, 3, 1, 4, off that way; a sync that skipped rekordbox finished the order; then 2 reads and
rekordbox is put to 4, 1, 2, 3: both sides end 4, 1, 2, 3, where Tidal's order, 2, 3, 1, 4, should lead as both
sides had changed. Four of 90 random histories end so, on `main` and on the branch alike. Without the
later order in rekordbox nothing is lost. No track is lost.

**Closes when:** a track off the way those moves went, while the ones that read are on it, is kept as moved, and no
older list Tidal serves again reads so, driven through `sync pair`. An issue: the order a person made on Tidal
is undone and the pair said synced.

**Closed 2026-12-25, #1914.** Such a track is kept as moved from the order the stop's moves left Tidal in (`pair_write._moved_off`), marked as told from one list, and leads only while Tidal is still read with it off there (`pair_plan._unseen_moved`, `docs/restart/r3096.md`). Not from an order Tidal is known to have stood in since the snapshot, nor while one from before it may still be served, six hours from it, when a list cannot tell the two apart and it ends as before. One made and undone since is still read as a person's, a residual of its own. `tests/test_sync_pair_order_after_stop.py` drives it. Where the sync that finishes the order sends moves of its own it is as it was, a residual of that unit.

---

## R-3097. A track a sync asked Tidal for itself where no date of that add could be read, taken off both sides and put back on Tidal within ten minutes, is taken off there again

**Found:** at the build of R-3059, #1873, 2026-12-24.

**The mechanism.** What is left of R-3059. A sync's own add is held to the date Tidal's answer gave it. Where there is
none, the ten minutes of R-3046 stand: the answer was lost, the track was left out of it and found by the read
back, the playlist was served from before the add or gave no date, or the add was one of a second or later
request, after 100 tracks, that failed, where the adapter does not tell one never sent from one in doubt.

**Measured cost.** Driven on fakes through `sync pair`: put back on Tidal two minutes on, the next sync takes the
track off there, as before R-3059, and added once more after that it stays.

**Where the date could be had.** A read back lists each track with its own date, and so does the next sync's listing while the
track stands on both sides. Neither is held.

**Closes when:** those dates are held in place of the ten minutes. Ledger only: it needs a lost answer or a stale
one, and then three acts inside ten minutes.

---

## R-3098. The date a sync holds its own add to is the playlist's, and how it stands to the date Tidal gives the track was never seen on a live account

**Found:** at the build of R-3059, #1873, 2026-12-24.

**The mechanism.** `last_item_added_at`, which the client reads inside its add, says when a playlist's last track was
added. The plan compares it with the date Tidal lists for the track. Nothing here shows the two are the same moment, so
`OWN_ADD_OVER` holds a minute over it, a choice and not a measured fit.

**Measured cost.** None seen, since no live account was asked. On fakes, a track dated more than a minute after its playlist, taken off
in rekordbox alone, would come back on both sides, which R-3046 ended. Dated within it, it stays off, driven at 30
seconds. A person's put back inside the same minute is taken off: with Tidal's clock more than about nine minutes ahead
that is new, since it is dated past the ten minutes that stood before (4 of 4 at 700 and 3600 seconds ahead).

**A second way in, by old readings.** Where the plan's listing, the adapter's own and the opened playlist all lack a person's add
from more than a minute before, and the reading inside the sync's add is from between the two, the date is the person's and the count
beside it agrees. The sync's own add, off in rekordbox alone since, then comes back where Tidal's clock runs ahead, driven at
300 seconds; clocks level it stays off. The readings were made by a fake; no provider was seen serving them.

**Closes when:** an attended sitting reads both dates of one add, and the minute is cut to what it shows. Ledger only.

---

## R-3099. A track Tidal withdrew that is back at the end of the playlist with no title or artist moves its row to the end in rekordbox where a sync skips a side and the track reads at the next

**Found:** at the review of R-3072, #1884, 2026-12-25.

**The mechanism.** A sync that skips a side keeps the order each stood in and which side led (R-3038). While the track does not read neither side's order reads as changed, so Tidal leads by default, and that is kept as if Tidal's order were owed to rekordbox. Once the track reads, Tidal stands as that sync kept it, so its order leads again and the row goes to the end. With no side skipped rekordbox's order leads there, since the two sides then stand apart at the snapshot.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t3` withdrawn and synced, then back last with no title and either side skipped. That sync left rekordbox at 1, 2, 3, 4, and with the track read the next left both at 1, 2, 4, 3. No track is lost.

**Closes when:** a sync that holds such a row and skips a side keeps rekordbox's place as the one owed, driven through `sync pair` with the track read at the next. An issue: an order in rekordbox is undone and the pair said synced.

**Closed 2026-12-26, #1917.** The sync that skips a side records which such rows it left in place, and the next leaves them there, read or not, where nothing else on Tidal has moved (`pairs.OrderLeft.returned`, `pair_plan._held_since`, `docs/restart/r3099.md`). `tests/test_sync_pair_unread_returned.py` drives it. A stop after the skipped sync and a withdrawal a skipped sync was the first to miss are filed apart, and a row with no title beside one new on both sides is R-3106's.

---

## R-3100. After a sync pair stopped at its add with an order still owed to Tidal, a person's move there of that track past only tracks a sync added since the last whole one is undone by the next sync

**Found:** building R-3076, #1894, and at its review round one, 2026-12-25.

**The mechanism.** R-3076 tells a person's move of a track a stopped sync was adding by where it stands: an add lands last, so one before a track that sync read there was moved. A track the same sync added itself says nothing, since in which order Tidal puts and dates the tracks of one request was never measured, and what a sync is known to have added since the snapshot is kept without saying which sync it was. So a move past those alone reads as no move, and the owed order is sent. A pair no sync has finished yet is as it was too, whatever track was passed, with no snapshot to say which dates are from an older list; that was not driven. The same before R-3076.

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3; 4 and 5 added and rekordbox put to 3, 4, 2, 5, 1; both adds landed and the sync stopped there, rekordbox applied or skipped; Tidal put to 1, 2, 3, 5, 4: the next sync left both sides 3, 4, 2, 5, 1. No track is lost, and a move of either past a track that was there before leads.

**Closes when:** a sitting shows in which order Tidal puts and dates the tracks of one add, and a stop's add standing before another reads as moved by a person where that order says so. Ledger only: it needs new tracks changed only with each other between a stop and the next sync.

---

## R-3101. After a sync pair stopped at its add with an order still owed to Tidal, an old list Tidal serves again, holding that track elsewhere from minutes before, can read as a person's move of it

**Found:** at review round two of R-3076, #1894, 2026-12-25.

**The mechanism.** R-3076 tells that stop's own add from the same track in an older list by the date Tidal gives it, and by each order the pair keeps as known. Two older lists pass both. One is from before the last whole sync, where Tidal's clock runs ahead of this machine's by more than the time between the old add and that sync, which let go of the orders kept before it. The other holds the track where a person put it on Tidal and took it off again, no sync between, within ten minutes of the stop.

**Measured cost.** Driven on fakes through `sync pair`: the first in 8 of 8 with the clock 70 to 900 seconds ahead of an add dated 60 seconds before that sync, and none at 50 or less; the second in 2 of 2. The old list goes into rekordbox and the order made there is lost on both sides. No track is lost. It needs every read of the playlist, at any offset, to serve the old list, and the track added, taken off and added again within minutes; neither that serving nor how far Tidal's clock stands from a Mac's was measured.

**Closes when:** a sitting measures Tidal's clock against the Mac's and whether every offset can serve an old list, and a stop's add is told from the track in one by what that write itself read. Ledger only: its input was never seen produced.

---

## R-3102. After two stopped sync pairs in a row with no skipped sync before them, a move made on Tidal of a track Tidal named at neither does not lead once the track reads

**Found:** at the build of R-3073, #1891, 2026-12-25.

**The mechanism.** R-3073 reads what a stop kept of a track it could not read only where it is the one stop since the snapshot (`_unseen_at_lone_stop`). As built, what a second stop kept could be the first one's own moves, and a track nobody touched then led over the last order made in rekordbox. R-3060 landed since and keeps no such move as a person's (`pair_write._unseen`), so the limit may now be more than is needed. It was kept at the merge, since what lifting it writes on both sides had no review.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3073: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 1, 3, 2, 4 and that sync stopped at its first move, the next left the pair out; rekordbox put to 2, 1, 3, 4 and that sync stopped before a move; rekordbox put to 1, 4, 3, 2 and 4 read again: both sides end 1, 4, 3, 2, and the move made on Tidal is undone. No track is lost.

**With the limit lifted, on the code with R-3060 merged in.** 130 random histories of two or three stops with nobody touching Tidal: none ends differently. 240 with a move made there, some with more after: 27 more end in the stopped order with the moved track in it; in the few where Tidal was reordered again after a stop, whether it should was not judged. The history above still ends 1, 4, 3, 2, since the first stop's move put 3 before 4 again and the second kept 4 as not moved.

**Closes when:** a move made on Tidal of a track two stops in a row could not read leads once it reads, the history above among them, `_unseen_at_lone_stop` no longer asking for the one stop, driven through `sync pair`. Beside R-3074, #1892. An issue: an order a person made on Tidal is undone and the pair said synced.

---

## R-3103. Where Tidal lists one row as two releases, a move of a track Tidal did not name does not lead over a stopped sync pair that had sent a move

**Found:** at review round two of R-3073, #1891, 2026-12-25.

**The mechanism.** `pair_plan._unseen_at_stop` asks whether Tidal stands in an order the stopped write's moves can have left (`StoppedWrite.ways`). Those orders name the row once for each release and the order now names it once, so they never read as the same, and one track alone standing so is asked instead, which fails for one back where it was.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3073. A pair synced as 1, 2, 3, 4 with a second release of 3 last on Tidal; 4 served with no title and put before 3 there; rekordbox put to 1, 3, 2, 4 and that sync stopped at its first move; rekordbox put to 1, 4, 3, 2 and 4 read again: rekordbox ends 1, 4, 3, 2 and the move made on Tidal is undone, where with no move sent both end 1, 3, 2, 4. Naming each row once in those orders ends both so. No track is lost.

**Closes when:** each order in `StoppedWrite.ways` is read with a row named once, driven after a stop alone and after a skipped sync and a stop. Ledger only: it needs two releases of one row, a track not named and a stop among the moves at once.

---

## R-3104. After a sync pair that skipped a side and one that stopped, an order a person made on Tidal and then in rekordbox too is undone on both once a track Tidal did not name reads

**Found:** at review round one of R-3073, #1891, 2026-12-25.

**The mechanism.** R-3049 has a stopped order led for by a move an earlier skipped sync kept (`pair_plan._unseen_at_stop`), and asks neither whether rekordbox has been put in Tidal's order since nor whether it still holds the track, or any it passed. The stopped order is then written over both sides. R-3073 asks both after a stop with no skipped sync before it, and leaves this as it was, since its card does.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3073. A pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 2, 1, 3, 4 and Tidal skipped; rekordbox put to 1, 3, 2, 4 and that sync stopped before a move; rekordbox put to 1, 2, 4, 3, as Tidal stands, and 4 read again: the next sync left both sides 1, 3, 2, 4. With 4 taken out of rekordbox and the rest put to 3, 2, 1 instead, it left both 1, 3, 2. The same with a track added by the stopped sync. No track is lost.

**Closes when:** the two questions `_unseen_at_lone_stop` asks are asked after a skipped sync too, driven through `sync pair`. An issue: the order a person made is undone on both sides and the pair said synced.

**Closed 2026-12-26, #1919.** The plan finishing a stopped order asks both after a skipped sync too, a continue of the stopped run since or not: whether rekordbox stands as Tidal does or as the last stop found it (`pair_plan._at_odds`), and whether it still holds the track, and one it passed, of those it held at the snapshot. A track it never held, its side skipped, is not one taken out. Where a sync skips a side after the stop, neither is asked, which is filed apart. `docs/restart/r3104.md` has the rest, `tests/test_sync_pair_order_since.py` drives it. A stop with no skipped sync before it is as it was.

---

## R-3105. A track Tidal lists with no title or artist that a sync pair keeps in rekordbox's place, moved on Tidal while the plan waits at its gate, does not stop the write, and once it reads that move is undone

**Found:** at the review of R-3080, #1897, 2026-12-25.

**The mechanism.** The check before a write stops where a track the plan put where Tidal lists it has moved there since (`pair_check._unread_replaced`, R-3043). It asks nothing of one the plan kept in rekordbox's place, and the gate's digest holds no place of either, so a plan made after the move carries the same digest though its gate may name the track (R-3080). `test_one_moved_on_tidal_after_a_plan_that_did_not_place_it_is_not` holds this where rekordbox's order leads.

**Measured cost.** Driven on fakes through `sync pair` by the reviewer, the same on `main`: a pair with 3 and 4 served with no title and rekordbox put to 1, 3, 2, 4, then Tidal to 4, 2, 1, 3. With the plan at its gate Tidal went to 4, 3, 2, 1 and the gate was approved. Rekordbox was written 4, 2, 1, 3, and once both read Tidal was put to that too. No track is lost.

**Closes when:** a row kept in rekordbox's place that moved on Tidal after the plan stops the write as moved, where Tidal's order leads. Ledger only: the window is one open gate, and the guide says which moves stop a write.

---

## R-3106. Where Tidal's order leads a sync pair and the only track Tidal lists with no title or artist, or every one of them, keeps its place in rekordbox, it goes behind a neighbour that has itself moved, on a side of others neither side had it on, and once it reads Tidal is put in that order too

**Found:** building R-3080, #1897, 2026-12-25.

**The mechanism.** R-3080 places a row that keeps rekordbox's place by every track it stands beside there, only where another such row follows Tidal, since its card left one unread track, and two that keep their places alike, as they were. `pair_merge.placed` still puts those behind the row before them in rekordbox, which Tidal's order may have moved. Nothing at the gate names them.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4 with 3 alone served with no title, rekordbox put to 1, 2, 4, 3, a whole sync, then 4 put to the head on Tidal (4, 1, 2, 3). Both sides had 3 last, and the next sync wrote rekordbox 4, 3, 1, 2; with 3 read again the one after wrote Tidal the same. With 1 and 3 so served, rekordbox put to 3, 1, 2, 4 at a sync that skipped rekordbox, and the same move on Tidal, rekordbox ended 3, 1, 4, 2, then Tidal too. No track is lost.

**Closes when:** a row kept in rekordbox's place is put by `pair_merge.standing_as`, or named at the gate, whether or not another follows Tidal, driven through `sync pair`. `tests/test_sync_pair_two_unread.py` and `tests/test_sync_pair_unread_place.py` hold several orders as they are now, which that changes. An issue: an order a person made on Tidal is undone and the pair said synced.

---

## R-3107. Where a sync pair finishes a stopped order that Tidal's order led, and one track Tidal lists with no title or artist is placed by that order while another keeps rekordbox's place, the second goes behind a neighbour that has itself moved, and once they read Tidal is put in that order too

**Found:** at the merge of R-3080 with R-3052, #1897, 2026-12-26.

**The mechanism.** R-3052 has the finish of a stop that skipped rekordbox place such a row where the stopped order has it (`pair_plan._finish_followed`), and one owed its place in rekordbox stays behind the row before it. R-3080 places the second by every track it stands beside (`pair_merge.standing_as`), but not while a stopped order is finished, so there the neighbour rule still holds and the gate names nothing.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4 with 1 and 3 served with no title, rekordbox put to 1, 2, 4, 3, a whole sync; then 5 added in rekordbox between 4 and 3, Tidal put to 4, 1, 2, 3, and a sync that skipped rekordbox stopped at its add. Both sides had 3 after 1, 2 and 4. The next sync wrote rekordbox 4, 5, 3, 1, 2, and with both read again the one after wrote Tidal the same. No track is lost.

**Closes when:** the finish of a stopped order places such a row as `pair_merge.standing_as` does, or names it at the gate, driven through `sync pair`. `tests/test_sync_pair_unread_place.py` holds two orders of a finish as they are now, which that changes. An issue: an order a person made on Tidal is undone and the pair said synced.

---

## R-3108. After a sync pair that skipped a side, an order made in rekordbox since is undone once a track Tidal listed with no title or artist, moved there before that sync, reads

**Found:** at the build of R-3054, #1870, 2026-12-25.

**The mechanism.** A sync that skips a side keeps a track it could not read as moved on Tidal (R-3042), and once it reads that move leads, whatever rekordbox's order was put to since. That is right where the sync did not know of the move. Since R-3054 it does: it counted the move, let Tidal's order lead by it, and a rekordbox order made after is the newer one, as it is with every track read. The rule is older than R-3054 and `test_a_place_rekordbox_was_skipped_for_still_leads` pins it, but R-3054 reaches it from more histories, since a counted move is now kept where Tidal had been put to rekordbox's order around the track. Not the owed order undone in the other residual of this card, where rekordbox was left as it was. R-3050, R-3060 and R-3074 are other faults of what the same function keeps, each of a move nobody made or one already taken.

**Measured cost, where `main` did not do it.** Driven on fakes through `sync pair`, the pair synced as 1, 2, 3, 4, with no stopped sync in it: `("unread 1", "rekordbox 1324", "account 2134", "skips rekordbox", "rekordbox 3214", "skips account")`, then 1 reads and the pair syncs. Since R-3054 both sides end 2, 1, 3, 4: the rekordbox order made last is undone, and the pair is said to be synced. On `main` before it, and with every track read, they end 3, 2, 1, 4. No track is lost. `test_known_wrong_an_order_made_in_rekordbox_over_two_skipped_syncs_is_undone` pins today's end.

**Of 90 random histories of this shape**, a move on Tidal and an order in rekordbox, a side skipped, another order in rekordbox, then it reads, with a second skip between in half: 37 end right where `main` did not, 3 the other way, 4 right and 2 wrong on both alike, and 44 wrong on both, each at another order. The three, rekordbox's order, Tidal's, then rekordbox's last, which `main` ended at: 4312, 1423, 3142; 3412, 1243, 4312; 2314, 1324, 2134; each ends at Tidal's. The first start below ended all 45 with two skips right, and none of the 25 wrong with one, which no sync between the last order and the reading sees.

**Two tested starts, both in `pair_write._unseen`, both taken out of #1870.** The rule those tests pin is that such a move leads once it reads, so each start changes ends R-3042's tests assert, and the card's work is to say which of them pinned the fault.
- *The narrow one.* A track kept as moved whose row a past sync linked is left out where the order kept before was led by Tidal's and this sync by rekordbox's. It mends the shape above with two skips. It changes 23 cases of `tests/test_sync_pair_order_since.py`, `test_a_move_of_a_track_unread_at_the_skipped_sync_leads_once_it_reads` first among them.
- *The whole one, and the place to begin.* The same, and also every linked track not read is left out at a sync that itself counted a move (`PairPlan.unread_reordered`), so the order kept says where it stands. Driven, it ends right the script above, the same with one skipped sync, and all three of the residual that depends on this one. It changes 44 cases of that file and 4 of `tests/test_sync_pair_unread_place.py` beside the three named `test_known_wrong_...`. Not fuzzed.

**`main` did it too, in other histories.** On `main` at `39840ad07`: 4 served with no title and put before 3 on Tidal, rekordbox skipped at its gate; rekordbox put to 3, 1, 4, 2 and skipped again; 4 reads, and the next sync puts both sides to 3, 1, 2, 4. With every track read they end 3, 1, 4, 2.

**The histories that ended worse than on `main`.** Of 1,180 random ones, 194 ended better and 7 worse; of 144 more, of stops with adds and removals, 6 and 1. By shape and seed of the review's fuzz, orders as rekordbox's then Tidal's before each sync, and the end, on `main` in brackets:
- This rule. Plain 29, the script above: 2134 (3214). Stops 51, 1 not read: 1243 and 2314, stopped before a move with rekordbox skipped; 4132 and 2314, the same; ends 4312 (4132). Short 10, 4 not read: 1324 and 1243; 3241 and 2134, rekordbox skipped; 3421 and 2134, served short of 2; ends 2134 (3421). Stops with adds and removals 30, 3 not read: 3412 and 1324, stopped before a move with rekordbox skipped; 5 added, 51423; 15243, stopped after one move and continued; ends 13524 (15243).
- Both sides changed since the last sync, so Tidal's order leads by the standing rule, as in the three at the foot. Plain 85, 3 and 4 not read: 1342 and 1234; 1324 and 1243; ends 1243 (1324). Members 46, 3 not read and 5 added: 13245 and 1234; 31245 and 13245; ends 13245 (31245). Waits 72, 2 not read: 3241 and 1234; 1324 and 3241; 1342, Tidal skipped; ends 3241 (1342). Waits 151, 1 and 3 not read, 1 moved on Tidal as a plan waited: 3124 and 2134; 1234 and 2314; 1324 and 1234; ends 1234 (1324).

**Three scripts of that file that R-3054 made end otherwise**, as they stood there, each then followed by `"unread", "syncs", "syncs", "syncs"`. Their openings there now skip rekordbox once more, before its first order, so each still reaches the state it pins.
- `("unread 1", "account 2134", "rekordbox 3124", "skips rekordbox", "rekordbox 2314", "move 2", "account 1234", "rekordbox 2341", "skips rekordbox", "rekordbox 3241", "move 1")`, of `test_a_track_put_back_after_the_stop_is_told_from_one_its_moves_put_there`. Its `"move 2"` now stops nothing, since Tidal's order leads there, so the helper refuses it: drive `"syncs"` in its place. Ends 1324, on `main` too, and with every track read 3241.
- `("unread 4", "account 1243", "rekordbox 1342", "skips rekordbox", "rekordbox 3142", "move 1")`, of `test_a_move_is_kept_where_a_stop_took_the_rest_past_it`: ends 3124, on `main` and with every track read 3142.
- `("unread 4", "account 4123", "rekordbox 2134", "skips account", "rekordbox 3214", "move 1", "account 2134", "syncs", "rekordbox 2314", "skips rekordbox", "rekordbox 1324")`, of `test_a_track_put_back_leads_for_no_order_a_later_sync_kept`. ANOTHER MECHANISM: the skipped sync took the move, and the sync that finished the stopped order kept 4 as moved after the person had put it back last. Ends 4231, an order nobody made, on `main` and with every track read 1324.

`main` ends each the same wrong way when it is driven to the state R-3054 reaches.

**Recheck with it, three histories of the fuzz that end otherwise than on `main`.** In each a person both moved the track on Tidal and reordered rekordbox since the last sync, so Tidal's order leads by the standing rule. That they are right is a judgement, not a check that passed: the fuzz moves a track to a place in the list as it then stands, so with every track read an earlier sync had already put it there, and that run ends as `main` does. Rekordbox's order, then Tidal's, at each sync, as they stood since R-3054:
- Seed 1049, 4 not read: 1234 and 1234; 4123 and 1234; 3421 and 4123. Ends 4123, on `main` 3421.
- Seed 1069, 2 not read: 1234 and 4213; 2413 and 4213; 1432 and 2413 with Tidal skipped. Ends 2413. On `main` 1432 where one more sync runs before 2 reads, else 2413.
- Seed 1096, 1 and 2 not read: 1243 and 2341; 1342 and 2341; 1234 and 3241 with Tidal skipped. Ends 3241, as with every track read and on `main` driven with these orders. In `main`'s own run of the seed Tidal stood at 2431, then 3214, and it ended 1234.

**Closes when:** a move a skipped sync itself counted leads over no rekordbox order made after that sync, with and without a stop, a track put back since is not kept as moved by the sync that finishes a stopped order, and one no sync knew of still leads, each script above driven through `sync pair` to the end with every track read. An issue: the order a person made is undone and the pair said synced.

---

## R-3109. After a sync pair that counted a track's move on Tidal while it had no title or artist and skipped rekordbox, an order made on Tidal is undone where rekordbox is reordered too

**Found:** at the review of R-3054, #1870, 2026-12-25.

**The mechanism.** What a skipped sync keeps of a track it could not read (`pairs.OrderLeft`, R-3042) says that it was moved, or that its place says nothing, though the sync counted the move and knew where the track stood (R-3054). So the next sync does not judge a later move of it, or of one it passed, against the order it was left in, reads Tidal as not reordered, and rekordbox's order leads. The same record, read the other way round, is R-3108, where rekordbox's order is the one undone; one change to what is kept mends both.

**Measured cost.** Driven on fakes through `sync pair`, the pair synced as 1, 2, 3, 4, with no stopped sync. In each both sides were reordered since the skipped sync, so Tidal's order should lead, as it did on `main` at `39840ad07` and does with every track read. No track is lost, and the pair is said to be synced.
- *One not read, put back as it reads.* `("unread 3", "rekordbox 2431", "account 1243", "skips rekordbox", "unread", "account 1234", "rekordbox 2143", "syncs")`: ends 2143, should be 1234. Put back while it still does not read, or moved elsewhere, it ends right. `test_known_wrong_a_track_moved_unread_and_put_back_as_it_reads_is_no_order_on_tidal` pins it.
- *Two not read that passed each other.* `("unread 34", "rekordbox 2143", "account 4123", "skips rekordbox", "account 4132", "rekordbox 2413", "syncs")`: ends 2413, should be 4132. With a second skipped sync at the end, `("unread 13", "account 2341", "rekordbox 1432", "skips rekordbox", "account 3241", "rekordbox 4321", "skips rekordbox")`: ends 3412, should be 3241. `test_known_wrong_a_move_of_the_other_of_two_unread_tracks_that_passed_is_undone` pins the first.

`main` ends each the same wrong way when it is driven to the same kept state: the first with no rekordbox order before the skipped sync, and the same for the third.

**How often.** Of 999 random histories of up to two skipped syncs, one or two tracks not read and both sides reordered, R-3054 ended 216 better than `main` and 3 worse: two were the second shape, and the third passed through the first.

**Depends on** R-3108, whose issue comes first: one fix serves both. The whole one of its two tested starts ends all three scripts above right; the narrow one, which ended all 45 of its two skip histories right, ends none of these. `test_a_track_moved_unread_and_put_back_does_not_undo_an_order_made_since` pins the end of the first shape's kin and is one of those that start changes.

**Closes when:** each script above ends as it should through `sync pair`, the tests that pin them changed to say so, and a put back that no sync counted still leads nothing. An issue: the order a person made on Tidal is undone and the pair said synced.

---

## R-3110. After a sync pair that skipped a side with rekordbox's order still owed, a move on Tidal of a track it lists with no title or artist, rekordbox left as it was, is undone once the track reads

**Found:** at the build of R-3054, #1870, 2026-12-24.

**The mechanism.** R-3054 counts such a move as a change of Tidal's order over an order made in rekordbox since, never over one the last sync left owed. After a sync that skipped a side while rekordbox's order led, with rekordbox as it was, that order still leads (`pair_merge.merge`), so the move is not taken, and the snapshot then moves with the sides apart on the track, which reads as a place rekordbox gave it. With no side skipped Tidal's later order leads. `test_a_place_rekordbox_gave_it_at_a_sync_that_skipped_rekordbox_is_owed_the_same` pins today's end. Not R-1404, R-1414 or R-1415, which are pairs whose Tidal order is never written.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 3, 4, 1 and rekordbox skipped at its gate; Tidal put to 2, 1, 3, 4. The next sync left rekordbox at 2, 3, 4, 1 and Tidal at 2, 1, 3, 4, and with 1 read again the one after put Tidal to 2, 3, 4, 1. No track is lost.

**Closes when:** a move made on Tidal after the skipped sync leads over the order that sync left owed, driven through `sync pair`, as it does for a track that reads. An issue: an order a person made on Tidal is undone and the pair said synced.

---

## R-3111. A track Tidal lists with no title or artist, moved on Tidal while a sync pair plan led by rekordbox's order waits at its gate, loses that move once it reads

**Found:** at the build of R-3054, #1870, 2026-12-24.

**The mechanism.** A write is refused as moved where a track the plan placed in rekordbox stands elsewhere on Tidal (`pair_check._unread_replaced`, R-3043). Where rekordbox's order leads the plan places none, so a move of one made since the plan is not seen, though a plan made after it would let Tidal's order lead (R-3054). The write goes ahead and the snapshot records the order it left. `test_one_moved_on_tidal_after_a_plan_that_did_not_place_it_is_not` pins that nothing is refused.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 4, 3, 2, 1 and the plan shown; Tidal put to 2, 1, 3, 4, then both gates approved. The sync left rekordbox at 4, 3, 2, 1 and Tidal at 1, 4, 3, 2, and with 1 read again the next put Tidal to 4, 3, 2, 1. No track is lost.

**Closes when:** the check before the write refuses as moved where a track with a row in the pair that does not read was moved on Tidal since the plan, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

---

## R-3112. A row put in for another of its recording at a new place in rekordbox, where both sides had agreed on the old one's, goes where Tidal lists the track after a sync that skipped a side

**Found:** at the review of R-3070, #1883, 2026-12-25.

**The mechanism.** R-3070 keeps a place by what the last whole sync says was still owed (`pairs.Pair.owed`). Where the sides agreed then, nothing was, and a new row standing elsewhere since may be where a person put it or only where rekordbox put an imported file, last. The sync after one that skipped a side puts it where Tidal lists it, as on `main`. With no side skipped the first sync leaves it, and it stands from then on (R-3051).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, its row removed from the collection and imported again as 9, put first; one sync with a side skipped, and the next put rekordbox to 1, 2, 3, 9. Holding it instead undid Tidal's place for a file merely imported again, driven at the review.

**Closes when:** a new row a person placed is told from one rekordbox appended. Ledger only: nothing kept says which.

---

## R-3113. A row put in for another of its recording left in the collection goes back where it was when it is moved in rekordbox

**Found:** at the build of R-3070, #1883, 2026-12-25.

**The mechanism.** The link of a track names the row that was replaced while that one stays in the collection, so the snapshot's own row is read as no track (`pair_plan.plan_pair`, `as_key`), and a move of it in rekordbox as no change of rekordbox's order. R-3070 keeps the place of a track that does not read, by what the last whole sync says was owed it; one that reads is as it was.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, every track reading: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; 9 moved to the front in rekordbox. The next sync put rekordbox back to 1, 2, 3, 9. With 4 itself moved there, both sides take 4, 1, 2, 3. The same in a pair outside GIG READY. No track is lost.

**Closes when:** a row in the playlist now and at the snapshot is read there as the track it is matched to now, for the order alone, never where the linked row stood beside it or has several releases. Built and driven at R-3070 and taken out as wider than its card. An issue: an order a person made in rekordbox is undone and the pair said synced.

---

## R-3114. Where a track Tidal lists with no title or artist reads at the sync straight after one that skipped a side, the place rekordbox gave it is undone

**Found:** at the build of R-3070, #1883, 2026-12-25.

**The mechanism.** The order a sync that skipped a side keeps names the side that led it (`pairs.OrderLeft.leader`), and with neither side changed since, that side leads again (`pair_merge.merge`). A place rekordbox gave a track that does not read moves neither side's order among the tracks that do, so the account is said to have led, and once the track reads the account's order is put in rekordbox. After a whole sync the snapshot's sides disagree on it and rekordbox leads (R-1404); the kept order is not asked the same. With a whole sync between, the place stands. The row need not have been replaced, so this is not R-3070. R-3099 is the same mechanism where Tidal had withdrawn the track; here a person gave the place.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced; 5 added on Tidal and either side skipped; with 4 read again the next sync put both sides to 1, 2, 3, 4, 5. No track is lost.

**Closes when:** a track that read since, owed its place in the order kept, makes rekordbox lead where neither side changed, driven through `sync pair` with R-3099's scenario beside this one, which one change may mend. An issue: an order a person made in rekordbox is undone and the pair said synced.

**Closed 2026-12-26, #1932.** Such a row keeps the place rekordbox gave it, as one Tidal withdrew and lists again does, and Tidal's order is written to match, unless a person moved something on Tidal since the last sync of both (`docs/restart/r3114.md`). `tests/test_sync_pair_unread_reads.py` drives it.

---

## R-3115. After sync pairs that skipped a side, with rekordbox put back in the order of the last whole sync, a track Tidal lists with no title or artist loses the place both sides held it in, though the order kept says rekordbox's place for it is still owed

**Found:** at the build of R-3079, #1896, 2026-12-25.

**The mechanism.** `_unread_followed` judges by the order kept since only where rekordbox's differs there from the last whole sync's. Where rekordbox was put back in that order, it compares the sides as the snapshot has them, which agree, so the track follows Tidal. What the kept order says is owed is read only to say a place is not. Tidal may by then stand where the sync's own write of the others left the track.

**Measured cost.** Driven on fakes through `sync pair` with no stop, so the same on `main`: a pair synced whole as 1, 4, 2, 3 with 4 served with no title; rekordbox put to 1, 3, 2, 4, Tidal to 1, 3, 4, 2, and a sync skipped Tidal; rekordbox put back to 1, 4, 2, 3 and a sync skipped rekordbox, which left Tidal at 1, 2, 3, 4 and said 4 is owed; rekordbox put to 4, 1, 3, 2, Tidal to 3, 2, 1, 4, and a sync skipped Tidal. Both sides ended 3, 2, 1, 4, with 4 last, where nobody had put it. Seen in one of 241 random scripts. No track is lost.

R-3070 names the same function and is another fault, a row replaced by one of the same recording.

**Closes when:** a row the kept order says is owed is held there too, driven through `sync pair`. An issue: a place a person gave a track is undone and the pair said synced.

---

## R-3116. After a sync pair that stopped among its moves on Tidal, a sync that skips a side says nothing of whose place a track Tidal lists with no title or artist stands in, and an order a person made on Tidal since is undone once it reads

**Found:** at the build of R-3079, #1896, 2026-12-25.

**The mechanism.** The moves a stopped write sent can carry an unread track past others, so where Tidal lists it since may be a place nobody gave it. R-3079 reads what the stop kept as owed only where it sent no move, so after one that did what is owed stays not known until a whole sync, and rekordbox's place is kept.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped at its first move; Tidal put to 1, 3, 2, 4 and then to 1, 4, 3, 2, each read until it settled; rekordbox put to 2, 4, 3, 1 and a sync skipped rekordbox. The next left rekordbox at 4, 3, 1, 2 and Tidal at 1, 4, 3, 2, and with 1 read again the one after put Tidal to 4, 3, 1, 2. No track is lost.

**Closes when:** a track whose place on Tidal a person set after such a stop, and not its half done moves, is known for one and followed, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

---

## R-3117. After a sync pair stopped and the next stopped too while finishing it, or skipped a side, a later one that skips a side says nothing of whose place a track Tidal lists with no title or artist stands in, and its place on Tidal is lost once it reads

**Found:** at the review of R-3079, #1896, 2026-12-25.

**The mechanism.** A plan that finishes a stopped order judges no unread track (R-3043, R-3052), so what it keeps, stopping again or skipping a side, does not say what is owed. R-3079 reads what the last stop or a sync since kept, and what is not known stays not known, so every sync until a whole one says nothing.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped before its first move and stopped the same way again; then rekordbox put to 2, 4, 3, 1, Tidal to 1, 4, 3, 2, and a sync skipped rekordbox. The next left rekordbox at 4, 3, 1, 2 and Tidal at 1, 4, 3, 2, and with 1 read again the one after put Tidal to 4, 3, 1, 2. The same with the second stop replaced by a sync that skipped rekordbox and finished the order. Continuing the stopped run by its id is not affected. No track is lost.

**Closes when:** a sync finishing a stopped order that sent no move says again what was owed before it, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced, after a plain second try.

---

## R-3118. Where a whole sync comes straight after a sync pair that stopped before its first move, and Tidal was reordered since, a track Tidal lists with no title or artist keeps rekordbox's place, and Tidal's order is undone once it reads

**Found:** at the build of R-3079, #1896, 2026-12-25.

**The mechanism.** R-3079 has a sync that skips a side past a stopped one say whose place each unread track stands in, and the sync after places the row by it. The sync that itself passes the stop places none where rekordbox's order led it (`plan_pair` empties `followed` where no order was kept since the stop and `pair_plan._since_followed` places no row). After a stop that Tidal's order led and that skipped rekordbox it places them (R-3082, #1901). Where that sync is whole, its snapshot moves with the row where rekordbox had it, so the sides stand apart there and nothing says why.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped before its first move with rekordbox skipped; then rekordbox put to 2, 4, 3, 1, Tidal to 1, 4, 3, 2, and a whole sync. It left rekordbox at 4, 3, 1, 2 and Tidal at 1, 4, 3, 2, and with 1 read again the next put Tidal to 4, 3, 1, 2. No track is lost.

The review drove the same with the clause that empties it taken out: both sides ended 1, 4, 3, 2, a place still owed to rekordbox stood, and 432 random scripts showed no loss.

**Closes when:** the sync that passes a stop which sent no move places such a row by what that stop kept as owed, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

**Closed 2026-12-26, #1938.** Where rekordbox's order led the stop, the sync that passes it places each such row by what the stop kept as owed, as with no stop (`places_unread` in `plan_pair`, `docs/restart/r3118.md`). `tests/test_sync_pair_unread_passed_stop.py` drives it. A stop Tidal's order led is R-3082's.

---

## R-3119. Where Tidal was reordered after a sync pair stopped among its moves and skipped rekordbox, the row of a track Tidal lists with no title or artist that was not moved again stays where rekordbox had it, and once it reads both sides are put in rekordbox's order

**Found:** at the build of R-3082, #1901, 2026-12-25.

**The mechanism.** A stop that sent moves may itself have put such a track where Tidal lists it, half done, and one reading of the playlist cannot tell that from a person's hand. So after such a stop only a track surely moved since the reading that settled is placed (`pair_plan._since_followed`), and any other stays behind the row before it in rekordbox, as before R-3082. That also holds back a track a person moved before the reading settled, and one that stands where all of the stop's moves, landed, had taken it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3082: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, rekordbox skipped and the sync stopped at its second move. Tidal then put to 4, 3, 2, 5, 1 and read until settled, then to 3, 4, 2, 5, 1. The sync that takes it leaves rekordbox at 3, 4, 2, 1, 5, and with 1 read again the one after puts Tidal there too. No track is lost. It takes a stop among its moves, two reorders on Tidal and at least three syncs between them that wrote nothing.

R-3118 names the same function and is another loss, after a stop that sent no move and that rekordbox's order led.

**Closes when:** the readings kept after such a stop say which tracks a person moved since it, not only since they settled. Ledger only: the card asks that a half done order never reach rekordbox, and this is the side of it that is safe.

---

## R-3120. Where rekordbox had given a track Tidal lists with no title or artist a place, a stopped sync pair then took Tidal's for it, and the sync after a reorder on Tidal skips rekordbox, the track goes back to rekordbox's place

**Found:** at the review of R-3082, #1901, 2026-12-25.

**The mechanism.** Two records say whose place such a row stands in, and here they differ. The stop's own order for rekordbox's rows (`row_order`) holds it, since only such tracks had moved on Tidal by then. The order kept beside it still names the row as owed rekordbox's place, since what a plan follows changes none of that until a write puts the row there (R-3053). `pair_plan._since_followed` reads the first, and a sync that skips rekordbox says the second again (`_says_owed`), which the next sync judges by.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3082: a pair synced as 1, 2, 3, 4 with 3 served with no title, rekordbox put to 1, 2, 4, 3 and synced; 5 put first in rekordbox, Tidal put to 3, 1, 2, 4, rekordbox skipped and the sync stopped at its add; Tidal put to 3, 4, 1, 2, 5, and a sync that skipped rekordbox. Both sides ended 4, 3, 1, 2, 5. With nothing skipped they end 3, 4, 1, 2, 5. Two skipped syncs and no stop lose it the same way. No track is lost.

R-3118 names the same function and is another loss, after a stop that rekordbox's order led, with no side skipped.

**Closes when:** a sync that skips a side says a row is owed rekordbox's place only where the stop before it did not follow Tidal for it, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

---

## R-3121. Where only a track Tidal lists with no title or artist is moved on Tidal after a sync pair that stopped once it had written rekordbox, its row stays where that write put it, and once it reads both sides are put in rekordbox's order

**Found:** at the review of R-3082, #1901, 2026-12-25.

**The mechanism.** The sync after finishes the stopped order, since no track that reads moved (R-1446), and keeps the moved track where the person put it on Tidal. A stop that wrote rekordbox says no order it owed rekordbox's rows (`pair_stopped.ROW_ORDER`), so the finish places none (`pair_plan._finish_followed`), and the snapshot moves with the sides apart on it and nothing saying why. R-3052 left such a stop as it was.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3082: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, and the sync stopped at its add, rekordbox written as 1, 4, 3, 5, 2. Tidal then put to 4, 3, 1, 2, 5. The next left rekordbox at 1, 4, 3, 5, 2 and Tidal at 4, 3, 1, 5, 2, and with 1 read again the one after put Tidal back to 1, 4, 3, 5, 2. No track is lost. R-3082 reaches it from one more state: a second stop that wrote rekordbox now puts the row where Tidal lists it, which is right, and a move of that track after it is then undone where before the sides had been left apart on it. Seen so in 3 of 149 random scripts.

R-3107 names the same function and is another fault, of two such tracks at the finish of a stop that skipped rekordbox.

**Closes when:** a finish of a stop that wrote rekordbox follows a track surely moved on Tidal since, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

**Closed 2026-12-26, #1942.** The finish of a stop that wrote rekordbox, whichever order led it, follows a track surely moved on Tidal since: from where that write began, or from the reading that settled after its moves, and from the list a sync since that skipped a side left (`pair_plan._finish_moved`). Both sides take the place it was put in, told by the tracks it was moved past, and every other row stands as rekordbox has it. One not surely moved stays as it did (`docs/restart/r3121.md`).
---

## R-3122. A track taken off Tidal and added again over an old list after a stopped sync pair was finished still has Tidal's own order undo one made in rekordbox

**Found:** at the review of R-3086, #1904, 2026-12-25.

**The mechanism.** A list that holds the track a sync added is read as from after that add (`pair_stopped.told_since`), and one in none of the orders in doubt ends the doubt. A track that was on Tidal before and was taken off is in lists from before the add too, and those a pair keeps carry no time (`Pair.read_past`), so one of them ends the doubt as it begins.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3086 and after. After a finished stop, track 4 taken off in rekordbox, Tidal put to 2, 1, 3, then 1, 3, 2, all taken by syncs that skipped rekordbox, then 4 added again over 2, 1, 3 served late: both sides end 1, 3, 2, 4 and not 2, 1, 3, 4 as rekordbox was put. No track is lost.

**Closes when:** the readings a pair keeps say when each was made, and only one from after the add tells. Ledger only: it takes a track removed and added again and two orders between, all before a sync that skips no side, and an old list at the end.

---

## R-3123. A sync finishing a stopped sync pair that adds a track to Tidal and moves it, planned from an old list, leaves an order nobody made on Tidal, which the next sync brings into rekordbox

**Found:** at the review of R-3086, #1904, 2026-12-25.

**The mechanism.** Where the new track is not wanted last, the write sends moves beside the add, planned from the list the plan read. Over an old one they put the tracks they name where they should go and leave the rest in the order Tidal really holds. The write keeps the order it meant to leave, so what Tidal then stands in is none known, and two readings make it a person's.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3086 and after, Tidal's list set by hand to what the one move does to it. Finished as 4, 3, 2, 1; rekordbox put to 5, 2, 1, 3, 4 with 5 new, served 2, 1, 3, 4 throughout: both sides end 5, 4, 3, 2, 1. After a second stop, 5, 4, 2, 1, 3. No track is lost. It needs the old list at every reading of that sync, the one after its moves among them.

**Closes when:** an order such moves can have made of the one last kept for Tidal is not read as a person's; driven through `sync pair`. An issue: an order nobody made goes into rekordbox and the pair is said synced.

---

## R-3124. After a sync pair stopped among its moves a second time, two syncs that skip Tidal over an old list, or an add that failed there, before a track is added still let the half done order into rekordbox

**Found:** at the review of R-3086, #1904, 2026-12-25.

**The mechanism.** Where a track added over an old list may really have landed is told, after a stop, from where that stop's moves can have left Tidal (`PairPlan.stop_ways`), and those are said only while no sync since kept an order. Two syncs that skipped Tidal keep the old list's order as where it stands, and an add that failed is a stop of its own that began from that list, so by the add nothing says where the moves had got.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3086 and after. A pair synced as 1, 2, 3, 4, a first stop, and a second stop that left Tidal 4, 2, 1, 3; two syncs that skipped Tidal, served 3, 2, 1, 4 (also 1, 2, 3, 4), then 5 added last over the same list: the next syncs leave both sides 4, 2, 1, 3, 5. So does an add of 5 that landed and failed, then 6 new. With one such sync before the add it stays right. No track is lost.

**Closes when:** a sync that keeps an order from a list alone after a stop also says where that stop's moves can have left Tidal; driven through `sync pair`, with an order made on Tidal after a right list still a person's. An issue: an order nobody made goes into rekordbox and the pair is said synced.

---

## R-3125. Where a sync after a stopped sync pair was finished only added a track to Tidal over a right list, putting Tidal back to the order before, that track last, ahead of the next sync is undone

**Found:** at the review of R-3086, #1904, 2026-12-25.

**The mechanism.** The price of R-3086. Until a list that holds the new track is read and kept, Tidal in the order last kept for it, the track last, reads just as it does where the add was made over an old list and Tidal stood there all along. It is taken as nobody's, and the order made in rekordbox stands.

**Measured cost.** Driven on fakes through `sync pair`. Finished as 4, 3, 2, 1; Tidal and rekordbox both put to 2, 1, 3, 4 with 5 new in rekordbox; a sync that skipped rekordbox added 5; Tidal then put to 4, 3, 2, 1, 5 with no sync between: the next sync leaves both sides 2, 1, 3, 4, 5, where before R-3086 the order on Tidal led. With a plain sync between that read Tidal, or one that skipped rekordbox alone, it leads. A sync with both sides skipped keeps nothing of a list in the order the stopped moves ended in, so after one it can still be undone: stopped on the way to 4, 3, 2, 1, finished as 1, 3, 4, 2, both sides put back to 4, 3, 2, 1 with 5 added, both sides skipped once, then Tidal put to 1, 3, 4, 2, 5 ends 4, 3, 2, 1, 5. An order Tidal had not stood in just before the add leads as it did.

**Closes when:** the write reads Tidal back once after such an add, one more request than it makes today, which the card declined. Ledger only: it takes an order made on both sides and then put back on one, between two syncs.

---

## R-3126. With no stopped sync, a sync pair that skips rekordbox and adds a track to Tidal over an old list still has the next sync undo the order made in rekordbox

**Found:** at the build of R-3086, #1904, 2026-12-25.

**The mechanism.** R-3086 is this after a stop, closed; R-3088 is another reading the same rule judges. What Tidal's order is known to have been is asked only after a stop whose moves were sent (`pair_plan._since_finished`). With none, any order Tidal reads in but the one last kept leads at once, with no second reading. A sync that skipped rekordbox and only added a track over an old list keeps that list's order, so the order Tidal held all along, the track last in it, leads at the next sync.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3086 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and a sync that skipped rekordbox sent it; rekordbox put to 2, 1, 3, 4, 5 with 5 new, and one sync that skipped rekordbox served 2, 1, 3, 4 until its add landed: the next sync leaves both sides 4, 3, 2, 1, 5 and says it synced. No track is lost. It needs the old list at every offset.

**Closes when:** an order Tidal is known to have stood in, or may have been left in by such an add, is not read as a person's reorder of a pair no sync stopped on, within the hours the provider may serve it; driven through `sync pair`. An issue: an order made in rekordbox is undone and the pair said synced.

---

## R-3127. A pair that waits for a track its own sync put on Tidal waits longer than six hours where the Mac's clock ran ahead when that sync kept the moment

**Found:** at the review of R-3093, #1907, 2026-12-25.

**The mechanism.** `pair_held.lately` reads a moment in the future as under six hours old, so the wait R-3093 added ends six hours
past the kept moment and not past the sync, and the warning says six hours after that sync.

**Measured cost.** Driven by the review on fakes, the kept moment set 24 hours ahead by hand: the pair was left out until 30 hours on,
where before R-3093 it synced at once. Nothing is written or lost. That a Mac's clock runs hours ahead was not seen, and every
other six hour rule of `sync pair` reads its moment the same way.

**Closes when:** a kept moment later than now is read as now. Ledger only: its input is not known to occur.

---

## R-3128. A track taken off on Tidal, put back first there with the first track taken off, is still taken out of rekordbox over the list from between those edits

**Found:** at the build of R-3093, #1907, 2026-12-25.

**The mechanism.** What is left of R-3093. For six hours after a skipped sync's add the pair now waits. Past
those hours a list without the add is taken as from after it, which it is so far as Tidal serves none older. It may still be from between two edits of a person's own, and it differs from the playlist in the first place alone,
which nothing can read (R-2964). While the gate waits it is the same: the check before the write is served the plan's own list.

**Measured cost.** Driven on fakes through `sync pair`, seven hours after the add, the same before R-3093: 6 taken off on Tidal, put back first there
and 1 taken off, then the list from before the last two edits served. 6 leaves the rekordbox playlist, listed at the gate as a
removal, and stays on Tidal; six hours on the next sync brings it back.

**Closes when:** R-2964's first place can be read. Ledger only: it takes three edits by hand on Tidal and an old list
between them, and the row comes back by itself.

---

## R-3129. Two old lists served to two syncs in a row, the first showing a new track and the second from before it, take its row out of rekordbox

**Found:** at the review of R-3093, #1907, 2026-12-25.

**The mechanism.** A sync that skipped rekordbox put 6 on Tidal, and a person moved it first there and took the first track off. The next
sync is served the list from before those two edits, 6 last, which it records as a whole sync and with that lets go of what
was kept of the add. The one after is served the list from before the add, where 6 is a track the snapshot held and now gone,
as any track taken off on Tidal is, and differs from the playlist in the first place alone (R-2964).

**Measured cost.** Driven by the review on fakes through `sync pair`, the same on `main`: 6 leaves the rekordbox playlist and comes back six
hours on. The list differs from the one the first sync left past its first place, so it is read again, and that read agrees.

**Closes when:** R-2964's first place can be read. Ledger only: it takes two different old lists in a row, one move and one
removal, and the row comes back by itself.

---

## R-3130. Where Tidal's order leads and a sync that skipped rekordbox added a row on Tidal and moved it up its list, the row a person put in rekordbox just before a track Tidal lists with no title or artist goes behind it on both sides

**Found:** at the build of R-3081, #1900, 2026-12-25.

**The mechanism.** An order written on Tidal keeps a track with no title behind the one it follows there (R-1264), so a row put between the two lands behind it. R-3081 puts back before it only a row that still stands last on Tidal, as an add leaves it. One the same sync then moved up stands where our own order put it, not last, and is left.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 1, 3, 2 with 1 served with no title; 6 added in rekordbox between 4 and 1, and a sync with rekordbox skipped leaves Tidal at 4, 1, 6, 3, 2; the whole sync after puts rekordbox there, and both stay so once 1 reads. With every track read they end 4, 6, 1, 3, 2. No track is lost.

**Closes when:** a row a skipped sync added and moved stays before such a track while it stands where that write left it, a person's move of either still followed, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.

---

## R-3131. Where a row was put in rekordbox just before a track Tidal lists with no title or artist and a whole sync added it last on Tidal, moving that row on Tidal takes the unread track along behind it on both sides

**Found:** at the review of R-3081, #1900, 2026-12-25.

**The mechanism.** The sync that adds the row sends no order, since every track it reads stands right, so the last sync holds the sides apart on the row and the unread track. The plan reads the unread one as the one rekordbox moved, whose place there Tidal is still owed, and so keeps it behind its rekordbox neighbour, which is the row, wherever Tidal's order takes that. R-3081 writes Tidal the order where a skipped sync came between, and so ends right. A sync rekordbox's order leads leaves the sides the same way.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, a whole sync, then 6 put to the head on Tidal and a sync: both sides end 6, 1, 4, 3, 2, where they end 6, 4, 3, 2, 1 with every track read. With 1 and then 2 moved on Tidal instead (2, 4, 1, 3, 6) they end 2, 4, 3, 6, 1. No track is lost.

Neither R-3070, a row replaced, nor R-3082, a stop on record.

**Closes when:** the sync that adds such a row puts it before that track on Tidal, or the next one reads the row and not the unread track as the one the sides stand apart on, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.

---

## R-3132. Where a sync that skipped rekordbox added a row last on Tidal and the next, adding a second beside it, stops before its first move, both rows a person put in rekordbox just before a track Tidal lists with no title or artist go behind it

**Found:** at the mutation table of R-3081, #1900, 2026-12-25.

**The mechanism.** The order that stop keeps has both rows in rekordbox's list and says only the first is owed its place there (`pairs.OrderLeft.owed`), the second being one its own order would have put right. The next sync sets that order aside (`pair_plan._put_before_unsent`) and asks `_put_before` for the first row alone; the second, neither owed nor unread, stands between it and the unread track and ends the run.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 5 added in rekordbox between 2 and 1 and rekordbox skipped, 6 added between 5 and 1, a sync that stops before its first move, and a whole one: both sides end 4, 3, 2, 1, 5, 6, where they end 4, 3, 2, 5, 6, 1 with every track read, with no stop, or with the stopped run continued. No track is lost.

Not `r3081-an-unread-track-that-reads-again-before-the-whole-sync`, where the word on the row is kept and no unread track is left to ask it.

**Closes when:** a sync that stops after its adds and before its first move keeps the word that each row it added is owed the place its order had for it, or the next one reads so, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.

---

## R-3133. Where Tidal's order leads and a sync that skipped rekordbox added a row last on Tidal behind a track listed with no title or artist, which reads again by the next sync, the row a person put in rekordbox just before it goes behind it

**Found:** at the build of R-3081, #1900, 2026-12-25.

**The mechanism.** R-3081 keeps such a row before a track Tidal still lists with no title. Once the track reads it is merged as any other, and Tidal's order, which leads as the skipped sync left it, has the row last. The order that sync kept says the row's place in rekordbox is still owed (`pairs.OrderLeft.owed`, R-3053), and only a track not read asks it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; then 1 read again, and a whole sync: both sides end 4, 3, 2, 1, 6, where they end 4, 3, 2, 6, 1 had it read all along, or not yet. No track is lost.

**Closes when:** a row the kept order says is owed rekordbox's place, last on Tidal as the skipped sync added it, is put before the track it was put before whether that one reads yet or not, and Tidal is written the order, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.

---

## R-3134. A track Tidal withdrew and lists again last with no title or artist keeps the place rekordbox has it in where Tidal's later order leads a sync pair, so once it reads both sides end in an order Tidal never had

**Found:** at the review of R-3118, #1938, 2026-12-26.

**The mechanism.** The record keeps a withdrawn track last, where nobody put it, so one listed there again is read as not moved, and rekordbox's place for it stands (R-3072). Where the other tracks were reordered on Tidal since, the row of it is still judged owed that place (`_unread_followed` in `pair_plan`), though with every track read Tidal's whole order would lead.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3118 and with a sync that skipped Tidal in the stop's place: a pair synced as 1, 2, 3, 4; 2 withdrawn and synced, then listed again last with no title; rekordbox put to 1, 2, 4, 3, the sync stopped before its first move; Tidal put to 4, 1, 3, 2, then a whole sync. It left rekordbox at 4, 1, 2, 3 and Tidal at 4, 1, 3, 2, and with 2 read again the next put Tidal to 4, 1, 2, 3. With every track read both end 4, 1, 3, 2. No track is lost, and the guide says a track back at the end cannot be told from one put there.

**Closes when:** it is decided whether a track back last is to follow Tidal once others were reordered there by a person. Ledger only: no place a person is known to have given is undone.

---

## R-3135. After a stopped sync pair, a person's move on Tidal of a track Tidal does not name no longer leads once they move two or more others past it before a sync skips a side

**Found:** at round two of the review of R-3074, #1892, 2026-12-25.

**The mechanism.** After a stop with no skipped sync before it, a track not read counts as moved by a person
only where the fewest moves from an order the stop can have left need it to have moved (`pair_write._unseen`,
R-3074). A person who moves it alone, and then moves others past it, leaves a list that fewer moves explain by
the others alone. The syncs in between, ending ok, record nothing about the track. R-3050 is of the same function with no stop among its syncs, and
R-3096 of a move that reads as unmoved against the older order; neither is this one.

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3, 4; 4 served with no title;
rekordbox put to 3, 2, 1, 4 and the sync stopped at its third move; Tidal put to 3, 2, 1, 4 and synced, then to
1, 4, 2, 3 and synced; rekordbox put to 4, 1, 2, 3 and Tidal skipped; rekordbox put to 2, 1, 3, 4 and 4 read
again: both sides end 2, 1, 3, 4, where before R-3074 they ended 1, 4, 2, 3. No track is lost. With every track
named the same history ends 2, 1, 3, 4 before and after, as do 120 of 120 such histories replayed so.

**Closes when:** a sync that ends ok beside a stopped write records which tracks it could not read stood moved,
driven through `sync pair`. Not an issue: what it ends as is what the pair does with every track named, and the
order is one move to put right.

---

## R-3136. An order a person made on Tidal and undid since the last sync that wrote both sides, served again after a stopped sync pair while a track has no title, is kept as theirs

**Found:** at the review of R-3096, #1914, 2026-12-25.

**The mechanism.** `pair_write._moved_off` keeps a move off where the stop left Tidal unless the list is an order
Tidal is known to have stood in. One made and undone with no sync between is in no record, and its listings are
those of a person's move that stands.

**Measured cost.** Driven on fakes through `sync pair`, the snapshot seven hours old. Synced as 1, 2, 3, 4;
rekordbox put to 3, 1, 4, 2 and the sync stopped once its moves had landed; Tidal put to 2, 3, 1, 4 and back; 2
served with no title and that undone order served at two syncs that skipped rekordbox and at the next; rekordbox put
to 4, 1, 2, 3: both sides end 2, 3, 1, 4, where they ended 4, 1, 2, 3 before R-3096. Of 30 such histories 27 end in
the undone order, and 18 did before, since a skipped sync ahead of the move already led there (R-3042). Once Tidal
serves its true order by the next sync that writes, the last rekordbox order leads. No track is lost.

**Closes when:** something other than the list says when Tidal's order was made. No issue: no list tells it from
the move R-3096 keeps, and it takes an old list served at every sync until the order is written.

---

## R-3137. Where the sync that finishes a stopped sync pair sends the rest of the order while Tidal gives a track no title, the stopped order leads as the person's own over one made in rekordbox since

**Found:** at the build of R-3096, #1914, 2026-12-25.

**The mechanism.** A track not read that stands elsewhere than in the order last kept is kept as moved by a
person (`pair_write._unseen`, R-3042). Where the sync that finds it so also sends the rest of the stopped
order, it puts that track where the stopped order has it, so the person's move is no longer on Tidal, and the
record still says that one is owed. Once the track reads, Tidal's order leads for it, and that is the stopped
one. R-3096's own rule asks whether the sync sends an order and keeps nothing where it does; the older one
does not ask. R-3050 is of the same function with no stop among its syncs.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3096. A pair synced as 1, 2, 3, 4;
rekordbox put to 3, 1, 4, 2 and the sync stopped at its second move; track 2 served with no title and Tidal put
to 2, 1, 4, 3; a sync that skipped rekordbox finished the order, and Tidal stood as 3, 1, 4, 2; then 2 reads and
rekordbox is put to 4, 1, 2, 3: both sides end 3, 1, 4, 2, the stopped order, which nobody made last, and the
pair is said synced. No track is lost.

**Closes when:** a sync that moves such a track itself keeps no move of it, or keeps it where the person put it,
driven through `sync pair`. An issue: the last order a person made is undone and the pair said synced.

---

## R-3138. Within six hours of the last sync that wrote both sides, a move made on Tidal of a track it gives no title after a stopped sync pair is still undone

**Found:** at the review of R-3096, #1914, 2026-12-25.

**The mechanism.** R-3096 keeps such a move where Tidal's list stands off every order the stop can have left. An
order from before the snapshot, served again, does the same, and no record holds one, so within
`pair_held.LATELY` of the snapshot `pair_write._moved_off` keeps nothing and the pair ends as it did before.
Telling the two from a later list was built and undone at the review: a skipped sync between takes the old
order for the one that stands, and it then ended on both sides.

**Measured cost.** Driven on fakes through `sync pair`: R-3096's own history with the snapshot under six hours
old ends 4, 1, 2, 3 where the person's was 2, 3, 1, 4. It takes a sync, a stop, a title Tidal leaves out, a move
of that track and two more syncs within those hours, and no track is lost.

**Closes when:** something other than the list tells a person's order from an older one served again, such as a
date Tidal gives of the playlist's last change. No issue: it is the six hours the pair's other orders wait
(R-3061), and nothing read today can shorten it.

---

## R-3139. The check before the write advises a continue that is refused where the old list served does not show the track a person added

**Found:** at the build of R-3094, #1908, 2026-12-25.

**The mechanism.** The advice reads what the list served holds. Where a person puts a track on Tidal while the gate waits and the
list served is the plan's own, the track is seen only by the read from further on, which answers that the list is old and not
why. The same where the track has no date, as one Tidal lists with no title has none, since an older list may show it.
And where the track was put there after the plan read that list and before the plan was held, which is as long as the rest of
the plan takes to read: its date is then from before the moment the check compares.

**Measured cost.** Driven on fakes through `sync pair`: 6 put back while the gate waited, the plan's list served. Refused with
nothing written, the step a wait and a continue, and that continue says the list gained 1 track and names a new run.

**Closes when:** the read from further on says which tracks it found. Ledger only: one wasted continue, which then says why.

---

## R-3140. A pair left out of a plan over an old list is said to be synced lately where its last sync is hours or days past

**Found:** at the build of R-3094, #1908, 2026-12-25.

**The mechanism.** A pair that lacks a track a sync put on Tidal has its list read again at the plan however long ago that
sync was (R-3067). Where that read says the list is old, the plan leaves the pair out in the sentence for a pair synced under
six hours ago. R-3094 put the hours into the check before the write alone.

**Measured cost.** Driven on fakes through `sync pair`: seven hours after a sync, 6 taken off on Tidal, 7 and 6 added there,
the list with 7 alone served. The pair is left out, as it must be, and the step named is right, but the message says it `was
synced lately`. The new run R-3094's refusal names says so too while the old list is still served.

**Closes when:** the plan's sentence says the hours past six, as the check's does. Earns an issue: it tells a person something false.

---

## R-3141. The check before the write says every list moved where one of two only read as old, and that a continue refuses again where a person may undo the change

**Found:** at the review of R-3094, #1908, 2026-12-25.

**The mechanism.** `_stale` words its refusal once for all its lists. One list that moved beside one served old is headed `2
list(s) moved since the plan`. And its step for a moved list says a continue `refuses again`, which stops being so once a person
takes off again on Tidal the track they put there while the gate waited. Both are older than R-3094, which adds a list served
old that gained a track to those it says so of.

**Measured cost.** Driven by the review on fakes through `sync pair`: a run part written, 5 put on Tidal after its write and
taken off again, an old list with 5 served. The new run named reached the same end as the continue would have, with an order
owed and with none. Each list is still named with what is known of it.

With this machine's clock two seconds behind Tidal's and the plan made at once, a track put on and taken off just before the
plan is said to be gained since it, and a new run named that a continue would not have needed. The skew between real clocks is
not measured.

**Closes when:** the heading counts the two kinds apart and the step says a continue may be refused. Ledger only: words, and the
step named always works.

---

## R-3142. Where a stopped sync pair's order was found finished within six hours and no sync read it there after them, a Tidal order a person makes that Tidal stood in earlier is still undone

**Found:** at the build of R-3084, #1905, 2026-12-25.

**The mechanism.** A sync that sends Tidal no move says when the stopped order was finished only off a list asked for six hours or more after the last move sent. One within them says none, since its list may be an old one while Tidal stands half way through a later stop's moves. Where the next sync to read the playlist finds it already put back to an earlier order, nothing ever showed it standing in the order kept, and a half done order and a person's read alike.

**Measured cost.** Driven on fakes through `sync pair`, as before R-3084: Tidal put to 2, 1, 4, 3 and synced with rekordbox skipped, rekordbox to 4, 3, 2, 1, the sync stopped at its last move, which landed; a sync that skips a side at once; seven hours on Tidal put to 1, 2, 3, 4: both sides end 4, 3, 2, 1. One more sync that skips a side past the six hours, before Tidal is touched, and the order put back leads. No track is lost.

**Closes when:** Tidal says when a list is from, or a read that cannot be an old one is found. Ledger only: every rule on a list from within the hours was driven to put a half done order into rekordbox (R-3061's record), so there is nothing to build until then.

---

## R-3143. A sync pair after a stop, served an old list from before a track was added to Tidal in the rest of the order the stop was moving it to, still records it as synced, and the half done order goes into rekordbox

**Found:** at the build and the review of R-3085, #1906, 2026-12-25.

**The mechanism.** R-3085 waits for a second reading where Tidal is known to have stood in the whole order a stop's moves end in before that stop. Where a track of that order was added since, by the stop or by an earlier whole sync, Tidal never stood in the whole of it, so an old list in the rest of the order, that track not in it, is still taken for the landing with the track not listed yet (`pair_plan._pending`, `pair_stopped.shows`). Beside R-3087, which is about the same place holding a pair too long.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3085 and after, the old list served at every offset. A pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 5, 4, 3, 2, 1 with 5 new, the sync stopped at its first move, which landed; the next sync served 4, 3, 2, 1: both sides end 2, 1, 3, 4, 5, the half done order. With 5 synced whole before the order was put back, that sync also takes 5 out of rekordbox, and the next brings it back. No track is lost in the end. Served from the list's start alone, the second is left out and settles right.

**Closes when:** a list lacking a track added since, in an order Tidal is known to have stood in without it, waits as R-3085's does within the six hours, driven through `sync pair`, with an order whose track Tidal is not listing yet still finished as `tests/test_sync_pair_hidden_stop.py` holds it. An issue: an order a person made is undone and the pair said synced.

---

## R-3144. While a stopped sync pair's landing waits for its second reading, putting Tidal back to an order its moves passed through leaves the pair out however long you wait

**Found:** at the review of R-3085, #1906, 2026-12-25.

**The mechanism.** Before R-3085 the first sync that read such a landing recorded it, and any order made on Tidal after that led. Now that sync waits where the list may be an old one, so the stopped write still stands at the next, and a list on its way short of the moves it sent is held as it is where no sync ran between (`pair_plan._pending`). The order read first may have been old and this one true, which nothing in either says. It is R-3087's hold, reached one sync later.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its last move, which landed; one sync, which waits; Tidal put to 1, 2, 3, 4, to 2, 1, 3, 4 or to 3, 2, 1, 4, at once or twenty hours on: every sync after leaves the pair out, writes nothing, and says the ways out, moving the playlist off that order in Tidal or releasing the pair. Any other order leads at the third sync that reads it, and taking Tidal through one that way and back is a way out too. Made with no sync since the stop, all were held or undone before R-3085 too.

**Closes when:** with R-3087, the hold is let go past six hours from the last move sent where two readings from after them agree on an order those known to have landed rule out. Ledger only: the pair says it was not synced and how to go on.

---

## R-3145. Two old lists that agree at every offset, in the order a stopped sync pair was moving Tidal to, are still taken for its landing

**Found:** at the build of R-3085, #1906, 2026-12-25.

**The mechanism.** R-3085 has such a list wait for a second reading at least five minutes on, or for a read from further on. A provider serving the same old list at every offset, both times, passes both, as two old readings pass every other wait the sync has (R-2964's limits).

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its first move, which landed; two syncs served 4, 3, 2, 1 whole: both sides end 2, 1, 3, 4, as one such sync did before R-3085. No track is lost. Half way at 2, 1, 3, 4, with that list served once and then 1, 4, 2, 3, an order Tidal had held earlier, served whole to three syncs, the third writes 1, 4, 2, 3 into rekordbox and both sides end 2, 1, 3, 4, where before R-3085 one such list did. One old from its start alone is told however often it is served.

**Closes when:** a list says when it is from. Ledger only: it takes a stop, an order put back to one Tidal had held within the hours, and the same old list served at every offset twice or more, five minutes apart.

---

## R-3146. After a skipped sync pair and one that stopped, a move past a track rekordbox was given since the last whole sync, and a person then took out, still leads

**Found:** at review round one of R-3104, #1919, 2026-12-26.

**The mechanism.** R-3104 reads a track as taken out of rekordbox where the snapshot holds it there. One a sync since put there, a side skipped, is not in the snapshot, so a move past it alone leads over the order made last in rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3104. Synced as 1, 2, 3, 4; 4 not read, 7 added on Tidal and brought into rekordbox by a sync that skipped Tidal; 4 put behind 7 on Tidal, and rekordbox skipped; a stop owing 1, 3, 2, 4, 7; 7 taken out of rekordbox and the rest put to 4, 3, 2, 1: both sides end 1, 3, 2, 7, 4. The sync brings 7 back for the same reason, so the move is still one between two tracks both sides end up holding.

**Closes when:** a track known to have been put in rekordbox since the snapshot and gone from it is read as taken out by the merge and by this rule alike. Ledger only.

---

## R-3147. After a skipped sync pair and one that stopped, a move past a track taken out of rekordbox and since put back on Tidal does not lead though the sync keeps that track

**Found:** at review round one of R-3104, #1919, 2026-12-26.

**The mechanism.** R-3104 leaves out a track the snapshot has in rekordbox that is not there now. One a person also took off Tidal and put back there later is kept by the sync, which adds it to rekordbox again, and the move past it is still left out. R-3073's path does the same.

**Measured cost.** Driven on fakes through `sync pair`: 4 moved before 3 on Tidal while not read, and a sync that skipped rekordbox; rekordbox reordered and Tidal skipped; a stop owing 1, 3, 2, 4, then 3 taken out of rekordbox, taken off Tidal and put back there, and rekordbox put to 4, 2, 1. Both sides end 4, 2, 1, 3, the last order made in rekordbox, and 1, 3, 2, 4 before R-3104. No order a person made last is lost.

**Closes when:** the rule reads which tracks the merge keeps rather than which rekordbox holds. Ledger only.

---

## R-3148. Where a sync pair skips a side after one that stopped, an order a person made on Tidal and then in rekordbox too is still undone on both once a track Tidal did not name reads

**Found:** at review round one of R-3104, #1919, 2026-12-26.

**The mechanism.** R-3073 and R-3104 ask whether rekordbox stands as Tidal does, and whether it still holds the track and those it passed, where the stop is the last sync. Where one that finishes with a side skipped comes after it, still finishing its order, `plan_pair` takes what that sync kept and asks neither, with or without a skipped sync before the stop. So the stopped order is written over both sides.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3104. Synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal, and rekordbox skipped; rekordbox put to 2, 1, 3, 4 and Tidal skipped; rekordbox put to 1, 3, 2, 4 and that sync stopped before a move, rekordbox skipped; rekordbox put to 1, 2, 4, 3, as Tidal stands, and Tidal skipped again; 4 read again: the next sync left both sides 1, 3, 2, 4. The same with no sync that skipped Tidal before the stop, with that last skip before rekordbox is put so, and with the stop pending or continued. With 4 taken out of rekordbox and the rest put to 3, 2, 1, both end 1, 3, 2. No track is lost.

**Closes when:** both questions are asked there too, driven through `sync pair`. An issue: the order a person made is undone on both sides and the pair said synced.

---

## R-3149. a stream the provider refused is recorded with its full request address, the account's session identifier in it

**Found:** at sitting 137, 2026-12-27, reading `crate sync leftovers`.

**The mechanism.** `_judge_stream` in `src/cratekit/acquire/vendored.py` builds the `StreamRefused` message with the HTTP error's own text, and that text ends in the request's full address, whose query carries `sessionId`. The message is kept as the track's reason, so the leftovers log (`.cratekit/local/sync_leftovers.json` on the library volume) holds the identifier, and `crate sync leftovers` prints it on every read, to a terminal, a JSON envelope or a session's transcript.

**Measured cost.** Ten entries of the live log carried it at this sitting, one distinct value. Whether the identifier alone still signs a request was not tried, and whether the files backup carries that folder was not read. `src/cratekit/tagging/discogs.py` already takes its own token out of every note it keeps, so this is the one catalogue path seen to keep a credential.

**Closes when:** a refused stream's reason names the track, the status and the endpoint with no query, wherever an HTTP error's text is kept or printed on the acquire path, a test holds it, and the next write of the leftovers log takes the identifier out of the entries already there. It earns an issue: a credential is written to disk and printed.

---

## R-3150. A sync that stops after one that skipped a side loses the place of a track Tidal withdrew that is back last, once it reads

**Found:** at the review of R-3099, #1917, 2026-12-26.

**The mechanism.** The rows a sync that skipped a side left in place (`pairs.OrderLeft.returned`) are read only where no stopped write waits. A sync that then stops while the track still has no title owes Tidal an order that has the track last, and the sync that finishes it takes that order to rekordbox. Nor does a sync that skips a side name one while a stop stays on record with nothing left to finish (R-3079): it does not say whether a person moved the track on Tidal since the stop, and one who did would lose the place given.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t3` withdrawn and synced, back last with no title, one sync with rekordbox skipped, 5 put first in rekordbox, a sync stopped at its add, then 3 reads: both sides end 5, 1, 2, 4, 3. No track is lost.

**Closes when:** a sync that finishes or passes such a stop leaves the row where rekordbox has it, but for a track a person moved on Tidal since, driven through `sync pair`. An issue: an order in rekordbox is undone and the pair said synced.

---

## R-3151. A track Tidal withdrew that a sync skipping a side was the first to miss goes last in rekordbox once it is back last

**Found:** building R-3099, #1917, 2026-12-26.

**The mechanism.** A row keeps its place where the record says the service withdrew its track (`pairs.Pair.kept_off`), and only a sync that writes both sides records that. Where the first sync after the withdrawal skipped a side, the record still has the track at its old place, so back last it reads as moved there by a person, and Tidal's order leads.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t3` withdrawn, one sync with rekordbox skipped, then `t3` back last, read or not: both sides end 1, 2, 4, 3. With no side skipped they end 1, 2, 3, 4. No track is lost.

**Closes when:** a sync that skips a side keeps which tracks it found withdrawn, driven through `sync pair`. An issue: an order in rekordbox is undone and the pair said synced.

---

## R-3152. A move made on Tidal and put back since the last sync of both is forgotten by a further sync that skips a side, where it was read off a list served short or forty other orders were read after it

**Found:** at the review of R-3114, #1932, 2026-12-26.

**The mechanism.** A track Tidal lists with no title keeps its place in rekordbox once it reads, unless a person moved something on Tidal since the last sync of both (`pair_plan._moved_since_whole`). That is read off the orders the syncs since found, which leave out a list served short and keep the last forty (`pairs.WAYS_KEPT`). The order the last skipped sync kept is read as well, so one short list is seen until the next skipped sync replaces it.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced; 5 added last on Tidal, one sync with rekordbox skipped; 4 put first on Tidal and 3 withheld from the list, a second skipped; Tidal put back to 1, 2, 3, 4, 5, a third skipped; then every track reads: both sides end 1, 4, 2, 3, 5, where they ended 1, 2, 3, 4, 5 before R-3114. Whole syncs in place of the skipped ones end 1, 4, 2, 3, 5 as well. The forty orders were a script's, and nothing says use makes them.

**Closes when:** a full list of orders, and one read off a short list, say that something moved. Ledger only: the person put the move back, whole syncs forget it too, and the place kept is one a person gave.

---

## R-3153. A row put in for a track Tidal lists with no title, the old row left in the collection, loses the place rekordbox gave it where the track reads straight after a sync that skipped a side

**Found:** at the review of R-3114, #1932, 2026-12-26.

**The mechanism.** The order a skipped sync keeps says which rows Tidal is owed a place for by the row (`pairs.OrderLeft.owed`), and while the replaced row stays in the collection the link of the track names that one. So the new row is read as no track (`pair_plan.plan_pair`, `as_key`), `pair_plan._place_given` finds nothing owed, and Tidal's order leads. With the old row taken out of the collection the place stands. R-3113 is the same link read at another place. R-3115 is another way a place still owed is lost, with no row replaced.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced; 9, of 4's recording, put in its place with 4 left in the collection; 5 added last on Tidal, one sync with a side skipped, then every track reads: rekordbox ends 1, 2, 3, 9, 5. With no side skipped it ends 1, 9, 2, 3, 5. No track is lost. Driven the same with the old row gone and the new one put in between two syncs that skip a side: the second forgets what the first said was owed, and both sides end 1, 2, 3, 9, 5, where whole syncs end 1, 9, 2, 3, 5.

**Closes when:** `_place_given` reads a row of that order as the track it is matched to now, as `_unread_followed` does (`matched`), and a second skipped sync says it again for the new row, driven through `sync pair`. Ledger only: it needs a skipped sync and a track Tidal lists with no title before it, and no track, row or file is lost.

---

## R-3154. A sync that stops before one that skips a side loses the place rekordbox gave a track Tidal lists with no title, once it reads

**Found:** at the review of R-3114, #1932, 2026-12-26.

**The mechanism.** A place is held once the track reads only while no stopped write is on record (`pair_plan.plan_pair`, `given`), and a stop stays there until a whole sync. A sync that skips a side past one with nothing left to finish does say which places are owed since R-3079, but not whether a person moved the track on Tidal since the stop, and R-3099 (#1917) tried holding rows there and found such an order undone. So Tidal's order leads once the track reads. One sync finishing the stop says nothing of it at all (R-3117).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced; 5 added in rekordbox after 1, a sync stopped at its add, one with rekordbox skipped, then 4 reads: both sides end 1, 5, 2, 3, 4. With whole syncs they end 1, 5, 4, 2, 3. No track is lost.

**Closes when:** a sync past such a stop leaves the row where rekordbox has it, but for a track a person moved on Tidal since, driven through `sync pair`. R-3099's own residual on a stop closes the same way, for a row Tidal withdrew, so one change may mend both. Ledger only: it needs a skipped sync and a track Tidal lists with no title before it, and no track, row or file is lost.

---

## R-3155. A track that does not read is still carried on Tidal with the row it follows, where two rows that keep their place in rekordbox change places or that row was withdrawn and listed again

**Found:** at the review of R-3114, #1932, 2026-12-26.

**The mechanism.** Tidal's order written for a row that keeps its place leaves a track that does not read behind the one before it (`pair_plan.plan_pair`, `sent`). Where two such rows cross, `pair_merge.out_of_run` names one of them as moved, and an unread track behind the other goes with it. One Tidal withdrew and lists again (R-3099) is not among them, so a track behind it is carried as before.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 3 and 4 served with no title, rekordbox put to 1, 2, 4, 3 and synced; 5 added last on Tidal, one sync with rekordbox skipped; then 3 and 4 read and 5 does not, a sync of both, and every track reads: both sides end 1, 2, 4, 5, 3, where whole syncs with 5 reading throughout end 1, 2, 4, 3, 5. With 5 unread from the start whole syncs end 1, 2, 4, 5, 3 too, on `main` as well.

**Closes when:** an unread track nobody moved keeps the neighbour a person gave it, whichever row is written past it. Ledger only: whole syncs do the same by the standing rule that such a track stays behind the one listed before it.

---

## R-3156. One of two releases of a row moved on Tidal does not count as a move there, so the place rekordbox gave the row stands

**Found:** at the review of R-3114, #1932, 2026-12-26.

**The mechanism.** `pair_plan._moved_since_whole` reads Tidal's order by row, each row where its first release is listed. The other release moving alone is not seen, while `pair_plan._unread_followed` compares every release.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 4, 2, 3, the row of 4 two releases that Tidal lists together; both served with no title, rekordbox put to 4, 1, 2, 3 and synced; the second release alone moved past 2 and 3 on Tidal, 5 added, one sync with rekordbox skipped, then every track reads: rekordbox ends 4, 1, 2, 3, 5, where whole syncs end 1, 4, 2, 3, 5.

**Closes when:** the two read a row of two releases alike. Ledger only: the release that places the row did not move, and the place kept is one a person gave.
**Closes when:** a sitting measures whether every offset can serve an old list, and, if it can, the orders from before the last whole sync are kept as known for as long as Tidal may serve them. Ledger only: its input was never seen produced.

---

## R-3164. Where one sync pair stops among its moves and the next skips a side, a move made on Tidal before both of a track Tidal did not name does not lead once the track reads

**Found:** at the build of R-3102, #1918, 2026-12-27.

**The mechanism.** A stop keeps which tracks it could not read had been moved. Where its own move then puts another track past one of them again, a sync that skips a side reads that track as put back, and keeps nothing of it (`pair_write._unseen`). R-3102 has a second stop keep it, the whole list standing as the first one's moves can have left it, and leaves a skipped side as it was, since its card held one stop out of scope.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 1, 3, 2, 4 and that sync, one from before R-3054, stopped at its first move; the next sync skips either side, rekordbox put to 2, 1, 3, 4 before it or not; rekordbox put to 1, 4, 3, 2 and 4 read again: both sides end 1, 4, 3, 2 in all four, and the move made on Tidal is undone. With what R-3102 has a stop do done at a skipped side too, all four ended with that move leading. No track is lost.

**Closes when:** a sync that skips a side after one stop alone keeps such a move, as a second stop does, and one of a track nobody moved still leads nothing, driven through `sync pair`. R-3135 is another way such a move is let go of: others moved past it by the person. Ledger only, by METHOD's rule on song order findings: a stopped and a skipped sync and a track with no title come before it, and no track is lost.

---

## R-3165. A track Tidal did not name, moved there and then only partly put back after a stopped sync pair, still leads over an order made last in rekordbox once it reads

**Found:** at the review of R-3102, #1918, 2026-12-27.

**The mechanism.** A move of a track Tidal did not name is let go of only where the track is back for certain where it was before (`pair_plan._unseen_at_stop`). One moved again, neither where the person first put it nor quite where it began, is not told from one left where it was put, so it still leads.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 2 served with no title and put behind 3 on Tidal; rekordbox put to 3, 2, 1, 4 and that sync, one from before R-3054, stopped after two moves; Tidal put to 2, 3, 1, 4; rekordbox put to 4, 3, 2, 1 and 2 read again: both sides end 3, 2, 1, 4, on `main` before R-3102 too. Since R-3102 a second stop between, rekordbox put to 4, 1, 3, 2 and stopped at its first move, ends 4, 1, 3, 2 the same way, where it ended in the order made last. The order is one move to put right, and no track is lost.

**Closes when:** a track moved on Tidal and moved again before it reads leads only by where it stands then, after one stop and after several, driven through `sync pair`. Not an issue: it takes two moves of one track Tidal does not name with a stop between, and a third order in rekordbox.

---

## R-3166. A phone's genre answer kept because the taxonomy no longer declares it gives no reason and no genre that works

**Found:** at the review of #1973, U1214, 2026-12-27.

**The mechanism.** `crate swipe apply` keeps a waiting genre answer whose word
the active taxonomy stopped declaring, by the test `tag set` asks, and writes
"no longer a genre the active taxonomy declares" beside it
(`UNDECLARED` in `src/cratekit/swipe/genres.py`). U1214 gave the refusals of
that test the taxonomy's own reason and the genres that work. This line is not
a refusal: it is stored with the answer and is part of the plan a gate's digest
covers, so a card that changed refusal wording alone left it.

**Measured cost.** Driven on a stand in database: an answer of `Electronica`
reads kept, with that sentence alone. Reached only when the taxonomy is edited
between the answer and the pass, which was not driven end to end.

**Closes when:** the kept reason carries `Taxonomy.folder_problem`. Ledger only.

---

## R-3167. Where Tidal serves a list without a track it gives no title, the sync writes its row past others with nothing named, and that place is later kept as a person's

**Found:** at the review of R-3106's merge, #1921, 2026-12-28.

**The mechanism.** A track the short list does not show, with no place left beside the others in Tidal's order, goes behind the row before it in rekordbox. `main` does so too. Nothing says that place was ours, so the next sync reads it as rekordbox's own.

**Measured cost.** Driven on fakes, no stop and no skipped sync. 1, 2, 3, 4 synced; 2 has no title; rekordbox put to 4, 2, 1, 3 and synced. Tidal put to 1, 2, 3, 4 and served without 2: `main` and this unit both write 1, 3, 4, 2 to rekordbox, unnamed. Tidal then listed whole and put to 1, 2, 4, 3, both sides end 1, 4, 2, 3 on `main` and 1, 4, 3, 2 with R-3106, though a person's rekordbox order and Tidal both had 2 ahead of 3. SO R-3106 MAKES THIS ONE WORSE: it holds 2 to its side of every row, one of which our own write gave it, where `main` puts it behind the nearest, which moved. Of 130 random histories of this shape, two tracks the person's rekordbox order and Tidal both had one way ended the other, unnamed, in 2 with R-3106 alone, 13 on `main` alone and 10 on both. No track is lost.

**Closes when:** a sync off a short list records a place it gave a track the list does not show, and the next does not read it as a person's. Ledger only, by the board bar: it needs a track with no title and a list served short, and no track is lost.

---

## R-3168. Where Tidal's order leads a sync pair and a track added on Tidal cannot stand on both Tidal's side of a row kept in rekordbox's place and of the tracks both sides hold, it goes on another side of that row than Tidal has it, nothing names it, and once the row's track reads Tidal is put so too

**Found:** at the review of R-3106, #1921, 2026-12-26.

**The mechanism.** `pair_merge.standing_as` holds a row that keeps rekordbox's place to rekordbox's side of every track rekordbox has, and Tidal's order to the rest. A track only Tidal has can then fall on the other side of that row than Tidal lists it, where a track both hold has changed sides between them. The row has its place beside every track rekordbox has, so it is not one the plan says it could not place.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3106: synced as 1, 2, 3, 4 with 3 served with no title, rekordbox put to 1, 2, 4, 3, a whole sync, then Tidal put to 2, 1, 3, 5, 4 with 5 added. Rekordbox was written 2, 1, 5, 4, 3, where Tidal has 5 behind 3, and neither the gate nor the warning names 3. Since R-3106 it can happen where no other such track follows Tidal: past three stopped syncs, rekordbox 1, 6, 3, 2, 7, 4 and Tidal 2, 7, 1, 5, 3, 6, 4 with 7 served with no title, rekordbox was written 2, 1, 5, 3, 6, 7, 4, with 5 ahead of 7, where `main` left it in Tidal's order. No track is lost.

**Closes when:** such a row is named at the gate and in the warning, in words true of it, driven through `sync pair`. Ledger only, by the board bar: it needs a track Tidal lists with no title or artist, and no track is lost.

---

## R-3169. Where a sync pair places two rows in rekordbox's place and the first goes past a track added on both sides, the second is named as having no place in Tidal's order though one that fits both exists

**Found:** at the review of R-3106, #1921, 2026-12-26.

**The mechanism.** `pair_merge.standing_as` places the rows one at a time in rekordbox's order, each past the tracks added since that Tidal lists ahead of it. It does not ask whether a later row must stand before such a track.

**Measured cost.** Driven on fakes: 1 and 3 served with no title, rekordbox 2, 4, 3, 1 synced, then 5 added last in rekordbox and Tidal put to 1, 4, 2, 5, 3. Rekordbox was written 4, 2, 5, 3, 1 with 1 named, where 4, 2, 3, 1, 5 has every track on a side one of them had it. `main` wrote 4, 3, 1, 2, 5 and named nothing.

**Closes when:** the rows are placed together, or a row goes past such a track only where every later one still has a place. Ledger only: the track is named.

---

## R-3170. Where a sync pair finishes a stopped order beside a track Tidal lists with no title or artist, two tracks that read can end in an order neither side had them in, and nothing names them

**Found:** at the merge of R-3106, #1921, driving the finish of a stopped order beside it on main, 2026-12-28.

**The mechanism.** Not traced. The stopped order is finished as it was owed, and a track the stopped sync was adding is placed by that order, though a person has moved others since and both sides have the track elsewhere.

**Measured cost.** Driven on fakes, the same on `main` and with R-3106, in five of 1,177 histories: 3 and 4 served with no title, rekordbox 3, 1, 2, 4 synced, Tidal put to 4, 3, 1, 2, rekordbox to 4, 1, 3, 5, 2 with 5 added, a sync that stopped at that add with rekordbox skipped, then Tidal put to 3, 4, 1, 5, 2. Both sides ended 3, 4, 5, 1, 2, where both had 1 ahead of 5. No track is lost.

**Closes when:** a finish leaves no two tracks in an order neither side had, or names them. Ledger only, by the board bar: it needs a stopped sync, and no track is lost.

---

## R-3171. The warning of a sync pair that skipped rekordbox says where rows with no place in Tidal's order go, though nothing was written there

**Found:** at the review of R-3106, #1921, 2026-12-26.

**The mechanism.** `pair_screen` says a row that could not be placed "goes behind the nearest track before it in rekordbox that stays" of the plan, whichever side the sync skipped, as it does the clause on rows that go where Tidal lists them.

**Measured cost.** Driven on fakes: 3 served with no title, rekordbox 1, 3, 2, 4 synced, Tidal put to 2, 1, 4, 3, and two syncs that skipped rekordbox. Each said so, and rekordbox was not touched.

**Closes when:** both clauses say the row will go there once rekordbox is synced. Ledger only: a wording.

---

## R-3172. A lapsed backup acknowledgment or an open rekordbox closes an approved adoption when its job is run late

**Found:** at the round one review of #1972, U1213, 2026-12-27.

**The mechanism.** `adopt move` checks the acknowledgment before it touches its job, so a late run refuses and the job stays queued. `adopt apply --job` leaves it to the worker, whose refusal fails the item, and the job closes. An approval found days later through the owed list is likely to meet exactly that, and must be planned and approved again. This was so before U1213, and changing it is an end the card does not name.

**Measured cost.** One more plan, rehearsal and approval. Nothing is written, and the refusal says why.

**Closes when:** `adopt apply --job` checks what a person can put right before it claims its item, as `adopt move` does. Ledger only.

---

## R-3173. A rekordbox playlist key that starts with a hyphen makes an export resume command the parser refuses

**Found:** at the round one review of #1972, U1213, 2026-12-27.

**The mechanism.** The resume line of a queued `export playlist` job prints the playlist as a bare word after the verb. A key that starts with a hyphen is read as an option, so the command the warning and the owed list give is refused before the verb runs. The line was built the same way before U1213, which only prints it in two more places.

**Measured cost.** The reviewer drove the parser alone. rekordbox gives numeric ids, so only a playlist named by a title that starts with a hyphen can meet it.

**Closes when:** the resume line puts the playlist where no value can be read as an option. Ledger only.

---

## R-3174. A queued rebuild gives no warning that nothing is written and is not on the owed list

**Found:** at the round one review of #1972, U1213, 2026-12-27.

**The mechanism.** `crate rebuild` queues a job and returns, as the approved verbs do, but its job carries no gate run, which is how U1213 tells an approval that only queued from work that waits by design. So its envelope gives no `approved-not-run` warning and the owed list does not name the job.

**Measured cost.** Read, not driven. It is a recovery verb, run by hand with somebody watching.

**Closes when:** the rebuild's queueing envelope says that nothing is written yet, with its command, and the owed list names its job. Ledger only.

---

## R-3175. A gate answered abort after its job was queued leaves the job on the owed list as approved

**Found:** at the round one review of #1972, U1213, 2026-12-27.

**The mechanism.** The owed list reads the queue and not the run's answers, so a run decided again as abort after its job was queued is still listed as approved and never run. Its command then meets the abort at the gate and writes nothing.

**Measured cost.** One line that asks for a command which declines. The entry's detail names `crate job cancel`, which clears it.

**Closes when:** the list reads the answer the run holds now, or answering abort cancels the job that run queued. Ledger only.

---

## R-3176. An approved job a dead driver left running, or one that is blocked, is not on the owed list

**Found:** at the round one review of #1972, U1213, 2026-12-27.

**The mechanism.** The `approved-not-run` kind of `crate status --owed` lists queued jobs alone, as card #1972 asks. A driver killed inside its item leaves the job `running` until the next resume moves it, and a job that stopped for a refusal a person can clear is `blocked`. Neither is listed, though each still holds an approval nobody finished.

**Measured cost.** Read, not driven on a library. `crate job list` shows both, and the same resume command finishes the first.

**Closes when:** the kind reads every open job that carries a gate run, saying which state it is in, without naming one a live driver holds. Ledger only.
