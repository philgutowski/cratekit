# The data layer, schema and integrity: deep dive

Read at commit `2e6a81278`. Paths are from the repository root, and `core/` and the like stand for `src/cratekit/core/`.
**Driven** means I ran the product's own code on a disposable library in a scratch folder, through the test suite's own fixtures. **Read** means I opened the code and did not run it. Counts come from short scripts over the syntax tree unless a line says otherwise. A residual is called open when its ledger entry carries no closure and I found no later record or commit that closes it.

## What is there today

There is no application database. The state of one library lives in seven places.

| Place | Medium | Who writes it | What guards it |
|---|---|---|---|
| The rekordbox library | SQLite, encrypted, through pyrekordbox 0.4.4 and SQLAlchemy | 33 `commit_guarded` call sites in 28 modules | `core/rb_writer.py:1209` and the session gates, `core/session.py:605` |
| Tags in the audio files | containers through mutagen | `core/tags.py` for a file in the library. The converter and the downloader tag the files they make | each file read back, old values logged for 90 days |
| State files | 129 declared entries | one owner module each, with few exceptions | `core/state_files.py`, `core/config.py:906` |
| The streaming account | a remote service with no undo | `modules/outbound/tidal_account.py` | the provider gate, the outbound ledger, the pairs record |
| The configuration | TOML | setup and the `config` verbs | version, migration ladder, lock |
| The taxonomy | TOML | the `taxonomy` verbs | numbered feature versions 1 to 6 |
| The phone | browser storage | `swipe/web` | answers kept in two stores and joined by id |

The state files are declared in one table (`core/state_files.py`, 1,515 lines). Each entry says its root, its path and what a restore does with it, and each library entry also says what a fork does with it.

| Root and role | Entries | Folder | On a restore |
|---|---|---|---|
| Installation (this Mac) | 50 | installation state | left alone |
| Library, `COUPLED` | 20 | `coupled/` | replaced with the database |
| Library, `SURVIVES_ROLLBACK` | 7 | `history/` | kept |
| Library, `NEVER_RESTORED` | 52 | `local/` | left alone |

Among them are 64 JSON documents, 3 JSON lines logs, 33 locks, 2 keychain items and 3 folders that each hold a SQLite store (jobs, review, swipe answers). The rest are folders, TOML and logs.

```mermaid
flowchart LR
  T[Terminal] --> S
  A[Menu bar app] --> S
  N[Night job] --> S
  P[Phone service] --> S
  S{session lock, staging lock, job driver lock}
  S --> DB[(rekordbox database)]
  S --> F[audio files and tags]
  S --> ACC[(streaming account)]
  DB -. after the commit .-> H[history: session log, ledger, pairs]
  DB -. after the commit .-> C[coupled: baseline, genre moves, tombstones]
  ACC -. after the call .-> H
  R[restore] ==> DB
  R ==> C
  R -. never touches .-> H
```

**How a document is written.** `config.atomic_write_bytes` (`core/config.py:906-932`) writes a temporary file beside the target, syncs it, sets mode 0600 and renames it. It has 91 call sites in 72 modules. Every change rewrites the whole document. `append_durable_bytes` (`core/config.py:935-955`) appends one record to a log.

**How a version is read.** There is no shared rule. I read every reader I could find.

| What it does with a version it does not know | Where |
|---|---|
| Refuses any other number | about 22 JSON readers, for example `core/session.py:340-345`, and the 3 SQLite stores |
| Refuses only a newer one and says to upgrade | 6, for example `core/tree_registry.py:377-382` |
| Reads 1 and 2 | 3, for example `modules/outbound/pairs.py:42-43` |
| Reads it as empty or as a cache miss | about 14, for example `acquire/isrc_cache.py:272` |
| Has no version at all | at least 9, among them `adopt/genre_moves.py`, which a restore replaces |

Two places can move a document forward. The configuration has a ladder that holds no step yet (`core/config.py:476`). The taxonomy has six numbered versions with features tied to them (`core/taxonomy_model.py:23-38`), and it is the one good example in the code.

**The commit points of a native landing, in order** (`crate intake land`, read, and driven at three of the gaps):

| Step | Where | What a hard kill just after it leaves |
|---|---|---|
| 1. Files moved into the library | `intake/landing.py:1006` | files with no row, no session record |
| 2. Session record opened, capture attached | `intake/native.py:853-858` | an open record, cleared by `crate session release` |
| 3. Database commit | `intake/native.py:992` | rows with no record of what landed |
| 4. Landing recorded in the session log | `intake/native.py:1001-1019` | fingerprint and baseline not updated |
| 5. Fingerprint, vocals and genre baseline | `intake/native.py:1021-1026` | read back not done |
| 6. Read back, close, filing in a second session, account archive | after it | the pass finishes these on a rerun, not driven |

## What is sound

These are real strengths. A redesign should keep them.

- **One declared inventory.** 129 entries in one file, with the restore role, the fork answer and the reason beside each. A folder per role means an entry's location cannot disagree with its role (`core/state_files.py:190-197`). 160 tests in `tests/test_config.py` hold the table together.
- **One safe way to write a document**, private modes included (`core/config.py:906-932`). A person never sees a half written JSON file.
- **The guard on the rekordbox database is sound.** `commit_guarded` (`core/rb_writer.py:1209-1283`) refuses while rekordbox runs, while cloud sync is active, on a table or column outside the whitelist, on a row carrying a beat grid value and on a change under an adds only mark, and it rolls back on any refusal. A new rekordbox version is let in only after five checks on a disposable copy (`core/rb_versions.py:1-20`).
- **An exception after a commit is handled.** `commit_witness` (`core/rb_writer.py:1187`) knows whether the commit landed, and 25 modules use it to record what landed before raising.
- **Refusing beats guessing.** Most stores refuse a document they cannot parse. The tree registry and the reconcile record never drop an entry they cannot read (`core/tree_registry.py:345-458`).
- **The SQLite stores are set up well**, with full synchronous writes, a busy timeout and an immediate transaction per write (`core/private_store.py:88-124`).
- **The large locks refuse by name instead of waiting** (`core/session_holders.py:343-390`, `core/staging_lock.py`, `core/jobs.py:1126-1148`). The app, the night, the phone and a terminal can all run at once and each is told who holds what.
- **The restore point is trustworthy.** A capture is checked on a copy, and its files and folders are flushed to the drive before the record that vouches for it (`core/snapshot.py:243-256`, `:764-776`). A restore writes a latch before its first destructive step, so a killed one refuses writes (`core/restore.py:29-30`).
- **The pair engine has a step journal** (`sync/held_plan.py:236-310`, steps at `sync/pair_model.py:1043-1082`). It records each step as it lands, and marks a playlist before making it. The adoption pass and the job queue keep journals of their own. Most other database writers record only after their commit (DATA-2).
- **Remote creates are reserved under a lock first**, so two exports never make one playlist twice (`modules/outbound/ledger_reserve.py:1-12`).
- **A source guard names all 30 functions that take a capture** and checks that each attaches it and records its commit (`tests/test_write_session.py:1871-1911`).
- **A phone answer is hard to lose.** It is kept in two browser stores and leaves only when the Mac names its id (`swipe/web/outbox.js:1-14`).

## Findings

### DATA-1. After a restore, the next pair sync takes tracks off the streaming account

- **Severity:** HIGH
- **Status:** NEW. I searched the ledger, the solutions, the guide, the restart records and the open issues for a restore beside a playlist pair and found nothing.
- **Evidence:**
  - A pair is merged three ways, and the base is what each side held at the last sync. A track in the rekordbox base and not in rekordbox now is a removal (`sync/pair_merge.py:467-469`), and it comes off the account.
  - The base lives in `playlist_pairs.json`, which survives a restore (`core/state_files.py:1217-1224`). The reason given is true of the account half. The rekordbox half describes the database that was just replaced.
  - The planner knows that a row can be gone outright rather than marked removed (`sync/pair_plan.py:464-466`), and still counts it as removed.
  - Nothing in `core/restore*.py` or `session/restore_cli.py` mentions the pairs.
  - **Driven.** I paired a playlist of two tracks, added two on the account, synced, then ran `crate restore run` on that sync's session. The restore answered `ok` with no warning. The next `crate sync pair` planned `account_removes: 2`, its rehearsal line read "adds only, not rehearsed", and after both gates the two tracks were gone from the account.
  - The code already solves this for another record. `row_baseline.read` compares the database's update count with the one it stored and trusts nothing when it went backward (`write/row_baseline.py:171-180`).
  - Nothing else stops it. I found no limit on how many tracks one sync may take off, and the rehearsal rule counts only changes to the library.
  - The sitting record shows a restore on the live library only as a dry run (`docs/cutover.md:2919`), so this is waiting for the first real one. The reports of at least 8 verbs offer a restore as the undo, for example `tagging/rows_cli.py:222` and `sync/removed_cli.py:893`.
  - Why HIGH and not CRITICAL: it needs a restore first, and a person or a session sees the count of removals at two gates.
- **Why it matters as the code grows:** the live library had 240 pairs on 2026-12-27 (`docs/cutover.md:4310`). A restore to a day ago takes every track that a sync brought into any of them since then off the account. The account has no undo, and the run records name no track. The pair's record keeps the former order for a while under `ways_before` (`modules/outbound/pairs.py:286-288`), only to recognise an old list served late, and I found no verb that puts tracks back from it. The gate shows a count of removals and never says why. The deeper cause is that an inventory entry can say what a restored record did outside the database (`RollbackEffect`, `core/state_files.py:160-187`) and cannot say what a surviving record believes about the database. Each new two way feature will meet the same gap.
- **Recommended fix:**
  1. In `crate restore run` and `--from-backup`, clear the rekordbox side of every pair's base and say so in the report. **Driven** by clearing it by hand after the restore: the next sync took nothing off the account and put the two rows back in rekordbox. Clearing both sides did the same. The cost, also driven, is that a track taken off the account since the last sync comes back, so the report must say that too.
  2. Store the database's update count with the base, and treat a lower count as no base, as `row_baseline` does. This covers a copy put back by hand.
  3. Add a field to the inventory for surviving entries, `describes_database`, required by a test, with the action a restore takes.
  4. Later, split the record so the rekordbox half is `COUPLED` and the account half survives.
  - To verify, turn the drive above into a test: restore, sync, and assert that nothing leaves the account.
- **Effort:** S for steps 1 to 3, M for step 4
- **Risk of ignoring it:** the undo path quietly destroys playlists on the one system that cannot be restored.

### DATA-2. What a database commit did is written down only afterwards, and nothing says what was about to happen

- **Severity:** HIGH
- **Status:** NEW for the landing and the removal. Related and open: R-48 and R-2302 (the same window beside the Trash and the Liked playlist), R-85 (asks for "an intent record"), R-2796, R-1892.
- **Evidence:** I killed the process with `SIGKILL` at three points on a disposable library.

  | Killed between | What was left | What the product said next |
  |---|---|---|
  | The removal's commit and its record (`sync/removed.py:1474` and `:1482`) | row deleted, file still on disk, no tombstone, answer still `waiting` | `swipe apply` answered `no_op` with no warning, `delete review` offered nothing, `doctor` named neither the session nor the file |
  | The landing's commit and its record (`intake/native.py:992` and `:1001`) | rows and playlist made, session record holding only its lock holder | the same landing answered `no_op`, and `landings_of_pass`, the proof `sync mark --pass` waits for, was empty (`intake/native_plan.py:1063-1082`) |
  | The landing's moves and its rows (`intake/landing.py:1006`) | file in the library, no row, no session record | the same landing answered `no_op`, `doctor` did not name the file |

  - `crate session release` then marks the open record abandoned (`core/session_holders.py:461-479`) without asking the database what landed.
  - The window is not only one line long. After the SQL commit the binding walks every playlist and may save an XML file, then the version check runs (`core/rb_writer.py:1273-1283`), then `_landed_rows` reads the database (`intake/native.py:1006-1012`), and only then is the record written, to a library drive that is often external. I did not time it.
  - Four of the 28 modules with a commit write their facts before the first write, by putting them in the record before the capture is attached: `tagging/rows.py:645-648`, `tagging/genre_set.py:598-600`, `organize/mirror_edits.py:1353-1356` and `analysis/head_adopt.py:889-896`.
  - One writer names the window and picks its safe side: a baseline write lost to a crash reads as a hand change, "which writes over nothing" (`write/row_baseline.py:188-189`). That is a known and accepted trade-off. The landing and the removal make no such choice.
  - The suite kills a process inside the gates (`tests/test_session_cli.py:383-404`). No test kills one between a commit and its record.
- **Why it matters as the code grows:** the session log is the only place these facts live, and at least 29 modules read it (DATA-5). Every new writer inherits the gap by copying the pattern. The removal runs when a phone syncs, with nobody at its gate. No music is lost and the capture still allows a restore, which is why this is not graded higher.
- **Recommended fix:**
  1. Add `session.intend(record, key, payload)`, written before the commit, and a `landed` flag written after it. For the removal, everything but the final sequence is known in `CollectionRemoval.prepare` (`core/rb_writer.py:1341`), and the reader already ignores a named row the database still holds (`deletion/library.py:567-578`).
  2. Make `commit_guarded` take the session record as a required argument and refuse one with no intent, so no writer can skip it.
  3. Make `session release`, `doctor` and the next gated write settle an open record: compare the intent's rows with the database, then complete or void it.
  4. Write the landing's file moves into the same intent before the first move.
  - Start with `commit_removal`, then the landing. To verify, keep my three drives as tests, each asserting that the next run finishes the work.
- **Effort:** M for the two paths and the settle step, L for all 28 modules
- **Risk of ignoring it:** each hard kill or unplugged drive leaves a library that disagrees with its own history, and nothing says so.

### DATA-3. A version can only refuse, so documents change shape silently, and an older build erases what a newer one wrote

- **Severity:** HIGH
- **Status:** KNOWN AND OPEN for the outbound ledger (R-876) and for unpinned shapes (R-55). Accepted for the pairs (`modules/outbound/pairs.py:19-20`). Not recorded for the other stores.
- **Evidence:**
  - Raising a version makes every older build refuse the whole document, so nobody raises one. The reason is written down twice, at `core/review.py:408-410` and in R-876 (`docs/ledger/R-0740-R-0888.md:4576`).
  - The pairs record went from 25 fields, nested ones included, on 2026-12-11 to 53 on 2026-12-27. `PAIRS_VERSION` stayed at 2 the whole time (measured from the git history of `modules/outbound/pairs.py`).
  - **Driven across the last two releases.** v0.25.0 wrote one pair with 11 fields. v0.24.0, five days older, then marked a different pair. The first pair came back with 6 fields. `order_ways`, `owed`, `read_past`, `returned` and `ways_before` were gone, with no message and the version still 2.
  - **Driven across stores.** I added an unknown field to 22 stores' documents and wrote again through each store's own code. 3 refused the document. 19 took it and dropped the unknown top level field. 14 also dropped an unknown field inside a record.
  - Two builds over one library is normal here, not only after a rollback. At one sitting the installed and night copies were an older build while every step ran on the development checkout (`docs/cutover.md:3502`).
- **Why it matters as the code grows:** each feature adds fields to a shared document. Each release makes the gap between an installed copy and the newest state wider. A pipx rollback is the natural answer to a bad release, and it is the act that loses the data.
- **Recommended fix:**
  1. Carry unknown fields through a rewrite, in one shared place (DATA-4). This closes R-876.
  2. Give each document two numbers: the version that wrote it, and the lowest version that may write it. An older build may then read, and refuses to write with an upgrade remedy only when it must.
  3. Pin the exact set of keys to the version in a golden file per document, so a new field without a decision fails the suite. This closes R-55.
  - To verify, keep both drives as tests. The first can run the previous release's source from `git archive`.
- **Effort:** S for the pin, M for the rest once DATA-4 exists
- **Risk of ignoring it:** a rollback made to fix one thing silently damages the ledger and the pairs, and the first sign is a duplicate playlist or an order put back wrong.

### DATA-4. There is no shared document layer, so each store writes its own reader, writer, lock and refusal

- **Severity:** HIGH
- **Status:** KNOWN in part. `sync/record_file.py` (U320) shares a reader between a few stores. No decision against a shared layer was found.
- **Evidence:**
  - 117 `json.loads` calls in 75 modules, 91 atomic writes in 72 modules, 107 `to_json` and 25 `from_json` methods.
  - The version is called `version`, `schema_version`, `schema`, `format`, `cache_version`, `list` or `manifest` depending on the store.
  - `PairStore._pair` (`modules/outbound/pairs.py:526-676`) is 151 lines and 96 branches of hand written checks. On 2026-10-10 it was 39 lines. `Pair` has 27 fields, 23 of them optional.
  - One optional field costs six edits in that file alone. Commit `0803a73e3` shows them for `read_past`: the field (`:285`), `to_json` (`:353`), the check (`:613`), the constructor call (`:670`), the reset rule (`:838`) and the code that fills it (`:858`).
  - The parts of an answer already exist. `sync/held_plan.py:50-117` encodes and decodes any registered dataclass, and holds a plan only when it reads back equal.
- **Why it matters as the code grows:** the rule for a bad document is decided again in each module. That is how `genre_moves` came to read a damaged file as empty and then write over it (R-1966, open), while its neighbour `row_baseline` refuses. At five times the features this is several hundred hand written readers.
- **Recommended fix:** a small module, `core/documents.py`, with one declaration per state entry.

  ```python
  PAIRS = Document(
      key="playlist_pairs",            # the inventory entry, which gives path and role
      model=PairsDocument,             # frozen dataclasses, decoded by type
      version=3, writable_since=2,     # the two numbers of DATA-3
      steps={2: v2_to_v3},             # dict to dict, no I/O, as the config ladder is
      on_damage=Refuse("playlist-pairs-unreadable"),
      lock_wait=10.0,
  )
  with PAIRS.change(cfg) as doc:       # lock, read, migrate, yield, write, keep unknown fields
      doc.pairs[key] = replace(doc.pairs[key], owed=owed)
  ```

  1. Build it from the `held_plan` codec and move three small stores first: `genre_moves`, `backup_facts` and `owned_left`. None of them takes a lock, and `genre_moves` reads damage as empty.
  2. Move the pairs next, while no other change is open on that file. 20 open pull requests touch the pair engine, so agree the order first.
  3. Add a test that every new inventory entry has a `Document` or a named exemption.
  - To verify, decode and encode a copy of every real document at an attended sitting and compare the bytes.
- **Effort:** M for the module and three stores, L for all of them
- **Risk of ignoring it:** every feature pays the same tax, and the safety rules drift apart store by store.

### DATA-5. The session log has become a database of facts with no schema, no index and no end

- **Severity:** MEDIUM
- **Status:** KNOWN AND OPEN for growth (R-599). NEW as a structural finding.
- **Evidence:**
  - A session record is one JSON file with an open `detail: dict[str, Any]` (`core/session.py:276-299`). At least 19 different keys are stored in it by name.
  - 42 call sites in 29 modules read the whole log. `scan_log` parses every file each time (`core/session.py:460-484`).
  - Other features depend on facts it holds: which rows a pass landed, each INBOX playlist by id, the provider track behind a row, every removal.
  - Every gated write reads the whole log and refuses if one record does not parse (`core/session.py:545-583`).
  - Nothing removes a record. The live library had 205 by 2026-11-30 (`docs/cutover.md:3136`). Notes inside one record are slower still: 3,000 files took 77 seconds (R-3003).
- **Why it matters as the code grows:** the log began as an undo record. It is now the join table between passes, rows and the account. Each feature that needs a past fact adds a key and one more full scan.
- **Recommended fix:** keep the record files as the source. Add a SQLite index beside them with typed tables for landings, removals, INBOX playlists and provider tracks, filled in the same step that writes the record and rebuilt from the files when it is missing. Move the 42 readers to queries one table at a time. To verify, have `doctor` compare the index with a fresh scan for one release.
- **Effort:** M
- **Risk of ignoring it:** gates slow down year by year, and a key whose shape changed is found only when a later pass cannot read it.

### DATA-6. The three SQLite stores have no way to change version, and they alter the file before they check it

- **Severity:** MEDIUM
- **Status:** NEW
- **Evidence:**
  - Jobs, review and swipe answers each compare one stored number and refuse any other (`core/jobs.py:276`, `core/review.py:551`, `swipe/store.py:249`). There is no migration step anywhere.
  - The swipe store has grown five columns through hand written `ALTER TABLE` while its schema stayed at 1 (`swipe/store.py:163-172` and `:241-243`).
  - An older build ignores a column it does not know. That has done no harm yet. The column that limits what a phone may remove, `phones.cap`, was already in v0.20.0, the first release with `swipe apply`, and landing approval and its column arrived together in v0.25.0. Nothing protects the next column that narrows a rule an older build already runs.
  - All three run their `CREATE TABLE` statements before they read the version (`core/jobs.py:269-270`, `core/review.py:544-545`, `swipe/store.py:238-243`). A build that is about to refuse a newer file may already have put back a table the newer one dropped.
  - The jobs remedy is to finish or cancel the work and start a fresh queue (`core/jobs.py:282-285`).
- **Why it matters as the code grows:** these are the stores a person's answers and verdicts live in. The first change that is not a new nullable column has no path.
- **Recommended fix:** one numbered migration list per store in `core/private_store.py`, using `PRAGMA user_version`, one immediate transaction per step and a copy of the file before the first. Read the version before any other statement. Add a lowest writing version, as in DATA-3, for columns that carry a safety rule. To verify, open a copy written by each past release.
- **Effort:** S to M
- **Risk of ignoring it:** the first real schema change strands every open question and every waiting swipe.

### DATA-7. Every change rewrites a whole document, and the fix is being made one store at a time

- **Severity:** MEDIUM
- **Status:** KNOWN AND OPEN, store by store: R-286, R-854, R-858, R-1586, R-2229.
- **Evidence:**
  - Five residuals describe the same shape in five stores. R-1586 fitted about 17.6 GB of writes for one ledger of 7,773 entries. R-2229 fitted about 38 GB for the clip index over a first run.
  - The pairs record is read and written whole by every setter (`modules/outbound/pairs.py:702-736`). I built it at two sizes, with synthetic data. 250 pairs of 150 tracks with 5 past orders each is 30.6 MB, with 0.36 s to read and 0.79 s to write. 50 pairs with all 40 past orders kept is 39.9 MB. A sync calls several setters per pair, among them `sync/pair_write.py:149`, `:619`, `:1148` and `:1169`.
- **Why it matters as the code grows:** cost is size times number of changes, and both grow with the library. At the first size above one setter costs about a second, so a sync that writes every pair spends several seconds a pair on pairs that did not change.
- **Recommended fix:** move the stores that hold many independent records into one SQLite file per restore role, so a change is one row (see the target below). To verify, count bytes written during one full sync before and after.
- **Effort:** L in total, M for the pairs alone
- **Risk of ignoring it:** a sixth and seventh residual of the same kind, and slow syncs on an external drive.

### DATA-8. A track has several identities and no record that joins them

- **Severity:** MEDIUM
- **Status:** NEW as a whole. The copied fold is KNOWN AND ACCEPTED, held equal by `tests/test_match_states.py:429-461`.
- **Evidence:**
  - A track is known by content id, file path, ISRC, provider track id and folded artist and title. Which row an account track is has to be worked out again by each feature. `sync/track_rows.py:1-20` says the database cannot always answer, so it reads every file on the music volume.
  - A map from file to provider track was declared and never built (`track_provider_id_cache`, `core/state_files.py:715`, no reader or writer). The join is instead kept in part in the pairs' links, the ledger's rows, the session records and the job items.
  - The provider track is recorded only for label landings (`intake/native.py:1150-1153`), and is read back by a scan of the whole session log (`organize/account_mirror.py:474-494`).
  - At least nine text folds exist with different rules, among them `acquire/match_identity.py:179`, `core/tombstone.py:137`, `modules/reports/duplicates.py:118`, `modules/tools/setbuilder.py:172`, `tagging/titles.py:55` and `label/verify.py:18`. Some differ for a good, written reason.
  - `core/tags.py:55` calls itself the one ISRC fold. Four lines use their own that keeps hyphens (`sync/removed.py:209`, `:387`, `:680`, `swipe/unlist.py:327`). Both sides there come from one provider, so the risk today is low.
- **Why it matters as the code grows:** every feature that touches the account and the library needs this join. Each new one adds a matcher, a cache or a file walk.
- **Recommended fix:** a `track_identity` table keyed by content id, with path, ISRC, provider track, how it was learned and when. Fill it at the landing, the pair link and the review answer, which already know the answer. Put the folds in one module with a name per purpose, and replace the four bypasses. To verify, compare the table with `track_rows` on a copy of the library.
- **Effort:** M
- **Risk of ignoring it:** more ways to answer one question, and they will not agree.

### DATA-9. The same fact is kept in many places, and each feature has its own way to reconcile it

- **Severity:** MEDIUM
- **Status:** NEW as a whole
- **Evidence:**
  - A genre is held in the file tag, the row, the taxonomy folder, `row_baseline`, `genre_moves`, the phone's answers and the account mirror. A favourite is held in a playlist, a month playlist, a playlist in each genre folder (`write/genre_favorites.py:1-22`), a person's colour (`favorites/colour.py:1-12`), the account's hearts, the ledger and the answers store.
  - Drift is found by at least ten separate mechanisms, for example `core/convergence.py`, `core/reconcile.py`, `write/row_baseline.py`, `adopt/genre_moves.py`, `organize/mirror_edits.py`, the three `repair` verbs and the `favorites` verbs. They share no word for a difference, no report and no policy for who wins.
  - Two of them rest on rules every writer must remember. "EVERY WRITER OF A ROW'S GENRE OR VOCAL TAGS records what it wrote" (`write/row_baseline.py:9-13`). "EVERY VERB THAT CHANGES A ROW'S GENRE SAYS IT" (`adopt/genre_moves.py:10-13`). A row's genre is written at four places: `tagging/rows.py:663`, which `tag suggest` shares, `tagging/genre_set.py:678`, `organize/mirror_edits.py:1386` and the native landing. All four record the baseline today. No test lists them, so a fifth could forget. The second rule already has an exception its text does not name: the account's mirror edits move the playlists themselves in the same write and record no move.
  - DATA-1 is what happens when one mechanism knows something, here that the database went backward, and another does not.
- **Why it matters as the code grows:** a new writer that forgets one record is not a crash. It is a row read as a hand change, or a track left in an old folder, found weeks later.
- **Recommended fix:**
  1. Move the two records inside the guarded genre writer, so a caller cannot forget them.
  2. Add a source guard like the one for captures, listing every genre and vocal writer.
  3. Write a table of facts in `CONCEPTS.md`: which place owns each, which are copies, who repairs them.
  4. Give all of them one result type, a list of differences with owner, copy and proposed act, and one `doctor` line.
- **Effort:** S for steps 1 to 3, M for step 4
- **Risk of ignoring it:** correct features that slowly disagree with each other.

### DATA-10. Plans and proofs read whole tables, removed rows included

- **Severity:** MEDIUM
- **Status:** NEW. Timing is left to the performance note.
- **Evidence:**
  - 25 calls load every collection row as an object through `get_content()` with no filter, for example `tagging/rows.py:327`, `write/routing_pass.py:504` and `deletion/run.py:211`. 34 load every playlist and 6 every membership. A plain load includes removed rows: 18,611 rows of which 11,207 were live (`docs/cutover.md:3082`).
  - `node_tables` reads three whole tables and hashes every collection row to prove nothing else moved (`core/rb_nodes.py:341-363`). `reorder_children` runs it before and after each folder (`core/rb_nodes.py:292-300`), and the rotation calls that once per folder (`intake/rotate.py:1070-1075`). Reordering 12 folders takes at least 24 readings, on top of the pair around the whole write (`:1107`, `:1160`).
  - A removal digests every row of every table three times (`core/rb_removal.py:423`, called at `core/rb_writer.py:1373`, `core/rb_removal.py:700` and `core/rb_writer.py:1416`).
  - 70 queries run inside loops in 38 modules. The ones that grow with the library read a tree one playlist at a time (`write/tree_read.py:62-68`) or one track at a time (`write/vox_tag.py:132-138`).
- **Why it matters as the code grows:** all of this is linear in the library, and some of it is linear times folders. From 20,000 to 200,000 rows a proof costs ten times as much each, inside the write lock.
- **Recommended fix:**
  1. Take one reading per write and pass it to `reorder_children`, which needs only the parent's children in between.
  2. Add a read module, `core/library_read.py`, that returns the columns a plan needs in a few set based queries, live rows by default.
  3. Replace the per row digest with change tracking on the tables the plan does not name.
  - To verify, count statements and rows read in the suite's largest fixture, and fail a write that reads a table more than twice.
- **Effort:** M
- **Risk of ignoring it:** writes that hold the library longer and longer as it grows. How long is for the performance review to measure.

### DATA-11. Document locks wait in silence, some across a network call, and a few documents have no lock

- **Severity:** MEDIUM
- **Status:** NEW
- **Evidence:**
  - `config.exclusive_lock` blocks with no time limit and no message (`core/config.py:1045`).
  - The outbound ledger and the pairs record hold it across a provider call, at `modules/outbound/ledger_reserve.py:247`, `:348`, `:368`, `:431` and `modules/outbound/pairs.py:1000`, `:1031`. The provider gate may itself wait up to 120 seconds for its own lock (`core/provider_gate.py:66`) and sleep out a `Retry-After`. `modules/outbound/pairs.py:1050` holds the pairs lock across a whole database session, capture included. Taking the lock first is deliberate and right. Holding it with no limit and no words is the problem.
  - **Driven.** Two processes writing one document at the same moment, forced to start together, lost one of the two writes in 99 of 100 rounds for `backup_facts` (`core/backup_facts.py:441`) and 96 of 100 for `genre_moves` (`adopt/genre_moves.py:130` and `:152`). Neither takes a lock. For `backup_facts` the loss makes a backup look older, the safe way, and R-558 (open) says two backup jobs can run at once. For `genre_moves` a lost `record` leaves a track in its old genre folder, and a lost `discharge` is harmless. In use the overlap is rare, since one runs under the session lock and the other just after a job lets it go (`adopt/move_cli.py:718`).
  - `commit_guarded` checks neither the session lock nor that a capture was attached. 33 modules each open `assert_gates` themselves. The source guard covers the capture, and nothing checks it at run time.
  - No deadlock was found. A script listed the calls made inside 106 `with` blocks that take a document lock. In that list no two locks nest in opposite orders. No written lock order exists.
- **Why it matters as the code grows:** the app, the night, the phone and a terminal already overlap. A frozen window with no reason is the likeliest first symptom.
- **Recommended fix:** give every document lock a limited wait that then refuses and names the holder. `config.lock_within` (`core/config.py:1086`) already waits with a limit, but it skips the write when time runs out, which suits only a cache. Build the refusing form once, in DATA-4. For a remote create, write an intent, release the lock, make the call, then record it, as the pair engine does. Put the two unlocked stores behind the same helper. Write the lock order down in `docs/DEVELOPING.md`.
- **Effort:** S for the limits and the two stores, M for the creates
- **Risk of ignoring it:** hangs that look like crashes, and a rare lost write nobody can explain.

### DATA-12. Several stores grow for ever, and each has its own idea of retention

- **Severity:** MEDIUM
- **Status:** KNOWN AND OPEN in parts: R-599 (session log), R-1077 (rehearsal records), R-1774 (night log).
- **Evidence:**
  - Kept with a limit: captures (5, or 30 days, `core/restore_retention.py:35`, `:38`), the tag write log (90 days), held plans (30 days), step notes (2 days), pass timings.
  - Kept for ever: run records ("run records are never pruned", `cli/gates.py:1139`), session records, rehearsal records, jobs, review verdicts, swipe answers, several caches.
  - Run records had reached 3,789 by 2026-11-30 (`docs/cutover.md:3136`), and six modules read the whole folder.
  - Captures have a rule and still held 92.9 GB in 322 captures after a prune on 2026-12-19, with none past the rule (`docs/cutover.md:4113`). The size is writes per day times database size times 30 days, and the limit in bytes exists and is off by default (`core/restore_retention.py:62`).
- **Why it matters as the code grows:** more features mean more gated writes, and each capture is about 281 MB (`docs/cutover.md:2704`). Twice the writes on twice the library is four times the space.
- **Recommended fix:** make retention a required field of the inventory entry (`forever`, `days`, `count`, `bytes`), with one sweep that applies it and one `doctor` line that reports size. Turn on a byte limit for captures. Use the filesystem's copy on write clone for a capture where the volume has it.
- **Effort:** S for the field and the sweep, M for clones
- **Risk of ignoring it:** a full drive in the middle of a write.

### DATA-13. The binding's interface is the library's interface, across 86 modules

- **Severity:** MEDIUM
- **Status:** NEW. The exact pin and its reason are KNOWN AND ACCEPTED (`pyproject.toml:53`).
- **Evidence:** only 12 modules import pyrekordbox, which is good containment on paper. But the raw handle is passed everywhere. 75 modules call its readers 253 times, and 26 modules run 60 SQL statements on its session. Together that is 86 modules in 15 packages, 78 of them outside `core/`. The removal path also reads the binding's private registry (`counter_at_commit`, `core/rb_removal.py:91`).
- **Why it matters as the code grows:** the pin cannot stay for ever, since a rekordbox release that changes the schema or the key needs a newer binding. Today that change could touch 86 modules. The same spread is why the whole table loads of DATA-10 are hard to fix in one place.
- **Recommended fix:** the read module of DATA-10, returning plain frozen rows, plus a ratchet test that stops new uses of the raw handle outside `core/` and lowers the count over time. The project already keeps ratchets like this under `tests/ratchets/`.
- **Effort:** S for the ratchet, L for the move
- **Risk of ignoring it:** one upstream release becomes a rewrite under time pressure.

### DATA-14. Small gaps at the edges of a careful layer

- **Severity:** LOW
- **Status:** NEW, except the layout version, which is KNOWN AND ACCEPTED (`core/config_base.py:27-34`).
- **Evidence:**
  - 12 declared entries have no reader or writer in `src`, `app` or `scripts`: `provider_folder_cache`, `genre_lookup_cache`, `app_token`, `dashboard_snapshot`, `favorites_state` and its lock, `energy_feature_cache`, `genre_gaps`, `genre_tag_undo_log`, `playlist_parole_ledger`, `track_provider_id_cache` and `label_outcomes`. Three of them are `COUPLED`. `write_session_lock` (`core/rb_writer.py:1132`) is called only by tests.
  - Six lock files are composed by hand and not declared, for example at `intake/file_steps.py:193` and `core/pass_timings.py:147`.
  - `atomic_write_bytes` syncs the file and not its folder, and does not ask for the drive's full flush. Captures do both (`core/snapshot.py:243-256`), for the reason written at `core/config.py:958-962`. A session record can therefore be less durable than the commit it describes.
  - Two rehearsal writers use a fixed temporary name with no sync (`intake/rehearsal.py:768`, `intake/rehearsal_rule.py:225`).
- **Why it matters as the code grows:** the inventory is what restore, fork and `doctor` trust. Dead entries teach readers to doubt it.
- **Recommended fix:** a test that every entry has a reader and a writer or a named exemption, removal of the dead ones, and a folder sync in `atomic_write_bytes` for records about a commit.
- **Effort:** S
- **Risk of ignoring it:** low, mostly confusion.

## The target, and the order to get there

The aim is not one database for everything. It is one way to hold a document, one way to change its shape, and one record of what is about to happen.

```mermaid
flowchart TD
  I[Inventory entry: path, role, version, retention, describes database] --> D[Typed document layer]
  I --> Q[SQLite state store, one file per restore role]
  D --> L[lock with a limit, migrate, write, keep unknown fields]
  Q --> M[numbered migrations]
  J[Intent, then commit, then landed] --> Q
```

| Order | Move | Why then |
|---|---|---|
| 1 | Clear the rekordbox base of the pairs on a restore (DATA-1) | Small, and it closes the only path here that destroys data on the account |
| 2 | Intent before commit for the removal and the landing (DATA-2) | The two writes with the most readers, and one runs with nobody at the gate |
| 3 | `core/documents.py` with three small stores, golden keys and unknown fields kept (DATA-3, DATA-4) | Everything later uses it |
| 4 | Migrations in `core/private_store.py` (DATA-6) | Needed before any new table |
| 5 | A state store in `history/`: session facts index, then pairs, then the outbound ledger (DATA-5, DATA-7) | The biggest documents with the most rewrites |
| 6 | A state store in `coupled/`: `row_baseline`, `genre_moves`, tombstones and declines, `track_identity` (DATA-8, DATA-9) | Captured and replaced with the database, as today |

Keep two files, not one, because a restore replaces `coupled/` and must not touch `history/`. Leave small, rarely written documents as JSON. A person can read them, and they gain nothing from a table.

**How to prove nothing is lost.** For one release write both forms, read the old one, and have `doctor` compare a digest of the two in one canonical order. Switch the reads in the next release. Keep an export to the old JSON for a rollback until two releases have passed. Run the first conversion on copies of the real documents at an attended sitting, and compare record counts and every key.

## What breaks first at scale

1. **The first restore after months of pair syncs** (DATA-1). It needs no growth at all.
2. **A rollback or a second build over one library** (DATA-3). The gap widens with every release.
3. **The pair engine's record** (DATA-4, DATA-7). 27 fields and 96 branches today. More pairs and longer histories raise both the cost of a change and the size of each write.
4. **Facts lost to a kill** (DATA-2). The chance per write is small. It grows with the number of unattended writes.
5. **The session log and run records** (DATA-5, DATA-12). Every gate reads one and every status screen reads the other.
6. **Space for captures** (DATA-12). 92.9 GB on 2026-12-19, growing with writes times database size.
7. **Whole table proofs** (DATA-10). Linear in the library, and worst where a folder loop repeats them. Not timed here.
8. **A rekordbox release the pin cannot read** (DATA-13). Not under this project's control, and 86 modules wide.

## Not checked

- No wall clock timing of the database reads, and no timing of the window between a commit and its record. My numbers for the pairs record were taken on synthetic data while the suite was running.
- Nothing was run on a Mac, on an external drive, with the real rekordbox or against the real account. The account in the drives is the suite's fake.
- The kill drives used `SIGKILL` on Linux. A power loss, which can also lose unsynced folder entries, was not staged.
- Whether other surviving documents mix facts about the database and the account. I checked the pairs in full and the outbound ledger only in part.
- The version handling of the provider gate's state, the energy calibration and undo logs and the vocal calibration.
- The fix for DATA-1 was tried by clearing the base by hand in a scratch test. No code for it exists yet.
- The phone's own stores were read in the web app's source and not run in a browser.
- `crate rebuild` and `restore --from-backup` were not driven. The second replaces the same database, so I expect DATA-1 there too.
