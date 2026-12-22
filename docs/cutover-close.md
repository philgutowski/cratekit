# Closing U29, row by row

What closing U29 (#29) still takes, one line per Feature Inventory row the
records still owe, sorted by what closes it: Phillip's word, a run on a
throwaway at an ordinary sitting, or something only Phillip or new hardware
can supply. U1190 wrote it as a reading, not a build: no row ran, no
disposition changed, and nothing was posted on #29 or A5 (#178). Whatever it
proposes is proven only by the sittings and Phillip's answers that follow.

**Read on** `e7d68eb723002acb7e96de4809cd81655fb0dce2` (`main`, 2026-12-22),
from these records, each cited below by the short name in brackets:

- [s134] `docs/cutover.md`, sitting 134, the `U29, the reading` row: a worker's
  reading of the 37 rows on `51358ef5`, "24 proven live, 7 in part, 3 never,
  3 cut or deferred", no workflow newly proven live.
- [#29] U29's latest Progress comment, 2026-12-19 (comment 7860583757), which
  records the same reading and lists what is still owed.
- [#29/126] U29's Progress comment for sitting 126, 2026-12-11 (comment
  7609569244), which sorts the remainder into what a sitting can run alone
  and what needs Phillip.
- [s101] `docs/cutover.md`, sitting 101, U29's per workflow cutover lines and
  the paragraph under them.
- [s104] `docs/cutover.md`, sitting 104, the rows for `master` and `skills
  install`.
- [s126] `docs/cutover.md`, sitting 126, the row 12 line for `restore prune`.
- [parity] `tests/test_cutover_parity.py`: `dispositions()` from
  `registry.FEATURES`, `OWED` (`core`, `module`, `reshaped`) and
  `covering_verbs()`.
- [CUT] `CUT.md`, the cut and deferred workflows.
- [A5] A5 (#178), whose one open line is line 9.

## The count

| | Rows | Source |
|---|---|---|
| Feature Inventory | 37 | [parity], `test_the_inventory_is_complete_and_contiguous` |
| Owed by disposition (`core`, `module`, `reshaped`) | 34 | [parity], `dispositions()` |
| Owed rows with a landed verb | 34 of 34 | [parity], `backlog()` is empty |
| Proven live | 24 | [s134], [#29] |
| In part | 7: rows 12, 18, 22, 23, 30, 33, 36 | [s134], [#29] |
| Never run live | 3: rows 4, 7, 17 | [s134], [#29] |
| Cut or deferred | 3: rows 16, 19, 32 | [s134]; [parity] reads 16 and 19 `cut`, 32 `defer` |

So the cutover is mechanically possible, every owed row having a landed verb
[parity], and what is left is live proof or Phillip's word on the 10 rows
below.

## Every row still owed

One line per row the reading leaves short of proven live, each in exactly one
group. Row 12 is split across groups, since its verbs close differently; the
row closes when every part of it has.

| Row | Workflow | Covering verbs [parity] | Still unproven | Group |
|---|---|---|---|---|
| 4 | single file ingest | `intake file` | never run live [s134], [#29] | throwaway |
| 7 | fallback lossy acquisition | `acquire fallback`, `acquire fallback-fetch`, `acquire audit`, `acquire download` | never run live, off by Phillip's lossless policy [s101] | Phillip's word |
| 12 | guarded database writes, per surface | `rebuild`, `restore run`, `restore bare-metal`, `tree revert`, `session release`, and others | in part: `rebuild`, `tree revert`, `session release`, `restore run` and the bare metal restore not live; `restore prune` live at sitting 126 [s126], [#29/126]; the rest owed [#29] | split: `tree revert` and `session release` Phillip's word, `rebuild` a throwaway, the bare metal restore hardware, `restore run` not sorted by the records |
| 17 | filename and path repair | `repair paths` | never run live [s134], [#29] | throwaway |
| 18 | genre correction for a tag already too coarse | `tag retag` | in part: it ran live and correctly wrote nothing [s101]; a retag that writes is owed [#29] | throwaway |
| 22 | label import and label harvest | `label harvest`, `label import`, `label approved` | in part: `label harvest` in no live row [s101], [#29] | throwaway |
| 23 | label to streaming playlist folders | `label heard`, `label mark`, `label playlists`, `label prune` | in part: waits only on `label heard`, the created playlist prune having run live at sitting 121 [s134] | Phillip or hardware |
| 30 | set recording mastering | `master` | in part: one job on a 60 second click track at sitting 104; a real set recording owed [s104] | Phillip or hardware |
| 33 | operator skill layer | `skills install` | in part: 12 installed into a scratch folder at sitting 104; the install into the home skills directory owed [s104] | Phillip's word |
| 36 | playlist export to a streaming service | `export archive`, `export playlist`, `export prune`, `export set` | in part: `export archive` could not fire after a native landing, R-995 [s101], [#29]; since U1202 the library's own holding proves a set, so a run is owed | Phillip's word, or a run at a sitting |

### The three cut or deferred rows

These are decisions, never backlog [parity], and need nothing to close U29.

| Row | Workflow | Disposition [parity] | The decision |
|---|---|---|---|
| 16 | camelot padding pass | cut | [CUT], "A script absorbed in halves": the naming engine writes the padded form and `name apply` repairs filenames and title tags; wiring the rekordbox Name half (`write/metadata.plan_title_padding`) was offered and declined on 2026-08-24, recorded as R-165. A3 (#176) counted 13 unpadded titles on a copy at sitting 11 and the author left them as they are, R-165 staying open with the count (`docs/cutover.md`, sitting 11). |
| 19 | streamed-track playlist scan | cut | [CUT], "A row that describes something that does not exist": the source script has no streamed-track detection, so nothing is behind the row; the script itself maps to `report library`. |
| 32 | web dashboard and desktop application | defer | [CUT], Deferred: the CLI is the launch product, confirmed 2026-08-24, and no workflow may need a window. Sitting 120's reading in `docs/cutover.md` notes the row reads deferred while the menu bar app answers live gates, and calls the reshaping Phillip's. |

## Phillip can declare it

A row or part row whose proof is his word rather than a run.

- **Row 7, `acquire fallback`.** The fallback is off by his lossless policy
  [s101], and [#29] owes "`acquire fallback`, or Phillip's word that it is
  cut". Proving it live would download a lossy file the policy refuses, so a
  run is not the conservative way to close it; his word is.
- **Row 33, `skills install` into the home skills directory.** The install
  itself was proven into a scratch folder [s104]; what is left is the write
  into his own skills directory, which only he chooses to make [#29/126].
- **Row 36, `export archive`.** When this was read the verb could not fire
  after a native landing, since it waited on an intake file a native landing
  never writes (R-995 in
  `docs/ledger/R-0889-R-1099.md`) [s101]. [#29/126] reads it as his word or a
  unit for R-995. That unit is built (U1202, #1734): with no name the verb now
  files a set whose tracks the library holds, so a run at a sitting can close
  the row.
- **Row 12, `tree revert` and `session release`.** Neither has a live occasion
  today [#29/126]: each answers a failure, and making one on the live library
  to prove it is not a run any rule allows. His word that the fixture and
  copy proofs are enough closes this part.

## A throwaway can prove it

A row an attended sitting can run alone under CLAUDE.md's rules, on a
throwaway or a disposable copy, as [#29/126] lists. Each run proves its row
only if its plan finds work, so each line says how to give it work. Every step
below is for an attended card to carry; none ran here.

- **Row 4, `intake file`.**
  1. Make a throwaway click track of 60 s, as sitting 134's six were, at a
     rate rekordbox exports as [#29/126] puts it (the records name no rate,
     so the card names one), and put it inside the library, since a native
     `intake file` plans the file where it sits and it must be inside the
     library (`docs/GUIDE.md`).
  2. `crate intake file LIBRARY/THROWAWAY.aiff`, read its plan (one
     collection row and one INBOX playlist). `intake file` is not among the
     verbs CLAUDE.md lets take an adds only plan straight to its gate, and it
     has never applied live, so rehearse it first on a disposable copy with
     library state redirected (`docs/METHOD-local.md`), both backups under
     five days, and answer `intake.file.native` as the session when the
     digests match.
  3. Read the row back, then remove the throwaway from the collection and
     its file by hand, a database copy reading none left, as sitting 134 did
     for its throwaways.
- **Row 17, `repair paths`.** Its plan finds work only for a file over
  `naming.path_budget_bytes` (250) or repeating its title, and it never
  renames a file the collection references (`docs/GUIDE.md`).
  1. Make a scratch folder inside the library, outside the collection, and
     put a throwaway click track in it under a name over the path budget.
  2. `crate repair paths --root SCRATCH_FOLDER`, read the proposal, accept
     it with `crate review resolve`, then `crate repair paths --apply --root
     SCRATCH_FOLDER` under its gate. Without `--root` the scan covers the
     whole library root and `--apply` renames every accepted proposal
     (`crate repair paths --help`), so the root is never left out.
  3. Read the new name back and delete the throwaway.
- **Row 18, a `tag retag` that writes.** It replaces a genre too coarse to be
  final, never one set by hand, and asks the catalogue for the new one
  (`docs/GUIDE.md`). The records do not say whether a throwaway gives it
  work: a click track has no catalogue entry, so its plan may find nothing.
  1. Copy two library files whose genre reads a word too coarse to be a genre
     into a scratch folder outside the library.
  2. `crate tag retag SCRATCH_FOLDER`, read the plan, and apply only if it
     offers a genre for a copy.
  3. Read the tag back on the copy, reject any review item the copies
     raised, and delete the copies. If the plan finds nothing, the row stays in part and the sitting records why.
- **Row 22, `label harvest`.** It offers the labels behind a playlist as
  review items, and `label registry adopt` adds each accepted one not already
  held (`docs/GUIDE.md`), so it finds work only on a playlist holding a label
  the registry lacks.
  1. A playlist made by hand on the account for the check, holding one or two
     tracks of a label not yet in the registry.
  2. `crate label harvest PLAYLIST_URL`, read the review items it offers,
     accept one with `crate review resolve`, then `crate label registry
     adopt`.
  3. Read the registry back, take the check's label out again with `crate
     label registry remove NAME` if Phillip does not want it, and delete the playlist.
- **Row 12, `rebuild`.** It proves the row only on a tree that has drifted.
  1. `crate converge`. If every tree converges, `rebuild` has no work, the
     part stays owed, and nothing is made to drift on the live library.
  2. If a tree reads unconverged, `crate rebuild --tree TREE_ID --actor session`
     (`docs/GUIDE.md`; it refuses with no actor), rehearsed on a copy first,
     then answered at its gate as the session.
  3. `crate converge` again, reading the tree converged.
- **`backup prune` at its gate.** Not an owed row: row 31 is proven by
  `backup run` [s101], and [#29/126] lists `backup prune` because it joined
  the row after the proof. `crate backup prune`, read the snapshots it would
  delete and keep, answer `backup.prune.confirm`, and read the remote back.
## Not sorted by the records

- **Row 12, `restore run`.** [#29] owes it and [#29/126] places it in no
  group. A `crate restore run --from-backup --target` run into an empty
  folder rehearses the database half elsewhere (`docs/GUIDE.md`), which is
  what [s101] already records as "`restore` only rehearsed to scratch" and
  counts as not live, so a throwaway run would not move the row. What would
  prove it live cannot be read from the records; it is left to Phillip
  (question 5 below).

## Needs Phillip or hardware

- **Row 23, `label heard`.** It moves a dated playlist's tracks into the year
  playlist and removes the dated one (`docs/GUIDE.md`), so it needs a dated
  label playlist Phillip has heard [#29/126].
- **Row 30, `master` on a real set recording.** Only Phillip's own set
  recording proves it; the click track run proved the job [s104].

### The bare metal restore onto a spare drive

Row 12's last part and A5's one open line, line 9: "A bare metal restore onto
a spare drive" [A5]. It alone needs hardware, a drive that can be replaced
wholesale, and A5 records since 2026-10-12 that no session can reach it.
`crate restore bare-metal --target SPARE_DRIVE --accept-replacement --dry-run`
is its plan (`docs/GUIDE.md`); the run itself, and the tick on A5, wait on the
drive and on Phillip.

## Where the records disagree

- **Row 23.** Sitting 101 read it in part on `label prune` (owed by the
  author) and `label heard`; [s134] reads it waiting only on `label heard`,
  the prune having run live at sitting 121. The later reading is taken.
- **Rows 30 and 33.** Sitting 101 listed both as never run live; [s104] moved
  each to in part. The later reading is taken.
- **Row 12's `restore run`.** [s101] says `restore` was only rehearsed to
  scratch; [#29] owes it; [#29/126] places it in no group. Left unsorted
  above rather than guessed.
- **The retirement condition.** #29's comments name the A5 lines and the
  full cycle; #29's body also asks every workflow to run live once. Both are
  given under Retiring DJ_tools, and neither is taken over the other.
- **Sitting 129.** [#29] notes it has no section in `docs/cutover.md`; nothing
  in it bears on a row.

## Retiring DJ_tools

The comments give the condition as every A5 line closed and Phillip's word
that he has lived a full cycle on Cratekit alone [#29], [s101]. #29's own
body asks more: its Approach cuts over one workflow at a time, "each after
its replacement runs correctly on the live library at least once", and its
Verification is "every inventory row maps to a verb; a full sync cycle runs
on Cratekit alone". Read by the body, the 10 rows above are owed as well, or
Phillip's word on each. Today A5 line 9 is open [A5], so DJ_tools is not
retired on either reading.

### Phillip's questions

Ready to copy to the decisions page, one per row in the first group, one
for the row the records do not sort, and the full cycle question, each with a conservative recommendation first.

1. **Row 7, the lossy fallback.** The fallback is off by your lossless policy
   and has never run live. Declare row 7 cut, or keep it owed for a live run
   that downloads a lossy file?
   - **Declare it cut (recommended):** nothing lossy is downloaded, and the
     verbs stay in the product, off by default.
   - Keep it owed: a sitting downloads one lossy file under a relaxed policy
     to prove it.
2. **Row 33, the skill install.** The install was proven into a scratch
   folder; your own skills directory has not been written. Declare row 33
   enough in part, or have a sitting install into your skills directory?
   - **Declare it enough in part (recommended):** nothing is written under
     your home folder by a sitting.
   - Install at a sitting: one run of `crate skills install` with no `--into`,
     read back.
3. **Row 36, the export archive.** It could not fire after a native landing
   (R-995). Card a unit for R-995 and keep the row owed, or declare the
   archive cut?
   - **Card a unit for R-995 (recommended; built since as U1202):** the row closes when the archive
     reads the landing's own record and then runs live once.
   - Declare it cut: the row closes now and the archive stays unusable after
     a native landing.
4. **Row 12, `tree revert` and `session release`.** Neither has a live
   occasion; each answers a failure. Declare their fixture and copy proofs
   enough, or keep them owed until an occasion arises?
   - **Declare them enough (recommended):** nobody makes a failure on the
     live library to prove a recovery verb.
   - Keep them owed: row 12 stays in part until a real failure needs one.
5. **Row 12, `restore run`.** A restore into an empty folder is what
   sitting 101 counted as not live, and no record says what a live one is.
   Declare the rehearsals enough, or keep it owed for a live restore?
   - **Keep it owed (recommended):** a restore in place is the one write
     that replaces the library, so nothing is declared without a run you
     choose; the bare metal restore onto a spare drive may prove both.
   - Declare it enough: row 12's `restore run` part closes on its
     rehearsals to scratch.
6. **A full cycle.** DJ_tools retires once every A5 line is closed and you
   say you have lived a full cycle on Cratekit alone. Have you?
   - **Not yet (recommended):** A5 line 9 is open, so the answer waits on the
     spare drive and the throwaway sittings above.
   - Yes: recorded on U29 at the next sitting, retirement then waiting on
     A5 line 9 and on the 10 rows above, each run or declared.
