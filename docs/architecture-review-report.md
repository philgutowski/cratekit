# Cratekit architecture review

| | |
|---|---|
| Commit reviewed | `2e6a81278f50d96cbfc9ad34b21ce3b0594d7d41` (`main`, 28 December 2026) |
| Question | will the architecture hold up as many more features are added, and what should change first |
| Changed by this review | nothing but this report and its deep dives |
| Deep dives | [modularity](architecture-review/modularity.md), [playlist sync engine](architecture-review/sync-pair-engine.md), [passes, jobs and gates](architecture-review/orchestration.md), [data layer](architecture-review/data-layer.md), [API and contracts](architecture-review/api-contracts.md), [phone page and menu bar app](architecture-review/frontends.md), [security and reliability](architecture-review/security-reliability.md), [testing and developer experience](architecture-review/testing-dx.md), [scaling](architecture-review/scalability.md), [history and growth](architecture-review/history-and-growth.md) |

## 1. Executive summary and readiness verdict

### Verdict: conditional go

The foundation will carry many more features. Three things around it will not, and two of them slow the work today: the
playlist sync engine, the way work is proved and merged, and the missing rules about how features may lean on each other.
Three small holes should be closed this week, whatever else is decided, and the nightly test run needs splitting within
about three nights, before it is cut off.

**What holds, and should be kept.** Every write to rekordbox's database goes through one guarded writer, behind a gate
bound to one exact plan. One registry holds all 160 commands, one format holds every answer, and every
failure has one of 333 declared reasons. Tests keep the layers apart, refuse copied code and refuse a beat grid write. No
test can touch the real library. Nearly every decision has a written reason, which is what made this review possible.

**What can go on now:** features in tagging, analysis, labels and reports, new commands that only read, repairs of live
faults, and small additions to the screens and panels that exist.

**What should wait, and until when:**

| Wait with | Until | Findings |
|---|---|---|
| any new rule for playlist order | the random test is in the suite and the pair planner is split | ARCH-001, ARCH-004, ARCH-005 |
| more build sessions at once | a required check proves the merged tree | ARCH-006 |
| a new phone screen | the page reaches the phone as one complete set | ARCH-019 |
| a new step in the sync pass | the steps are one table with one runner | ARCH-011 |
| a new feature that writes shared state | the document layer exists | ARCH-016 |

### The five findings with the most leverage

1. **ARCH-002, Critical. A restore makes the next playlist sync take tracks off the streaming account.** Driven twice
   on made up data. The product's undo destroys data on the one side that has no undo. Under a day to close.
2. **ARCH-003, Critical. The build lane does not check who wrote a comment**, and the repository has been public since 2
   November. Under a day to close. Protecting `main` and the version tags (ARCH-007) belongs with it.
3. **ARCH-001, Critical. One function of 1,257 lines decides the whole playlist sync.** All 20 open pull requests edit it,
   15 conflict with `main`, and each repair files more findings than it closes (ARCH-004). Freeze the rules, commit the
   random test, split, then change the design.
4. **ARCH-006, High. Nothing proves the tree that lands.** `main` was red behind green checks at least five times in a
   month, and since 24 December one change takes a median of 17 hours from its first commit to `main`. This is the real
   limit on speed.
5. **ARCH-009, High. No rule says which feature may import which.** 83 modules in 10 packages form one circle, up from 2
   in early October. A rule that holds today's state takes under a day, and stops the growth.

### Assumptions

* The request calls this a web application. Section 2 says what is really here, and how each area of the request was
  mapped to it.
* Growth means more features by one owner and several automated build sessions, for one household and a few friends. It
  does not mean many users on a server.
* A trade-off that the project wrote down and accepted is marked as known. It is raised again only where its reason no
  longer holds.
* `main` moved while this was written. Everything here is about the commit above.

## 2. Current architecture map

### What this really is

The request calls it a web application. It is a **Python command line tool and library** (`crate`, 273,128 lines in 549
files), with three things around it: a **menu bar app** in Swift that runs the command line tool and reads its JSON, a
**phone web page** in plain HTML and JavaScript served by a small loopback service, and **scheduled jobs** on one Mac.
There is no hosted server, no multi user login and no shared database. Each area of the request maps to what exists:

| Area in the request | Here |
|---|---|
| Frontend | the phone page (`swipe/web/`, 4,542 lines, no build step) and the menu bar app (`app/`, 15,322 lines of Swift) |
| API | the JSON envelope of 160 commands (`cli/output.py`), and 14 routes under `/api/v1` for the phone (`swipe/service.py`) |
| Routing | the static command registry (`cli/registry*.py`) and the phone service's route table |
| Database, ORM, schema | rekordbox's own encrypted SQLite, through pyrekordbox and SQLAlchemy, which this product may not reshape, and 129 declared state entries of its own |
| Sign in and roles | bearer tokens for paired phones with a removal cap and a landing right, the macOS keychain for the accounts, one owner at the Mac. No roles beyond that, which is right for one household |
| Background jobs | a job queue in SQLite (`core/jobs.py`), a nightly pass and the phone service under launchd |
| Traffic | tracks, playlists, phones and account calls, not web requests |

### System context

```mermaid
flowchart TB
  dj(["The DJ at the Mac"])
  phone(["Paired phones: web app in the browser"])

  subgraph mac["The DJ's Mac"]
    app["Menu bar app<br/>Swift, app/"]
    agents["launchd agents<br/>night pass, phone service"]
    svc["Phone service on loopback<br/>swipe/service.py"]
    crate["crate: command line tool and library<br/>Python, src/cratekit"]
    rb["rekordbox 7 and its agent"]
    db[("rekordbox database<br/>encrypted SQLite")]
    music[("Music files on the library volume")]
    lib[("Library state beside the music<br/>79 declared entries")]
    inst[("Installation state on the Mac<br/>50 declared entries")]
    keys[("macOS keychain")]
  end

  tail["Tailscale: private HTTPS"]
  account["Streaming account API"]
  meta["Metadata and set list sites<br/>Discogs, Beatport, Deezer and others"]
  shop["Bandcamp purchases"]
  remote[("Backup remote over rclone")]

  dj --> app
  dj --> crate
  phone --> tail --> svc
  app -- "runs a verb, reads JSON" --> crate
  agents --> crate
  agents --> svc
  svc -- "calls the dispatcher in process" --> crate
  crate -- "guarded writer, only while rekordbox is closed" --> db
  rb --> db
  crate --> music
  crate --> lib
  crate --> inst
  crate --> keys
  crate -- "one paced and counted gate" --> account
  crate --> meta
  crate --> shop
  crate --> remote
```

### Flow one: a sync pass, from the account's new music to a landing

```mermaid
sequenceDiagram
  autonumber
  actor P as Person, menu bar app or launchd
  participant L as crate sync land
  participant A as Streaming account
  participant Q as Job queue, SQLite
  participant T as Tail: verbs run in process
  participant W as Guarded writer
  participant G as Run record and gate
  participant D as rekordbox database

  P->>L: start a pass
  L->>A: read playlists through the provider gate
  L->>Q: queue intake and download jobs, drive each to settled
  L->>T: tag, guess, analyse, restamp and name the staged files
  T->>W: plan the landing and rehearse it on a disposable copy
  T->>G: offer the plan's digest and stop
  P->>G: approve that digest
  G->>W: continue the run
  W->>W: version pins, processes, sync canary, lock, snapshot
  W->>D: commit what the whitelist admits, then read it back
  W->>G: record the session, which can be restored
```

### Flow two: a phone's answers

```mermaid
sequenceDiagram
  autonumber
  participant J as Phone web app
  participant B as Outbox: localStorage and IndexedDB
  participant S as Phone service, loopback
  participant V as Answers store, SQLite
  participant R as Unattended runner, a thread of the service
  participant C as crate swipe apply
  participant D as rekordbox database

  J->>B: keep each answer at once
  B->>S: POST /api/v1/answers with the phone's token
  S->>V: record the batch in one transaction, repeats recognised
  S-->>B: what was taken
  S->>R: kick one run
  R->>C: plan on a copy, rehearse, offer a digest
  R->>C: answer the gate as app, bound to that digest
  alt every guard passes
    C->>D: guarded writer
  else rekordbox open, backup old, volume away or plan changed
    C-->>V: nothing written, the reason kept for the phone
  end
```

### Key module dependencies

Arrows point from the importer. Between feature packages only the 17 pairs that import each other are drawn, each side
reaching the other (ARCH-009).

```mermaid
flowchart TB
  cli["cli: registry, gates, tail, sync land<br/>69 files, 37,850 lines"]

  subgraph features["Feature packages: one shared rank, no rule between them"]
    direction LR
    intake["intake<br/>33,155"]
    sync["sync<br/>27,439"]
    modules["modules<br/>20,624"]
    tagging["tagging<br/>17,051"]
    label["label<br/>13,095"]
    acquire["acquire<br/>12,584"]
    swipe["swipe<br/>9,987"]
    adopt["adopt<br/>8,382"]
    analysis["analysis<br/>7,855"]
    organize["organize<br/>7,483"]
    favorites["favorites<br/>5,291"]
    export["export<br/>3,517"]
    vocals["vocals<br/>929"]
  end

  write["write: native and XML writers<br/>24 files, 15,841 lines"]
  core["core: jobs, session, guarded writer, config, state<br/>75 files, 40,956 lines"]
  output["cli/output.py: envelope and digests<br/>lives in cli, ranked as foundation"]

  cli --> features
  features --> write
  features --> core
  write --> core
  core --> output

  intake <--> sync
  intake <--> acquire
  intake <--> adopt
  intake <--> analysis
  intake <--> export
  intake <--> favorites
  intake <--> label
  intake <--> swipe
  sync <--> label
  sync <--> modules
  sync <--> organize
  sync <--> swipe
  label <--> acquire
  label <--> organize
  label <--> tagging
  organize <--> export
  analysis <--> vocals
```

### Stack and dependencies

| Part | What | Note |
|---|---|---|
| Language | Python 3.12 and 3.13, Swift 5 for the app, plain JavaScript | CI installs and lints on both, and the test suite never runs on 3.13 (ARCH-062) |
| Command line | argparse over a static registry, 160 commands in 45 groups, 79 with a gate | |
| Library database | pyrekordbox 0.4.4 exactly, SQLAlchemy 2.1 | 0.5.0 is out. The pin is deliberate, since the binding follows rekordbox's schema |
| Streaming account | tidalapi 0.8, one paced gate (`core/provider_gate.py`) | 0.9 is out, held back by the vendored downloader |
| Vendored downloader | `src/cratekit/_vendor/`, 5,070 lines, AGPL | its upstream is gone, and it holds back typer, rich, pycryptodome and marshmallow too |
| Sound and tags | mutagen, Pillow, librosa, numpy, scipy, torch for vocals, ffmpeg | the last five only in extras or as a program |
| Overlap | `requests` and `curl_cffi` both fetch pages | justified, one shop answers only a browser's handshake |
| Unused | the `web` and `desktop` extras (FastAPI, uvicorn, Jinja, pywebview) | imported by nothing (ARCH-050) |
| Missing | a lockfile, a type checker | ARCH-041, ARCH-024 |

### Health checks on this commit

| Check | Result |
|---|---|
| `ruff check src tests scripts` | passes |
| `scripts/scan_repo.py` | passes, 26 seconds |
| Test suite, once, on Linux with four processes | 33,935 passed, 28 failed or could not start, 13 skipped, 38 minutes. All 28 fail again alone and need macOS or read this container's hardware |
| Nightly battery on macOS, this same commit | passes: 34,134 passed, 1 skipped, 67 minutes. The job used 70 of its 90 minutes, 59 the night before |
| Type check | none in the project. One run of mypy for this review: 1,178 errors in 189 files, two of them live faults |
| Coverage | configured and never run |
| Browser scenarios of the phone page, twice | 123 and 124 of 125 passed. Two scenarios are unsteady, and the page is not at fault in the one that was traced (ARCH-034) |
| Swift tests | not run here, since this container has no Swift toolchain. The project's own workflow runs them on a Mac for changes under `app/` |
| Build | the wheel installs in CI on 3.12 and 3.13, checked there on each pull request |

### What the history says

The product grew 26 percent in December. The playlist sync engine grew by half in the last week, the rest by 7 percent.
There were 743 fixes, 408 features and 5 refactorings in four weeks. `docs/GUIDE.md` or `pair_plan.py` is in 45
percent of all merge conflicts. [History and growth](architecture-review/history-and-growth.md) has the tables.

## 3. Scorecard

1 is failing, 3 is sound with a structural gap, 5 is ready for five times the size.

| Area | Score | Why, in one sentence | What would raise it |
|---|---|---|---|
| Modularity | 3 | Layers, registry and duplicate checks are enforced by tests, while the features themselves form one circle of 83 modules and one function decides the whole playlist sync. | ARCH-001, ARCH-009 |
| Data layer | 3 | The guarded writer and the declared inventory of state are excellent, while a restore can leave state that lies and older builds erase newer fields in silence. | ARCH-002, ARCH-016 |
| API contracts | 3 | One envelope, one closed list of causes and gates bound to digests hold everywhere, while the content of nearly every answer is undeclared and some readers parse English. | ARCH-013, ARCH-014 |
| Frontend | 3 | Both screens guard a person's answers and approvals with real care, while a release can reach the phone half taken and one file holds every phone screen, which the last screen added broke. | ARCH-019, ARCH-020 |
| Security and reliability | 3 | The product itself earns a 4 for its gates, tokens and careful undo, and the build lane a 2, because it trusts public text and nothing protects what every user installs. | ARCH-003, ARCH-007, ARCH-017 |
| Testing and developer experience | 3 | The care is far above average, while the most expensive tests hold up the most fragile code and no check proves what lands. | ARCH-005, ARCH-006 |
| Scalability | 3 | Start up, status and landings will carry five times the features, while every phone request and every small removal costs the whole library, and the hourly limit of account calls is already met. | ARCH-018, ARCH-021, ARCH-022 |

### What breaks first

**With five times the features:** the playlist sync and the pass around it, because every account feature ends there
(ARCH-001, ARCH-011). Next the hour's calls to the account, since each new feature draws on the same 5,000 (ARCH-018).
Then the price of one phone answer (ARCH-022).

**With five times the code:** the proof and the landing, not the program. Start up loads 31 of about 500 modules, and with
800 commands the parser would take 0.05 seconds. The nightly run is about three nights from its limit (ARCH-005), landing
already takes most of a day (ARCH-006), and the circle of features grows with each month (ARCH-009).

**With ten times the data,** in the order the limits are met:

| | Limit | When |
|---|---|---|
| 1 | calls to the account in an hour | met now: 6,115 in three steps on 28 December, against 5,000 an hour |
| 2 | two phones dealing at once | at today's library size, 13 to 22 seconds here |
| 3 | one phone batch with a removal | at today's size about 49 seconds of work here, in a straight line |
| 4 | `crate sync removed` never finishes | about 1,740 playlists as shipped, 5,860 on the owner's limits, by a model |
| 5 | space for restore points | about 300 GB for a 1 GB database at ten writes a day |
| 6 | filing favourites by file name | about an hour at 5,000 hearts and 200,000 rows |

These times come from a Linux container and made up data. They show how cost grows. They do not promise seconds on the
owner's Mac.

## 4. Findings ledger

**How to read it.** *Critical* means data can be lost, a hole is open today, or a structure already stops work from
scaling. *High* means it will clearly fail or slow every change as the code grows. *Medium* is a real cost that stays
contained. *Low* is tidying. Effort is S (under a day), M (days) or L (a week or more). **New** means I found no
earlier record of it, **known** means the ledger or a document already has it. I opened every line cited for a
Critical or High finding myself, and where it says *driven* the fault was made to happen on a disposable copy.
Paths in a list that start with a folder name such as `sync/` are under `src/cratekit/`.

### Critical

#### ARCH-001. One function of 1,257 lines decides the whole playlist sync, and every change must edit it

- **Where:** `plan_pair`, `src/cratekit/sync/pair_plan.py:46-1302`, called from one place, `sync/pair_screen.py:190`.
- **What is wrong:** the function reads both sides, matches tracks, works out who moved what, decides the order,
  merges, and builds the plan. It was 658 lines on 22 December. All 20 open pull requests edit it, 15 of them conflict
  with `main`, and 155 of their 190 pairs conflict with each other. Three rewrite the same statement (line 792) in
  three different ways.
- **Why it matters as the code grows:** two people cannot change the sync at the same time, so the work queues. In the
  week from 21 December, 61 of the 114 merges that touched the source touched this engine. Any feature that needs the
  sync waits behind them.
- **Fix:** split it along the order it already runs in, keeping every behaviour: read (lines 46 to 108), match (110 to
  229), bases (231 to 530), order (531 to 775), places (776 to 953), merge (954 to 973), writes (975 to 1302). Each
  stage becomes a function in its own file, `pair_observe.py`, `pair_match.py`, `pair_base.py`, `pair_order.py` and
  `pair_place.py`, taking and returning frozen records. Prove it with the 58 pair test files,
  `scripts/behaviour_compare.py`, `scripts/killset.py` and the simulation of ARCH-005. Then add a test that refuses a
  function over 300 lines in this package.
- **Effort:** L. **Risk of ignoring it:** the 20 changes are joined by hand one after another, and each landing makes
  the rest stale. **Status:** its length is known (R-1907), the contention is new.
  **Deep dive:** [PAIR-1](architecture-review/sync-pair-engine.md).

#### ARCH-002. After a restore, the next playlist sync takes tracks off the streaming account

- **Where:** `sync/pair_merge.py:467-472`, `core/state_files.py:1217-1224`. Nothing in `core/restore*.py` or
  `session/restore_cli.py` mentions a pair.
- **What is wrong:** the sync remembers what rekordbox held at the last sync. A restore puts the database back to an
  earlier day and leaves that memory as it was. The next sync then reads every track added in between as one a person
  removed, and offers to take it off the account. **Driven twice:** pair a playlist, sync two new tracks in, run
  `crate restore run`, sync again. The restore gave no warning, the plan said two account removals, the rekordbox gate
  read "adds only, not rehearsed", and both tracks left the account.
- **Why it matters as the code grows:** the live library had 240 pairs on 27 December (`docs/cutover.md:4310`), and at
  least eight commands name a restore as their undo. The account itself has no undo. Every new two way feature will
  meet the same gap, because the state inventory cannot say that a file which survives a restore describes the
  database.
- **What limits it:** it needs a restore first, and I found no real one on the live library yet, only a dry run
  (`docs/cutover.md:2919`). Both gates do count and name the removals. They never say why.
- **Fix:** have a restore clear the rekordbox side of every pair's memory and say so. Tried by hand on the copy: the
  next sync then took nothing off the account and put the two rows back. Also store the database's update count beside
  that memory and treat a lower count as no memory, as `write/row_baseline.py:171-180` already does. Then add a
  required field to the state inventory, `describes_database`, so the next such file cannot be added without an answer.
- **Effort:** S. **Risk of ignoring it:** the undo quietly destroys playlists on the one system that cannot be
  restored. **Status:** new. **Deep dive:** [DATA-1](architecture-review/data-layer.md).

#### ARCH-003. The build lane does not check who wrote a comment

- **Where:** `scripts/board.py:1427-1481`, `docs/METHOD.md:367-372`, `docs/decisions-page.md:46-47`.
- **What is wrong:** build sessions take direction from comments on cards, and the code decides who is speaking from
  the text of the comment. GitHub also sends the author and the author's tie to the repository, and nothing reads them.
  This was safe while the repository was private. It has been public since 2 November, and anyone with a GitHub account
  may comment.
- **Why it matters as the code grows:** this queue is how the product is built, 1,725 commits in the last 14 days, by
  sessions that nobody is watching and that merge their own work. More cards and more builders mean more sessions
  reading public text.
- **What limits it:** I found no sign that anyone has used it. All of the last 300 comments are from the owner's account.
  The sessions are also told to treat such text as untrusted. I did not test whether one would act on it.
- **Fix:** in `load_comments`, keep only comments whose `author_association` is `OWNER` and say how many were set
  aside. Give the skills one command for reading comments, `board.py comments N`, in place of their own calls. Limit
  comments to collaborators in the repository's settings. Later, give the builders an account of their own.
- **Effort:** S. **Risk of ignoring it:** a stranger's words steer a session that can change what every installation
  runs. **Status:** new. **Deep dive:** [SEC-1](architecture-review/security-reliability.md).

### High

#### ARCH-004. The rules for playlist order are guesses about the past, and fixing them does not converge

- **Where:** `sync/pair_plan.py:506-953`, `sync/pair_stopped.py`, `sync/pair_write.py`, and the stored record at
  `modules/outbound/pairs.py:146-195` and `:215`.
- **What is wrong:** which tracks belong is decided by a small and sound three way merge (`sync/pair_merge.py`). Which
  *order* they stand in is worked out again on every run, from what an earlier stopped sync, a skipped side, a list
  served late or a track without a title may have meant. Each new combination has been answered with one more rule and
  one more stored field. `OrderLeft` did not exist on 23 December and had 14 fields on the 27th.
- **Evidence that it does not settle:** since 22 December, 62 merged units changed this engine and filed 180 new
  findings between them. The 20 open pull requests close 20 findings and file 64. I ran 288 random histories of 12
  steps through the real command, on the suite's own fakes. Every one ended with both sides equal and no track was
  ever lost, but 8 ended wrong: 7 kept or brought back a track a person had taken off, and 1 undid a person's order.
  Two of them reduce to five plain steps with no stop in them: add a track on the account, sync with the account side
  skipped, take the track off, sync. It comes back on both sides.
- **Why it matters as the code grows:** conditions multiply where features only add. At this rate the engine keeps
  taking half of all source work and the count of open findings does not fall.
- **Fix:** stop adding order rules now. After the split (ARCH-001), store the agreed list itself and what each side was
  last known to hold, settle an open request before planning, and let one declared side own the order when in doubt.
  ADR draft 1 has the design, the evidence and the choice the owner has to make.
- **Effort:** S to freeze, L to replace. **Risk of ignoring it:** a hand made order is lost now and then, and the
  engine never gets finished. **Status:** each case is known, that the set does not converge is new.
  **Deep dive:** [PAIR-2 and PAIR-3](architecture-review/sync-pair-engine.md).

#### ARCH-005. The playlist sync can only be tested through the whole command, and the search that finds its faults is thrown away

- **Where:** `tests/test_sync_pair*.py` (58 files, 3,838 cases), `tests/test_sync_pair.py:191-203`,
  `intake/rehearsal_rule.py:102`.
- **What is wrong:** no test calls `plan_pair`. One sync in a test is up to five runs of the whole command. These cases
  are 11 percent of the suite and 52 percent of its time, 1.19 seconds each against 0.14 for the rest. In 42 of them,
  drawn at random, the planner took 2 percent of the time, and hashing the write code for the rehearsal rule took 29.
  About half of the 87 latest unit records mention a random search that found faults. None was ever committed.
- **Why it matters as the code grows:** the nightly suite went from 29.5 minutes on 23 December to 67.4 on the 28th, and
  83 percent of the added time is these tests. On this very commit the job took 70 of the 90 minutes it is allowed
  (`.github/workflows/macos-battery.yml:37`). At the pace of the last five nights it is cut off in about three more, and
  the release uses the same job.
- **Fix:** read that hash once per test session (the testing audit tried it: 31 percent less processor time on pair
  tests, 11 percent on other whole command tests). Commit the random search as a test with fixed seeds and named
  invariants: no track lost, a removed track stays removed, both sides equal, a second sync writes nothing, a person's
  order survives. After the split, move the rules' tests to plain tables on the pure stages and keep about ten whole
  command tests for each path.
- **Effort:** S for the hash and the seeds, L for the tables. **Risk of ignoring it:** no nightly verdict and no
  release once the limit is met. **Status:** new, the suite's speed in general is known (R-2068).
  **Deep dive:** [DX-1](architecture-review/testing-dx.md), [PAIR-4](architecture-review/sync-pair-engine.md).

#### ARCH-006. Nothing proves the tree that lands, and landing is a queue of one worked by hand

- **Where:** `docs/METHOD.md:259`, `.github/workflows/ci.yml:3-18`, `scripts/cloud_battery.py:521` and `:644`,
  `.claude/skills/cloud-unit/SKILL.md:285-360`.
- **What is wrong:** no required check runs the test suite. Each author runs it in a container and writes the result
  into a record by hand. The comparison takes away whatever is already red on `main` and calls it the machine's, so a
  broken `main` looks normal. If `main` moves, the author starts again.
- **Evidence:** in 30 days `main` was red at least five times behind ten green checks, about 14 hours in all. The
  nightly run failed on every one of its 28 completed runs from 1 to 22 December, while 303 merges landed. The median
  time from the last merge of `main` to landing went from 0.2 to 1.5 hours, and from first commit to landing from 1.6
  to 17.4.
- **Why it matters as the code grows:** this is the real limit on how much can ship, and more builders make it worse,
  since each one makes the others start again.
- **Fix:** track the tests that cannot pass on Linux in a file, one reason each (28 today, all bound to macOS or to this
  container). Run the suite on every pull request in four parallel parts, about 11 minutes by the testing audit's
  estimate. Report only for a week, then make it required. Write one landing script, `scripts/land.py`, that refuses
  without a verdict for that exact head. The reason against it was the minutes of a private repository
  (`docs/ideation/2026-10-27-release-pipeline.md:58-66`), and the repository is public now.
- **Effort:** M. **Risk of ignoring it:** red windows get longer and landing slower with each builder.
  **Status:** known and accepted (R-115), raised again because its reasons have expired.
  **Deep dive:** [DX-2 and DX-3](architecture-review/testing-dx.md), [PAIR-5](architecture-review/sync-pair-engine.md),
  [history and growth](architecture-review/history-and-growth.md).

#### ARCH-007. `main` and the version tags are unprotected, and `crate doctor` offers the highest tag it sees

- **Where:** repository settings, `cli/doctor_model.py:400-416`, `cli/doctor_state.py:762-806`,
  `scripts/release.py:573-575`, `.github/workflows/ci.yml` (no `permissions:` block).
- **What is wrong:** read from GitHub on 28 December: `main` is not protected, there are no rulesets, and secret
  scanning, push protection and dependency alerts are off. `crate doctor` lists the repository's tags and prints the
  command that installs the highest one. Nothing checks that the tag is a published release or that its commit is on
  `main`. `v0.25.0` is not signed.
- **Why it matters as the code grows:** every build session can push to `main`, and one tag reaches every installation.
- **Fix:** forbid force pushes and deletion on `main`, and moving or deleting `v*` tags. Turn on secret scanning and
  push protection. Give `ci.yml` read only permissions. Have `doctor` read published releases and refuse one that is
  not on `main`. Requiring checks on `main` comes with ARCH-006, because the numbering of findings pushes there
  directly today (172 of 175 direct commits in 14 days).
- **Effort:** S. **Risk of ignoring it:** one confused session can rewrite `main`, or offer every user a version nobody
  reviewed. **Status:** new as a risk. **Deep dive:** [SEC-3](architecture-review/security-reliability.md).

#### ARCH-008. A change of order is approved without being shown, and cannot be put back

- **Where:** `sync/pair_screen.py:690-691`, `:704-705`, `:967-986`, `sync/pair_cli.py:1161-1187`,
  `app/Sources/CrateEngine/GateSummary.swift:268-269`.
- **What is wrong:** when a sync changes only the order of a playlist, every count at the gate is zero. The one item
  says "order" and the length of the list. The menu bar app then says "No track changes in rekordbox; approving records
  1 playlist pair as synced on this side", and approving it rewrites the order. **Driven** for the gate's facts, read
  for the app's words. The earlier order is deleted with the plan when the run ends.
- **Why it matters as the code grows:** the gate is the last brake on a wrong order, and most open findings about this
  engine end in one. Two December syncs moved 419 and 176 places (`docs/cutover.md:3981`, `:4014`).
- **Fix:** count the tracks that change place on each side, name them in the item and the totals, and say it in the app
  and in the final message. Keep both earlier orders for 30 days. Then add `crate sync pair --undo RUN`, which plans
  from that file and asks the same gates.
- **Effort:** S to show and keep, M for the undo. **Risk of ignoring it:** a set order made by hand is lost with an
  approval on record. **Status:** new. **Deep dive:** [PAIR-6](architecture-review/sync-pair-engine.md).

#### ARCH-009. No rule says which feature may import which, and 83 modules now form one circle

- **Where:** `tests/test_layering.py:87` gives every feature package one shared rank,
  `tests/test_import_rules.py:117-118` caps what `core` may offer, and the largest knot is in `intake/`, `sync/`,
  `swipe/`, `organize/` and `export/`.
- **What is wrong:** the rules between layers are strong and hold. Between features there is none. 83 of the 380 feature
  modules, in 10 packages, can each reach the other 82. In early October the largest circle was 2. It stays out of
  sight because nearly all of these imports sit inside functions. Shared helpers have nowhere to go: copying is
  forbidden by a test, `core` is full (442 names of 442), so they land in whichever feature came first.
- **Why it matters as the code grows:** no feature in the circle can be understood, tested or moved alone. One cost is
  here already: every one of 36 commands traced reaches 290 to 311 modules, so the list of code that must force a new
  rehearsal has to be kept by hand.
- **Fix:** write down one order of packages and test it, with today's 76 upward imports as a list that may only shrink.
  Add one rank for code that features share, with two packages, `cratekit.rehearse` and `cratekit.account`. Then take
  twelve measured steps, most of them moving a small helper, which bring the circle from 83 to 21. ADR draft 2.
- **Effort:** S for the rule, M for the steps. **Risk of ignoring it:** the starting list was 24 in October, 41 in
  November and is 76 now. **Status:** new. **Deep dive:** [MOD-1 and MOD-2](architecture-review/modularity.md).

#### ARCH-010. Commands call commands by building text and reading the answer by string key

- **Where:** `cli/tail.py:146-161`, 44 calls in 11 modules. The refusal read back as data is at `sync/cli.py:804-811`
  and `cli/sync_land.py:612-660`.
- **What is wrong:** a sync pass runs other commands by composing their command line, running them in the same process
  and parsing the JSON they print. An answer that is not JSON becomes an empty dictionary and the child's error text is
  dropped. Nine modules make 651 reads by string key. The rule that a refusal's `detail` "is never read for control
  flow" (`core/cause.py:1399-1401`) is broken by the pass itself.
- **Why it matters as the code grows:** a renamed flag, key or label is invisible to the import graph and to a linter,
  and reads as "nothing to do" in a run nobody watches. The app, the night pass and now the phone all sit on this path.
- **Fix:** keep running the real command, since it gives one gate and one record a step, and give its answer a type.
  Beside each command a pass runs, a small frozen dataclass with `from_envelope` that refuses on a missing key. Add one
  test that parses every composed command line. Then turn `intake land`, which the pass, Bandcamp, labels, sets and the
  phone all drive, into a function with typed input and result.
- **Effort:** S for the test, M for the readers, L for the functions. **Risk of ignoring it:** a quiet wrong answer at
  night on the real account. **Status:** the design is known and accepted (U190), the broken rule is new.
  **Deep dive:** [ORCH-1](architecture-review/orchestration.md), [MOD-4](architecture-review/modularity.md).

#### ARCH-011. A new step in the sync pass is a change across the system

- **Where:** `cli/sync_owned_step.py:114-187`, `:221-231` and `:912`, `cli/sync_land.py:2160-2204`,
  `cli/sync_bandcamp.py:520-556`.
- **What is wrong:** a step is a constant in up to eight tables, a branch in the function that builds its command line,
  and a place in a long run of control flow with two different orders. The last four steps cost 23 to 45 files and
  3,067 to 3,831 lines each, tests and documents included. The logic that rehearses a waiting run exists three times.
  The four drivers of a pass have drifted: `sync bandcamp` takes no staging lock where the others do (R-1739).
- **Why it matters as the code grows:** every account feature ends up as a step here. Four came in eleven days.
- **Fix:** one table of typed steps (name, function, gate, when to run, what to do on a refusal, whether it rehearses)
  and one runner that owns progress, timing, stops, resuming and a journal. Move the six steps behind `pair` first,
  then the pass's own twelve, then the other three drivers.
- **Effort:** M for the first six, L for all. **Risk of ignoring it:** this becomes the next file nobody can change
  safely, after the pair planner. **Status:** new.
  **Deep dive:** [ORCH-2 and the target](architecture-review/orchestration.md).

#### ARCH-012. The main safety rule lives in prose, in a test and in three engines, and not in the registry

- **Where:** `CLAUDE.md:116-162`, `tests/test_rehearsal_coverage.py:42-119`, `intake/rehearsal_verbs.py:84-120`,
  `intake/rehearsal_scoped.py:67-110`, `intake/land_cli.py:1433-1480`, `cli/registry.py:76-119`.
- **What is wrong:** which writes must be rehearsed on a copy first is decided by one good function
  (`intake/rehearsal_rule.py:131-177`). Which *command* falls under which part of the rule is written in a paragraph of
  524 words, in tables inside a test, and in 35 declarations. A command's entry in the registry has no field for it.
  Three functions judge a kept rehearsal, and on the same facts two say "differs" where the third says "equal".
- **Why it matters as the code grows:** it is the rule that protects the library, and every new writer adds to all of
  its homes. 17 commits edited the paragraph between 9 and 22 December, and no test ties it to the code.
- **What limits it:** every difference found so far fails to the safe side.
- **Fix:** make it a declared field of the registry entry (always, only when it changes something, small additions
  exempt, own path, recovery), with the reason. Derive the test, the gate's words and a table in the guide from it. Cut
  the paragraph to the principle. Fold the three judgements into one `verdict` function.
- **Effort:** M. **Risk of ignoring it:** prose and code disagree about when a library is protected, and nobody can say
  which is right. **Status:** the rule is accepted (U1092), where it lives is new.
  **Deep dive:** [ORCH-3](architecture-review/orchestration.md), [MOD-6](architecture-review/modularity.md).

#### ARCH-013. What a command answers has no enforced shape, and the app and phone read facts out of sentences

- **Where:** `cli/output.py:32-79` and `:448`, `cli/__init__.py:77-99`,
  `app/Sources/CrateEngine/GateSummary.swift:172-216` and `:397-406`, `app/Sources/CrateEngine/SyncPass.swift:307-312`,
  `swipe/landing.py:67`, `:134`, `:140`.
- **What is wrong:** 160 commands share five payload names, typed only at their top level. The check exists and only
  tests call it. One escape is live: `backup run` emits a field no schema declares, a test pins it, and the app depends
  on it (`backup/cli.py:546`). Where a fact is missing from the payload, the readers take it out of an English
  sentence. That has drifted already: since 17 December the approval window drops three clauses the engine writes, one
  of them that a playlist does not exist yet (`swipe/energies.py:380-392`), and no test failed.
- **Why it matters as the code grows:** adding one field for the app or the phone touches a median of 31 files, because
  the same name is written again by hand in Python, Swift, JavaScript, schemas, fakes and tests.
- **Fix:** a shipped package, `src/cratekit/contracts/`, with typed payloads for the ten commands the app reads first,
  schemas generated from it, a check where the envelope is built, and a list of undeclared commands that may only
  shrink. Put the facts beside the sentence in every gate item, so a person reads the sentence and a program reads the
  facts.
- **Effort:** M for the ten, L for the rest. **Risk of ignoring it:** a person approves a plan from a window that left
  something out. **Status:** new, two symptoms known (R-570, R-571).
  **Deep dive:** [API-1 and API-2](architecture-review/api-contracts.md).

#### ARCH-014. No part of the system can tell which build it is talking to

- **Where:** `cli/output.py:165-179`, `swipe/service.py:560-574`, `cli/swipe_login.py:105-114` and `:370-374`,
  `swipe/web/outbox.js:271-293`, `app/Bundle/Info.plist:21-24`.
- **What is wrong:** the command line, the menu bar app, the running phone service and the phone's page carry no build
  identity. After an upgrade in place, the old service process goes on serving the new page files. **Driven:** it then
  refused a valid new answer, and the page is built never to send a refused answer again. The natural repair, installing
  the service again, does nothing while the same settings are loaded.
- **Why it matters as the code grows:** eight releases were cut between 15 November and 27 December, and each can open
  this window. On 2 December three copies ran on one machine, and two of them read 0.20.0 although they held later code
  (`docs/cutover.md:3488`).
- **Fix:** one fingerprint of the version, the schemas and the page files. The service compares it with the package on
  disk and restarts itself when they differ. Status, `doctor` and the app report it. First, under a day: give an answer
  the Mac does not know its own code, so the phone keeps it, and compute the page's cache name from its files.
- **Effort:** S for the first step, M for the rest. **Risk of ignoring it:** answers lost and approvals carried out by
  mixed code, more often with each release. **Status:** new.
  **Deep dive:** [API-3](architecture-review/api-contracts.md).

#### ARCH-015. What a database write did is recorded only after it is done

- **Where:** `sync/removed.py:1474` and `:1482`, `intake/native.py:992` and `:1001-1026`,
  `core/rb_writer.py:1273-1283`, `core/session_holders.py:461-479`.
- **What is wrong:** the landing and the removal commit to rekordbox's database first and write down what they did
  afterwards. **Driven** with a kill between the two: the rows were gone, the file was still on the disk, the next run
  said there was nothing to do, and neither `doctor` nor the review of deletions named it. Clearing the open session
  then marks it abandoned without asking the database what happened.
- **Why it matters as the code grows:** that record is the only place the fact lives, and at least 29 modules read it.
  Every new writer copies the pattern, and one of them runs with nobody at its gate.
- **What limits it:** no music is lost and the restore point still works.
- **Fix:** write the intent before the commit and a `landed` mark after it. Make `commit_guarded` refuse a session with
  no intent, so no writer can skip it. Let `doctor`, `session release` and the next write settle an open intent by
  asking the database. Start with the removal, then the landing.
- **Effort:** M. **Risk of ignoring it:** each hard kill or unplugged drive leaves a library that disagrees with its own
  history. **Status:** new, neighbours known (R-48, R-85, R-2302).
  **Deep dive:** [DATA-2](architecture-review/data-layer.md).

#### ARCH-016. State files have no shared layer and no way to change shape

- **Where:** `modules/outbound/pairs.py:41-43` and `:526-676`, `core/review.py:404-412`, `core/jobs.py:262-290`,
  `swipe/store.py:236-258`, `core/config.py:476`.
- **What is wrong:** the product keeps 129 declared state entries. Where each lives and what a restore does with it is
  declared well. How each is read, written, locked and upgraded is written again in every owner: 117 JSON reads in 75
  modules, 91 file writes in 72. A version number can only refuse, so nobody raises one, and documents change shape
  silently. The pairs record grew from 25 to 53 fields in 16 days at the same version. **Driven:** the previous
  release rewrote that file and dropped five fields of a pair it was not even asked about. Of 22 stores tried, 19 drop
  a field they do not know. The three SQLite stores have no upgrade step at all.
- **Why it matters as the code grows:** each feature adds fields. Two builds over one library is normal here
  (`docs/cutover.md:3502`), and going back a release after a bad one is what loses the data.
- **Fix:** one small module, `core/documents.py`: a declared document has a model, a version, the lowest version that
  may write it, upgrade steps, a rule for damage and a lock with a limit, and it carries unknown fields through a
  rewrite. Golden files pin its keys. Give `core/private_store.py` numbered migrations. ADR draft 3.
- **Effort:** M for the module and three small stores, L for all. **Risk of ignoring it:** a rollback made to repair one
  thing damages another without a word. **Status:** partly known (R-55, R-876).
  **Deep dive:** [DATA-3, DATA-4 and DATA-6](architecture-review/data-layer.md),
  [ORCH-10](architecture-review/orchestration.md), [PAIR-13](architecture-review/sync-pair-engine.md).

#### ARCH-017. A call to the streaming account can wait for ever, and it holds the only lock while it waits

- **Where:** `core/provider_gate.py:1092-1146` and `:1184-1185`.
- **What is wrong:** every account call goes through one well made gate that paces and counts. No call has a time limit,
  and the client library sets none. **Driven** by the security audit against a listener that accepts and never answers:
  after 60 seconds the call was still waiting and the machine's one provider lock was still held.
- **Why it matters as the code grows:** about 80 files in 11 packages depend on this gate. One dead connection, for
  example after the Mac sleeps, stops downloads, the night pass and every account feature, and nothing says so.
- **Fix:** `kwargs.setdefault("timeout", (10, 60))` in the gate's wrapper, with both numbers in the settings, and a test
  with a listener that never answers. The project already wrote the lesson down next door
  (`tagging/searchers.py:123-124`).
- **Effort:** S. **Risk of ignoring it:** a stopped night that looks like work. **Status:** new.
  **Deep dive:** [SEC-2](architecture-review/security-reliability.md).

#### ARCH-018. Account calls follow the number of playlists and not the number of changes

- **Where:** `sync/pair_check.py:250-320` and `:712-713`, `organize/account_mirror.py:802-804`,
  `core/config_schema.py:514`.
- **What is wrong:** each sync reads every pair again just before it writes, about four calls a pair, whichever changed.
  On 28 December, 15 new tracks in one playlist cost 1,988 calls (`docs/cutover.md:4357`), and the mirror 2,094 more
  (`:4371`). If one playlist moved in the meantime, the whole write is refused: three of the last eight full syncs were
  (`:4075`, `:4124`, `:4264`).
- **Why it matters as the code grows:** ten times the playlists is about 78,000 calls for one round, 15 hours at today's
  limit of 5,000 an hour. Each new account feature draws on the same hour, and raising the limit raises the risk of
  being blocked.
- **Fix:** one snapshot of the account that every engine reads and none owns, beside `acquire/listing.py`. Skip the
  second read for a pair with nothing to write. Check and write pair by pair, and leave a moved pair out by name. Add a
  test that counts calls on a made up account of 240 playlists with one changed.
- **Effort:** S for the skip, M for the rest. **Risk of ignoring it:** passes that take an evening and a night pass that
  cannot finish. **Status:** its parts are known (R-1242, R-2784, R-2817), the sum is new.
  **Deep dive:** [SEC-5](architecture-review/security-reliability.md), [PAIR-8](architecture-review/sync-pair-engine.md).

#### ARCH-019. A release reaches the phone one file at a time, so the page can open blank and stay blank offline

- **Where:** `swipe/web/sw.js:27-44`, `swipe/web/app.js:1619`, `swipe/web/index.html:21`.
- **What is wrong:** the page's offline worker fetches, times out and stores each file on its own. Nothing ties the files
  of one release together, so an old page can meet a new script. The first screen is shown by the script's last line, so
  any earlier error leaves the page empty, with no message. **Driven** with three past releases served through the real
  worker: the latest opened blank when only the first file was slow, and two others opened blank, and stayed blank
  offline, when the connection dropped half way.
- **Why it matters as the code grows:** 13 of 31 past releases held such a pair of files, and each new file or button adds
  one. The page exists for use away from the Mac, which is when a bad mix cannot heal.
- **What limits it:** no answer is lost, and the next quick visit in reach of the Mac repairs it.
- **Fix:** install the page as one set. The service computes the cache name from the files, the worker answers from its
  own cache only, and a new release arrives whole or not at all. Put a plain sentence and a reload button in the page
  for the case that the script does not start.
- **Effort:** M. **Risk of ignoring it:** after some release a phone away from home shows an empty page, and nobody at the
  Mac can see it. **Status:** known in part (R-2358, R-2276).
  **Deep dive:** [UI-1](architecture-review/frontends.md).

#### ARCH-020. One file holds every phone screen, and the last screen added broke the deck

- **Where:** `swipe/web/app.js` (1,619 lines, 18 shared variables), the lists at `:265-266`, `:380` and `:541-549`, and
  `swipe/web/app.css:233-245`.
- **What is wrong:** which screens lie over the deck is written by hand in five places. The Stats sheet of 2 December is
  missing from two. **Driven:** open Stats while the deck loads and close it, and the deck says "Loading the next tracks"
  for good. Put the app away and back with Stats open, and the clip stays silent while the button says it plays. Both have
  been on `main` for 26 days with every scenario green.
- **Why it matters as the code grows:** 49 of the 88 commits to the page changed this file, and every new screen must be
  remembered in five places.
- **Fix:** add Stats to both lists today, with two scenarios. Then one table of screens that says what covers the deck and
  what runs on entering and leaving, a flat file for each screen, and one small store with separate parts for server,
  offline and view state. No framework is needed. Do it after ARCH-019, since more files make that fault worse.
- **Effort:** S for the repair, M for the rest. **Risk of ignoring it:** the sixth screen repeats the same faults.
  **Status:** new. **Deep dive:** [UI-2](architecture-review/frontends.md).

#### ARCH-021. Each phone request for six tracks copies and reads the whole library

- **Where:** `swipe/deal_cli.py:342-357`, `swipe/service.py:368-401` and `:627-631`, `core/rb_copies.py:108-135`.
- **What is wrong:** a deal copies the database, loads every row, asks for artists one at a time and checks a file on disk
  for every track, to choose six. Nothing is kept for the next request, and any number of requests run at once in one
  Python process. **Measured** on a made up library of 20,000 rows: 4 to 5 seconds and 7,641 statements, where one joined
  statement gives the same facts in 0.11 seconds. Two phones at once took 13 and 22 seconds in two runs. At 100,000 rows
  one deal took 33.
- **Why it matters as the code grows:** cost is rows times requests, and each new filter is one more read per row. No
  phone can be dealt to while rekordbox is open, because the copy refuses.
- **Fix:** today, one joined statement, a file check only for the tracks about to be sent, and at most two deals at a
  time. Then one kept reading of the library inside the service, rebuilt when the database changes, and served with its
  age while rekordbox is open.
- **Effort:** S, then M. **Risk of ignoring it:** the phone feels broken as soon as two people use it.
  **Status:** known in part (R-2263). **Deep dive:** [PERF-1 and PERF-7](architecture-review/scalability.md).

#### ARCH-022. Applying one swipe reads the whole database nine times and copies it twenty

- **Where:** `swipe/apply_cli.py:339` and `:353`, `core/rb_removal.py:423-496` and `:700`, `core/rb_writer.py:1373` and
  `:1416`, `core/session_analysis.py:91-110`.
- **What is wrong:** a batch of one dislike and one favourite made 20 whole copies, loaded every row 12 times, read and
  hashed every row of every table 9 times and walked the library volume 14 times. I counted this again and got the same.
  The plan is rehearsed before the gate and once more when the gate is answered. At 20,000 rows it is about 49 seconds of
  work here, in a straight line with the size of the library.
- **Why it matters as the code grows:** a phone sends its answers ten seconds after a swipe, and each batch starts a run.
  With automatic apply on (it is off as shipped), steady swiping keeps the Mac busy without a pause. Every new kind of
  answer that writes adds a capture, a check and two walks.
- **Fix:** keep every guard and make it cheaper. Wait for a quiet minute or two, so one run settles many swipes. Reuse
  the rehearsal made before the gate when nothing changed. Prove that nothing else moved by noting the rows touched,
  with temporary triggers, in place of reading everything three times. On made up copies that took 0.33 seconds against
  about 9. Arm the volume watch once per run.
- **Effort:** S for the wait, M for the others. **Risk of ignoring it:** the feature that should feel instant becomes the
  slowest thing the Mac does. **Status:** the guard is deliberate and stays (U288), its cost is new.
  **Deep dive:** [PERF-2 and PERF-6](architecture-review/scalability.md).

### Medium

#### ARCH-023. Fourteen hand kept lists name the kinds of answer, and the last kind reached nine of them

- **Where:** `swipe/status.py:84-87` and `:115-119` against `swipe/auto_apply.py:115-120`, `swipe/web/app.js:1114-1124`,
  `app/Sources/CrateEngine/StatusReading.swift:492-497`.
- **What is wrong:** energy was the fifth kind of answer a phone can give. **Driven:** with one energy answer waiting, the
  status says nothing waits, so the phone shows no Approve and the menu stays silent, though the guide promises both
  (`docs/GUIDE.md:756-757`). After a run that set only vocals or energy, the status counts three zeros, and the menu bar
  says "nothing changed" (the first half driven, the Swift line read). The five day limit for backups is also written
  once in Python and once in Swift, with no test between them.
- **Why it matters as the code grows:** a sixth kind means fourteen edits in three languages, and no compiler helps.
- **Fix:** today, energy in the two status lists. Then one table beside `Kind` in `swipe/answers.py`, a last apply that
  maps each kind to its count, and one JavaScript and one Swift file generated from it (with ARCH-013).
- **Effort:** S, then M. **Risk of ignoring it:** answers that wait with no sign, and true actions reported as nothing.
  **Status:** live fault, new consequence of R-2475. **Deep dive:** [API-4](architecture-review/api-contracts.md),
  [UI-3](architecture-review/frontends.md).

#### ARCH-024. 92 percent of the functions are annotated and nothing checks an annotation

- **Where:** `pyproject.toml:193` (ruff's `E9`, `F` and `I` only, no type checker), `cli/converge.py:154`,
  `swipe/answers.py:240-241`.
- **What is wrong:** one run of mypy took 21 seconds and named 1,178 errors in 189 of 549 files. Two are live faults,
  and I reproduced both. `crate converge --tree` with an unknown tree ends in an internal error, because
  `Outcome.REFUSED` does not exist. A phone batch holding an absurdly long number ends the same way in place of its
  refusal.
- **Why it matters as the code grows:** account ids, rekordbox ids, playlist ids and digests are all plain text values,
  often side by side in one call. Only the slow tests can catch a swap today, and the large refactors asked for here
  need a faster net.
- **Fix:** repair the two, each with a test. Add the type checker with today's count per package as a ceiling that may
  only fall. Then give the four kinds of id and the two kinds of digest a type of their own, in `sync/` and
  `modules/outbound/` first.
- **Effort:** S for the ceiling, M for the ids. **Risk of ignoring it:** more faults of this kind among the errors
  nobody has read. **Status:** new. **Deep dive:** [DX-4](architecture-review/testing-dx.md).

#### ARCH-025. A night that ends badly leaves one sentence, and sometimes loses its pass

- **Where:** `cli/sync_land.py:2160-2204`, `cli/sync_night.py:585-593`, `cli/__init__.py:752-757`,
  `cli/doctor_state.py:959-990`.
- **What is wrong:** an error outside the pass's own stop class leaves the night's record without the pass it belongs
  to, and later nights then refuse while files sit in staging (R-1869, driven again). A fault keeps its name and
  message and no traceback. A failed run keeps no record. Nothing notices a night that never ran, or one that hangs.
- **Why it matters as the code grows:** more of the product runs unattended each month, and in 273,000 lines
  `KeyError: 'id'` has no address.
- **Fix:** end every exception in `_sync_land` through `_ended`. Write the traceback, with credentials cut, to a
  private file named in the cause. Save failed runs. Write the night's record when it starts as well as when it ends,
  and have `doctor` warn when the last one is more than a day late.
- **Effort:** S each. **Risk of ignoring it:** a fault that shows only at night takes several nights to find.
  **Status:** partly known (R-1869, R-1774). **Deep dive:** [ORCH-5 and ORCH-6](architecture-review/orchestration.md),
  [SEC-9](architecture-review/security-reliability.md).

#### ARCH-026. Shared logic lives inside command files, and long files are back

- **Where:** `intake/cli.py`, `acquire/match_cli.py`, `intake/missing_cli.py`, `sync/mark_cli.py`,
  `cli/sync_land.py` (2,249 lines).
- **What is wrong:** 26 of the 125 command modules are imported by another package for what they hold, not for their
  command. `intake/cli.py` alone serves 22 modules in 6 packages. 20 source files are over 1,500 lines, where the
  November refactor left one.
- **Why it matters as the code grows:** each new caller pulls in a parser and a gate, or goes through text (ARCH-010).
  Two cards that share a file wait for each other: 13 percent of December's merges touched `cli/sync_land.py`.
- **Fix:** one rule in `tests/test_import_rules.py`: a command module is imported by the shell and its own package only,
  with today's 83 pairs as a list that may only shrink. Move three engines out first, to `intake/listing.py`,
  `acquire/library_view.py` and `sync/marking.py`. Split `cli/sync_land.py` by reason to change, when a card is about
  to work there.
- **Effort:** M. **Risk of ignoring it:** queues on the same few files. **Status:** new, the length is known (R-2034).
  **Deep dive:** [MOD-3 and MOD-7](architecture-review/modularity.md).

#### ARCH-027. A new command means about 25 files, and several of the registers could write themselves

- **Where:** `cli/gate_names.py:18`, `tests/test_cli_contract.py:972`, `tests/ratchets/reserved_causes/`,
  `intake/rehearsal.py:45`, `intake/rehearsal_scoped.py:243`.
- **What is wrong:** ten recent commands took 21 to 68 files each. Tests enforce nearly every edit, which is why few
  mistakes get through. Two questions about a new state file are asked by nothing: whether a rehearsal copies it, and
  whether a rehearsal watches it.
- **Why it matters as the code grows:** the registers do not get cheaper with practice, and the two unasked questions
  can be answered wrongly in silence.
- **Fix:** put a gate's plain name on its declaration, add two required fields to the state inventory, and let a
  command write the pin files so that a person reviews the difference only.
- **Effort:** S each. **Risk of ignoring it:** a steady tax on every card. **Status:** new.
  **Deep dive:** [MOD-5](architecture-review/modularity.md).

#### ARCH-028. Records grow without end, and the session log has become a database with no schema

- **Where:** `core/session.py:276-299` and `:460-484`, `cli/gates.py:1139`, `modules/outbound/pairs.py:702-736`,
  `core/restore_retention.py:62`.
- **What is wrong:** 42 places in 29 modules read the whole session log, one file at a time, for facts such as which
  rows a pass landed. Run records are never pruned, and nine places list the whole folder. Every change to one playlist
  pair rewrites the whole pairs file. Restore points held 92.9 GB on 19 December, and their limit in bytes is off as
  shipped.
- **Why it matters as the code grows:** the cost follows the age of the library and the number of writes. Every gated
  write reads the log first, and refuses if one record cannot be read.
- **Fix:** keep the record files and add a small SQLite index beside them for the facts other features ask for. One
  module that lists runs. Retention as a required field of the state inventory, with one sweep that applies it.
- **Effort:** M. **Risk of ignoring it:** gates that slow down year by year, then a full drive in the middle of a write.
  **Status:** known in parts (R-599, R-1077, R-1586). **Deep dive:** [DATA-5, DATA-7 and
  DATA-12](architecture-review/data-layer.md), [ORCH-9](architecture-review/orchestration.md).

#### ARCH-029. A track has several identities, and one fact is kept in many places

- **Where:** `sync/track_rows.py:1-20`, `write/row_baseline.py:9-13`, `adopt/genre_moves.py:10-13`,
  `core/state_files.py:715`.
- **What is wrong:** which rekordbox row an account track belongs to is worked out again by each feature, from paths,
  codes and folded titles. The table meant to hold the answer was declared and never built. A genre stands in at least
  seven places, and two of the records that keep them equal depend on every writer remembering to call them.
- **Why it matters as the code grows:** a writer that forgets is not a crash. It is a row read as changed by hand, found
  weeks later.
- **Fix:** a `track_identity` table, filled where the answer is known (the landing, the pair link, the review). Move the
  two records inside the guarded genre writer. Write down in `CONCEPTS.md` which place owns each fact.
- **Effort:** S for the writer, M for the table. **Risk of ignoring it:** features that slowly disagree.
  **Status:** new as a whole. **Deep dive:** [DATA-8 and DATA-9](architecture-review/data-layer.md).

#### ARCH-030. Plans read whole tables, and the raw database handle is used in 86 modules

- **Where:** `core/rb_nodes.py:292-363`, `core/rb_removal.py:423`, `tagging/rows.py:327`,
  `intake/native_plan.py:865-890`, `pyproject.toml:53`.
- **What is wrong:** 25 places load every collection row as an object, removed rows included. Rows are found by file name
  with one scan of the whole table for each name, 0.06 seconds each at 20,000 rows, and filing favourites asks for every
  heart. Only 12 modules import the database binding, but its handle is passed to 86.
- **Why it matters as the code grows:** the work grows with the library and sits inside the write lock. The binding is
  pinned to one version, and the rekordbox release that forces a new one could touch all 86 modules under time pressure.
- **Fix:** above a dozen names, read id and path of every row once and look the names up. Then a read module,
  `core/library_read.py`, that returns plain rows for what a plan needs, shared with ARCH-021. A test that counts uses of
  the raw handle outside `core/` and lets the number only fall.
- **Effort:** S for the names and the count, L for the move. **Risk of ignoring it:** one upstream release becomes a
  rewrite. **Status:** new, the pin is accepted. **Deep dive:** [DATA-10 and
  DATA-13](architecture-review/data-layer.md), [PERF-5](architecture-review/scalability.md).

#### ARCH-031. File locks wait in silence, and two stores take none

- **Where:** `core/config.py:1045`, `modules/outbound/ledger_reserve.py:247`, `core/backup_facts.py:441`,
  `adopt/genre_moves.py:130`.
- **What is wrong:** a document lock waits with no limit and no message, in places across a call to the account. Two
  stores take no lock. **Driven:** two writers forced to start together lost one of the two changes in 99 of 100 rounds
  for the backup facts and 96 of 100 for the genre moves.
- **Why it matters as the code grows:** the app, the night, the phone and a terminal already overlap.
- **Fix:** one form of lock that waits a limited time, then refuses and names the holder, built into the shared document
  layer (ARCH-016). Put both stores behind it first.
- **Effort:** S. **Risk of ignoring it:** a frozen window with no reason, and a rare lost change nobody can explain.
  **Status:** new. **Deep dive:** [DATA-11](architecture-review/data-layer.md).

#### ARCH-032. A phone's approval is one long held request, and errors lose what the cause knows

- **Where:** `swipe/approve.py:135-136`, `swipe/service.py:274-276` and `:299-306`, `swipe/web/app.js:1484`.
- **What is wrong:** the whole write runs inside the request, minutes on a real library, and its result is kept in
  memory. If the connection drops, the phone says "Not approved" while the Mac goes on writing. Every refusal but two
  becomes a 503 without its remedy, and the phone sends the same answers again every five seconds.
- **Why it matters as the code grows:** each approval moved to the phone repeats the design. Landings already have.
- **What limits it:** nothing is ever written twice, since the digest binds the plan.
- **Fix:** answer at once with the run's id and let the page follow `GET /api/v1/runs/{run_id}`. Send `retryable`, the
  remedy and the steps with each error.
- **Effort:** M. **Risk of ignoring it:** a person is told no when the answer was yes, and acts on it.
  **Status:** known (R-2391, R-2502). **Deep dive:** [API-6 and API-7](architecture-review/api-contracts.md).

#### ARCH-033. What may change in a contract is a habit, and the checks between languages run a day late

- **Where:** `tests/test_cli_contract.py:391-397`, `.github/workflows/app.yml:15-25`, `swipe/web/contract.json`.
- **What is wrong:** the habit is good: from v0.21.0 to v0.25.0 the app's fixtures gained 225 keys and lost none. The
  rule is written nowhere. A Python rename that breaks the app or the page is first caught by the nightly run.
- **Why it matters as the code grows:** no reader has met a version 2 of anything outside a test.
- **Fix:** one page, `docs/contracts.md` (adding is free, removing or renaming needs a new major version, both served
  for two releases), a script in CI that compares the shipped contracts with the last tag, and the contract tests on pull
  requests.
- **Effort:** S to M. **Risk of ignoring it:** the first break is found on a phone. **Status:** new, where the tests
  run is accepted (R-115). **Deep dive:** [API-5 and API-8](architecture-review/api-contracts.md).

#### ARCH-034. The phone page's 125 scenarios run by hand only, and two of them are unsteady

- **Where:** `tests/browser/swipe_app.cjs` (`:4395-4396` and `:1602-1606`), `docs/DEVELOPING.md:99-108`.
- **What is wrong:** no workflow runs them. The audit ran all 125 twice, and 123 and 124 passed. One scenario reads the
  phone's store before the page has finished starting, so it fails at random though no answer is lost. The other failed
  once, and its cause is a guess. The made up Mac they run against already lags the real one.
- **Why it matters as the code grows:** the page is where most new features show. A check that fails at random is
  switched off, so the two come first.
- **Fix:** let the two scenarios wait for the state they need. Then a job for pull requests that touch `swipe/`, in
  parallel parts, since the set takes about seven minutes in a row.
- **Effort:** S for the repair, M with the job. **Risk of ignoring it:** the next broken screen is found by a person, as
  the last one was not for 26 days (ARCH-020). **Status:** known (R-2246, R-2451), the two names are new.
  **Deep dive:** [DX-10](architecture-review/testing-dx.md), [UI-8](architecture-review/frontends.md).

#### ARCH-035. What the phone fetches and stores grows with the library

- **Where:** `swipe/service.py:403` with `:213`, `swipe/web/pack.js:225-241` and `:316-321`, `swipe/web/app.js:699-701`.
- **What is wrong:** each clip or cover request reads the whole index of clips. Marking one answer walks every track kept
  on the phone, 0.2 seconds at 5,000 tracks where a lookup by its key takes 0.001. The reply with the playlists is
  0.8 MB at 20,000 rows and 5 to 8 MB at 200,000, and the page keeps it in a store that holds about five. **Driven:**
  when it does not fit, the page still says "Ready offline", and offline it shows no playlist at all.
- **Why it matters as the code grows:** the cost of one swipe or one small file follows the size of everything.
- **Fix:** keep the parsed index in the service. Read and write one row by its key. Keep the tree in the larger store and
  say when it could not be kept. Later, the playlists without their tracks, and the tracks on request.
- **Effort:** S. **Risk of ignoring it:** packs fill slowly, and "Ready offline" is sometimes not true.
  **Status:** new, writing the index is known (R-2229). **Deep dive:** [UI-5](architecture-review/frontends.md),
  [PERF-4](architecture-review/scalability.md), [API-9](architecture-review/api-contracts.md).

#### ARCH-036. The menu bar app decides what may start in five places, and its coordinator has no tests

- **Where:** `app/Package.swift:21-23`, `app/Sources/CratekitBar/CratekitBarApp.swift:119-134`, and in
  `app/Sources/CrateEngine/`: `SyncPass.swift:30-78`, `BackupRun.swift:86-114`, `SwipeReview.swift:82-88`,
  `MenuSummary.swift:325-363`.
- **What is wrong:** the split into a tested engine and thin views is right. But the order in which the app may start a
  sync, a backup or an apply by itself lives in the part with no tests, 1,395 lines. Five functions each answer "may this
  start now". The commit that added the Back up now button, with three small changes beside it, touched 11 Swift source
  files.
- **Why it matters as the code grows:** each long action must be taught to every other. Four actions make six pairs,
  eight make 28.
- **Fix:** one type in the engine that knows what is running and answers `canStart(action)` with a reason in words. Then
  one `AppModel` in the engine, tested with stand in runners, that the views only show.
- **Effort:** S for the first, L for all. **Risk of ignoring it:** a new action starts beside one it should wait for. The
  locks still protect the data, so the cost is confusion. **Status:** new.
  **Deep dive:** [UI-7](architecture-review/frontends.md).

#### ARCH-037. `crate sync removed` stops working once the account has enough playlists

- **Where:** `sync/removed_kept.py:88-92` and `:244-248`, `sync/removed_cli.py:513-520`.
- **What is wrong:** the command must have read every synced playlist within the last six hours. When one whole reading
  takes longer than six hours of the call limit, the first reads expire before the last are made, and no number of runs
  gets to the end. By a model on the code's own rates, that is at about 1,740 playlists on the limits as shipped and
  5,860 on the owner's. The account has 775 today.
- **Why it matters as the code grows:** it does not slow down first. It stops, with nothing that says why.
- **Fix:** work out at the start what a whole reading needs, and refuse with both numbers and the setting to change. Then
  let the life of a read grow with the work, and share one reading of the account (ARCH-018).
- **Effort:** S for the message, M for the rest. **Risk of ignoring it:** tracks taken off a playlist are never offered
  for removal. **Status:** new, six hours is a recorded choice. **Deep dive:**
  [PERF-3](architecture-review/scalability.md).

#### ARCH-038. A download that is cut short can be filed as the whole track

- **Where:** `src/cratekit/_vendor/downloader/download.py:294`, `acquire/vendored.py:594-616`,
  `acquire/cli.py:472-492`.
- **What is wrong:** a failure of the last piece is forgiven, and a track that comes as one file has only a last piece.
  The check before landing reads the header only. **Driven** by the security audit: a made up file of 60 seconds, cut
  in transit, was accepted and plays for 45.
- **Why it matters as the code grows:** more unattended downloads meet more cut connections, and nobody listens to each
  file. The loss is found on a deck.
- **Fix:** compare the decoded length with the declared one before a lossless file lands. The rule already exists at
  `analysis/decode.py:344-349` and one other verb uses it.
- **Effort:** S. **Risk of ignoring it:** a few tracks end early, tagged, analysed and filed. **Status:** new.
  **Deep dive:** [SEC-4](architecture-review/security-reliability.md).

#### ARCH-039. Nothing limits how many tracks an unattended run may remove

- **Where:** `swipe/auto_apply.py:233-258`, `swipe/plan.py:285-318`.
- **What is wrong:** when a paired phone syncs, every waiting dislike that passes the rules is applied, however many
  there are. The safeguards are real (off as shipped, a rehearsal on a copy, the Trash and not deletion, keep folders,
  backups under five days old). None of them asks whether the number is reasonable.
- **Why it matters as the code grows:** more phones and more sources of dislikes feed one automatic removal, so a fault
  or a lost phone shows up as a large and perfectly rehearsed plan.
- **Fix:** a setting, for example 25 removals, above which the run waits at its gate for a person. That state and the
  phone's Approve button exist.
- **Effort:** S. **Risk of ignoring it:** a long evening of restoring tracks. **Status:** new.
  **Deep dive:** [SEC-7](architecture-review/security-reliability.md).

#### ARCH-040. Every download depends on one unofficial adapter, and the second one was never tried

- **Where:** `docs/adapters.md:12-13`, `acquire/streamrip.py:209-212`.
- **What is wrong:** when the provider changes something, the written recovery is to switch to the second adapter. That
  adapter has only run against a stand in. Its calls are neither counted nor paced, an expired session is refused, and
  its files land without tags (R-2196, R-2197, R-2199, R-2201).
- **Why it matters as the code grows:** the account side is the part that changes most, and it is the part that would
  stop.
- **Fix:** run the second adapter once, attended, into a scratch folder, and repair R-2197 before relying on it. Add a
  small weekly check that the provider's answers still have the expected shape, and show its age in `doctor`.
- **Effort:** M. **Risk of ignoring it:** the recovery turns out to be a project and not a switch. **Status:** known.
  **Deep dive:** [SEC-6](architecture-review/security-reliability.md).

#### ARCH-041. Nothing pins the environment that the proofs run in

- **Where:** `pyproject.toml:40-59` and `:142`, `docs/DEVELOPING.md:22`, `.github/workflows/ci.yml:151`,
  `.github/workflows/macos-battery.yml:47-54`.
- **What is wrong:** there is no lockfile, by decision ("the bounds are the lock"). Upstream releases caused two
  unplanned red periods in December. The nightly run tests a cached environment, and a new installation gets the
  versions of its own day.
- **Why it matters as the code grows:** each dependency and each installation adds a pair of versions nobody has run,
  and other people install this now.
- **Fix:** one lockfile for development and CI, bounds kept for people who install. Attach the exact versions to each
  release and have the README and `doctor` install with them. One weekly run on the newest versions.
- **Effort:** S. **Risk of ignoring it:** a working release stops installing on a day nobody changed anything.
  **Status:** accepted, worth another look. **Deep dive:** [DX-9](architecture-review/testing-dx.md),
  [SEC-8](architecture-review/security-reliability.md).

#### ARCH-042. The guide is one file that nearly every change edits, and evidence files are most of the checkout

- **Where:** `docs/GUIDE.md` (81,470 words), `docs/mutation/` (4,926 of 7,854 tracked files).
- **What is wrong:** 304 of the last 321 source units edited the guide, and it is in a third of all merge conflicts. It
  states the sync's decision rules a third time, after the code and a solution file. The mutation evidence is 84
  percent of the size of a checkout.
- **Why it matters as the code grows:** both grow with the number of changes and not with the product, and every build
  session pays for them.
- **Fix:** keep the rule that a change corrects its documents, and change the shape. Take decision rules out of the guide
  and into the tables that test them, printed to a reference page by a script. Generate the list of verbs, flags and
  settings. Keep one compact file of kills for each unit and move finished replays out of the tree.
- **Effort:** M. **Risk of ignoring it:** a guide nobody can read, and a tax on every unit. **Status:** new for the
  guide, known for the evidence (R-2068). **Deep dive:** [DX-5 and DX-6](architecture-review/testing-dx.md),
  [history and growth](architecture-review/history-and-growth.md).

#### ARCH-043. Test files are each other's library, and 2,900 patches hold the source layout in place

- **Where:** `tests/test_config.py`, `tests/test_restore.py`, `tests/test_sync_pair_order_since.py:16-30`,
  `docs/DEVELOPING.md:297-330`.
- **What is wrong:** 600 of the 762 Python files under `tests/` import a test file, in chains up to 20 deep. 2,900
  patches name a function by its module, so a function cannot move until every patch of its name is found, and a patch
  that stops biting fails silently.
- **Why it matters as the code grows:** every refactor asked for in this report pays this price.
- **Fix:** a package `tests/worlds/` for the shared builders, and a guard that no test file imports another, with
  today's list only shrinking. Pass the few real seams (processes, clock, database opener, account, file mover) in as
  one object, starting with `core.rb_writer` and `core.preflight`.
- **Effort:** M, then L spread out. **Risk of ignoring it:** splitting a large file stays dear, so large files stay.
  **Status:** new, and accepted for the patches (U300, U329).
  **Deep dive:** [DX-7 and DX-8](architecture-review/testing-dx.md).

#### ARCH-044. There are six ways to keep an approved plan

- **Where:** `cli/gates.py:552`, `sync/held_plan.py:34`, `organize/mirror_frozen.py:41-44`,
  `setbuilder/from_sets.py:971-981`.
- **What is wrong:** each feature that must hold a plan between the approval and the write has its own format, lifetime
  and answer to a damaged file.
- **Why it matters as the code grows:** "what was approved is what is applied" has to be proved again for each one.
- **Fix:** one `Plan` protocol on the codec of `sync/held_plan.py`, which is the good one, with one folder and one rule
  for its age. Convert the four hand written ones first.
- **Effort:** L. **Risk of ignoring it:** a seventh. **Status:** new.
  **Deep dive:** [ORCH-4](architecture-review/orchestration.md), [MOD-11](architecture-review/modularity.md).

#### ARCH-045. A rehearsal redirects the whole process it runs in

- **Where:** `intake/rehearsal.py:277-301`, `swipe/auto_apply.py:312-314`.
- **What is wrong:** a rehearsal points three environment variables at its scratch area, for every thread. The phone
  service rehearses on a thread. **Driven:** while it does, the service tells a phone that no landing waits.
- **Why it matters as the code grows:** functions called by two consumers in one process (ARCH-010) are unsafe while the
  installation lives in the environment.
- **Fix:** run unattended applies in a child process now. Later, pass an `Installation` value in and read the
  environment once, at the edge.
- **Effort:** S, then L. **Risk of ignoring it:** low today, high with the next background service. **Status:** known
  (R-2294), and the reason for leaving it no longer holds. **Deep dive:** [ORCH-7](architecture-review/orchestration.md).

#### ARCH-046. `crate job cancel` says cancelled while the job goes on

- **Where:** `cli/jobs.py:245-265`, `core/jobs_drive.py:431-441`.
- **What is wrong:** cancelling marks the row and never asks whether a worker is running it. **Driven:** the worker went
  on through the other 4 of its 6 items, then failed with an internal error.
- **Why it matters as the code grows:** 22 commands queue jobs, and the app and the phone will want a Stop button.
- **Fix:** refuse while a worker holds the job. Then record a request that the worker reads between items.
- **Effort:** S. **Risk of ignoring it:** a person believes work has stopped that has not. **Status:** known (R-1119).
  **Deep dive:** [ORCH-8](architecture-review/orchestration.md).

#### ARCH-047. Nearly half of the pair planner serves a case seen once, and a person cannot say which side leads

- **Where:** `sync/pair_plan.py` (215 of `plan_pair`'s 461 branches, and writes to the record at ten places such as
  `:1543` and `:2483`), `docs/GUIDE.md:3208-3735`.
- **What is wrong:** the largest family of rules is about tracks the account lists with no title. The sitting records
  show one, and it was the product's own reading mistake. Planning also writes state and reads the clock, so a plan
  cannot be replayed. No option lets a person say which side's order should win, though the engine often cannot know.
  Nothing limits how many tracks one sync may take off.
- **Why it matters as the code grows:** this family multiplies with every other one.
- **Fix:** read the count each plan already keeps (`unread` in its totals) before writing another such rule. Pass the
  time in and return the notes to store. Add `--order rekordbox` or `--order account` for one run. Hold a pair that
  would lose more than half of its tracks until it is named.
- **Effort:** S to measure, M for the rest. **Risk of ignoring it:** half the effort goes to a case that may not exist.
  **Status:** new. **Deep dive:** [PAIR-7, PAIR-9, PAIR-10 and PAIR-11](architecture-review/sync-pair-engine.md).

#### ARCH-048. Personal detail reaches the public repository, and the scan cannot see it

- **Where:** `scripts/scan_repo.py:205-218`, `docs/cutover.md`, `favorites/people.py`, `README.md:11` and `:26`.
- **What is wrong:** the rule is "no personal data", and the scan looks for credentials, paths and names it was told
  about. In a cloud session, where most commits are made, it is told about none. The sitting record is a dated diary of
  one person's library and account. The README still calls the repository private.
- **Why it matters as the code grows:** every sitting adds to it, and what is published cannot be taken back.
- **Fix:** move the sitting record to a private place and keep here only what a unit needs. Move people from code to
  configuration. Give cloud sessions the declared names through their environment. Correct the README.
- **Effort:** S for the scan and the README, M for the rest. **Risk of ignoring it:** a public diary that grows by
  itself. **Status:** new. **Deep dive:** [SEC-11](architecture-review/security-reliability.md).

### Low

| ID and title | Where | Why it matters as the code grows | Fix | Effort | Risk of ignoring it |
|---|---|---|---|---|---|
| ARCH-049. A run record is read, changed and saved with no lock | `cli/verbs/runs.py:194-221`, `cli/gates.py:674-683` | a terminal, the app, a phone and the night can all answer a gate | a revision number checked on save | S | a lost or misnamed answer |
| ARCH-050. A feature toggle hides a command and switches nothing off | `core/profiles.py`, `pyproject.toml:145`, 33 modules outside `label` import it whatever the toggle says | it forces hidden imports, and the `web` and `desktop` extras are used by nothing | say that a toggle is a presentation setting, and drop the two extras | S | confusion |
| ARCH-051. Some split files are still one module | `core/rb_call_time.py:14`, `core/session_call_time.py:14`, `core/restore_perform.py:35` | about 130 lookups that only a run can check, on the code that writes the library | no new use of the pattern, pass the collaborator in | S | low while there are three |
| ARCH-052. Two central tables hold mostly facts about features | `core/cause.py:544`, `core/state_files.py:331` | 40 and 26 merges changed them since 25 November | keep them now, let each package declare its rows once they pass about 2,000 lines | M, later | low |
| ARCH-053. Small leaks at the edges | `cli/__init__.py:608` and `:942`, `tests/test_layering.py:97-106` | lists of features kept by hand in the dispatcher and in a guard | derive both | S | low |
| ARCH-054. A second list of 35 refusal words that the product hardly reads | `cli/exit_codes.py:76-523` | a new author has two lists to choose from | move the remedies into `REASONS` | S | low |
| ARCH-055. Reading the phone's deal changes the store | `swipe/store.py:755-768` | anything that repeats a GET deals again | a deal id from the page | S | tracks that come round late |
| ARCH-056. A phone's token never ends, and the Mac trusts whatever answers on its port | `swipe/phones.py:187-198`, `cli/swipe_login.py:105-114` | phones gain rights month by month | show when each was last seen, expire the forgotten, check the reply | S | a lost phone keeps its rights |
| ARCH-057. The credential scrubber knows only the names it was given | `core/cause.py:1349-1376` (R-3157, R-3158) | each new client brings its own spelling | cut the whole query by default | S | an identifier in a pasted error |
| ARCH-058. 12 declared state entries have no reader or writer | `core/state_files.py` | restore and `doctor` trust this list | a test for it, and remove the dead ones | S | confusion |
| ARCH-059. Some pair costs grow with the square of the data | `sync/pair_stopped.py:927-939`, `write/playlist_pair.py:432-438` | each written pair copies the whole database | one copy for the whole rekordbox half | M | little at 240 pairs |
| ARCH-060. The merge does not check what it needs from its caller | `sync/pair_merge.py:508-515` | a track left out of its input vanishes with nothing said | assert that every kept track is in the result | S | a silent loss after a later edit |
| ARCH-061. Most literal pins guard nothing | `tests/ratchets/reserved_causes/` | 42 percent of the changes to source edit a pin file | keep the check and the 132 pins that matter | S | friction |
| ARCH-062. The test suite never runs on Python 3.13, and coverage is configured and never run | `pyproject.toml:13` and `:235`, `.github/workflows/ci.yml:119-135` | CI only installs, imports and lints on 3.13 (accepted, R-115), so a user there is the first to run most of the code | run both once a week | S | low |
| ARCH-063. A second developer meets stale facts first | `README.md:26`, `docs/METHOD.md:242`, `:267`, `:409` | only the owner and the build sessions can continue the project | one page, `CONTRIBUTING.md`, under 600 words | S | a lost first day |
| ARCH-064. Two open pages overwrite each other's answers | `swipe/web/outbox.js:159-189` and `:193-226` | a tablet or a desktop browser makes two tabs normal | one record per answer, keyed by its id | S to M | answers vanish with no message. The installed page has one window |
| ARCH-065. Lists and settings on the phone have no room to grow | `swipe/web/app.js:615-668` and `:908-926` | each new option goes to whichever sheet has space | a settings sheet, a filter over the playlists, older pages of history | M | the page gets harder to use |
| ARCH-066. Weak contrast on Approve, fixed text size, sheets that are not dialogs | `swipe/web/app.css:722-725`, `swipe/web/index.html:113` | every new screen copies the same values | a darker accent for buttons, sizes that follow the phone's setting | S | hard to read outdoors |
| ARCH-067. The terminal prints nothing of most plans | `cli/render.py:746` and `:774` | of the 68 commands with a plan, one prints its items, one does for a single option, and 66 print neither items nor totals | one general summary | S | low, gates do show their facts |
| ARCH-068. No history of time or calls is kept | `core/pass_timings.py:9` | every fixed budget is met one day, and is found by hitting it | one line per step, and `doctor` warns at 80 percent | S | nights that stop for a reason known a week before |

## 5. Major changes and incremental improvements

### Do this before building major new features

| Change | Why it cannot wait | Findings |
|---|---|---|
| Close the three holes: restore and pairs, who wrote a comment, branch and tags | each is open now and takes under a day | ARCH-002, ARCH-003, ARCH-007 |
| Prove the merged tree with a required check | everything below is a refactor, and needs a net that does not depend on one container | ARCH-006 |
| Freeze the order rules, keep the random test, split the pair planner | half of all source work goes there and its queue blocks itself | ARCH-001, ARCH-004, ARCH-005, ARCH-008 |
| Write the order of features down and test it | a rule costs a day, and the circle has grown with every month without one | ARCH-009 |
| Make a pass a table of typed steps, and rehearsal a field of the registry | every account feature ends in a pass, and every writer meets the rehearsal rule | ARCH-010, ARCH-011, ARCH-012 |
| One document layer, intent before commit | each new feature adds a file and fields that an older build erases | ARCH-015, ARCH-016 |
| Deliver the phone page as one set, then one table of screens | must come before the next screen, since each file added makes the first fault worse | ARCH-019, ARCH-020 |
| One kept reading of the library for the phone, and a cheaper proof after a removal | both costs grow in a straight line with the library, and every new kind of answer multiplies them | ARCH-021, ARCH-022 |
| Let every part say which build it is | a phone answer that an older build does not know is dropped today, and each new kind of answer meets this | ARCH-014 |
| A time limit on account calls, and one reading of the account that all steps share | one call without an answer holds every other one, and a fourth step would not fit in the hour's calls | ARCH-017, ARCH-018 |

### Fix along the way

| Change | When | Findings |
|---|---|---|
| Typed contracts for the ten commands the app reads, then the rest | when a command's answer changes | ARCH-013 |
| Engines out of command files, long files split by reason to change | when a card is about to work there | ARCH-026 |
| Guide generated where it can be, decision rules moved out | with the split of the pair planner | ARCH-042 |
| Shared test builders, fewer patches by module name | with each refactor | ARCH-043 |
| Session facts index, retention, track identity | when a feature next asks the log a question | ARCH-028, ARCH-029 |
| Read module and the raw handle | when a verb that loads a whole table is touched | ARCH-030 |
| Lists of answer kinds, one table with generated copies | the two missing entries now, the table with the contracts work | ARCH-023 |
| Type check, lockfile | now as a ceiling and a file, types for the ids with the refactors | ARCH-024, ARCH-041 |
| A bad night, silent locks, `job cancel`, the ceiling on removals, the length check | small and separate, phase A or when nearby | ARCH-025, ARCH-031, ARCH-046, ARCH-039, ARCH-038 |
| Approval as a run the phone can follow, a written rule for contracts | with the contracts work | ARCH-032, ARCH-033 |
| The phone's scenarios in CI, what the phone stores | with the page as one set | ARCH-034, ARCH-035 |
| Registers that write themselves | when the next command is added | ARCH-027 |
| One rule for what may start in the menu bar app | before its next long action | ARCH-036 |
| The six hour limit of `sync removed` | the message soon, the rest with one snapshot of the account | ARCH-037 |
| The second download adapter, tried once | at an attended sitting | ARCH-040 |
| One way to keep an approved plan, applies in a child process | with the table of steps | ARCH-044, ARCH-045 |
| Rules for tracks with no title | measure before the next one is written | ARCH-047 |
| Personal detail out of the public tree | soon, since what is published cannot be taken back | ARCH-048 |
| Everything in the Low table | when nearby | ARCH-049 to ARCH-068 |

## 6. Phased action plan

Each row can become a card on the board, or one card for each sentence where a row has several. None was filed.

### Phase A: quick wins, each under a day

In this order. The first three close something that is open today, and the fourth has a date.

| # | Do | Finding | Done when |
|---|---|---|---|
| A1 | Keep only the owner's comments in `load_comments`, one command to read them, comments limited to collaborators | ARCH-003 | the same text under two authors gives two answers in `tests/test_board_cloud.py` |
| A2 | A restore clears the rekordbox side of every pair's memory and says so | ARCH-002 | a test pairs, syncs, restores and syncs, and nothing leaves the account |
| A3 | Protect `main` against force pushes and deletion and `v*` tags against moving. Secret scanning and push protection on. Read only permissions in `ci.yml` | ARCH-007 | the settings read back over the API, and the release workflow passes a dry run |
| A4 | Hash the write code once per test session. Split the macOS battery in two. **Due within about three nights**, before the job is cut off | ARCH-005 | the nightly job is under 45 minutes |
| A5 | A time limit on every account call | ARCH-017 | a test with a listener that never answers ends inside the limit |
| A6 | Show how many tracks change place, in the gate, the app and the last message. Keep both old orders for 30 days | ARCH-008 | an order only plan no longer reads "No track changes" in the app's own fixture test |
| A7 | Freeze the order rules and settle the 20 open pull requests: land 1979, 1946 and 1967, close the others as ledger entries and keep their histories as seeds | ARCH-004 | no open pull request edits `plan_pair`. This departs from `docs/METHOD.md:108`, so it is the owner's decision |
| A8 | Repair the three live faults: energy answers not counted, `converge --tree`, the long number | ARCH-023, ARCH-024 | one failing test each, now passing |
| A9 | End every exception of a pass through `_ended`, keep the traceback, write the night's record at its start | ARCH-025 | a fault raised in a stand in step is found from `crate sync night --last` |
| A10 | Add `PACKAGE_ORDER`, the list of 76 and the limit of 83 | ARCH-009 | a planted upward import fails the suite |
| A11 | A ceiling of unattended removals. Refuse a cancel while a worker runs. Compare decoded and declared length before a lossless file lands | ARCH-039, ARCH-046, ARCH-038 | one test each |
| A12 | A lockfile for development and CI. A type check whose count may only fall | ARCH-041, ARCH-024 | CI installs from the lockfile and runs both |
| A13 | Add Stats to both lists of screens. Repair the two unsteady scenarios | ARCH-020, ARCH-034 | both faults have a scenario, and all 125 pass ten times in a row |
| A14 | One joined statement for a deal, a file check only for the tracks to be sent, two deals at a time. Wait for a quiet minute before an unattended apply | ARCH-021, ARCH-022 | a test on 20,000 made up rows counts one statement for the facts, and twenty swipes make one run |

### Phase B: structural refactors, in order of dependency

**B1. A required check that proves the merged tree (M).** *Needs nothing. For ARCH-006.*
1. Put the tests that cannot pass on Linux in `tests/known_failures/linux.txt`, each with its reason. Fail when a listed
   test passes.
2. Add a workflow for pull requests that runs the suite in four parts, balanced by the last timing report. Report only for
   a week.
3. Let the numbering of findings pass as a named exception, then make the check required, with branches up to date.
4. Write `scripts/land.py`, which does the landing steps in order and refuses without a verdict for that head.

*Verify:* replay the five merges that broke `main` in December on scratch branches and see five red results. The median
time from the last merge of `main` to landing falls back under 0.3 hours.

**B2. The random test of the playlist sync (S to M).** *Needs A7. For ARCH-004 and ARCH-005.*
1. Commit a seeded walk through the real command: edits on both sides, skips, a stop at each step, tracks without a title,
   lists served late.
2. Assert that no track is lost, a removed track stays removed, both sides end equal, a second sync writes nothing, and a
   person's order survives. List today's failing seeds by name.
3. Run 50 histories on each pull request and thousands at night.

*Verify:* the known failing seeds fail, and nothing else does. It took about two seconds a history here.

**B3. Split `plan_pair`, keeping every behaviour (L).** *Needs B1 and B2. For ARCH-001 and ARCH-005.*
1. Move the match stage first, since it reads nothing that later stages set.
2. Then read, bases, order, places and writes, one pull request each, passing frozen records.
3. Pass the time in, and return what is to be stored in place of storing it while planning.
4. Move the rules' tests to tables on the stages, one stage at a time.

*Verify:* the pair tests unchanged and green, `scripts/behaviour_compare.py` with ten more scenarios, `scripts/killset.py`
still killing what it killed, and the same digests from the same seeds before and after. No function over 300 lines. The
pair tests take under 500 seconds in all.

**B4. Break the circle of features (M).** *Needs A10 and B1. For ARCH-009.*
1. Move the nine small helpers of the [table of twelve steps](architecture-review/modularity.md).
2. Create `cratekit.rehearse` and `cratekit.account` under the new rank `shared`.
3. Hand the landing its riders from the shell.

*Verify:* the circle is 21 or less, the list of 76 is shorter after each step, and no command's output changes.

**B5. Rehearsal as a field of the registry, one verdict (M).** *Needs B4, step 2. For ARCH-012.*
1. A test that puts the same facts to all three verdict functions. It fails today on two of three rows.
2. One `verdict` function in `cratekit.rehearse`, then the field on `Entry`.
3. Generate the coverage test, the gate's words and the guide's table from it. Cut the paragraph in `CLAUDE.md`.

*Verify:* `tests/test_rehearsal_coverage.py` passes with its own tables deleted.

**B6. The table of steps (M, then L).** *Needs B5. For ARCH-010 and ARCH-011.*
1. One index of runs in place of nine folder scans.
2. The six steps behind `pair` become rows with one runner, one way to rehearse and a journal the night copies.
3. `sync land`'s own twelve steps, then Bandcamp, labels and sets.

*Verify:* the pass tests unchanged. A step that does nothing touches two files.

**B7. The document layer and intent before commit (M, then L).** *Needs B1. Independent of B3 to B6 until the pairs
move. For ARCH-015 and ARCH-016.*
1. `core/documents.py` with three small stores, golden keys, unknown fields kept.
2. Numbered migrations in `core/private_store.py`.
3. `session.intend` for the removal and the landing, then required by `commit_guarded`.
4. The pairs record, once B3 is done.

*Verify:* the previous release rewrites a newer document in a test and nothing is lost. A kill between commit and record
is settled by the next run.

**B8. The new order rule (M).** *Needs B3 and B7, step 4, and the owner's answer to ADR draft 1. For ARCH-004.*
1. Build it beside the old rule and print where they differ for a few sittings.
2. Switch, delete the six fields the old rule needed, and make older builds refuse the record.

*Verify:* the random test has no failing seed but those after a request without an answer.

**B9. Contracts and build identity (M).** *Needs nothing, best after B1. For ARCH-013 and ARCH-014.*
1. An answer the Mac does not know gets its own code, and the phone keeps it.
2. The fingerprint, compared by the service, shown by status, `doctor` and the app.
3. `src/cratekit/contracts/` with ten payloads and typed gate facts, then generated Swift and JavaScript.
4. A script that compares the contracts with the last tag, in CI.

*Verify:* start the last release's service, replace the package, and see it restart and accept the answer. Reword every
sentence in `swipe/energies.py` and see no reader change.

**B10. One snapshot of the account (M).** *Needs B4, step 2. For ARCH-018.*
1. No second read for a pair with nothing to write.
2. Held reads move beside `acquire/listing.py`, and the mirror and the removed track check read through them.
3. Check and write pair by pair.

*Verify:* on a made up account of 240 playlists with one changed, a test counts the calls and holds them under a stated
number.

**B11. The phone page as one set, then its screens (M).** *Needs A13. For ARCH-019 and ARCH-020.*
1. The service computes the cache name from the page's files, and the worker answers from its own complete set only.
2. A sentence and a reload button for a page that does not start.
3. The table of screens, then one flat file for each screen, starting with the Mac's status, approval and landing.
4. The browser scenarios as a job on pull requests that touch the page.

*Verify:* the three past releases of ARCH-019 open in both cases of a half taken release. Adding a screen touches one table.

**B12. One reading of the library, and a cheaper proof (M).** *Needs B1. For ARCH-021 and ARCH-022.*
1. `swipe/library_view.py`: the facts a deal needs and the playlist tree, rebuilt when the database changes.
2. Reuse the rehearsal made before the gate when digest and database are unchanged.
3. Note touched rows with temporary triggers and compare them with the plan. Keep the full reading at night and in the tests
   that plant a stray change, and run both for some weeks before relying on the triggers.

*Verify:* ten deals make one copy. One dislike makes no full reading. Every planted stray change is still caught.

### Phase C: guardrails to keep

| Guardrail | Where it lives | What it stops |
|---|---|---|
| Direction between features, with a list that may only shrink | `tests/test_import_rules.py`, `tests/ratchets/direction/` | a new circle |
| No function over 300 lines, no new file over 1,500, today's exceptions named and falling | a ratchet test beside `tests/test_duplication.py` | the next `plan_pair` |
| A command module is imported by the shell and its own package only | `tests/test_import_rules.py` | engines hidden in command files |
| Every state entry has a document declaration, a retention rule and an answer to `describes_database` | `tests/test_config.py` | silent loss after a restore or a rollback |
| Every write to rekordbox has an intent | refused by `commit_guarded` itself | a commit with no record |
| Every outside call and child process has a time limit, or a line saying why not | a source guard in the style of the existing ones | a wait without end |
| Every command the app or phone reads has a declared payload, and the list of those without one only shrinks | `src/cratekit/contracts/`, `tests/test_cli_contract.py` | a renamed key nobody notices |
| Contracts compared with the last release | CI, a script beside `scripts/dump_schemas.py` | a break found on a phone |
| Type errors per package may only fall | CI's lint job | swapped ids, names that do not exist |
| Seconds per test file have a ceiling, falling only | a script that reads the timing report | a battery that outgrows its limit |
| Calls to the account are counted in a test | the made up account of the suite | cost that follows size and not change |
| A page made of two releases still opens | a browser scenario with an old and a new set of files | a blank page away from home |
| Copies and full readings for one small write are counted and pinned | `tests/test_swipe_apply.py`, `tests/test_swipe_auto_apply.py` | a small action that costs the whole library |
| Each step's time and calls are kept, and a warning comes at 80 percent of a limit | `core/pass_timings.py`, `crate doctor` | limits found by hitting them |

**Conventions worth writing down in `docs/METHOD.md`:**

* *A rule that decides is tested by calling the function that decides.* A test through the whole command proves that a
  path is wired, and a path gets about ten.
* *Two repairs of the same function in one week are a design question.* The third goes to the owner as a choice, not to
  the board as a card.
* *One card in ten is for shape*, with a number that must go down.
* *An accepted trade-off names what would end it.* Two of the reasons behind High findings here had expired without
  anybody being told.
* *A decision that binds more than one feature gets a short record* in `docs/adr/`: context, decision, alternatives,
  trade-offs, and the test that holds it.

## 7. ADR drafts

Three drafts for the owner to accept, change or refuse. Nothing in them has been built.

### ADR draft 1. The playlist sync keeps an agreed list, settles a doubt before it plans, and one side owns the order

**Status:** proposed. Replaces the order rules of `plan_pair`. Findings ARCH-001, ARCH-004, ARCH-005.

**Context.** `crate sync pair` keeps one rekordbox playlist and one playlist on the account the same, in both directions.
The merge itself is small, pure and sound (`src/cratekit/sync/pair_merge.py`). What has grown is everything that decides
what to feed it. The stored record (`src/cratekit/modules/outbound/pairs.py:215`) holds one snapshot, taken at the last
sync that finished whole. A sync that skips a side or stops part way moves no snapshot, so everything that happened since
is remembered beside it and worked out again by the next plan. 13 of the record's 27 fields, and the 14 fields of
`OrderLeft` inside one of them, exist for that. The list the two sides were being moved toward is stored nowhere.

**Decision.**

1. Store the **agreed list**: what both sides are owed after the last merge, in order.
2. Store for each side what it was **last known to hold**. That is one list, or two after a request with no answer.
3. What a person did on a side is the difference between its list now and the nearest of those. It is applied to the
   agreed list, and each side is then written toward the result. A skipped side, a stopped write and a second stop become
   one case: a side that does not hold the agreed list yet.
4. **Settle before planning.** If a request has no answer, or the account serves a list known to be older, read again or
   wait for the next pass. Never plan over a doubt.
5. **One side owns the order**, rekordbox unless the pair says otherwise. It wins when both sides moved the same track,
   and when a request with no answer leaves two readings possible. The gate then offers the other order as one choice.
6. The command, its gates, matching, the account adapter, the write journal and `pair_merge` stay as they are.

**Target structure.** Stages from frozen input to frozen output, each testable without a database:

```text
observe   both sides as they are now, with how far each reading can be trusted
settle    the open request: landed, not landed, or wait
merge     the agreed list, plus what a person did on each side since
write     the requests that bring each side to it, recorded one by one
```

**Evidence.** I gave the same 288 random histories (12 steps of edits, skipped sides, stopped writes, tracks without a
title and lists served late) to the real command and to a 90 line sketch of this decision.

| | Ended wrong | Lost a track | Sides unequal at the end | Asked for one more pass |
|---|---|---|---|---|
| Today's engine | 8 | 0 | 0 | 0 |
| The sketch | 0 | 0 | 0 | 14 |

Over 42,000 more histories the sketch ended wrong in 7, each after a request whose answer never came. The sketch models
one playlist and no library, matching or gate, so this is a reason to build a prototype and not a proof. The sketch was
finished before the 288 were run, and was not changed after.

**Alternatives considered.**

* *Keep adding rules.* The open queue is the measure: 20 pull requests close 20 findings and file 64.
* *Freeze and accept the known cases.* The owner's present direction for rare order findings, and the right first step. It
  leaves 1,257 lines in the path of every later change to the sync.
* *The declared side always leads.* Simplest to explain, and a fair fallback, but it drops order edits made on the other
  side, which the guide promises to keep (`docs/GUIDE.md:3406-3410`).
* *Rewrite the whole package.* Not needed, and it would put paid for behaviour back in play.

**Trade-offs, and what the owner has to accept.**

* Today the order made last leads, also after a skip or a stop, and where both sides moved the account's leads. Under this
  decision that stays true for an ordinary sync, and in doubt the owning side's order stands until a person taps.
* A pair whose account list is served late waits one pass. So does a list a person has put back exactly as the account
  held it within the last six hours.
* A few cases cannot be decided from the lists alone. The sketch then keeps a track too many, never one too few.
* The stored record needs a migration, and older builds must refuse the new one (ADR draft 3).
* The 1,851 test functions of the pair engine are the acceptance suite. Where an old rule and the new one disagree, the
  owner decides once and the test changes with the decision.

**Order of work:** show order changes at the gate, freeze, commit the simulation, split the function keeping behaviour,
run the new rule beside the old for a few sittings and print where they differ, then switch.

### ADR draft 2. Features have an order, shared code has a home, and passes run typed steps

**Status:** proposed. Findings ARCH-009, ARCH-010, ARCH-011, ARCH-012.

**Context.** `tests/test_layering.py` ranks foundation, domain, infrastructure, write, modules and cli, and holds. All
feature packages share one rank, so nothing says whether `intake` may import `sync` or the other way round. Both do. There
are 640 imports between modules of different features, and 83 of the 380 feature modules form one circle. Copying is
refused by a test and `core` is full by a test, so shared code lands in a feature. How features use each other's
*behaviour* has the same gap: a pass builds a command line and reads string keys out of the JSON that comes back.

**Decision.**

1. Write the order down and test it, counting imports inside functions:

   ```python
   PACKAGE_ORDER = (  # bottom to top, an import may only point down
       "deletion", "acquire", "adopt", "modules", "intake", "tagging", "analysis",
       "label", "favorites", "sync", "export", "organize", "swipe", "vocals")
   NEVER_IMPORTED = {"backup", "master", "session", "setbuilder", "skills"}  # a new feature starts here
   CYCLE_LIMIT = 83  # only ever lowered
   ```

   564 of the 640 imports obey it today. The other 76 go into `tests/ratchets/direction/` as a list that may only shrink.
2. Add one rank, `shared`, above `write` and below the features, for code that serves features and is not core. It
   starts with `cratekit.rehearse` (the rehearsal modules now in `intake`, 2,595 lines) and `cratekit.account` (the
   session with the streaming account and its readers, 4,152 lines). Measured on the import graph, that alone takes the
   76 to 56 and the circle from 83 to 66.
3. The landing calls features above it so that their rows join its commit. Turn that round: `intake.land_native` takes a
   tuple of riders, each with `plan`, `write`, `recheck` and `payload`, and the shell hands them in, as
   `cli/swipe_serve.py:71` already does with `Wiring`.
4. A pass is a table of typed steps with one runner. A step calls a function with typed input and result. Until such a
   function exists, it runs the command as today and reads the answer through a small `from_envelope` type that refuses on
   a missing key.
5. Whether a command must rehearse is a field of its registry entry.

**Alternatives considered.**

* *Merge the packages that import each other.* One package of more than 80,000 lines hides the circle and does not end it.
* *An event bus between features.* This is one process with one person at the gate. Indirect calls would make a pass
  harder to follow for no gain.
* *Service functions for everything first.* The right end state, too large a first step. Typed answers give most of the
  safety in days.
* *Leave it.* The list of upward imports was 24 in October, 41 in November and is 76 now.

**Trade-offs.** The order is a judgement: this one has the fewest imports against it today. Moving code changes import
lines and pins in many files, so the moves need quiet days in the pull request queue. A step table is less free than
code, and a step that does not fit it should be argued for in review. The command line stays the public contract, so the
menu bar app and the skills see no change.

### ADR draft 3. One document layer for state, and every write says what it is about to do

**Status:** proposed. Findings ARCH-002, ARCH-015, ARCH-016.

**Context.** `core/state_files.py` declares 129 state entries: where each lives, who owns it, and what a restore does with
it. That is a real strength. What is *inside* each one is not declared. Every owner writes its own reader, writer, lock,
version check and refusal. A version can only refuse, so versions are not raised, and an older build quietly drops what a
newer one wrote. The session log says what a database write did only after the write.

**Decision.**

1. One small module, `core/documents.py`, and one declaration for each document:

   ```python
   PAIRS = Document(
       key="playlist_pairs",            # the inventory entry: path, role, retention
       model=PairsDocument,             # frozen dataclasses, decoded by type
       version=3, writable_since=2,     # the lowest version that may still write this file
       steps={2: v2_to_v3},             # dict to dict, no input or output
       on_damage=Refuse("playlist-pairs-unreadable"),
       lock_wait=10.0,
   )
   ```

   Reading checks, upgrades and decodes. Writing keeps every field it does not know. A golden file for each document
   pins its keys, so a new field without a decision fails the suite.
2. `core/private_store.py` gains numbered migrations with `PRAGMA user_version`, one transaction a step, after a copy of
   the file. The version is read before anything else runs.
3. **Intent before commit.** `session.intend(record, key, payload)` is written before the commit and marked landed after
   it. `commit_guarded` requires it. `doctor`, `session release` and the next write settle an open intent by asking the
   database.
4. The state inventory gains two required fields: `describes_database`, so a restore knows which surviving files it has
   just made false, and `retention`.
5. State that holds many records and changes often moves to two SQLite files, one for what a restore keeps and one for
   what it replaces. Small files that a person may want to read stay JSON.

**Alternatives considered.**

* *Leave each owner its own format.* It works while one author holds all of it in mind.
* *Move everything to SQLite at once.* A large change over files that work, with a real chance of losing state.
* *A schema library.* A runtime dependency in the slim core for what dataclasses and a dictionary of steps can do. The
  codec exists already at `src/cratekit/sync/held_plan.py:50-117`.

**Trade-offs.** Two ways of keeping state live side by side for some months. The first conversion of each file needs both
forms written for one release, `doctor` comparing them, and an export back for a rollback. Start with three small stores
that take no lock or read damage as empty (`genre_moves`, `backup_facts`, `owned_left`), then the pairs, once the pair
engine's pull requests are settled.

## Appendix

### A. Where each finding comes from

Each deep dive uses its own numbers. This table joins them.

| Finding | Deep dive numbers |
|---|---|
| ARCH-001 | [PAIR-1](architecture-review/sync-pair-engine.md) |
| ARCH-002 | [DATA-1](architecture-review/data-layer.md) |
| ARCH-003 | [SEC-1](architecture-review/security-reliability.md) |
| ARCH-004 | [PAIR-2 and PAIR-3](architecture-review/sync-pair-engine.md) |
| ARCH-005 | [DX-1](architecture-review/testing-dx.md), [PAIR-4](architecture-review/sync-pair-engine.md) |
| ARCH-006 | [DX-2 and DX-3](architecture-review/testing-dx.md), [PAIR-5](architecture-review/sync-pair-engine.md), [history and growth](architecture-review/history-and-growth.md) |
| ARCH-007 | [SEC-3](architecture-review/security-reliability.md) |
| ARCH-008 | [PAIR-6](architecture-review/sync-pair-engine.md) |
| ARCH-009 | [MOD-1 and MOD-2](architecture-review/modularity.md) |
| ARCH-010 | [ORCH-1](architecture-review/orchestration.md), [MOD-4](architecture-review/modularity.md) |
| ARCH-011 | [ORCH-2 and the target](architecture-review/orchestration.md) |
| ARCH-012 | [ORCH-3](architecture-review/orchestration.md), [MOD-6](architecture-review/modularity.md) |
| ARCH-013 | [API-1 and API-2](architecture-review/api-contracts.md) |
| ARCH-014 | [API-3](architecture-review/api-contracts.md) |
| ARCH-015 | [DATA-2](architecture-review/data-layer.md) |
| ARCH-016 | [DATA-3, DATA-4 and DATA-6](architecture-review/data-layer.md), [ORCH-10](architecture-review/orchestration.md), [PAIR-13](architecture-review/sync-pair-engine.md) |
| ARCH-017 | [SEC-2](architecture-review/security-reliability.md) |
| ARCH-018 | [SEC-5](architecture-review/security-reliability.md), [PAIR-8](architecture-review/sync-pair-engine.md) |
| ARCH-019 | [UI-1](architecture-review/frontends.md) |
| ARCH-020 | [UI-2](architecture-review/frontends.md) |
| ARCH-021 | [PERF-1 and PERF-7](architecture-review/scalability.md) |
| ARCH-022 | [PERF-2 and PERF-6](architecture-review/scalability.md) |
| ARCH-023 | [API-4](architecture-review/api-contracts.md), [UI-3](architecture-review/frontends.md) |
| ARCH-024 | [DX-4](architecture-review/testing-dx.md) |
| ARCH-025 | [ORCH-5 and ORCH-6](architecture-review/orchestration.md), [SEC-9](architecture-review/security-reliability.md) |
| ARCH-026 | [MOD-3 and MOD-7](architecture-review/modularity.md) |
| ARCH-027 | [MOD-5](architecture-review/modularity.md) |
| ARCH-028 | [DATA-5, DATA-7 and DATA-12](architecture-review/data-layer.md), [ORCH-9](architecture-review/orchestration.md) |
| ARCH-029 | [DATA-8 and DATA-9](architecture-review/data-layer.md) |
| ARCH-030 | [DATA-10 and DATA-13](architecture-review/data-layer.md), [PERF-5](architecture-review/scalability.md) |
| ARCH-031 | [DATA-11](architecture-review/data-layer.md) |
| ARCH-032 | [API-6 and API-7](architecture-review/api-contracts.md) |
| ARCH-033 | [API-5 and API-8](architecture-review/api-contracts.md) |
| ARCH-034 | [DX-10](architecture-review/testing-dx.md), [UI-8](architecture-review/frontends.md) |
| ARCH-035 | [UI-5](architecture-review/frontends.md), [PERF-4](architecture-review/scalability.md), [API-9](architecture-review/api-contracts.md) |
| ARCH-036 | [UI-7](architecture-review/frontends.md) |
| ARCH-037 | [PERF-3](architecture-review/scalability.md) |
| ARCH-038 | [SEC-4](architecture-review/security-reliability.md) |
| ARCH-039 | [SEC-7](architecture-review/security-reliability.md) |
| ARCH-040 | [SEC-6](architecture-review/security-reliability.md) |
| ARCH-041 | [DX-9](architecture-review/testing-dx.md), [SEC-8](architecture-review/security-reliability.md) |
| ARCH-042 | [DX-5 and DX-6](architecture-review/testing-dx.md), [history and growth](architecture-review/history-and-growth.md) |
| ARCH-043 | [DX-7 and DX-8](architecture-review/testing-dx.md) |
| ARCH-044 | [ORCH-4](architecture-review/orchestration.md), [MOD-11](architecture-review/modularity.md) |
| ARCH-045 | [ORCH-7](architecture-review/orchestration.md) |
| ARCH-046 | [ORCH-8](architecture-review/orchestration.md) |
| ARCH-047 | [PAIR-7, PAIR-9, PAIR-10 and PAIR-11](architecture-review/sync-pair-engine.md) |
| ARCH-048 | [SEC-11](architecture-review/security-reliability.md) |
| ARCH-049 | [API-10](architecture-review/api-contracts.md), [ORCH-11](architecture-review/orchestration.md) |
| ARCH-050 | [MOD-8](architecture-review/modularity.md) |
| ARCH-051 | [MOD-9](architecture-review/modularity.md) |
| ARCH-052 | [MOD-10](architecture-review/modularity.md) |
| ARCH-053 | [MOD-12](architecture-review/modularity.md) |
| ARCH-054 | [API-12](architecture-review/api-contracts.md) |
| ARCH-055 | [API-11](architecture-review/api-contracts.md) |
| ARCH-056 | [SEC-10](architecture-review/security-reliability.md) |
| ARCH-057 | [SEC-12](architecture-review/security-reliability.md) |
| ARCH-058 | [DATA-14](architecture-review/data-layer.md) |
| ARCH-059 | [PAIR-12](architecture-review/sync-pair-engine.md) |
| ARCH-060 | [PAIR-14](architecture-review/sync-pair-engine.md) |
| ARCH-061 | [DX-11](architecture-review/testing-dx.md) |
| ARCH-062 | [DX-12](architecture-review/testing-dx.md) |
| ARCH-063 | [DX-13](architecture-review/testing-dx.md) |
| ARCH-064 | [UI-4](architecture-review/frontends.md) |
| ARCH-065 | [UI-6](architecture-review/frontends.md) |
| ARCH-066 | [UI-9](architecture-review/frontends.md) |
| ARCH-067 | [UI-10](architecture-review/frontends.md) |
| ARCH-068 | [PERF-8](architecture-review/scalability.md) |

### B. Known and accepted, and left alone

These came up in the audits and are right as they are, for the reason the project already gives:

* No beat grid write, in any container, with two suites holding it.
* A library at the core and a command line on top, with no web framework and no build step for the phone page.
* pyrekordbox pinned to one exact version, since the binding is tied to rekordbox's schema.
* The downloader kept as a copy inside the tree, since its upstream is gone, behind one adapter.
* A gated write that waits for a person, and a rehearsal on a copy for what changes or removes.
* A run log in files rather than a hosted log service. This is a private tool on one Mac.
* The core package held at its present number of public names. It forces the question of where shared code belongs,
  which is the right question (ARCH-009 answers it).

### C. Not checked

* **The live system.** No rekordbox, no real library, no account and no phone was opened. Sizes of the real library and
  account come from the project's own sitting records and are marked as such.
* **macOS.** The suite ran on Linux. launchd, the keychain, the menu bar app's build and the Swift tests were read and not
  run.
* **The cost of an account call.** Counts come from the code and the sitting records, with a stand in for the account.
* **What build sessions do when a comment is hostile.** The finding rests on the code and the written protocol. No text
  was planted, and nothing was posted to GitHub.
* **The git history for old secrets.** The scan covers the tree at one commit. Turning on GitHub's scanning (ARCH-007)
  covers the history.
* **The sketch behind ADR draft 1** models one playlist and nothing around it.
* **More in each deep dive.** Every note ends with its own list of what was not checked. They are not all repeated here.

### D. How this was done

Nine domains were audited in parallel, each with its own note and its own evidence. Every Critical and High finding was
then opened again line by line by the author of this report, and eight of them were driven or measured a second time on
throwaway data. For the Medium and Low findings the cited lines were opened and most of the counts were made again with
a second script. Claims that did not hold were corrected, dropped or lowered. Where a note and this report give
different severities, the report is the later judgement. Numbers without a source next to them were measured for this
review at the commit named on the first page.

### E. What might deserve a card

Nothing was filed, and no card or thread was touched. If the owner agrees with the plan, these are ready to become cards:

* **Rows A1 to A14 of phase A**, in that order. A3 needs the owner's own hands in the settings of the repository. A7,
  A11 and A12 need a word from the owner first: A7 departs from `docs/METHOD.md`, A11 needs a number, and A12 reverses a
  recorded decision. The others can be taken as they stand.
* **Steps B1 to B12 of phase B**, one card for each numbered line, with the *Verify* line as its bar.
* **Five plain steps in the playlist sync that no ledger entry is about.** Add a track on the account, sync with the
  account side skipped, take the track off again, sync: it comes back on both sides. R-3146 names the cause in passing.
  It belongs with the new design (ARCH-004) and not with one more rule.
* **Four known entries that this review would raise from the ledger to the board.** R-2294, because a cost was found where
  the entry had none (ARCH-045). R-1119, because the app and the phone will want a Stop button (ARCH-046). R-1869,
  because the same loss still follows from other faults (ARCH-025). R-2197, before anybody relies on the second download
  adapter (ARCH-040).
