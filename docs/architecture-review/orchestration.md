# Background jobs, gates and orchestration: deep dive

Read at commit `2e6a81278f50d96cbfc9ad34b21ce3b0594d7d41`. Every line cited was opened at that commit. Short paths in tables are
under `src/cratekit/`. Timings were taken while the test suite was running, so they read high. Experiments ran against scratch
folders, with every provider step stood in. The ledger rarely marks an entry closed, so each residual called open here was also
looked for in `docs/restart/`, in commit subjects and in the code.

## What is there today

A verb is a registry row plus a handler. A handler answers an envelope, stops at a gate, or queues a job. A pass is a verb that
runs other verbs inside its own process by building their command lines and reading their JSON answers back.

### From argv to a result

```mermaid
flowchart TD
  A[argv: terminal, menu bar app, launchd, phone service] --> B[cli.run or cli.dispatch builds the parser]
  B --> C[toggle and stub check, configuration read]
  C --> D[RunState, Gates and Context]
  D --> E[verb handler]
  E -->|short verb| F[Envelope]
  E -->|decision needed| G[Gates.require]
  G -->|no answer bound to this digest| H[run record saved, blocked envelope]
  H --> I[a person, the session, the app or a phone answers with the digest]
  I -->|run decide, then continue| C
  E -->|long verb| J[(job queue, SQLite)]
  J --> K[jobs.drive under one kernel lock per job]
  K --> L[one worker from the handler table, item by item]
  L --> F
  E -->|a pass| M[tail.dispatch: argv list out, JSON text back]
  M --> B
```

- **Parsing and dispatch.** `run` and `dispatch` each build the parser from 160 registry entries
  (`src/cratekit/cli/__init__.py:1284-1313`, `:773-815`). One function runs the verb and turns every ordinary exception into a
  cause (`src/cratekit/cli/__init__.py:1130-1273`).
- **Locks.** One staging lock for a whole pass, reentrant inside one process (`src/cratekit/core/staging_lock.py:106-138`). One
  session lock per database write (`src/cratekit/core/session.py:664`). One kernel lock per job
  (`src/cratekit/core/jobs.py:1126-1148`).
- **Verb to verb.** The seam is `tail.dispatch`: it runs `cli.run(["--output", "json", *argv])` into a string buffer and calls
  `json.loads` on it (`src/cratekit/cli/tail.py:146-161`).

Every place a verb is driven that way, found with a syntax tree walk, is 44 calls in 11 modules under `src/cratekit/`:
`cli/sync_land.py` lines 1010, 1372, 1415, 1530, 1541, 1645, 2124, 2141, 2151. `cli/land_set.py` 235, 279, 305, 376, 377, 378,
473. `cli/sync_bandcamp.py` 158, 323, 339, 429, 550, 555, 556. `cli/tail.py` 155, 357, 431, 455, 815, 886. `cli/label_sync.py`
198, 208, 212, 440. `cli/sync_owned_step.py` 350, 868, 944, 966. `cli/sync_pair_step.py` 234, 278, 305. `cli/sync_night.py` 986,
`cli/verbs/runs.py` 318, `cli/swipe_serve.py` 31 and `swipe/landing.py` 258.

Two more go through a local name in `src/cratekit/swipe/auto_apply.py:241` and `:252`. One path starts a separate process, the
detached job (`src/cratekit/core/jobs.py:1298`, called from `src/cratekit/cli/jobs.py:512`). Nesting reaches three levels:
night, pass, verb. Each nested call builds a parser and loads the configuration again, 8.6 to 22.4 ms in all, so time is not the
problem.

### The job engine and its neighbours
The queue is one engine with one driver, and it is good. Around it stand five other ways to hold work in progress:

| Mechanism | Unit | What it keeps | How it resumes |
|---|---|---|---|
| Job queue, `core/jobs.py`, `core/jobs_drive.py` | item | SQLite rows, frozen payload and configuration | `--job ID`, settled items skipped |
| Gate run, `cli/gates.py` | decision | one JSON file per run | `--run ID` |
| Chain, `cli/tail.py` and four drivers | step | a dictionary in memory, plus the pass id on the run record | `--pass-run ID`, every step worked out again from the queue |
| Organize steps, `organize/steps.py` | step | closures in memory | run it again |
| Held plan, `sync/held_plan.py` | step list | a file per plan for 30 days | the same gate run |
| Night, `cli/sync_night.py`, `cli/night_retry.py` | pass | one status file, one budget file, one retry file | `continue_pass`, four provider reasons only |

Job states move forward through a declared table (`src/cratekit/core/jobs.py:106-115`). There is no lease and no heartbeat, and
none is needed: a driver holds a kernel lock that dies with it. A failed item is recorded and the loop goes on
(`src/cratekit/core/jobs_drive.py:455-467`). The engine retries nothing by itself, so a poison item costs one attempt per resume
a person or the night asks for. `attempts` is counted (`src/cratekit/core/jobs_drive.py:368`) and never limits anything.

### Gates and plans
A gate run moves through these states: offered (digest and screen kept), answered (option, actor and digest), then applied,
stale (the plan moved, so it is offered again), withdrawn by the verb, or retired when a person answers `abort`. Nothing
expires. The registry declares 123 gate slots on 79 verbs, 85 distinct names, 39 of the slots being the one shared cloud sync
gate. 80 slots bind a plan digest. `gate.require` is called at 76 sites in 64 files and `digest_of` at 110 sites in 93 files.

What stands between the plan shown and the plan applied depends on the verb:

| How the plan is held | Kept | Used by |
|---|---|---|
| Planned again, digests compared | nothing kept | most gates |
| `held_plans` file | 30 days | `sync pair` |
| `mirror_plans` file | 7 days | the account mirror, `organize/mirror_frozen.py` |
| `frozen` on the run record, four different shapes | for ever | `export/set_frozen.py`, `setbuilder/from_sets.py`, `sync/removed_cli.py`, `tagging/suggest_cli.py` |
| Job payload | for ever | the 22 queued verbs |
| Rehearsal record and rehearsal area | for ever, or until removed | the 39 verbs that write the database |

### The rehearsal rule
The decision is one good function, `rehearsal_required` (`src/cratekit/intake/rehearsal_rule.py:131-177`). Which verbs it
governs is spread over 35 `rehearsal_verbs.Verb(` declarations, a table in a test (`tests/test_rehearsal_coverage.py:42-119`), a
bullet of 47 lines and 524 words in `CLAUDE.md:116-162`, and again in `docs/METHOD-local.md`, `docs/GUIDE.md` and the sitting
skills. Five functions drive a rehearsal, three work out a verdict and five guard an apply (ORCH-3).

### The sync pass

```mermaid
flowchart LR
  L[launchd, 03:17] --> N[sync night]
  R[retry agent, up to 3 tries] --> N
  N -->|argv and JSON| P[sync land]
  P --> S1[preflight] --> S2[sync] --> S3[intake] --> S4[missing] --> S5[download]
  S5 --> S6[tag, guess, analyze, restamp, name] --> S7[rehearse] --> S8[land stops at its gate]
  S2 -->|nothing new| Q[pair]
  S4 -->|nothing new| Q
  Q --> Q1[pairs, then marks and twins, twin moves, rotation, set archive, mirror]
  S8 --> Q2[pairs, marks and twins only]
```

The first twelve names and `pair` are declared as data (`src/cratekit/cli/sync_land.py:112-118`). What runs, in what order and
after which ending is control flow (`src/cratekit/cli/sync_land.py:2083-2204`), steered by four exception classes of its own,
none of them a `CratekitError` (`src/cratekit/cli/tail.py:192-235`, `src/cratekit/cli/sync_land.py:243-254`). The six things
behind `pair` appear in no step list.

What the last four steps cost, by unit number in the commit subjects, tests and documents included:

| Step | Commits | Files | Lines added | Of them in `src/` |
|---|---|---|---|---|
| INBOX rotation, U1119 | 9 | 45 | 3,831 | 767 |
| Account mirror, U1159 | 9 | 23 | 3,067 | 413 |
| Set archive, U1202 | 11 | 31 | 3,528 | 754 |
| Twin moves, U1204 | 8 | 29 | 3,657 | 767 |

**One failure traced.** The account's sign in lapses during the download.

1. The worker raises `Parked` (`src/cratekit/acquire/cli.py:773-789`) and the driver returns the item to pending and blocks the
   job (`src/cratekit/core/jobs_drive.py:444-449`).
2. `raise_for_state` turns the job into `JobBlocked` (`src/cratekit/core/jobs.py:747-778`), and the inner dispatcher turns that
   into JSON.
3. `tail.settle` ignores that answer's word and reads the queue again, "the queue is the truth"
   (`src/cratekit/cli/tail.py:446-465`).
4. `download` raises a stop (`src/cratekit/cli/sync_land.py:1546-1547`), and `_ended` rebuilds the cause with the whole pass
   under `detail["sync_land"]` (`src/cratekit/cli/sync_land.py:1994-2015`).
5. The outer dispatcher turns it into JSON again. The night digs `detail.sync_land.summary` out of it
   (`src/cratekit/cli/sync_night.py:585-593`) and writes its record as stopped (`:1153-1160`).
6. The person learns from the app's notification (`app/Sources/CrateEngine/SyncSaid.swift:366-386`), `crate sync night --last`,
   or doctor's note.

It works, and it keeps the reason whole. It takes five exceptions and two trips through JSON.

### Scheduling
| Situation | What happens | Judgement |
|---|---|---|
| Two passes at once | the staging lock refuses the second | sound |
| A job still running | the night refuses (`src/cratekit/cli/sync_night.py:319-337`) | sound |
| The Mac asleep at 03:17 | launchd fires on wake, by `docs/GUIDE.md:1691` | documented, not driven here |
| Drive away, or no network | refused before any call, then retried up to three times an hour apart (`src/cratekit/cli/night_retry.py:56-77`) | sound |
| Another drive in the library's place | refused, nothing made on it (`src/cratekit/cli/sync_night.py:390-423`) | sound |
| Night's provider budget spent | the pass stops, the next firing continues it | sound |
| Clock change | the night runs noon to noon in local time (`src/cratekit/core/night_budget.py:62-72`), and two hints add a day in a fixed offset, so they can read one hour off | cosmetic |
| A night that never fired, or was killed | nothing notices (ORCH-6) | gap |
| Two installations on one library | write and session locks are per library, while queue, runs and staging lock are per installation | partly covered (ORCH-11) |

### Error model and observability
333 declared reasons, and an undeclared one refuses to build (`src/cratekit/core/cause.py:1418-1425`). A walk of `src/cratekit`
without the vendored tree finds 334 broad handlers: 282 `except Exception` and 52 `except BaseException`. 142 raise again, 107
keep the exception, 5 only log and 80 are silent. Nearly all carry a written reason. I read those in the orchestration modules
and found none that hides a write. Python logging is used at 88 call sites, with no file, no format and no level configured for
the product's own loggers.

## What is sound

- **One destructive spine.** `session.assert_gates` orders volume, library identity, unresolved sessions, acknowledgment, lock
  and record, and a raise always ends the record (`src/cratekit/core/session.py:604-729`). 35 call sites use it. Keep it.
- **A crash safe job engine.** Kernel lock liveness, items released before a park, the verdict recorded before the raise
  (`src/cratekit/core/jobs_drive.py:435-510`), and the whole configuration frozen per job. One handler table
  (`src/cratekit/cli/handlers.py:41-69`) and one caller of the driver.
- **Gates that bind.** An explicit gate cannot be answered inline, a moved digest is stale, a moved pin is stale, and there is
  no blanket yes (`src/cratekit/cli/gates.py:801-812`, `:891-931`). The app and a phone must quote the digest they were shown.
- **The plan is taken again on the write handle** and a different digest refuses (`src/cratekit/swipe/apply.py:576-588`). This
  is the right defence against a moved world.
- **`held_plan` is the model to copy.** A closed codec, held only when it reads back equal, digest checked again on load, pruned
  after 30 days (`src/cratekit/sync/held_plan.py:123-193`).
- **The night is careful with money and with other people's time.** The provider budget is charged before the first call
  (`src/cratekit/core/night_budget.py:9-32`), the record is written before optional work
  (`src/cratekit/cli/sync_night.py:993-1000`), and an owed record is never overwritten by a refusal (`:829-873`).
- **A waiting gate is not lost.** `crate status` lists every run at a gate (`src/cratekit/cli/status_glance.py:233-264`), an
  unreadable record is shown as unreadable, and the app notifies for each new waiting gate
  (`app/Sources/CrateEngine/SyncSaid.swift:360`).
- **Coverage of the rehearsal rule is derived.** The guard takes its population from the registry, so a new verb that writes the
  database fails the build until it is placed (`tests/test_rehearsal_coverage.py:125-131`).
- **Acceptable trade-offs.** No daemon and no broker: one person, one Mac, a file lock and SQLite are enough at ten times the
  data. `core` importing `cratekit.cli.output` is a recorded choice (`docs/DEVELOPING.md:236`). Running verbs in process was the
  right first move, because it reuses every check a terminal gets.

## Findings

### ORCH-1. Verbs call verbs through command lines and parsed JSON, and that is now the internal API
- **Severity:** HIGH.
- **Status:** KNOWN AND ACCEPTED (U190, `docs/restart/u190.md`) for the seam. NEW for the broken contract.
- **Evidence.**
  - 44 call sites in 11 modules, listed above. The request is a list of words. The reply is `tuple[int, dict[str, Any]]`
    (`src/cratekit/cli/tail.py:142-161`). An answer that is not JSON becomes `{}`, and what the child wrote to its error stream
    is dropped (`:154-161`).
  - The nine orchestration modules hold 8,173 lines and 651 reads of a dictionary by string key, counted with a syntax tree walk
    that includes other dictionaries.
  - `Cause` says "`detail` is never read for control flow" (`src/cratekit/core/cause.py:1399-1401`). The chain does exactly
    that. `sync all` puts its sources, refusals and warnings into the detail "so a chain that reads one refusal as its own
    choice decides from the rest" (`src/cratekit/sync/cli.py:804-811`), and `_queued_nothing` reads them back to turn a refusal
    into a success (`src/cratekit/cli/sync_land.py:612-660`). `land-set` lifts display labels off a gate screen
    (`src/cratekit/cli/land_set.py:338-349`).
  - Names are copied by hand because the chain may not import the features: nine constants in `src/cratekit/cli/tail.py:72-123`,
    whose comments say they are spelled there and held by a test.
  - It has cost defects already. Four records in `docs/solutions/integration-issues/` are lessons about one verb reading
    another's job or answer, two of them marked high. A review's one blocking finding was nested dispatch losing provider spend
    and ceiling lines (`docs/restart/u1131.md`).
- **Counter evidence.** Tests hold the copied words to their owners, every child runs its own gates, and a nested call costs
  under 23 ms. I found no single test that parses every composed command line.
- **Why it matters as the code grows.** A renamed flag, summary key or label is invisible to the import graph and to ruff, and
  would be to a type checker. With 160 verbs that is held by care. At five times the verbs each new composition adds readers of
  someone else's dictionary, and the phone service now sits on the same path.
- **Recommended fix.** An application service per composed verb: a typed request in, a frozen result out. The command line, the
  pass, the night and the phone service call it alike, and only the outermost caller renders an envelope. First steps: (1) add
  one test that feeds every composed argv to `build_parser`. (2) Give `sync all` a declared result field for partial refusals
  and delete the detail reader. (3) Move `intake land` first, since the pass, Bandcamp, labels, sets and the phone all drive it.
  **Verify** with the existing pass tests unchanged and a snapshot of each envelope before and after.
- **Effort:** L in all, S for steps 1 and 2. **Risk of ignoring it:** silent drift between a verb and its callers, found at
  night on a real account.

### ORCH-2. The pass is control flow and parallel tables, so every new step is a change across the system
- **Severity:** HIGH. **Status:** NEW. The missing staging lock is KNOWN AND OPEN (R-1739).
- **Evidence.**
  - Four steps were added in eleven days, 23 to 45 files each (table above). All four edit
    `src/cratekit/cli/sync_owned_step.py`, `src/cratekit/cli/sync_land.py`, the guide, the vocabulary and the sync skill.
  - A step in `src/cratekit/cli/sync_owned_step.py` is a constant in up to eight places: `VERBS`, `GATES`, an argv, a note, a
    key, `REHEARSED_WITH`, `CALLED` and `_LEFT_CODES` (`:114-187`, `:912`), then an `if` in `argv_of` (`:221-231`) and special
    cases inside the shared planner (`:420`, `:434`).
  - The order lives in two branches that differ. With nothing to land the pass plans all six
    (`src/cratekit/cli/sync_land.py:2176-2189`). With a landing waiting it plans pairs, marks and twins only (`:2196-2199`). The
    difference is deliberate, and is written only as code and comments.
  - Those planners are timed as one row, `pair` (`src/cratekit/cli/sync_land.py:2177`).
  - The rehearse logic for a waiting run exists three times: `src/cratekit/cli/sync_owned_step.py:929-972`,
    `src/cratekit/cli/sync_pair_step.py:263-315`, `src/cratekit/cli/land_set.py:289-335`.
  - The night's record has fields for the pairs and the twin moves only (`src/cratekit/cli/sync_night.py:658-681`), and its
    `next` line names only those two (`:1113-1124`). A rotation, set archive, mirror, mark or twin left at its gate is not in
    the night's record. `crate status` and the app still name it, so it is not lost.
  - The four drivers drift. `sync land`, `label sync --go` and `land-set` take the staging lock. `sync bandcamp` does not, times
    only the steps it shares, and calls the rehearsal with no check for the older XML medium
    (`src/cratekit/cli/sync_bandcamp.py:520-556`), where `sync land` asks first (`src/cratekit/cli/sync_land.py:2135-2149`)
    because `intake land --rehearse` refuses there (`src/cratekit/intake/land_cli.py:661-667`). By reading, a Bandcamp pass
    there would fetch and tag, then always stop. I did not drive it.
- **Why it matters as the code grows.** The pass is where every account feature ends up. At this rate it gains a step every few
  days, each one edits the same files, and the drivers fall further apart.
- **Recommended fix.** One table of typed steps and one runner (see the target below). First slice: the mark, twin, twin move,
  rotation, set archive and mirror become rows, `argv_of`, the parallel tables and the three rehearse copies go, and the night
  copies one generic list of waiting steps. Second slice: `sync land`'s own twelve steps, then Bandcamp, labels and sets.
  **Verify** with `tests/test_sync_land.py` and its rotate, sets, twin moves and mirror siblings, `tests/test_label_sync_go.py`,
  `tests/test_sync_bandcamp.py` and `tests/test_intake_land_set.py` unchanged. Then add a do nothing step and count the files it
  touches: the goal is two.
- **Effort:** M for the first slice, L for all. **Risk of ignoring it:** the pass becomes the next module nobody can change
  safely, after the pair planner.

### ORCH-3. The rehearsal rule has one decision function and at least four other homes
- **Severity:** HIGH. **Status:** NEW for its representation. The rule itself is KNOWN AND ACCEPTED (U1092).
- **Evidence.**
  - The registry entry has no field for it (`src/cratekit/cli/registry.py:76-119`). The policy table is in a test
    (`tests/test_rehearsal_coverage.py:42-119`), which proves that a module calls some `assert_may_apply`, not that the call
    sits on the path that writes (`:139-155`).
  - The prose copy is a bullet of 524 words in the file every session loads (`CLAUDE.md:116-162`). 17 commits edited it between
    2026-12-09 and 2026-12-22. No test ties it to the code: `inbox.rotate`, `tag.peak` and `intake.unland` are in the test's
    tables and are covered in the bullet only by "every other verb".
  - Five drivers: `src/cratekit/intake/rehearsal_verbs.py:218-301`, `src/cratekit/intake/rehearsal_scoped.py:552-588`,
    `src/cratekit/intake/land_cli.py:1199-1279`, `src/cratekit/swipe/apply.py:825-873` and
    `src/cratekit/intake/unland.py:551-573`. Three verdicts (`src/cratekit/intake/rehearsal_verbs.py:87`,
    `src/cratekit/intake/rehearsal_scoped.py:67`, `src/cratekit/intake/land_cli.py:1433`) and five guards
    (`src/cratekit/intake/rehearsal_verbs.py:162`, `src/cratekit/intake/rehearsal_scoped.py:152`,
    `src/cratekit/intake/land_cli.py:1084`, `src/cratekit/intake/rehearsal_ask.py:139`, `src/cratekit/tagging/rehearsed.py:95`).
  - The copies already differ. After a failure four drivers keep the area and one removes it. After a success the scoped driver
    reads whether the area is gone (`src/cratekit/intake/rehearsal_scoped.py:591-597`), while the shared one states
    `"area removed": True` after a removal that ignores errors (`src/cratekit/intake/rehearsal_verbs.py:289-291`,
    `src/cratekit/intake/rehearsal.py:339-342`, R-2755).
  - Putting verbs on the rule took 12 units between 2026-12-09 and 2026-12-22 (U1093, U1095 to U1097, U1138, U1171, U1178 to
    U1180, U1193 to U1195, by commit subject): 22 to 63 files a unit, 112 commits, 306 files and 46,049 added lines in all, of
    which 11,469 are source. Part of that is real work, since each verb needed an apply that can run on a copy.
  - Whether a verb is proven depends on a hash of seven whole packages, 256 files
    (`src/cratekit/intake/rehearsal_verbs.py:55-57`, `src/cratekit/intake/rehearsal_rule.py:170-176`). 412 of the 1,725 commits
    of the last 14 days touch them. Each of the four releases after v0.21.0, the first to carry the rule, changed 18 to 92
    Python files there in 17 days, so installing any of them makes every verb unproven at once, and the skip for adds is lost,
    `playlist add` aside, until each verb has rehearsed and applied again. The wide net is a stated choice
    (`src/cratekit/intake/rehearsal_verbs.py:51-54`). Its price grows with release pace.
- **Why it matters as the code grows.** This is the main safety rule of the product. Today a new gated writer needs a
  declaration, a classifier, a driver, gate facts, a guard call, a proof call, a test row and edits in several documents. The
  build enforces the declaration, the call and the test row, and nothing else.
- **Recommended fix.** Make the policy one declared field on `Entry`: always, changes only, small adds exempt, own path, or
  recovery, with the reason. Derive the coverage test, the gate facts and a generated table in the guide from it, and cut the
  `CLAUDE.md` bullet to the principle and a pointer. Fold the five drivers into one with one failure policy. Then measure a
  narrower fingerprint, the import closure of the module that writes, before choosing it. **Verify:** the coverage test passes
  with its tables deleted, and a test fails when the generated table is out of date.
- **Effort:** M for the field and the generated table, L with the drivers. **Risk of ignoring it:** prose and code disagree
  about when a library is protected, and nobody can say which is right.

### ORCH-4. There is no one Plan, so each feature invents how its plan is held
- **Severity:** MEDIUM. **Status:** NEW. R-2635 covers the unbounded size of one of the shapes.
- **Evidence.** Six ways to hold a plan, in the table above. The four `frozen` shapes are each written by hand, and
  `src/cratekit/setbuilder/from_sets.py:971-981` repeats the digest, kept writes and freeze logic of
  `src/cratekit/export/set_frozen.py:252-266`. The mirror's codec is at version 9 (`src/cratekit/organize/mirror_frozen.py:41`).
  They answer a damaged plan differently: `sync removed` refuses (`src/cratekit/sync/removed_cli.py:693-714`), while a set
  export and the mirror plan again (`src/cratekit/export/set_frozen.py:146-170`, `src/cratekit/organize/mirror_frozen.py:14`).
  The nearest thing to a typed step, `Step` in `src/cratekit/organize/steps.py:38-101`, holds closures and cannot be stored.
- **Why it matters as the code grows.** "What was approved is what is applied" has to be shown again for each shape, and each
  new expensive plan adds one.
- **Recommended fix.** One `Plan` protocol: items, digest, classified, encode, decode, apply. Build it on `held_plan`'s codec
  with one directory and one retention rule. Convert the four `frozen` users first, then the mirror. **Verify:** one
  parametrised test per plan type that it reads back equal, that a changed byte refuses, and that a missing file has the
  declared answer.
- **Effort:** L. **Risk of ignoring it:** contained today, since most gates plan again, but each shape is a place for an
  approval to mean something else.

### ORCH-5. A pass that ends outside its own stop wrappers is forgotten by the night
- **Severity:** MEDIUM, and the best value for its size. **Status:** KNOWN AND OPEN (R-1869). The cause is wider than that entry
  records.
- **Evidence.** For a pass that stopped, the night learns the pass from `cause.detail.sync_land` alone
  (`src/cratekit/cli/sync_night.py:585-593`). Only `_ended` puts it there, and `_sync_land` calls it only for its own stop
  class: there is no `except CratekitError` or `except Exception` after the handlers at
  `src/cratekit/cli/sync_land.py:2160-2204`. I reproduced it with the steps stood in. A wrapped stop left the night's record
  with `pass_run` and `continue_pass` set. The same reason raised as a plain `CratekitError`, and a `KeyError`, both left them
  `None`, although the pass had already saved its identity on its own run record (`:579-586`). The next firing then refuses
  while staging holds a file (`src/cratekit/cli/sync_night.py:473-499`). R-1869 is the real case: a night of 2026-11-21 died
  after 32 of 32 downloads, and its record named no pass, no staging folder and no gate.
- **Why it matters as the code grows.** Every new step brings new ways to raise inside that block, and each one that comes after
  a download stops all later nights until a person works out which pass it was.
- **Recommended fix.** Catch every other exception in `_sync_land` and end through `_ended`. As a second line, have the night
  read `related_runs` from the child's run record when the detail is missing. **Verify** with one test per ending: wrapped,
  plain refusal, defect.
- **Effort:** S. **Risk of ignoring it:** the unattended feature stops, with files stranded in staging. No data is lost and the
  app does notify.

### ORCH-6. After a bad night there is a sentence, not evidence
- **Severity:** MEDIUM, and cheap to fix. **Status:** NEW. The log's growth is KNOWN AND OPEN (R-1774).
- **Evidence.**
  - A defect keeps `f"{type(exc).__name__}: {exc}"` and nothing else, at the dispatcher (`src/cratekit/cli/__init__.py:752-757`)
    and at the item boundary (`src/cratekit/core/jobs_drive.py:272-280`). `traceback` is never imported in `src/cratekit`
    outside the vendored tree, and there is no debug switch. Four log calls pass `exc_info`.
  - A verb that fails keeps no run record. The dispatcher saves one on success, on a stop that can resume and on a withdrawn
    offer only (`src/cratekit/cli/__init__.py:1180-1181`, `:1211-1212`).
  - The pass keeps the command words of its children and not their run ids or exit codes (`src/cratekit/cli/tail.py:353-357`),
    and a run record has no parent field (`src/cratekit/cli/gates.py:580-600`).
  - One status file holds one night. Both launchd streams go to one file with no rotation
    (`src/cratekit/cli/schedule.py:325-326`).
  - Nobody judges a night that did not happen. Doctor's check is a note "in every state"
    (`src/cratekit/cli/doctor_state.py:959-990`), the schedule's last run row is never compared with the schedule
    (`src/cratekit/cli/schedule.py:1106-1107`), and the glance's urgency has no word for it
    (`src/cratekit/cli/status_glance.py:330-355`). The app notifies for a stopped or refused night and for a waiting gate. I
    found nothing in it for a night that never ran.
- **Why it matters as the code grows.** In 273,000 lines, `KeyError: 'id'` from an unattended run has no address. The cost of
  each such defect grows with the code, and more of the product now runs unattended.
- **Recommended fix.** (1) Write the trace, with credentials removed, to a private file named by the run id, and name the file
  in the cause. (2) Save a run record for a failed run, with outcome, reason and parent run. (3) Keep the last 30 nights. (4)
  Let doctor warn when the schedule is loaded and the last firing is more than a day overdue. (5) Rotate the log. **Verify** by
  raising inside a stand in step and finding the line from `crate sync night --last` alone.
- **Effort:** S to M. **Risk of ignoring it:** faults that show only at night take several nights each.

### ORCH-7. A rehearsal redirects the whole process, which blocks an in process service
- **Severity:** MEDIUM. **Status:** KNOWN AND OPEN (R-2294), and the reason it was left is no longer true.
- **Evidence.** `redirected` sets three environment variables and resets the configuration cache for the process
  (`src/cratekit/intake/rehearsal.py:277-301`). The phone service runs applies on a thread of the same process
  (`src/cratekit/swipe/auto_apply.py:312-314`). R-2294 found no cost because no route read redirected state. U1187 then added
  one: the landing route reads every run record, with no lock (`src/cratekit/swipe/service.py:520-523`,
  `src/cratekit/swipe/landing.py:159-172`, `src/cratekit/cli/swipe_serve.py:39-68`). I reproduced it: while one thread is inside
  a rehearsal, another is told that no landing waits, and a run record saved then goes into the rehearsal's area.
- **Counter evidence.** All approvals share one lock (`src/cratekit/swipe/service.py:270-272`) and the answers store is opened
  by library. I found no path to a misdirected database write. The harm today is a false "nothing waits" while a rehearsal runs.
- **Why it matters as the code grows.** ORCH-1's services need two callers in one process. With the installation held in
  `os.environ`, that is unsafe by construction.
- **Recommended fix.** Now: run unattended applies in a child process, one of the three ways out R-2294 lists. Then: an
  `Installation` value (configuration directory, state directory, configuration) passed to `state_path` and the stores, with the
  environment read once at the edge. **Verify** by turning my reproduction into a test.
- **Effort:** S for the child process, L for the context. **Risk of ignoring it:** low today, high the day a second long lived
  consumer shares the process.

### ORCH-8. `crate job cancel` says a running job is cancelled while it goes on
- **Severity:** MEDIUM. **Status:** KNOWN AND OPEN (R-1119, `docs/ledger/R-1100-R-1335.md:396-404`).
- **Evidence.** The verb reconciles and cancels with no check for a live driver (`src/cratekit/cli/jobs.py:245-265`). The drive
  loop looks at its own signal only and never at the row's state (`src/cratekit/core/jobs_drive.py:435-441`). Reproduced with
  two processes: cancel exited 0 and said cancelled, the driver ran the other 4 of 6 items, then failed with `internal-error`,
  "cannot move from cancelled to succeeded". The stale sweep beside it takes the driver lock first
  (`src/cratekit/cli/jobs.py:431-441`), so the safe form exists. The guide documents the verb and does not mention this
  (`docs/GUIDE.md:249`).
- **Why it matters as the code grows.** 22 verbs queue jobs, some move files, and the app and the phone will want a Stop button.
- **Recommended fix.** Record a cancel request on the row, have the loop read it between items, and answer "asked to stop" until
  the driver has. Refuse at once as the smaller step. **Verify** with the two process case above. **Effort:** S. **Risk of
  ignoring it:** a person believes work stopped that did not.

### ORCH-9. Runs, jobs and sessions are never cleaned up, and the queue cannot be, because it is also the record
- **Severity:** MEDIUM. **Status:** KNOWN AND OPEN (R-599, R-1077, R-870, R-1500, R-2635, R-1774). NEW for kept rehearsal areas
  and for the queue's second job.
- **Evidence.**
  - "Run records are never pruned" (`src/cratekit/cli/gates.py:1139`). Nine places list and parse the whole folder on their own,
    among them `src/cratekit/cli/gates.py:1445`, `src/cratekit/cli/verbs/runs.py:382`, `src/cratekit/cli/sync_land.py:525`,
    `src/cratekit/cli/sync_pair_step.py:159` and `src/cratekit/cli/swipe_serve.py:50`. The pass does it again for each
    playlist's mark and twin (`src/cratekit/cli/sync_owned_step.py:314-318`, `:342`, `:241`).
  - Measured on synthetic smallest records: 0.04 s a scan at 1,000, 0.15 to 0.18 s at 5,000, 0.88 to 0.92 s at 20,000. An
    unfiltered `list_jobs` takes 0.51 to 0.62 s at 20,000 jobs, 145 MB on disk with the write ahead log, since it decodes every
    payload and the configuration each job carries. How many of each the owner's Mac holds is not known here.
  - The queue has no delete. 29 of 40 reads of it have no state filter, in 16 files, because finished jobs are how a pass knows
    its playlists (`src/cratekit/cli/sync_land.py:1326-1335`) and its download (`:1471-1495`). An age limit would break both.
  - Every guarded write parses the whole session log, and one unreadable record refuses every write
    (`src/cratekit/core/session.py:545-582`).
  - After a failure four of the five rehearsal drivers keep a full copy of the database and the library state copied with it.
    Nothing removes it, doctor does not name it, and the same run then refuses because the area exists
    (`src/cratekit/intake/rehearsal.py:146-154`, R-2903). `docs/cutover.md:3757` counts 2.7 GB of rehearsal areas changed since
    the backup before.
- **Counter evidence.** Database snapshots, held plans, mirror plans, the tag write log and the file steps do age out
  (`src/cratekit/core/state_files.py:631-639`, `:1294-1306`), so the habit exists.
- **Why it matters as the code grows.** Ten times the runs turns each of these into seconds on common paths, and the disk use
  sits on the library's own drive.
- **Recommended fix.** (1) One run index module that every reader uses, closed runs moved to an archive folder after 90 days.
  (2) A small pass table for what a pass took and downloaded, after which old jobs can go. (3) Keep the newest failed rehearsal
  area, remove those older than 7 days, and let doctor name them. Verify with a test that no other module globs the run folder,
  and a timing at 20,000 records.
- **Effort:** M. **Risk of ignoring it:** slow decay, then a full drive or a slow gate.

### ORCH-10. Stores refuse another schema version and have no way to move forward
- **Severity:** MEDIUM. **Status:** NEW.
- **Evidence.** The queue answers any other version with "finish or cancel the jobs the other version queued, then let this one
  start a fresh queue" (`src/cratekit/core/jobs.py:275-289`). A fresh queue loses the record ORCH-9 describes. A run record of
  another version is an `internal-error` (`src/cratekit/cli/gates.py:603-616`), so one bump makes every waiting gate unreadable.
  The phone's answers store adds missing columns in place but refuses a new version (`src/cratekit/swipe/store.py:237-257`). All
  three are still at version 1, so no one has met this yet. Precedents for moving forward exist:
  `src/cratekit/label/registry.py:440` and the configuration's own migration.
- **Why it matters as the code grows.** ORCH-8's cancel request and ORCH-9's index both want a new column or key. The present
  design makes that change feel dangerous, so people will work around it.
- **Recommended fix.** An ordered list of migrations per store, run inside the opening transaction after a copy of the file.
  Keep the refusal for a version newer than the build. **Verify** with a fixture database at each old version. **Effort:** M.
  **Risk of ignoring it:** the first needed change strands live work.

### ORCH-11. A run record is read, changed and written with no lock, and does not name its library
- **Severity:** LOW. **Status:** NEW for the write. KNOWN AND OPEN for the library (R-2659, R-1767).
- **Evidence.** `run decide` loads, records and saves (`src/cratekit/cli/verbs/runs.py:194-221`), and `label sync` edits another
  run's record the same way (`src/cratekit/cli/label_sync.py:408-410`). `save` is atomic but compares nothing
  (`src/cratekit/cli/gates.py:674-683`), so the last writer wins. I did not drive a collision. The state inventory says a run
  record names its library (`src/cratekit/core/state_files.py:567-573`), and the record has no such field
  (`src/cratekit/cli/gates.py:578-600`).
- **Why it matters as the code grows.** A terminal, the app, a phone and the night can now answer gates.
- **Recommended fix.** A revision number on the record, checked on save, and the library's id written when the run is made.
  **Verify** with two loads and two saves, the second refused. **Effort:** S. **Risk of ignoring it:** a lost answer, which
  reads as a gate that still waits.

## What breaks first at scale

1. **Adding to the pass** (ORCH-2). A step already touches 23 to 45 files, and four came in eleven days.
2. **The rehearsal rule as prose** (ORCH-3). Every gated writer edits the same paragraph, and every release makes all of them
   unproven together.
3. **Finding out why** (ORCH-5, ORCH-6). Unattended work grows and leaves one sentence behind.
4. **Verb composition** (ORCH-1). Fails quietly, one renamed key at a time, as drivers multiply.
5. **A second consumer in one process** (ORCH-7). The first background service beside the phone's meets it.
6. **Whole folder and whole queue reads** (ORCH-9). About a second per read near 20,000 records, many reads per pass.
7. **The first schema change** (ORCH-10).

## Recommended target

Three layers, reached in slices, with no rewrite.

**1. A table of typed steps and one runner**, in a new `src/cratekit/pipeline/`:

```python
@dataclass(frozen=True, slots=True)
class Step:
    name: str
    run: Callable[[PassContext], StepResult]    # a typed service call, never argv
    reads: frozenset[str]                       # rows of core/state_files.py
    writes: frozenset[str]                      # registry.WRITE_SURFACES
    gate: str | None                            # a GateSpec name
    resume_key: Callable[[PassContext], str]
    on_refusal: OnRefusal                       # stop, say and go on, wait for a person, next firing
    rehearse: Rehearse                          # never, when the rule requires, always
    when: Callable[[PassContext], bool]         # lands something, nothing to land, a folder is mapped
```

The runner owns progress lines, timings, the stop, the resume command, and a journal keyed by the pass id with one row per step:
child run id, outcome, reason, start and end. The night copies the journal and never digs in a cause. Night, `sync land`,
`sync bandcamp`, `label sync --go`, `land-set` and organize's areas become tables.

**2. One `Plan`** (items, digest, classified, encode, decode, rehearse, apply) on `held_plan`'s codec, with the rehearsal policy
as a field of the registry entry.

**3. Application services** that take a request and an explicit `Installation` and return a typed result. The command line, the
phone service and the runner are three callers of one function. The envelope stays the contract with the Swift app, which is
where it belongs.

**Order of work.**

| Slice | What | Size | Proof |
|---|---|---|---|
| 0 | ORCH-5 catch all, ORCH-6 trace file and failed run record, ORCH-8 refusal, one test over every composed argv | S each | new tests, each failing first |
| 1 | One run index in place of nine scans | M | no other module globs the folder |
| 2 | The six steps behind `pair` as rows, one rehearse helper, a generic waiting list on the night's record | M | the pass tests unchanged, a do nothing step touches two files |
| 3 | Rehearsal policy on `Entry`, generated documentation | M | the coverage test with no tables of its own |
| 4 | `sync land` on the runner, then Bandcamp, labels and sets | L | envelope snapshots before and after |
| 5 | `intake land` as a service, `Installation` passed in, then the other composed verbs | L | the phone service with no `wiring.dispatch` |

Slices 0 to 3 should come before more steps join the pass. The 20 open pull requests are all on the pair engine and all edit
`sync/pair_plan.py`, which slices 0 to 3 leave alone. I did not check their other files.

## Not checked

- No test was run, since the suite held the machine. Reproductions were scripts over the real modules.
- Nothing ran on macOS. launchd's behaviour on wake and at a clock change is from the guide.
- The real number of run records, jobs, session records and kept rehearsal areas on the owner's Mac.
- The Bandcamp stop on the XML medium (ORCH-2) and a run record collision (ORCH-11) are read, not driven.
- Not opened: `core/convergence.py`, `cli/converge.py`, `favorites/rehearsed.py`, `intake/file_steps.py`, and the scopes inside
  `core/provider_gate.py`. `cli/status_owed.py` was read in part.
- The 80 silent broad handlers were counted by a parser. I read those in the orchestration modules only.
- Lines added per unit include mutation tables, tests and documents, and count commits whose subject names the unit, so a commit
  without the number is missed.
