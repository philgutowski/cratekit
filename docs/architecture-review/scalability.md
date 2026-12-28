# Performance and scaling: deep dive

Pinned at commit `2e6a81278f50d96cbfc9ad34b21ce3b0594d7d41`. Read only review. Finding prefix PERF.

**Score: 3 out of 5.** Start up, the menu bar's status call and the landing path are in good shape and will carry five times the
features. The phone service and the removal path do work in proportion to the whole library for every small request, so they will
feel slow at today's size on a bad day and will stop being usable at ten times the data. The account's call budget is the one limit
that has already been met. The fixes are local: one kept reading of the library, and a proof that looks at what changed in place of
everything.

## What is there today

### How the numbers were taken

Every number marked "measured" comes from a Linux container with 4 cores, 16 GB of memory and Python 3.12.3. It is not the owner's
Mac, and other review work ran on the same machine, so the numbers show how cost grows and are not a promise of seconds. "Processor
seconds" is given where the clock could have been disturbed.

- **Library.** Synthetic encrypted databases with the binding's own schema and invented names. Tempo columns were left empty.
  - 20,000 rows: 164.5 MB, 8,333 artists, 2,400 playlists, 34,000 memberships.
  - 100,000 rows: 822 MB. 200,000 rows: 1,645 MB, 24,000 playlists.
  - The owner's library is 18,308 rows, 31,120 memberships, 2,359 playlists and 281 MB (`docs/cutover.md:2539`). My rows are
    about half the size of the owner's on disk, so costs that follow file size read low here.
- **Whole flows** (a removal, a phone batch, a landing) were timed by running one existing test with synthetic rows added to the
  test's own database, which is not encrypted. Copies, reads and walks were counted by a small plugin in the same single tests.
- **A hint for the Mac:** the integrity check took 0.47 s there for 281 MB, against 1.19 s here for 164.5 MB. For work that follows
  file size the Mac is about four times faster per megabyte. I have no such pair for work done in Python.

### Where the whole library is read

```mermaid
flowchart LR
  phone[Phone page] -->|deal, playlists| svc[swipe/service.py]
  phone -->|answers, 10 s after a swipe| svc
  app[Menu bar app] -->|every 60 s| status[crate status]
  night[Night pass and Sync] --> land[crate sync land]
  svc -->|one copy and every row per deal| copy[(copy of the database)]
  svc -->|one run per batch, same process| apply[crate swipe apply]
  apply -->|"20 copies, 9 full readings"| db[(rekordbox database)]
  apply -->|14 walks| vol[(library volume)]
  land -->|"0 or 4 copies, 5 or 9 loads of every row"| db
  land -->|calls per playlist| acct[(streaming account)]
  status -->|run and session records only| state[(state folder)]
```

`crate status` is the one regular caller that never opens the library.

### What was measured, in eight parts

**A. A phone request and the thread model.** One Python process, one thread per request, no limit on threads
(`src/cratekit/swipe/service.py:627-631`). A deal copies the database, opens it, loads every row as a mapped object, asks for artist
and genre names one artist at a time, checks a file on disk for every row in scope, and then picks 6 tracks. Nothing is kept for the
next request. One deal took 4.9 to 5.5 s at 20,000 rows and 33 s at 100,000. Because the work is Python, ten phones do not run side
by side: ten deals at once took 67 to 73 s and 1.56 GB of memory at 20,000 rows. See PERF-1.

**B. `crate status` each minute.** It reads run records and session records and no library row
(`src/cratekit/cli/status.py:303`, `src/cratekit/cli/status_glance.py:216`). It grows with the number of stored runs, not with the
library. It took 0.38 s with 3,800 runs and 205 sessions, which is about today's count (`docs/cutover.md:3136`), and 1.18 s with
20,000 and 1,000. The app's limit is 30 s and a refresh joins one already running
(`app/Sources/CrateEngine/StatusRefresher.swift:13-15`).

**C. Whole library passes in `crate sync land`,** counted up to its gate in a test pass.

| | Rehearsed pass | Adds only pass, no rehearsal (U1092) |
|---|---|---|
| Whole copies of the database | 4 | 0 |
| Loads of every collection row | 9 | 5 |
| Reads of every session record | 16 | 9 |
| Walks of the library volume | 2 | 0 |
| Indexes of the music folder (`src/cratekit/intake/cli.py:1065`, `src/cratekit/intake/missing_cli.py:700`) | 2 | 2 |

The tag reading behind an index is shared inside one process and costs about a sixth the second time. The database rows are not
shared: 4 of the 9 loads are `landing_target` asking for one column (`src/cratekit/intake/shelve.py:224-238`). DATA-10 covers the
pattern.

**D. The provider budget** is the real limit on features that sync more things, and it is already met. SEC-5 and PAIR-8 give the
counts. The gate itself is sound. What is dropped first is the account mirror, planned last, then the pair plan.

**E. The database writer.** Each write session makes one capture, which is one copy and a check on a second copy. A removal adds
three readings of every row of every table. See PERF-2. At a 1 GB database one copy would cost about half a second here and one
check about seven, read off the table below.

**F. Memory.** Loading every row as mapped objects took 105 MB at 20,000 rows, 485 MB at 100,000 and 957 MB at 200,000. Artist and
genre names for every row added another 1,140 MB at 200,000. The analysis pool sizes itself by memory and swap
(`src/cratekit/core/pool.py`), and is sound.

**G. Storage.** Captures dominate: 92.9 GB in 322 captures with none past the rule (`docs/cutover.md:4113`). See DATA-12. The clip
index and run records are small on disk and dear to read. See PERF-4 and ORCH-9.

**H. The order of the limits** is in "What breaks first at scale".

### Measured costs

| Operation | 20,000 rows | 100,000 | 200,000 |
|---|---|---|---|
| One whole copy (`disposable_copy`) | 0.09 s | 0.36 s | 0.77 s |
| Open a read only copy | 0.26 s | 0.51 s | 0.96 s |
| Integrity check | 1.2 s | 5.9 s | 11.0 s |
| Load every row through the mapper | 0.86 s | 4.8 s | 8.1 s |
| Artist and genre name for every row | 1.6 to 2.5 s, 7,633 statements | 11 s, 38,005 | 17 s, 75,725 |
| The same facts by one joined statement (processor) | 0.12 s | 0.71 s | 2.6 s |
| Playlist tree with members | 2.0 to 2.7 s | 8.0 s | not run |
| One reading of every table for a removal | 2.9 to 3.7 s | 18.2 s | not run |
| Find rows by one file name | 60 to 68 ms | 295 to 353 ms | not run |

| Phone service, through `App.handle` | 20,000 rows and clips | 100,000 |
|---|---|---|
| `/deal`, one phone | 4.9 to 5.5 s | 33.0 s |
| `/playlists` | 2.3 to 2.9 s, 0.76 MB | 12.6 s, 3.77 MB |
| `/clip` or `/cover` | 0.04 to 0.06 s | 0.23 s |
| `/status`, `/history` | 0.002 s | not run |
| 2, 5 and 10 deals at once | 13 s, 36 s, 67 to 73 s | not run |
| Peak memory at 1, 2, 5 and 10 deals | 315, 455, 882, 1,558 MB | 842 MB for one phone |

| Whole flow, unencrypted test database | 0 extra rows | 5,000 | 20,000 |
|---|---|---|---|
| One dislike through `crate swipe apply`, gate then apply | 0.55 s | not run | 35.1 s |
| One phone batch, one dislike and one favourite, applied by the service | 0.98 s | 10.6 s | 48.8 s |
| A landing of three files | 0.51 s | not run | 6.1 s |

### My numbers for findings that other notes hold

| Finding there | What I measured |
|---|---|
| SEC-5, PAIR-8, account calls per playlist | Three steps on 28 December used 6,115 calls (`docs/cutover.md:4357`, `:4367`, `:4371`). The mirror's shipped ceiling of 1,000 (`src/cratekit/core/config_schema.py:536`) was set on 19 December from plans of 677 to 805 calls, and a plan took 1,025 nine days later. By the guide's own rule a night on shipped settings then no longer plans the mirror at all (`docs/GUIDE.md:1533-1535`) |
| DATA-7, documents rewritten whole | One load, change and durable save of the outbound ledger: 0.05 s at 1 MB, 0.66 s at 10 MB, 3.5 s at 50 MB |
| DATA-10, whole table reads | The mapper costs about 20 times one joined statement: 2.57 against 0.12 processor seconds at 20,000 rows |
| DATA-5, ORCH-9, run and session records | `read_runs`: 0.12 s for 3,800, 0.91 s for 20,000, 4.35 s for 100,000. One phone batch reads every session record 18 times |
| API-9, size of the playlists reply | 0.76 MB at 20,000 rows, 3.77 MB at 100,000 |
| DATA-12, captures | One phone batch makes 7 captures. Ten writes a day on a 1 GB database is about 300 GB held for thirty days |
| DX-1, battery time | Not measured here |

**Measured a second time** by the author of the report, on a fresh synthetic library of 20,000 rows: one deal took 4.2 s and ran
7,641 statements (4.8 processor seconds, against 0.11 for one joined statement). Two deals at once took 22 s, where the table says
13, and five at once had not finished after 90 s, where the table says 36. So the figures for several phones move a lot with the
machine, and always in the wrong direction. One phone batch took 10.7 s at 5,000 extra rows and 20.1 s at 10,000, with the same
counts of copies, loads, readings and walks.

## What is sound

- **Start up scales with features.** `crate --version` imports 31 of about 504 cratekit modules and takes 0.15 s. The parser for
  160 verbs costs 9 ms, for 800 verbs 53 ms and for 1,600 verbs 138 ms. Five times the verbs would not be felt.
  `tests/test_cli_lazy.py:29` pins a ceiling for `doctor`. `swipe serve --help` loads 452 modules in 0.93 s and has no ceiling, which
  is worth one more line in that test.
- **Status is cheap and well behaved** (answer B above).
- **A pass that only adds copies nothing before its gate** (U1092, counted above), and `sync pair` never loads the whole collection:
  0 loads in a pair write that touched rekordbox.
- **Tags are read once a process** (U249, `src/cratekit/acquire/match_library.py:326`). Indexing 4,000 files took 0.68 s the first
  time and 0.11 s the second.
- **Budgets fail closed.** A call over the limit stops the verb with a reason and keeps a reserve for a person
  (`src/cratekit/core/config_schema.py:541`).
- **Unattended work queues instead of piling up.** One apply runs at a time, and any number of batches that arrive during it become
  one more run (`src/cratekit/swipe/auto_apply.py:303-318`).
- **The dear half of a copy is the check, not the copy.** Making copies on purpose, never sharing the live file, is right and is
  cheap. Nothing below asks for fewer safety steps, only for cheaper ones.
- **The parts of a better design exist already:** `trees.index_active_rows` (`src/cratekit/write/trees.py:594`) indexes every row
  once, `cached` in the service accepts an index already read, and the private store has a read only mode (U1188).

## Findings

### PERF-1. A phone deal costs the whole library, nothing is kept, and requests pile up without a limit

- **Severity:** HIGH.
- **Status:** KNOWN AND OPEN in part. R-2263 notes the copy per request and the clip check for every row, and waits for a real deal to
  be timed. The statement per artist, the missing limit and what several phones do together are NEW.
- **Evidence:**
  - Every deal opens its own copy and loads every row (`src/cratekit/swipe/deal_cli.py:342`, `:88-92`), then builds facts for every
    row in scope, reading `ArtistName` and `GenreName` one row at a time (`:347-357`). Those two properties run one statement per
    distinct artist: 7,633 statements at 20,000 rows.
  - The service passes a filter that checks each row's clip on disk (`src/cratekit/swipe/service.py:368-401`). Each check resolves
    two paths and stats a file (`:219-227`). In a profile of one deal this was 4.0 s of 8.8 s, over 20,000 calls, to choose 6 tracks.
  - `/playlists` makes two copies for one reply (`src/cratekit/swipe/deal_cli.py:134`, `:180`).
  - There is no limit on threads and no shared result (`src/cratekit/swipe/service.py:627-631`). Times and memory are in the tables
    above. Ten deals at once took 67 to 73 s.
  - The page sets no time limit on a request. Its one fetch takes an abort signal (`src/cratekit/swipe/web/api.js:72-81`), and nothing
    in `src/cratekit/swipe/web` makes one, so a phone waits for as long as the Mac takes.
  - A read only copy refuses while rekordbox or its agent runs (`src/cratekit/core/rb_copies.py:124`), so no phone can be dealt to
    while the owner has rekordbox open.
  - A copy is removed only when the code that made it finishes (`src/cratekit/core/rb_copies.py:108-122`), and nothing sweeps old ones.
    My test process was ended in the middle of ten deals and left nine whole copies, 1.6 GB, in the temporary folder.
- **Why it matters as the code grows:** cost is rows times requests. At 100,000 rows one deal was 33 s here. At 200,000 one deal
  would need about 1.2 GB. Every new filter or fact on the deal is one more read per row.
- **Recommended fix:** one kept reading of the library inside the service.
  1. (S) In `deal_items`, replace the two properties with one joined statement that returns id, title, artist, genre, path and date.
     Measured at 0.12 against 2.57 processor seconds.
  2. (S) In `service.py`, resolve the cache folder once per deal and check the file only for tracks about to be sent. Filter the rest
     by the index alone.
  3. (M) Add `src/cratekit/swipe/library_view.py`: one object holding those facts and the playlist tree, keyed on the size and time
     of the database and its log file. Build it under one lock, serve every phone from it, and rebuild when the key changes. While
     rekordbox is open, serve the last one and say how old it is.
  4. (S) Cap deals at two at a time and answer 503 with a retry time beyond that.
  5. (S) When the service starts, remove `cratekit-copy-` folders older than a day from the temporary folder.
  - Later, the same object kept as a small SQLite file is the shared read model that `doctor`, the pass and deletion can use, and is
    where DATA-10's `core/library_read.py` should live.
  - **Verify:** a test that builds 20,000 rows, asks for ten deals and counts one copy, one row query and fewer than ten file checks
    per deal.
- **Effort:** S for steps 1, 2, 4 and 5, M for step 3.
- **Risk of ignoring it:** the phone feels broken as soon as two people use it, and the service can use all the memory of a small Mac.

### PERF-2. Taking one track out reads the whole database many times, and each phone batch does it all again

- **Severity:** HIGH.
- **Status:** the cost is NEW. The proof that nothing else moved is a deliberate guard (U288, `docs/restart/u288.md`) and must stay.
  Copies per write are KNOWN AND OPEN (R-1080). DATA-10 lists the three readings and left their time to this note.
- **Evidence:**
  - One dislike through `crate swipe apply`, gate then apply, made 12 whole copies, 12 loads of every row, 9 readings and hashes of
    every row of every table, and 6 walks of the volume. (Three of the twelve loads, at `src/cratekit/sync/removed.py:1525`, happen
    only until a deletion position is held.)
  - One phone batch with one dislike and one favourite made 20 copies (9 integrity checks, 7 captures, 2 read only copies, 2
    rehearsal areas), 12 loads, 9 full readings, 18 reads of every session record and 14 walks.
  - A full reading fetches every column of every table and hashes each row in Python (`src/cratekit/core/rb_removal.py:423-496`). It
    runs three times a removal (`src/cratekit/core/rb_writer.py:1373`, `:1416`, `src/cratekit/core/rb_removal.py:700`).
  - Everything happens three times because the plan is rehearsed twice. The verb rehearses before it asks
    (`src/cratekit/swipe/apply_cli.py:339`), and answering the gate runs the verb again from the start, so it rehearses again before
    it writes (`:353`). The unattended run does the same (`src/cratekit/swipe/auto_apply.py:246-255`).
  - The phone sends its answers ten seconds after a swipe (`src/cratekit/swipe/web/outbox.js:17`), each batch starts a run
    (`src/cratekit/swipe/service.py:444`), and the run executes inside the service's own process
    (`src/cratekit/cli/swipe_serve.py:27-31`). `swipe.auto_apply` is off as shipped (`src/cratekit/core/config_schema.py:623`).
  - Timed at 20,000 rows: 35 s for one dislike and 49 s for one batch, almost all of it processor time. Growth is a straight
    line, about 1.7 ms a row for the dislike and 2.4 ms for the batch.
- **Why it matters as the code grows:** with `swipe.auto_apply` on, a person who swipes steadily keeps the Mac applying without a
  pause, and deals to other phones share the same Python process. By extrapolation a batch at 200,000 rows takes about eight minutes.
  Every new kind of answer that writes adds a session, and each session adds a capture, a check and two walks.
- **Recommended fix:** keep each guard and make it cheaper.
  1. (S) Wait for a quiet period, for example two minutes with no new answer, before an unattended run. One run then settles many
     swipes at the price of one.
  2. (M) Let the apply reuse the rehearsal made before the gate when the digest and the witness hash of the database are unchanged.
     That removes about a third of the work.
  3. (M) Prove confinement with temporary triggers on the write connection that note each row touched, and compare that list with the
     plan. I tried this on the synthetic databases. Three triggers on each of 37 tables took 5 ms to make. Deleting one track's rows
     with them on took 0.33 s at 20,000 rows and 1.67 s at 100,000, against 9 and 55 s for three readings, and the notes named exactly
     the deleted rows. SQLite comparing every table with the attached capture took 2.9 and 14.2 s, about the price of one reading.
     - Before trusting it: turn on `recursive_triggers` so a replaced row is seen, make sure the writer uses one connection
       throughout, and keep the full reading as a nightly check and in the tests that seed a stray change.
  4. (M) Take one capture per run instead of one per session. A restore then goes back to the start of the run and not to a point
     inside it, so this one is the owner's choice.
  - **Verify:** count copies and readings in `tests/test_swipe_apply.py` and `tests/test_swipe_auto_apply.py` and pin the numbers.
- **Effort:** S for step 1, M for each of the others.
- **Risk of ignoring it:** the feature that is meant to feel instant becomes the slowest thing the Mac does, and people stop trusting
  that a swipe was applied.

### PERF-3. The six hour life of a held read becomes a wall for `sync removed`

- **Severity:** MEDIUM.
- **Status:** NEW. The six hours are a recorded choice for 717 playlists (`src/cratekit/sync/removed_kept.py:88-92`).
- **Evidence:**
  - The verb must have a fresh read of every synced playlist before it can offer anything. A read counts as fresh for six hours,
    measured from the start of the run that uses it (`src/cratekit/sync/removed_kept.py:92`, `:244-248`). When a row is offered, each
    playlist is asked again (`src/cratekit/sync/removed_cli.py:513-520`).
  - So if reading everything takes longer than six hours of budget, the first reads expire before the last are made, and no number of
    runs reaches the gate. It does not get slower. It stops working.
  - I modelled this with the code's own rates (about 2,300 calls for 717 playlists, about 5,250 where a row is offered), in the best
    case where the verb is started again as often as the hour's budget allows, day and night:

    | Read line an hour | Nothing offered | A row offered |
    |---|---|---|
    | 1,125 (three quarters of the shipped 1,500) | about 2,440 playlists | about 1,740 |
    | 3,750 (three quarters of the owner's 5,000) | about 8,180 | about 5,860 |

  - The store is also written whole every 50 reads (`:104`, `:428`). Building it at 40 tracks a playlist took 0.6 s of writing at 775
    playlists, 10 s at 3,000 and 80 s with 3.5 GB written at 7,750.
- **Why it matters as the data grows:** the owner has 775 playlists today. Several thousand is the growth in question, and a friend on
  the shipped limits meets the wall at about twice today's count.
- **Recommended fix:** keep the rule that every playlist is asked, and remove the wall.
  1. (S) Say it early. Before the first call, work out what a whole reading needs from the count and the last run, compare it with what
     six hours allow, and refuse with both numbers and the setting to change.
  2. (M) Let the life of a read grow with the work, for example the greater of six hours and twice the time a whole reading needs, and
     show the age of the oldest read on the gate.
  3. (M) Share one reading of the account with the pair check and the mirror, as SEC-5 proposes, and store each playlist's read as its
     own row in SQLite.
  - Do not save calls by skipping playlists whose mark is unchanged. R-3008 records why: a list can gain a track with nothing to show
    it, and then a track still in use would be offered for removal.
  - **Verify:** a test with a fake account of 3,000 playlists, a budget of 1,125 and a clock, which must reach the gate.
- **Effort:** M.
- **Risk of ignoring it:** tracks taken off a playlist are never offered for removal, with no error that says why.

### PERF-4. Every clip and cover request reads the whole clip index

- **Severity:** MEDIUM.
- **Status:** the read is NEW. The write is KNOWN AND OPEN (R-2229, and DATA-7).
- **Evidence:**
  - `_file` calls `cached` without an index (`src/cratekit/swipe/service.py:403`), so `cached` parses the whole file for one name
    (`:213`, `src/cratekit/swipe/clips.py:320`). With 20,000 entries (4.1 MB) one request took 0.04 s, at 100,000 0.23 s, and at
    200,000 (41 MB) 0.55 s.
  - A phone fills a pack of 100 tracks by default and offers up to 5,000 (`src/cratekit/swipe/web/pack.js:18`, `:27`). Each needs a
    clip and a cover. At 100,000 clips a pack of 1,000 spends about eight minutes parsing the index.
  - The index is written whole after each cut (`src/cratekit/swipe/clips.py:432`). One write took 0.13 s at 20,000 and 1.5 s at
    200,000. A first run over 200,000 tracks would write about 4 TB, by arithmetic.
- **Why it matters as the data grows:** the cost of serving one small file follows the size of the library.
- **Recommended fix:** (S) keep the parsed index in `App`, keyed on the file's time and size. (M) Move the index to one SQLite table,
  one row per track. **Verify:** ask for 100 clips and count one parse.
- **Effort:** S for the read, M for the store.
- **Risk of ignoring it:** packs fill slowly, and a first clip run wears a drive for nothing.

### PERF-5. Rows are found by scanning the table once per file name

- **Severity:** MEDIUM.
- **Status:** NEW. The function's own text says it was chosen "so a handful of rows is read instead of the collection", which is
  right for a handful.
- **Evidence:**
  - `candidate_rows` runs one query per name and spelling, with a leading wildcard that no index can serve
    (`src/cratekit/intake/native_plan.py:865-890`, the filter at `:886`). One name cost 60 to 68 ms at 20,000 rows and 295 to 353 ms at
    100,000. One pass that indexes every row cost 0.8 to 1.2 s and 4.9 to 6.7 s, so it wins from about 15 names.
  - `gather` passes the path of every owned heart (`src/cratekit/favorites/backfill.py:201-209`). A landing passes every row it adds
    (`src/cratekit/intake/native.py:894`), and `src/cratekit/favorites/split.py:107` every path of the split.
  - From these numbers, 500 hearts at 20,000 rows is about half a minute, and 5,000 hearts at 200,000 rows about an hour.
- **Why it matters as the data grows:** both factors grow together, so ten times the library is a hundred times the work.
- **Recommended fix:** (S) in `candidate_rows`, above 12 names, read id and path of every row once, keep a dictionary from file name to
  rows, and look names up in it. The resolver after it does not change. **Verify:** the existing tests, plus one that asks for 200
  names and counts one query.
- **Effort:** S.
- **Risk of ignoring it:** filing favourites becomes the longest step of a pass for no good reason.

### PERF-6. Every guarded write walks the whole library volume twice

- **Severity:** LOW.
- **Status:** KNOWN AND ACCEPTED. `docs/solutions/integration-issues/a-guard-that-refuses-an-empty-list-cannot-see-a-barren-one.md:90`
  says "a wider root costs a walk and nothing else". The cost had not been measured.
- **Evidence:** the watch lists and stats every analysis file under the library root before and after the body of each session
  (`src/cratekit/core/session_analysis.py:91-110`, armed at `src/cratekit/core/session.py:687`, roots from
  `src/cratekit/core/analysis_store.py:43-53`). On a synthetic tree of 102,888 files in 22,433 folders, warm and on a local disk, the
  watch around an empty body took 3.9 s. One phone batch runs it seven times, so about 27 s of walking at that size, on top of the
  times in PERF-2.
- **Why it matters as the code grows:** it is a fixed price on every write, and new features add write sessions.
- **Recommended fix:** arm it once per run instead of once per session. Keep the wide root for the outer pair and watch only the
  analysis share in between. **Verify:** count walks in the batch test, two in place of fourteen, and keep the tests that plant a
  moved file.
- **Effort:** S.
- **Risk of ignoring it:** slow small writes on an external drive, nothing worse.

### PERF-7. Every phone request takes the answers store's write lock

- **Severity:** LOW.
- **Status:** NEW. API-9 notes that a deal reads every answer inside the lock. The wait it causes is measured here.
- **Evidence:** the service opens the store on each request to check the token (`src/cratekit/swipe/service.py:308`), and opening it
  runs its set up inside a write transaction (`src/cratekit/swipe/store.py:224-238`). A deal holds the same lock while it reads every
  answer and orders the whole library (`:755-759`): 0.31 s at 20,000 rows and answers, 4.3 s at 200,000. Another request's open waited
  up to 0.63 and 4.4 s.
- **Why it matters as the data grows:** one slow deal delays every other request, a clip included, and the lock gives up after 30 s.
- **Recommended fix:** check tokens through the read only store. Set the store up once when the service starts. In `deal`, read and order
  first, then take the lock, check that the chosen tracks are still free, and record them. **Verify:** hold the write lock in a test and check that a clip is still served.
- **Effort:** S.
- **Risk of ignoring it:** odd pauses that nobody can explain.

### PERF-8. Nothing keeps a history of time or calls, so each limit is found by hitting it

- **Severity:** LOW.
- **Status:** one record for the latest pass alone is KNOWN AND ACCEPTED (U1127). No history of calls per step is NEW.
- **Evidence:** `src/cratekit/core/pass_timings.py:9` says "ONE PASS AT A TIME", with at most 400 entries (`:41`). The growth of calls
  can be seen only by reading sitting records in `docs/cutover.md` by hand. That is how a ceiling set at 1,000 on 19 December was
  passed on 28 December without a warning, and `docs/GUIDE.md:1535-1536` still gives a whole plan as about 700 to 800 calls.
- **Why it matters as the code grows:** the budgets are fixed numbers next to a load that grows. Every one of them will be met.
- **Recommended fix:** append one line per step and pass to a small SQLite table: step, seconds, calls, items, database size. Have
  `crate doctor` warn when a step's last value is over 80 percent of its limit. **Verify:** a test that feeds three rising passes and
  reads the warning.
- **Effort:** S.
- **Risk of ignoring it:** nights that stop for a reason that could have been told a week before.

## What breaks first at scale

**At five times the features:** the account's call budget, because new account features draw on the same hour (SEC-5, PAIR-8). Next is
the price of a phone batch, since each kind of answer that writes adds a session with a capture, a check and two walks (PERF-2, PERF-6).
Start up and the parser do not break.

**At five times the code:** nothing in run time that I found. Start up stays lazy. The cost there is in tests and structure, which other
notes hold (DX-1).

**At ten times the data,** in the order the limits are met:

| Order | Limit | Trigger |
|---|---|---|
| 1 | The hour's calls to the streaming account | already met: 6,115 calls in one day's three steps against 5,000 an hour, and 1,500 as shipped |
| 2 | Two phones dealing at once | today's library: 13 s each here at 20,000 rows, over a minute for ten |
| 3 | A phone batch with a removal | today's library with `swipe.auto_apply` on: about 49 s of work here at 20,000 rows, and linear |
| 4 | `sync removed` never reaches its gate | about 1,740 playlists as shipped, about 5,860 on the owner's limits (modelled) |
| 5 | Space for captures | a 1 GB database with ten writes a day, about 300 GB held |
| 6 | Filing favourites by file name | hearts times rows, about an hour at 5,000 hearts and 200,000 rows |
| 7 | Serving clips | past about 50,000 clips, a tenth of a second or more for each file |
| 8 | Memory of the service | about 100,000 rows with several phones, or 200,000 with one |
| 9 | Run records read each minute | past about 20,000 runs, about 16 months from now at the recorded 31 a day |

The change that moves most of these is one kept reading of the library with a clear key (PERF-1, step 3), followed by a removal proof
that looks at changes (PERF-2, step 3).

## Not checked

- **Times on the owner's Mac.** No real deal or batch has been timed. R-2263 is open for that reason. Everything here is relative.
- **Copy on write clones.** `docs/cutover.md:2709` says captures are fast "because the copies are APFS clones". The code calls
  `shutil.copy2` (`src/cratekit/core/rb_copies.py:64`), and only the staged audio is cloned on purpose
  (`src/cratekit/intake/rehearsal.py:109-121`). I believe `copy2` does not clone on macOS, but I could not test it here.
- **The trigger proof** was tried on copies of synthetic databases only, never through the guarded writer, and the time of the same
  delete without triggers was not taken.
- **The held read model** was not run against the real gate with a clock. It assumes the hour's budget is refilled every hour and that
  someone starts the verb again each time a run stops at its own ceiling of 500 calls, so real limits are lower.
- **A repeat of the ten phone run** was stopped by its time limit, so those figures come from one run on a busy machine. Growth from 1
  to 2, 5 and 10 phones was close to linear in that run.
- **`crate sync land` with pairs, end to end.** The tests use a stand in for the last steps, so the counts stop at the gate.
- **Read only in part:** `write/convergence_check.py`, `write/genre_favorites.py`, `sync/twins.py`, `organize/account_mirror.py` and
  `modules/tools/backup*.py`.
- **How much a browser keeps offline,** and how the page behaves when that is full (API-9).
- **The time a real provider call takes,** and the provider's own limit.
