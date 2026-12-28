# API design and contracts: deep dive

Read at commit `2e6a81278`. "Driven" marks a claim I ran in a scratch folder against copies of the code. Everything else was read at
the lines cited or counted by a script. No live service, library or phone was used. Two short forms: `web/` is
`src/cratekit/swipe/web/`, and a bare Swift file name is a file in `app/Sources/CrateEngine/`.

## What is there today

One engine talks to four kinds of reader: a Swift menu bar app, a phone page, operator skills and scripts, and other copies of
itself (a night copy, a running service). It does so through these contracts.

```mermaid
flowchart LR
  subgraph engine["crate, Python, 160 verbs"]
    V["verb handler<br/>data is a plain dictionary"] --> E["cli/output.py<br/>envelope 1, five payload names"]
    P["cli/progress.py<br/>progress/1 on stderr"]
    G["cli/gates.py<br/>run record and kept gate screen"]
    S["swipe/service.py<br/>HTTP /api/v1"]
    G --> S
  end
  E -->|"JSON on stdout"| A["menu bar app<br/>hand written Swift readers"]
  G -->|"run show, run decide"| A
  P --> A
  E --> K["operator skills, scripts"]
  S -->|"JSON over loopback"| W["phone page<br/>app.js, api.js, outbox.js"]
  S -.->|"top level keys tested against"| C["web/contract.json<br/>values are prose"]
  F["app test fixtures<br/>written by real verbs"] -.->|"compared by pytest"| E
  F -.->|"read by Swift tests"| A
```

| Contract | Declared in | Version | Held by |
|---|---|---|---|
| Envelope frame, 13 required keys | `src/cratekit/cli/output.py:165-179` | `envelope: 1` (`:27`) | `tests/test_cli_contract.py`, refused by name in Swift (`app/Sources/CrateEngine/Envelope.swift:191-194`) |
| Payload `data`, five names | `src/cratekit/cli/output.py:32-85` | all at major 1 | top level keys only, in tests only |
| Causes, 333 slugs, and exit codes | `src/cratekit/core/cause.py:544-1339`, `src/cratekit/core/exit_codes.py` | none | closed when a `Cause` is built (`cause.py:1418-1425`) |
| Status glance | `src/cratekit/cli/status_glance.py:45` | 1 | a real JSON Schema, `tests/schemas/status_glance.v1.json` |
| Progress events | `src/cratekit/cli/output.py:87-92` | `progress/1` | a schema file and `tests/test_progress_json.py` |
| Gate screen and run record | `src/cratekit/cli/gates.py:578-649` | run record 1 (`:30`) | digest binding. The facts are a free mapping |
| Phone HTTP, 14 routes | `src/cratekit/swipe/service.py:280-337`, `src/cratekit/swipe/web/contract.json` | 1 | route shapes in tests |
| Acquisition adapter, account seam | `src/cratekit/acquire/adapter.py`, `src/cratekit/modules/outbound/service.py:115` | typed Python | contract suites |

I loaded the registry in a short script. All 160 verbs declare `emits` and `output_schema`: 68 say `plan`, 48 `diagnostic`, 25
`job_state`, 17 `review_set` and 2 `match`. 79 verbs are gated, with 85 gate names. The five schemas declare 2 to 4 top level keys
each, typed only as `array`, `object`, `string` or `integer`. Nothing below them is declared anywhere, so `summary`, `totals`,
`progress`, every item and every `cause.detail` is a free dictionary of its verb. Only the glance and the progress events have a
schema that reaches their nested fields, and both live in `tests/schemas`.

### Three fields traced across the languages

No type, constant or word list is generated. Only the app's test fixtures are. I renamed one key in Python in a scratch copy, three
times, and ran the tests that sit on the seams (498, 462 and 286 of them). Every one passed in this container before the rename.

| Field | Spelled by hand in | What failed | Who is never told |
|---|---|---|---|
| `counts.remove`, what a phone's Approve deletes | `src/cratekit/swipe/approve.py:66`, `:80`, `web/contract.json:217`, `web/app.js:1179`, `:1313`, `:1394`, `GateScreen.swift:121` | 6 pins of the old word in `tests/test_swipe_approve.py`, and the one test that ties the app's count to the phone's | The page. Run on the renamed reply, its own functions print "Ready to apply: 1 favourite" for a plan that also deletes 2, and stop holding back the Approve on a phone paired as never removes. The Mac still refuses that phone (`src/cratekit/swipe/approve.py:170-175`) |
| Blocker code `volume_away` | `src/cratekit/swipe/status.py:60`, `web/app.js:1048`, `web/contract.json:205`, `MenuSummary.swift:370-379`, `StatusReading.swift:515-516`, `tests/schemas/status_glance.v1.json:94` | 6 pins in `tests/test_swipe_blockers.py` | The page, the app and the published schema, whose word list no driven glance reaches. Both clients fall back to a vague line |
| Landing fact `already present` | `src/cratekit/intake/land_native.py:370`, `src/cratekit/swipe/landing.py:67`, `GateSummary.swift:66` | 6 app fixtures, 4 landing tests, 11 tests of the phone's landing | The app. The fixtures are regenerated with one command, all six hold 0 for this fact, and no Swift test names its sentence, so it would vanish quietly |

So a rename always fails something in Python, and what fails is the old spelling and not the reader. What a test does tie across
languages today: routes and top level reply keys, the app's action words, count names, step names and refusal slugs, and gate names.
What nothing ties: nested keys, status and blocker codes, and every sentence a client builds on them.

### What one added field costs

I took seven recent units because they carried a fact from Python to the app or the phone, and counted the different files in their
non merge commits: U1009 26, U1024 31, U1058 36, U1080 38, U1102 48, U1126 29 and U1187 31. The median is 31. U1080, which showed
the live blockers, is typical: 5 Python files, 3 web, 3 Swift, 6 fixtures, 2 Swift tests, 1 schema, 9 Python tests and 9 docs.
Little of that is logic. It is the same name written again in a producer, a schema, a prose contract, a reader per language, a fake,
a fixture and a test for each. Few units pay it so far: of 339 units that touched code since 2026-11-25, 35 changed Python together
with the page or the app.

## What is sound

- **Closed vocabularies for failure.** A `Cause` with an undeclared slug cannot be built (`src/cratekit/core/cause.py:1418-1425`),
  its exit code is looked up from the slug and never stored beside it (`:1428-1431`), codes are banded by tens so a script can sort
  them without a table (`src/cratekit/core/exit_codes.py:30-35`), and a cause survives process boundaries whole. A reader that meets
  a slug from another version degrades to a visible failure, never to success (`src/cratekit/core/jobs.py:295-310`,
  `src/cratekit/cli/tail.py:396-413`).
- **Required keys with null values.** `pending_human_action` and `cause` are always present (`src/cratekit/cli/output.py:7-9`), and
  Swift treats absent as malformed and null as none (`app/Sources/CrateEngine/Envelope.swift:202-204`).
- **Tolerant enums in Swift.** An outcome, attention word or wait code the app does not know is kept and said, never folded into one
  it does (`Envelope.swift:8-10`, `Glance.swift:183-192`), and an unreadable source added later is still shown
  (`Glance.swift:333-339`).
- **Approval is bound to what was shown.** The app and a phone must name the digest (`src/cratekit/cli/gates.py:1129-1132`,
  `src/cratekit/cli/verbs/runs.py:213-220`), and the phone's two Approves check it again (`src/cratekit/swipe/approve.py:168-169`,
  `src/cratekit/swipe/landing.py:243-244`). This is what keeps most findings below from being harmful.
- **Answers are idempotent.** The phone gives each answer an id and keeps it until a result for that id comes back
  (`src/cratekit/swipe/web/outbox.js:260-265`). The store answers a repeat with `already recorded` and refuses the same id with
  other content (`src/cratekit/swipe/store.py:392-409`).
- **The app follows the engine.** It reads verbs and never state files (`docs/DEVELOPING.md:408`), and it renders a gate it does not
  know from its facts (`GateScreen.swift:253-282`), so neither a new state layout nor a new gate needs an app release.
- **Fixtures come from real verbs.** 47 files are written by driving the dispatcher and compared as text
  (`tests/test_app_fixtures.py:1-21`, `:875-891`).
- **Discipline has held so far.** I compared the app fixtures key by key across six release tags. From v0.21.0 to v0.25.0 they
  gained 225 key paths and lost none.
- **The provider seams are the best contract in the code.** Frozen result types refuse illegal combinations, dispatch is exhaustive
  by enum (`src/cratekit/acquire/adapter.py:1-15`, `:213-316`, `:369-386`), and one suite drives every adapter
  (`tests/test_adapter_contract.py`). The account's Protocol is held to both its adapter and the shared fake
  (`tests/test_outbound_tidal_account.py:1286-1290`).

## Findings

### API-1. The frame is typed, the payload is not, and nothing checks it where it is made

- **Severity:** HIGH for growth. It has caused little harm so far.
- **Status:** NEW as a whole. Two symptoms are KNOWN AND OPEN, R-570 and R-571.

**Evidence**
- `src/cratekit/cli/output.py:32-79`: five payload names stand for 160 verbs and describe only their top keys. An AST pass over
  `src/cratekit` found 429 `envelope(data=...)` calls in 132 files. 114 pass a dictionary literal. The 54 literal `summary`
  dictionaries use 72 different keys. There is no `TypedDict` and no payload class.
- `src/cratekit/cli/__init__.py:77-99`: `Context.envelope` takes `data: Mapping[str, Any]` and passes it on unchecked.
  `envelope_problems` has no caller in `src` at all. `tests/cli_drive.py:23-25` says so: "Nothing in the dispatcher validates what a
  verb emitted: U51 shipped an undeclared ``outbound`` key in ``job_state/1`` with the suite green."
- The check in tests is wide and shallow. One sample invocation per verb is guaranteed (`tests/test_cli_contract.py:945-954`), and
  for `swipe.apply` it is an empty store (`:994`).
- One escape is live. `crate backup run --job` emits `ages` beside the four declared fields (`src/cratekit/backup/cli.py:546`), and
  `tests/test_backup_cli.py:1498-1500` pins the violation. The app now depends on it: with `ages` missing, a backup that succeeded
  is shown as failed (`app/Sources/CrateEngine/BackupRun.swift:209-218`). Of the two repairs R-570 allows, moving `ages` under
  `progress` would now break every installed app, and declaring it would not.
- The schemas are test files. No package data line ships them (`pyproject.toml:155-170`), so an installed copy cannot say what it
  promises, and `docs/GUIDE.md:285` sends a script's author to `tests/schemas`.

**Why it matters as the code grows.** 14 of 160 verbs have a fixture that holds their whole shape. The other 146 are held below
their top keys only by what their own tests happen to assert. Each new reader copies names out of a handler, and nothing tells the
handler's next author that anybody reads them.

**Recommended fix.** Give payloads one source, `src/cratekit/contracts/`, shipped in the wheel.
1. Write frozen dataclasses for the payloads the app reads first: `status`, `run show`, `run decide`, `sync land`, `backup run`,
   `schedule show`, `session ack`, `swipe serve`, `swipe phones` and `swipe pair`. Declaring `ages` there closes R-570.
2. Generate JSON Schema from them with the existing `scripts/dump_schemas.py` pattern, and move `tests/schemas/` into the package.
3. Let the registry's `output_schema` name the verb's own payload, and check the emitted `data` in `output.build`. In tests a
   mismatch raises. In a release it adds a warning, since a finished write must never be reported as failed over a key.
4. Add a ratchet test that lists the verbs still without a declared payload. The list may only shrink, and no new verb may join.
- **Verify:** delete one key from a declared payload and see the producer's own unit test fail.
- **Effort:** M for the ten verbs, L for the rest under the ratchet.
- **Risk of ignoring it:** every other finding here gets more expensive with each verb.

### API-2. Sentences written for a person are read back as data on the screens that approve writes

- **Severity:** HIGH. Harm today is bounded, since each failure says less and the digest still binds the plan. It is HIGH because it
  sits on the approval path, has already drifted, and grows with every gate.
- **Status:** NEW. The ledger records no client that parses prose. R-2651, closed by U1186, was one fact the window left out. R-2559
  (OPEN) is the other half: a gate with no summary is approved with its plan under a closed Details list.

**Evidence.** The rule is written down twice. `src/cratekit/cli/output.py:5-6` says rendering never lives in a field, "so a wording
change is never a schema change", and `src/cratekit/core/cause.py:1399-1401` says `detail` is never read for control flow. These
readers go against it:

| Reader | What it takes out of a sentence |
|---|---|
| `app/Sources/CrateEngine/GateSummary.swift:172-190` | yes or no for a vocals answer, out of `artist - title: location (yes: ...)`, because the item does not carry it |
| `GateSummary.swift:194-216` | the folders a track leaves and joins, by splitting `change` on `", "`, and whether its level moved, from `energy 4 to 4` |
| `GateSummary.swift:397-406` | what an apply did, by splitting one message on `"; "` and `". A restore"` |
| `app/Sources/CrateEngine/SyncPass.swift:307-312` | whether the next Sync continues this pass, by finding `crate sync land --pass-run RUN` in a line of advice |
| `app/Sources/CrateEngine/MenuSummary.swift:674-705` | the cause of a stopped night, with patterns that guess which words are internal |
| `src/cratekit/swipe/landing.py:67`, `:134`, `:140` | the counts a phone approves, by the screen's display phrases, and two decisions by `startswith("none")` and `startswith("nothing")` |
| `src/cratekit/modules/outbound/service.py:54-63` | two sentences that other modules match on, kept for R-1031 and R-1032 |

It has drifted already. On 2026-12-17 the engine gained three clauses for an energy answer: `made for it` when it creates a
playlist, `not in the tree yet: ...` when a band's playlist does not exist, and `the Peak mark taken off`
(`src/cratekit/swipe/energies.py:380-392`). No file under `app/` mentions any of them. I passed the engine's own output through a
transcription of `energyMove`, and all three were left out. For a missing playlist the engine says
`energy 4 to 5, marked set by hand, leaves House / Low, not in the tree yet: House / Med`, and the approval line reads
`medium energy, leaves House / Low`. The person approving is not told. No test failed.

The gate that removes files has no fixture from a real run. None of the 47 holds `swipe.apply.confirm`.
`app/Tests/CrateEngineTests/GateSummaryTests.swift:160-174` types its screen by hand, from before that change.
`tests/test_app_gate_summary.py:1-8` states the risk itself: "A rename on either side would leave the window silently saying less".

**Counter evidence.** The Details list shows every fact as sent. A missing `adds` count is said as not shown, never as none
(`GateSummary.swift:48-53`), and the phone's landing card shows nothing it cannot read whole
(`src/cratekit/swipe/landing.py:152-155`). Python tests pin the action words, the vocals line and the gate's counts
(`tests/test_app_gate_summary.py:37-71`, `tests/test_swipe_apply_waiting.py:108-122`).

**Why it matters as the code grows.** 4 of 85 gates have plain sentences today (`GateSummary.swift:23-34`). Each further one adds a
parser in Swift, often one in Python for the phone, and freezes English that the engine's authors believe they may improve.

**Recommended fix.**
1. Today, under a day: add a `swipe.apply.confirm` fixture from a real plan with every answer kind, and let `GateSummaryTests` read
   it.
2. Put the facts on the items in `src/cratekit/swipe/apply_cli.py:100-110`: `chosen` for a vocals answer, and `level_from`,
   `level_to`, `leaves`, `joins`, `missing` and `peak_mark` for an energy answer. Keep the sentence beside them.
3. Add `continue_run` to the refusal detail of `sync land`, and a `counts` object to the landing's screen.
4. Give `GateSpec` a typed `facts` list, kept in the screen beside `shown`. Readers use `facts`. People read `shown`. An app that
   meets an older crate falls back to today's reading for two releases.
- **Verify:** reword every sentence in `energies.said` and `warnings_of` and see no reader change.
- **Effort:** S for step 1, M for 2 and 3, M for 4.
- **Risk of ignoring it:** a person approves a destructive plan from a window that left something out.

### API-3. No part of the system can tell which build it is talking to

- **Severity:** HIGH
- **Status:** NEW. R-2358 (OPEN) records one mild case of a mixed page.

**Evidence.** The envelope names no producer version (`src/cratekit/cli/output.py:165-179`), and the running service never compares
itself with the package on disk. The app is 0.1.0, build 1, in every release (`app/Bundle/Info.plist:21-24`).
`crate swipe serve --installed` reports no version (`src/cratekit/cli/swipe_login.py:525-529`), its probe accepts any 200
(`:105-114`), and `crate doctor` has no line for the service. A second `--install` does nothing while the same plist is loaded
(`:370-374`), so the natural command after an upgrade leaves the old process running. The upgrade note says nothing of the service
(`README.md:62-63`). A sitting record shows three copies on one machine, the installed one, the night's and the service's, with the
first two reading 0.20.0 whatever commit they held (`docs/cutover.md:3488`).

| Pairing | What happens | How I know |
|---|---|---|
| Newer page, older service process | Page files are read from disk per request (`src/cratekit/swipe/service.py:560-574`) while the routes stay in memory. After an upgrade in place from v0.22.0, the page offered Peak and the process refused it with 400 `swipe-batch-invalid` | driven |
| The same, on the phone | A 400 means "never send again" (`src/cratekit/swipe/web/outbox.js:271-279`, `:291-293`), so that answer stays refused after the service is restarted. Sent again: 0 times. History lists it with the Mac's message, so a person can notice and swipe again | driven in Node on the real `outbox.js` |
| Older process, newer modules | A route imports lazily, so newer `intake.land_cli` and `cli.verbs.runs` load into the old process without an error, in all four pairs of builds I tried. A phone's Approve would then run mixed code | driven, imports only |
| Older process, library's taxonomy raised by the newer crate | `/genres` and `/approval` answer 500 | driven |
| Newer `app.js`, older cached `index.html` | The worker falls back to its cache file by file after three seconds (`web/sw.js:27-44`), so a slow reply can give this pair. Since U1187 the page then stops at `web/app.js:1592`, before any screen shows, until both files are fresh. `web/sw.js:7` still names the cache `sift-shell-22`, which U1187 did not move | driven in Node with a stub page |
| Older page, newer service, or older app, newer crate | Works. Added fields are ignored and unknown words are shown as they are | read |
| Newer app, older crate | A key added later is optional where its reader's author remembered, as for `blockers`. A required one fails the whole status with "the status glance has no ..." (`app/Sources/CrateEngine/Glance.swift:275-276`, `:432-437`), which names the key and not the old crate | read |
| Older crate, newer run record | Keys it does not know are dropped and the record is saved back without them, at the same version 1 (`src/cratekit/cli/gates.py:602-649`, `src/cratekit/cli/verbs/runs.py:213-221`) | read |

**Counter evidence.** The damage is bounded. Every library write passes a gate bound to a digest and the guarded writer, an answers
store of another schema is refused by name (`src/cratekit/swipe/store.py:248-257`), and Restart in the app cures the service rows,
all but the refused answer. The product already solved the same problem for the night's agents (U1157,
`src/cratekit/cli/schedule.py:599-612`).

**Why it matters as the code grows.** 1,725 commits landed in the last 14 days, merges aside, and eight releases were cut between
2026-11-15 and 2026-12-27. Each upgrade can open the first four rows on a machine that runs the service, and nobody is told.

**Recommended fix.** One build identity, compared in three places.
1. A `contract` fingerprint, the hash of the shipped schemas and page files, and the version. A version alone does not separate two
   checkouts.
2. The service records it at start and compares it with the package on disk, by one small build file, before it serves a page or
   starts an apply. When it differs and no apply is under way, it exits, and launchd starts it again, since `KeepAlive` is true
   (`src/cratekit/cli/swipe_login.py:173`).
3. `GET /api/v1/status`, `--installed` and `crate doctor` report it, as U1157 does for the night. The app reads it from
   `crate status` and says which side is old.
4. An answer refused for a value this Mac does not know gets its own code, and the phone keeps it. Only a malformed batch is parked.
   Under a day.
5. Compute the shell cache name from the files' hashes, so nobody has to remember to move it.
- **Verify:** the scratch drive above, kept as a test: start the last tag's service, replace the package, and expect a restart and
  an accepted answer.
- **Effort:** S for 4 and 5, M for the rest.
- **Risk of ignoring it:** answers lost and approvals run by mixed code, more often with each release.

### API-4. One list of answer kinds is written out in eight places, and one copy fell behind

- **Severity:** MEDIUM
- **Status:** NEW consequence. R-2475 (OPEN) noticed the two counts and judged that no count is wrong.

**Evidence.** `src/cratekit/swipe/auto_apply.py:115-120` lists five kinds a person's apply settles, energy among them.
`src/cratekit/swipe/status.py:84-87`, the copy the status is read from, lists four. Its `_COUNTS` (`:115-119`) also leaves out
vocals and energy, so a last apply of those kinds is reported with no count. Driven: with one genre, vocals or dislike answer
waiting, `status.facts` says `needs_person`. With one energy answer waiting it says `waiting {}` and `reason none`. The page stops
there (`src/cratekit/swipe/web/app.js:1436`), so the phone offers no Approve, and the menu bar shows nothing. The answer does apply
when another kind waits beside it, or when a person applies at the Mac. The GUIDE promises the app's review and the phone's offer
for an energy answer (`docs/GUIDE.md:756-757`, `:4364-4366`). A test pins this copy's neighbours to the engine's and not this one
(`tests/test_swipe_status.py:177-184`).

The same facts are spelled in `src/cratekit/swipe/approve.py:66`, `web/contract.json:217`, `web/app.js:1311-1318`,
`GateScreen.swift:120-126` and `GateSummary.swift:98-127`, which makes eight, and once more in the browser fake. UI-3 counts every
such list, fourteen in all. The sentence for one wait, rekordbox left open, is written six times in three languages
(`src/cratekit/swipe/auto_apply.py:96`, `src/cratekit/swipe/landing.py:88`, `web/app.js:1029`, `:1046`, `MenuSummary.swift:374`,
`StatusReading.swift:511`). Some of that is right, since a menu and a phone speak differently, but they disagree too: after too many
codes the service says to wait ten minutes (`src/cratekit/swipe/service.py:346`) and the page says a minute (`web/app.js:117`).

**Why it matters as the code grows.** A sixth kind needs eight edits in four languages. Tests hold the two Swift lists and
`approve.py` to the engine, and nothing holds the others. Energy was the fifth kind, and this is what happened.

**Recommended fix.** One table beside `Kind` in `src/cratekit/swipe/answers.py`: for each kind, who applies it, its count's key and
its applied key. Derive `_COUNTED`, `_COUNTS`, `COUNTS` and `APPLIED_KINDS` from it, and generate the page's and the app's lists
from the contract package (API-1). `answers.py` is light, so `status.py` can read it without loading the engine, which is why it
keeps copies today (`src/cratekit/swipe/status.py:88-90`). First step, under an hour: add energy to `_COUNTED` and pin it to the
engine's set, as the test does for its neighbours.
- **Verify:** the scratch drive, kept as a test: one waiting answer of each kind gives the same reason.
- **Effort:** S for the repair, M for the table.
- **Risk of ignoring it:** the next kind is forgotten somewhere else.

### API-5. The checks between languages run where the change is not

- **Severity:** MEDIUM
- **Status:** partly KNOWN AND ACCEPTED (R-115 and the header of `.github/workflows/ci.yml:3-18`, CI does not run the suite), partly
  KNOWN AND OPEN (R-2246, the browser scenarios run in no gate). The drift of the fake is NEW.

**Evidence**
- The agreement is held by Python tests that read Swift and JavaScript with regular expressions
  (`tests/test_app_never_applies.py:41-48`, `tests/test_app_sync_words.py:26-31`, `tests/test_swipe_web.py:80-106`). A pull request
  runs none of them. The Swift job runs only for `app/**` and one test file (`.github/workflows/app.yml:15-25`). The first automatic
  run that can fail for a Python rename is the nightly one on `main` (`.github/workflows/macos-battery.yml:24`).
- The phone contract is checked at its top level only (`tests/test_swipe_service.py:599-606`). The two Approve routes are only seen
  refused there (`:587-598`), their replies being driven in suites of their own. `contract.json` holds prose as values
  (`web/contract.json:199-206`), so no tool can check a type from it.
- The page's behaviour is held by 4,528 lines of browser scenarios against a Mac written by hand. That fake is behind the service:
  its default status has no `applying` and no `blockers`, and its default counts have no `energy`
  (`tests/browser/swipe_app.cjs:99-101`).
- Whole envelopes are compared where a reader needs a few keys. `doctor.json` serves the Swift tests as a sample envelope only
  (`app/Tests/CrateEngineTests/CrateRunnerTests.swift:83-90`), and 15 commits have had to change it since it was made on 2026-11-25.

**Why it matters as the code grows.** The nightly run sees a day's merges at once, so the one at fault gets harder to find.

**Recommended fix.** Keep the accepted rule that CI does not run the suite, and add a short job of tests that need no Mac: the
contract tests by name, and `node --test` over `api.js` and `outbox.js`. Let the real service write the fake's replies as fixtures,
as the verbs do for the app. Add `src/cratekit/cli/**` and `src/cratekit/swipe/**` to the Swift job's paths.
- **Verify:** the three renames above fail the pull request.
- **Effort:** M.
- **Risk of ignoring it:** a broken pairing is found a day later, on `main`, by somebody else.

### API-6. A phone's write is one held request, and its outcome lives in memory

- **Severity:** MEDIUM
- **Status:** KNOWN AND OPEN, R-2391 and R-2502, both ledger only. U1187 repeated the design for landings.

**Evidence.** `POST /approve` and `POST /land` run the whole write inside the request (`src/cratekit/swipe/approve.py:135-136`,
`src/cratekit/swipe/landing.py:210-211`), and a swipe Approve rehearses on a copy first. For scale, two field passes spent 82.5 and
85.6 seconds on a landing's rehearsal and 21.1 and 18.5 on its write (`docs/cutover.md:4311`, `:4355`). The page sets no time limit
(`src/cratekit/swipe/web/api.js:78-81`), and when the connection drops it says `Not approved: The Mac did not answer`
(`src/cratekit/swipe/web/app.js:1484`, `:1577`) while the Mac goes on writing. Who applied which digest is kept in two dictionaries
(`src/cratekit/swipe/service.py:274-276`), so after a restart the same phone is told that the plan changed or that nothing waits.

| Request repeated after a lost reply | Result |
|---|---|
| `POST /answers` | safe, by the answer's id |
| `POST /approve`, `POST /land` | nothing is written twice, by the digest. The words are wrong. An automatic Approve whose reply was lost is sent once more when the page reopens (`web/app.js:1366-1384`) |
| `POST /pair` | the code is spent before the reply (`src/cratekit/swipe/phones.py:176-184`), so a new code is needed and a paired phone nobody holds is left behind |
| `GET /deal` | see API-11 |

**Why it matters as the code grows.** The dangerous half is done well, since nothing is applied twice. The cost grows with the
library, because the rehearsal copies and replays it, and with each further approval moved to the phone.

**Recommended fix.** Answer 202 with the run's id once the gate is answered, and add `GET /api/v1/runs/{run_id}` giving `running`,
`applied`, `partly applied` or `refused` with its cause. Store the digest and the phone beside the run, as an additive column
(`src/cratekit/swipe/store.py:241-243` already adds those). The page follows the run and never says "not approved" for silence.
- **Verify:** drop the connection in the middle of an Approve, restart the service, and see the page say applied.
- **Effort:** M.
- **Risk of ignoring it:** a person is told no when the answer was yes, and acts on it.

### API-7. The HTTP error model throws away what the cause already knows

- **Severity:** MEDIUM
- **Status:** NEW. R-2554 (OPEN) covers one instance, a wait with no code of its own.

**Evidence.** Two slugs map to 404 and 400, and every other refusal becomes 503 (`src/cratekit/swipe/service.py:299-303`), so a
store this build can never read looks the same as a busy one. A plain exception becomes 500 with one fixed sentence (`:304-306`).
`_error` keeps the slug and the message and drops `retryable`, the remedy and the steps (`:150-151`), though every `Cause` has them
(`src/cratekit/core/cause.py:1452-1462`). No reply carries `Retry-After`, the 429 included
(`src/cratekit/swipe/service.py:344-346`). `reason` and `applied_by` sit beside `error` and not inside it
(`src/cratekit/swipe/service.py:508-509`, `:516-517`), which the contract's error shape leaves out
(`src/cratekit/swipe/web/contract.json:6-12`) and only a route's prose note mentions. A run that applied part of its plan is
answered 409 `approval-waits` (`src/cratekit/swipe/service.py:512-517`), and the page prints it as "Not approved".

The client therefore guesses. After any failure but a 400 or a 401 it sends the same answers again every 5 seconds for as long as
the page is open (`src/cratekit/swipe/web/outbox.js:33`, `:260-283`). In Swift, `retryable` is decoded and never used
(`app/Sources/CrateEngine/Envelope.swift:98` is its only reader).

**Why it matters as the code grows.** Each new route adds its own refusals, sibling keys and special case in the page.

**Recommended fix.** Send `{code, message, retryable, remedy, steps}` in `error`. All are additive. Choose the status from the exit
code's band, which `core/exit_codes.py` already names: library and upstream 503 with `Retry-After`, gate 409, installation 500 with
its slug. Double the page's wait up to five minutes and stop it when `retryable` is false. Give a partly applied run its own code.
- **Verify:** a table test over the bands, and one Node test for the waits.
- **Effort:** S to M.
- **Risk of ignoring it:** small today, and hard to change once more clients depend on 503 meaning anything.

### API-8. Compatibility is a habit and not a rule

- **Severity:** MEDIUM
- **Status:** NEW

**Evidence.** The habit is good and measured above. The rule is spread over one comment in `src/cratekit/cli/status_glance.py:44`, a
note in its schema and about fifteen notes that "the version stays 1" in `web/CONTRACT.md`. A search of `docs/DEVELOPING.md`,
`docs/METHOD.md`, `CONCEPTS.md` and `docs/GUIDE.md` found no statement of what may change without a new major.
`tests/test_cli_contract.py:391-397` fails when a payload's top keys change without a bump, and says nothing of anything below them.
The release skill counts as breaking a change that "breaks an existing library or config" (`.claude/skills/release/SKILL.md:55-59`),
and names no contract. Two slugs have been removed with no list of retired ones (`vocal-scoring-unavailable`, `verb-retired`), while
exit codes have such a list, empty so far (`src/cratekit/core/exit_codes.py:301`).

**Why it matters as the code grows.** Every contract in the first table is still at version 1, so no reader has met a 2 outside a
test.

**Recommended fix.** One page, `docs/contracts.md`: adding a key or a word is free, removing, renaming or retyping one needs a new
major and both majors served for two releases. Then a script, `scripts/contract_compat.py`, that compares the shipped schemas, the
fixtures' key paths, the slugs and `contract.json` with the last tag. It can run in CI's `scan` job, which has full history and
needs no install (`.github/workflows/ci.yml:39-53`). Over the last four releases the key check would have passed and the slug check
would have named one removal, so it starts almost green.
- **Verify:** remove one key from a fixture on a branch and see the check name it.
- **Effort:** S to M.
- **Risk of ignoring it:** the first break is found on a phone.

### API-9. Replies grow with the library

- **Severity:** MEDIUM at ten times the data, LOW today
- **Status:** the parse of every kept gate screen on such a scan is KNOWN AND OPEN (R-2081). The rest is NEW.

**Evidence**
- `GET /playlists` sends the whole tree with every member's row id (`src/cratekit/swipe/deal_cli.py:106-129`), uncompressed
  (`src/cratekit/swipe/service.py:606-615`), and copies the database twice for one reply (`deal_cli.py:134`, `:180`). On synthetic
  trees with two to three playlists per track I measured 0.6 to 0.8 MB at 20,000 tracks, 2.8 to 4.1 MB at 100,000 and 5.5 to 8.1 MB
  at 200,000. The members are all but 0.3 MB of it. The page keeps the tree in local storage, which browsers commonly cap at about 5
  MB, and a failed write is silent (`app.js:699-701`), so filtering offline would stop with no word.
- `GET /deal` reads every answer ever recorded, inside the write lock (`src/cratekit/swipe/store.py:755-758`).
- `GET /landing` loads every run record in the folder for a phone that may land (`src/cratekit/cli/swipe_serve.py:47-67`), the page
  asks at each status read, and run records are never pruned (`src/cratekit/cli/gates.py:1139`).
- Four verbs take `--limit` and only `review list` has a cursor (`src/cratekit/cli/review.py:198-208`), so no other listing can be
  read a page at a time. A gate's plan is unbounded by decision (`src/cratekit/cli/gates.py:764-766`), and that one is right, since
  a cut list would be approved unseen.

**Why it matters as the code grows.** Each is linear in the library or its history, and no swipe, run or gate suite measures one.

**Recommended fix.** Send the tree without members, and members per playlist on request, with a tag so an unchanged tree costs
nothing. Fold answers into a standing table. Keep an index of runs that wait. Give the listing verbs one shared `--limit` and
`--after` in `cli/output.py` with a `next` key.
- **Verify:** a test that builds a library of 200,000 rows and holds each phone reply under one megabyte.
- **Effort:** M.
- **Risk of ignoring it:** slow and silent failures on large libraries only.

### API-10. A run record is read, changed and saved with no lock

- **Severity:** LOW
- **Status:** NEW

**Evidence.** `src/cratekit/cli/verbs/runs.py:194-221` loads, records and saves. `save` is atomic and takes no lock
(`src/cratekit/cli/gates.py:674-683`), and `record` replaces an earlier answer (`:1133`). The app, a phone and a terminal can all
answer one run. The library is safe, since the writer holds a file lock (`src/cratekit/core/rb_writer.py:1116`) and the digest
binds. What can be lost is the record of who answered, and keys a newer copy wrote (API-3).

**Why it matters as the code grows.** Each new place that may approve, as the phone in U1187, is one more writer.

**Recommended fix.** Hold `config.flock_exclusive` (`src/cratekit/core/config.py:1145`) across the three steps, refuse a second
answer that differs, and carry unknown keys through `from_json`.
- **Verify:** two processes answer one run at once, and the second is refused.
- **Effort:** S.
- **Risk of ignoring it:** a wrong name on an approval.

### API-11. Reading the deal changes the server

- **Severity:** LOW
- **Status:** KNOWN AND OPEN in part, R-2249.

**Evidence.** `GET /api/v1/deal` deletes and inserts rows before it replies (`src/cratekit/swipe/store.py:755-768`,
`src/cratekit/swipe/service.py:368-401`). A lost reply hides those tracks from that phone for 14 days by default.

**Why it matters as the code grows.** Anything that repeats a GET, a cache, a retry or a preload, would deal again.

**Recommended fix.** Take a deal id from the page and give the same tracks for the same id.
- **Verify:** ask twice with one id and get the same tracks.
- **Effort:** S.
- **Risk of ignoring it:** a few tracks come round late.

### API-12. Two registries of causes, one read by nobody

- **Severity:** LOW
- **Status:** NEW as a cost. The module says it itself.

**Evidence.** `src/cratekit/cli/exit_codes.py:76-523` reserves 35 causes with codes and remedies, and `:11-12` says "Nothing in
``src/`` reads this table yet". `REASONS` holds 333, and `tests/test_reserved_causes.py` holds the two equal.

**Why it matters as the code grows.** 39 slugs were added since 2026-12-01, each a choice of which list to extend.

**Recommended fix.** Move each reservation's remedy into `REASONS` as the slug's default. 628 of the 797 `refuse` calls in `src`
write their steps or remedy by hand.
- **Verify:** the table is gone and `tests/test_reserved_causes.py` reads `REASONS`.
- **Effort:** S.
- **Risk of ignoring it:** a new author fills in the wrong one.

### The target, and the order to reach it

```mermaid
flowchart LR
  T["src/cratekit/contracts/<br/>payloads, gate facts, phone routes,<br/>answer kinds, codes"] --> J["JSON Schema<br/>shipped in the wheel"]
  J --> SW["Swift types and word lists<br/>generated, checked in"]
  J --> JS["page constants and reply shapes<br/>generated, checked in"]
  J --> FX["fixtures and the phone's fake"]
  J --> CP["compatibility check<br/>against the last tag"]
  T --> RT["check at output.build<br/>and at the service's reply"]
```

1. This week, each under a day: the energy repair (API-4), keeping an answer whose value the Mac does not know and a computed cache
   name (API-3, steps 4 and 5), the real fixture for the swipe gate (API-2, step 1).
2. Next: the policy page and the check against the last tag (API-8), then the build identity (API-3). These two protect the rest.
3. Then `src/cratekit/contracts/` with the ten payloads and the phone's routes (API-1), typed gate facts (API-2), and a generator
   that writes one Swift file and one JavaScript file. A test fails when the generated text is not what is committed, as the
   fixtures do today. No framework is needed, and the page keeps having no build step.
4. The ratchet carries the other 150 verbs as they are touched.

After step 3 an added field is one line in one Python file, two regenerated files, and the readers that show it.

## What breaks first at scale

1. **An upgrade under a running service** (API-3). The window opens with every release already.
2. **The approval sentences** (API-2). The fifth gate the app explains, or the next clause the engine adds.
3. **The next answer kind or status code** (API-4), forgotten in one of eight lists.
4. **The author's time** (API-1). 31 files for one field, with most features now shown on three screens.
5. **The held request** (API-6), when a rehearsal passes the time a phone stays awake.
6. **The playlists reply** (API-9), somewhere past 100,000 tracks, when the kept copy no longer fits.

## Not checked

- No real browser, iPhone or macOS app was run. The mixed page was driven in Node with a stub page, and the service with plain
  requests.
- The upgrade was emulated by replacing the package files under a running process. A pipx upgrade was not run, and an Approve or a
  landing carried out by mixed code was not driven.
- `GET /landing` during an unattended rehearsal in the same process was read and not driven. The rehearsal moves the state folder
  for the whole process (`src/cratekit/intake/rehearsal.py:276-301`), so the phone could be told for a moment that no landing waits.
  R-2294 (OPEN) records the mechanism, from before that route existed.
- The operator skills were counted and not read for correctness. They name 60 payload paths by hand and a test holds some of them
  (`tests/test_crate_sync_skill.py:148-171`).
- Sizes in API-9 come from synthetic trees, not a real library.
