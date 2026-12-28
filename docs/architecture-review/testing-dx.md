# Testing strategy, CI, developer experience, process and documentation: deep dive

Commit read: `2e6a81278f50d96cbfc9ad34b21ce3b0594d7d41`, 2026-12-28. Paths are from the repository root.
"The window" is 2026-11-28 to 2026-12-28 unless a line says otherwise. "This run" is the one whole suite run made for this review, at this commit, on a four core Linux container with 15 GB of memory. Every number says how it was measured.

## What is there today

```mermaid
flowchart LR
  B["Builder's container"] -->|"whole suite, 2 to 4 times a unit"| V["Verdict in an ignored folder"]
  V -->|"typed by hand into docs/restart"| PR["Pull request"]
  PR -->|"ci.yml: scan, ruff, two installs, about a minute"| M["main"]
  PR -.->|"main moved: merge it in and run the suite again"| B
  M -->|"once a night: macos-battery.yml, whole suite"| N["Nightly verdict, blocks nothing"]
  M -->|"the same job"| R["Release"]
```

**The suite.** 787 Python files and 403,293 lines under `tests/`, against 273,000 lines of source. I classified all 19,750 test functions with a static script that follows each test through its helpers and fixtures. The first rule that matches wins. A guard reads this repository's own source, docs, skills or workflows as text or as a syntax tree. A whole verb test reaches `cratekit.cli.run`. A process test starts a program. The rest call functions directly. I read 52 random tests by hand and one was in the wrong class. Cases and seconds are from this run.

| Class | Functions | Cases | Share | Seconds | Share | Mean |
|---|---|---|---|---|---|---|
| Direct call (1,007 of the functions open a database) | 10,190 | 19,168 | 56% | 794 | 9% | 41 ms |
| Whole verb, in process | 7,611 | 10,895 | 32% | 7,128 | 81% | 654 ms |
| Starts a process (870 of 1,128 only ask ffmpeg for a small audio file) | 1,128 | 2,174 | 6% | 440 | 5% | 202 ms |
| Guard over source, docs, skills or workflows | 821 | 1,733 | 5% | 475 | 5% | 274 ms |

This run: 33,976 cases, 38.0 minutes of wall time, 8,837 seconds of summed test time, 28 failures, all of them the machine's (listed in DX-2).

**The gates.** A pull request runs the repository scan, ruff, a slim install and a cold install (`.github/workflows/ci.yml:3-18`). The suite runs in the author's container, read against the failures of the base commit (`scripts/cloud_battery.py:498` and `:609`), and once a night on macOS against `main` (`.github/workflows/macos-battery.yml:21-29`). `main` has no protection and no ruleset (`gh api`).

**The process.** One unit per pull request. 426 merges reached `main` in the window, 321 of them with source changes. Before the first edit a cloud builder reads `CLAUDE.md` (2,313 words), `docs/METHOD.md` (5,923) and the `cloud-unit` skill (3,709), counted with `wc -w`. `docs/GUIDE.md` is 81,470 words, `docs/cutover.md` 156,939, `CONCEPTS.md` 15,967.

**Where the lines go.** Of all lines changed in the window (3,376 commits that are not merges): mutation tables 52%, tests 17%, source 13%, ledger 11%, restart records 2%, the guide 1%. 55% of the commits touch no code, test, script or workflow. A median unit has 19 files: 5 of source with 214 lines, 2 of tests with 366 lines, 3 of mutation tables with 1,652 lines. Over the window 1.5 lines of tests were added for each line of source.

## What is sound

1. **No test can touch the real machine.** 19 autouse fixtures (`tests/conftest.py:68-626`) redirect every state root and refuse the keychain, the providers, rclone, launchd and the process table. The file says why they are not opt in (`:3-8`). This is what makes `-n auto` safe. Keep it as it is.
2. **Fakes, not mocks.** 403,000 lines of tests name `unittest.mock` 9 times. Tests drive real code against fakes that answer like the service. `tests/cli_drive.py:20-32` checks every envelope a driven verb emits against its declared schema, which nothing in the product does. Whole verb tests are the right tool for gates, envelopes and resumes. DX-1 is about using them for decision tables.
3. **Guards that hold the architecture.** Import direction with every allowance empty (`tests/test_import_rules.py:896`), no copied block of six lines (`tests/test_duplication.py:223`), two suites that forbid a beat grid write, the rehearsal coverage guard, the reserved cause table. They cost 5% of the seconds and they stop classes of defect.
4. **The guide cannot name a verb, flag or setting that does not exist** (`tests/test_docs_current.py:251-275`). Few projects have this.
5. **The Linux comparison is well made.** `scripts/cloud_battery.py` compares whole test ids, refuses another host, another rclone or a shallow clone, and records the tree it ran on (`:609-660`, `:718-747`). It is most of what a required check needs.
6. **Mutation testing with a memory.** `scripts/mutate.py` runs a null control (`:308`), refuses a red baseline (`:883`) and caps its table (`:30`). `scripts/killset.py` replays recorded kills across a refactor. That is the proof that makes the split asked for in DX-1 safe. Keep the tool and change its storage (DX-6).
7. **Pins per module instead of totals.** U125 and U296 ended a real merge hotspot. In 747 replayed merges, all pin files together conflicted about 12 times.
8. **Small, quick units, until last week.** Before 2026-12-22 a unit took a median 1.6 hours from first commit to merge (204 units). DX-3 says what changed.
9. **A nightly that names what is new.** Since U1175 (2026-12-22) its line lists the failing ids new and gone since the night before. The six nights since then are green.
10. **A recorded reason for almost everything.** About 3,160 residuals and 262 solution files, searchable. They made this review possible.

## Findings

### DX-1. The pair planner's rules can only be tested by driving the whole verb, and those tests nearly doubled the suite in four days

- **Severity:** HIGH
- **Status:** NEW. The speed of the suite in general is R-2068 (`docs/ledger/R-2021-R-2281.md:930`, open), which offers other levers. R-1907 (`docs/ledger/R-1793-R-2020.md`) says sync's longest functions need simplifying, ledger only.
- **Evidence.** The last six scheduled nights, same runner type, read from each run's junit report:

| Night | Cases | Pytest wall time | Summed test time | `tests/test_sync_pair*` cases | Their time | Their share |
|---|---|---|---|---|---|---|
| 12-23 | 30,852 | 29.5 min | 5,078 s | 1,025 | 423 s | 8% |
| 12-24 | 31,758 | 38.3 min | 6,600 s | 1,620 | 1,248 s | 19% |
| 12-25 | 32,558 | 44.9 min | 7,826 s | 2,412 | 2,694 s | 34% |
| 12-26 | 33,185 | 50.5 min | 8,822 s | 3,023 | 3,577 s | 41% |
| 12-27 | 33,565 | 56.6 min | 9,888 s | 3,403 | 4,673 s | 47% |
| 12-28, this commit | 34,135 | 67.4 min | 11,817 s | 3,838 | 6,017 s | 51% |

  - 83% of the added seconds are pair tests. The 29,667 tests present on every night took 4,739 s on the first, 5,262 s on 12-27 and 5,764 s on 12-28, so the runner explains little of the whole and about half of the last step.
  - This run, on Linux: 3,838 pair cases are 11% of the cases and 52% of the seconds (4,582 of 8,837).
  - `plan_pair` (`src/cratekit/sync/pair_plan.py:46-1302`) fetches facts and decides in one function. It was 658 lines on 2026-12-22 and is 1,257 now. It has one caller (`src/cratekit/sync/pair_screen.py:190`) and no test calls it by name.
  - So a rule is tested through the verb. One sync in a test is up to five runs of the command line (`tests/test_sync_pair.py:191-203`), and one rule can be 24 cases of three syncs each (`tests/test_sync_pair_order_since.py:59-73`).
  - I timed 40 random pair cases with a small plugin. A case ran the command line 20.5 times and called `plan_pair` 5.2 times at 4.8 ms each. **The planner was 1.7% of the time.** Hashing the write code for the rehearsal rule was 25% (`src/cratekit/intake/rehearsal_rule.py:102`, 14 calls a case, about 256 files read at each), durable writes 19%, building the parser of all 160 verbs 15%, opening databases 14%.
  - The contrast is in the same package. `merge` (`src/cratekit/sync/pair_merge.py:418`) is pure, and `tests/test_sync_pair_merge.py` holds 57 cases in 0.27 s on the 12-27 nightly, 5 ms each.
  - Nothing holds the time. "A new slow test is a finding" (`docs/METHOD.md:249`) is prose, and `tests/test_suite_distribution.py` pins only two pytest options.
  - The work did not converge. Since 2026-12-22, 62 units touched the engine, 59 of them to close a residual, and they filed 180 new ones (counted from the residual files each unit added). On 12-27 the owner decided that rare findings about song order stay in the ledger (U1216, `docs/METHOD.md:104`). That slows the intake and leaves the shape as it is.
- **Why it matters as the code grows.** The nightly job stops at 90 minutes (`.github/workflows/macos-battery.yml:37`), and the release uses the same job as its proof (`:26-29`). The job took 58.6 minutes on 12-27 and 70.3 on 12-28, and the suite grew by 7.6 minutes a night over these five nights. At that pace the limit is about three nights away. Every unit on any feature runs the whole suite two to four times (a median of 3 commits named in 217 battery records), so one engine's tests tax every change.
- **Recommended fix.**
  1. This week, S: read the rehearsal fingerprint once per test session, in a fixture beside `_rehearsal_proven` (`tests/conftest.py:436`), except for tests that change it. I tried it with a scratch plugin. The same 40 pair cases passed with 31% less processor time (35.4 to 24.5 s, two rounds each way), and 110 random cases of other whole verb tests passed with 11% less. That is about a sixth of the whole suite for a few lines. Then offer the owner the two levers R-2068 already names, no `fsync` in tests and one verb's parser at a time.
  2. This week, S: split the macOS job into parts by file, weighted by the last junit report, or raise its limit while that is built.
  3. Split `plan_pair` in two: a reader that returns one frozen `PairFacts`, and `decide_pair(facts) -> PairPlan` with no reader, database or account. Only about 28 of its lines touch either (`:52`, `:92`, `:187`, `:293`, `:466`, `:1005`, `:1125` and `:1274` are examples). Move those up first and change no rule.
  4. Move the rules' tests to tables on `decide_pair`. Then add generated sequences of edits checked against a few invariants: no track lost, both sides equal after a sync, a second sync writes nothing. Thousands of cases then cost seconds, and the generator finds the interactions that units find one at a time today.
  5. Keep whole verb tests for what only they prove: gates, resume, stops, a failed write. About ten a path.
  6. A ratchet in code: a check reads the junit report and holds a budget of seconds per test file, today's numbers as the ceiling, falling only.
  - Verify with `scripts/killset.py`: every recorded kill of the pair suites still dies, and the pair files take under 500 s in all.
- **Effort:** steps 1 and 2 S, steps 3 to 6 L.
- **Risk of ignoring it:** no nightly verdict and no release within days, a battery of an hour or more per run within weeks, and a planner nobody can change with confidence.

### DX-2. No gate runs the suite, and `main` was red behind green checks at least five times in the window

- **Severity:** HIGH
- **Status:** KNOWN AND ACCEPTED (R-115, `docs/ledger/R-0068-R-0156.md:2781-2868`, and `docs/METHOD.md:259`), one part KNOWN AND OPEN (R-2489, `docs/ledger/R-2282-R-2602.md:3060`). Most of the recorded reasons have expired, so I raise it again.
- **Evidence.**
  - "CI is not the merge gate and does not run the suite" (`docs/METHOD.md:259`). No check is required by GitHub either.
  - The proof of a merge is a sentence the author types into the unit's record. The files behind it are ignored by git (`.gitignore:62`).
  - The baseline excuses whatever is red on `main`. `cmd_baseline` writes every failing id (`scripts/cloud_battery.py:521`) and calls them "machine bound" (`:529`), and `cmd_compare` subtracts them (`:644`). No tracked file says which ids really are the machine's.
  - Five windows of a red `main`, each behind ten green checks on the pull request's head (read with `gh api`), about 14 hours in all. It is a lower bound, since I read them from records:

| Merged | What broke | Red until | Units merged meanwhile |
|---|---|---|---|
| #1227 and #1228, 12-01 15:05Z | 8 skill tests | 16:10Z, by a whole unit (`docs/restart/u1019.md:3`) | 6 |
| #1283, 12-01 20:18Z | 3 skill tests | 21:00Z, and a second unit (`docs/restart/u1034.md:3`) | 3 |
| U1052, 12-02 15:33Z | 1 pin, excused by its own baseline (R-2489) | 18:33Z, and a unit to explain it (`docs/restart/u1055.md`) | 0 |
| #1631, 12-19 10:11Z, one file | 3 skill tests | 14:25Z | 2 |
| U1178, 12-22 16:52Z | 1 behaviour test (`docs/restart/u1173.md`) | 21:45Z | 13 |

  - In the fourth window a unit recorded "0 newly failing, 179 the machine's" (`docs/restart/u1160.md:35`). Three of the 179 were broken tests of `main`, as the next record shows, back at 176 (`docs/restart/u1159.md:14`). The tool did what it was built to do, and nobody was told that `main` was red.
  - 23 of 321 source units merged without the latest `main`. In 14 of them (4%) `main` had moved under `src`, `tests`, `scripts` or `pyproject.toml`, so no battery ran the merged tree.
  - The nightly is a late second line. It was red on all 20 scheduled runs from 12-03 to 12-22 for four constant causes, "so nobody read its colour" (`docs/restart/u1175.md:1`), and at least four real failures hid behind them. It is set for 06:37Z, and GitHub started it 7 to 11 hours late on each of the last seven days.
- **Do the old reasons still hold?** R-115 refused a suite check because it could never be green on Linux, because deselecting hides a test, and because a job that skips a proof reads as one that ran it. Today 28 of 33,976 cases fail on Linux, in six files, and each for a machine reason: no `hdiutil` (12), no read only system volume (4), no `chflags` (2), macOS file names and Trash (5), pool sizes measured for another machine (4), a container's process table (1). A tracked list that is strict both ways runs every test and deselects none, and a listed test that starts to pass fails the check. That answers all three.
- **Why it matters as the code grows.** With two builders a red `main` costs a unit. With more it stops all of them at once, and each looks for the fault in its own branch first.
- **Recommended fix.**
  1. Track the list, `tests/known_failures/linux.txt`, each id with its cause. `compare` reads that file instead of a baseline measured on the spot.
  2. A `suite.yml` on `pull_request` only, with full history, split by file. From this run's times four parts of four cores would take 9.2 minutes for the slowest, and about 11 with setup. The last seven days had a median of 49 pull request runs a day, so about 36 runner hours a day. As far as I know GitHub's standard Linux runners have four cores and are free for public repositories (not verified here). After DX-1 two parts are enough.
  3. Report only for a week. Then make it required, with branches up to date. Let the residual numbering and the release commit through as named exceptions (346 and 6 direct commits in the window).
  4. Drop the baseline run from the `cloud-unit` skill, since the check proves the base. That gives one full run back to every unit.
  - Verify by replaying the five merges above on scratch branches and seeing five red results.
- **Effort:** M.
- **Risk of ignoring it:** every new builder raises the number of red windows and the cost of each one.

### DX-3. Landing is a queue of one, and one landing went from 12 minutes to an hour and a half

- **Severity:** HIGH
- **Status:** NEW as a whole. Its steps are decided one by one (U158, U196, `docs/METHOD.md:278-340`). U124, U125 and U296 already removed the worst shared files.
- **Evidence.** Read from the commit dates of all 321 source units:

| | Before 12-22 (204 units) | Since 12-24 (52 units) |
|---|---|---|
| Last merge of `main` to landing, median | 0.2 hours | 1.5 hours |
| Last edit of source or tests to landing, median | 0.7 hours | 6.7 hours |
| First commit to landing, median | 1.6 hours | 17.4 hours |

  - All 50 landings since 12-24 that merged `main` in did so only after the landing before them. Pair units came out one at a time, a median 1.75 hours apart, by day and by night. That is about 14 a day, however many builders work.
  - One example: R-3099 had its battery and table recorded on 12-26 at 06:58Z. It then merged `main` six more times, with one more fix between, and landed on 12-27 at 17:23Z.
  - The cause is one line of the skill, "only if main moved; then step 7 again in full" (`.claude/skills/cloud-unit/SKILL.md:290`), times a suite of 38 minutes, times one function that every unit edits. 20 pull requests are open, every one of them edits `src/cratekit/sync/pair_plan.py`, and the oldest is from 12-26. At this pace they need about 35 hours.
  - The landing itself is a page of about ten commands typed by hand (`.claude/skills/cloud-unit/SKILL.md:285-360`). Nothing refuses a merge that skipped one (the 23 merges of DX-2). `scripts/release.py:394-406` already refuses to cut without a battery verdict for its own commit, so the pattern exists.
  - What makes two branches collide, from 747 merges of `main` into unit branches replayed with `git merge-tree`, 177 of them (24%) in conflict:

| File | Merges in conflict | Why |
|---|---|---|
| `docs/GUIDE.md` | 57 | The same recipe on both sides (DX-5) |
| `src/cratekit/sync/pair_plan.py` | 39 | One function that every pair unit edits (DX-1) |
| `docs/residual-findings.md` | 25 | A list with one insertion point |
| The solution file on the two sided snapshot | 21 | The same rules in prose |
| `src/cratekit/sync/pair_write.py`, `pair_stopped.py` | 18 and 11 | The same engine |
| `CONCEPTS.md` | 11 | One glossary |
| All pin files together | about 12 | Fixed by U125 and U296 |

- **Why it matters as the code grows.** More builders do not make a queue of one faster. Each adds a merge of `main` and a battery to everybody else.
- **Recommended fix.**
  1. Now: land the open pair units in trains of three to five, joined on one branch, with one battery and one landing. It needs the owner's word, since a pull request per unit is a standing rule (U158).
  2. Move the proof of the merged tree to the parallel check of DX-2. At 11 minutes a run a strict "up to date" rule still allows about 100 landings a day.
  3. One script, `scripts/land.py`, that does the steps in order and refuses unless the verdict is for this head and `main` is its ancestor.
  4. Give a residual its identity from its file name on the branch, and number it, if a number is still wanted, in a workflow, so nobody pushes to `main` by hand.
  - Verify with the first row of the table above, back under 0.3 hours.
- **Effort:** S for step 1, M for the rest.
- **Risk of ignoring it:** this is the limit on how much the project can ship, and it is reached today.

### DX-4. The code is 92% annotated, nothing checks an annotation, and one check found two live defects in 21 seconds

- **Severity:** MEDIUM
- **Status:** NEW. No ledger entry, solution or METHOD line asks for a type checker. R-100 regrets it in passing, "nothing in the type checker separates them" (`docs/ledger/R-0068-R-0156.md:2082`).
- **Evidence.**
  - Of 10,719 functions, 91.6% annotate every parameter and the return, 8.0% some of them, 0.4% none (a syntax tree count over `src/cratekit` outside `_vendor`). Lowest are `backup` 36%, `master` 53%, `session` 58% and `export` 66%. 1,659 parameters and 185 returns are a bare `Any`. There are 982 dataclasses, no `NewType` and no `Literal`. Ruff selects only `E9`, `F` and `I` (`pyproject.toml:193`).
  - I ran mypy 2.5.0 in its default mode, from a scratch environment, read only. 21 seconds, 1,178 errors in 189 of 549 files: `cli` 144, `sync` 131, `tagging` 127, `modules/outbound` 124, `intake` 112, `write` 76, `core` 53, and 411 in the rest. I read about 200 of the messages and the code behind 20. Most are a name used for two things in one function, a type written too loosely, or a `None` that other code has already ruled out.
  - **Two are live defects.** `src/cratekit/cli/converge.py:154` names `Outcome.REFUSED`, and `Outcome` has no such member (`src/cratekit/core/cause.py:484-497`). `crate converge --tree` with a tree the registry does not know ends in `internal-error: AttributeError`, exit 1, instead of its refusal. I drove it in a scratch folder. It has been there since 2026-08-02 (`9ed1d73ad`), and I found no test, ledger entry or guide line that has it. The second is an edge: `src/cratekit/swipe/answers.py:240-241` reads `exc.msg` on any `ValueError`, and only a JSON syntax error carries it. A batch holding a number of more than 4,300 digits raises `AttributeError` instead of its refusal (I ran `parse_batch` on one), and the service answers it with a 500 (`src/cratekit/swipe/service.py:304-306`).
  - Three recorded classes of defect that distinct types would stop:
    - Two functions named `digest_of` return `str`: 16 hex digits of a plan (`src/cratekit/cli/output.py:322`) and a whole file's hash (`src/cratekit/adopt/revert_changed.py:34`). That is R-100.
    - `Wanted.ref` is a `str` whose meaning depends on `origin`, another `str` (`src/cratekit/acquire/match_list.py:44-58`). An identifier from one service was nearly handed to another (`docs/solutions/integration-issues/a-list-rows-ref-is-the-providers-track-only-when-its-origin-is-the-provider.md`).
    - Records read as open mappings raise `KeyError` or `AttributeError` far from the read (R-1171, R-1155, R-1564, R-1662).
- **Why it matters as the code grows.** An account id, a rekordbox id, a playlist id and a digest are all `str`, often in one signature (`src/cratekit/sync/twins.py:656`). Only tests can catch a swap today, and those are the expensive tests of DX-1.
- **Recommended fix.** A ratchet, not a campaign. mypy in the dev extra, a file with today's count per package, and a step in the lint job that lets a count only fall. Fix the two defects first, each with a test. Then `NewType` for the four identifiers and the two digests, in `sync/` and `modules/outbound/` first, and a typed run record. Verify by swapping two identifiers in a scratch copy and seeing the step fail.
- **Effort:** S for the ratchet, M for the identifiers.
- **Risk of ignoring it:** a refactor as large as DX-1's has no safety net but the slow suite.

### DX-5. The user guide is one hand kept file that states the sync rules a third time, and 95% of units edit it

- **Severity:** MEDIUM
- **Status:** NEW. That every change updates its docs is a dated decision (`docs/METHOD.md:515-543`), and I agree with it. What it has done to this one file is not recorded.
- **Evidence.**
  - `docs/GUIDE.md` is 6,739 lines and 81,470 words. It was 46 KB on 2026-10-01 and is 471 KB now. 304 of 321 source units edited it.
  - 82% of its words are 26 recipes, and four of them hold 47%: "Answers from a phone" (`:3827`), "Run a sync pass" (`:852`), "Keep custom playlists in rekordbox" (`:3096`) and "Keep the library tidy" (`:4841`), 8,600 to 10,500 words each. One bullet runs 36 lines and 765 words of rules with residual numbers in them (`:3208-3243`).
  - Those rules are written three times: here, in `plan_pair`, and in a solution file of 7,868 words that 91 commits edited in 30 days (`docs/solutions/integration-issues/a-two-sided-sync-snapshot-moves-only-when-both-sides-were-written.md`).
  - In 72% of the 747 replayed merges the guide had changed on both sides. All 57 conflicts were inside one recipe on both sides, so splitting the file by recipe would remove none of them.
  - Tests prove that every verb, flag and setting it names exists. Nobody proves that a paragraph of rules is true.
- **Why it matters as the code grows.** Five times the features at this density is a guide of 400,000 words. A person with a question is already lost in it.
- **Recommended fix.** In this order:
  1. Say what the guide is for: what a person does and sees, never how a tie is broken. Move the decision rules to the table that tests `decide_pair` (DX-1), one row a case with one plain sentence, and print it to a reference page by script.
  2. Generate the settings table and the verb and flag reference from `cli.registry` and `core.config_schema`, the way `scripts/dump_schemas.py` already generates schemas, and hold the output with a test.
  3. Give each recipe a word budget with a falling ceiling, starting at today's size. Then split per recipe.
  - Verify: the guide under 25,000 words, and under ten guide conflicts when a month's merges are replayed.
- **Effort:** M, much of it with DX-1.
- **Risk of ignoring it:** the guide stops being read and stays a tax on every unit.

### DX-6. Mutation tables are 84% of the checkout and half of all lines changed

- **Severity:** MEDIUM
- **Status:** KNOWN AND OPEN. R-2068 names keeping them out of the scanned text as a lever and waits for the owner. The growth is measured in `docs/solutions/workflow-issues/a-time-bar-against-an-old-commit-is-eaten-by-what-the-tree-accumulates.md:33-60`.
- **Evidence.** `docs/mutation` holds 265.6 MB of a 316.0 MB checkout, in 4,926 files (sizes from `git ls-tree -l`). It was 29.5 MB on 2026-11-14 and 246.1 MB two weeks later, when a refactor's replays landed. Those 1,125 files are 210.7 MB, the largest 10.6 MB. Units add about 20 MB a month. Tests that read every tracked file pay for it: in this run one test of `tests/test_scan_secret_equality.py` took 106 s and one of `tests/test_portability.py` 23 s.
- **Why it matters as the code grows.** It grows with units and refactors, not with source. A clone, a scan and the full history checkout that DX-2 needs all pay for it. This note asks for another large refactor, which would add 200 MB more if it were replayed the same way.
- **Recommended fix.** Keep the practice and change the store. Move the finished refactor's replays to a release asset or an archive branch. Keep one compact JSON file per unit with what `scripts/killset.py:3-8` says it reads: the file, the old and new text, the tests that died. Print the Markdown from it when a person wants one. Verify that `killset.py list` counts the same live kills before and after. Then add a size ceiling for the folder to the scan.
- **Effort:** M.
- **Risk of ignoring it:** slower clones and scans, and a repository that newcomers cannot search.

### DX-7. Test files are each other's fixture library

- **Severity:** MEDIUM
- **Status:** NEW.
- **Evidence.** Of 762 Python test files outside the ratchets, 600 import another `test_*` module, 1,682 edges in chains up to 20 deep (read from the syntax trees). 1,946 imports re-export a fixture under its own name, such as `from tests.test_rebuild import cfg as cfg`. `tests/test_config.py` is reached by 481 of 644 test files, `tests/test_restore.py` by 363. `tests/test_sync_pair_order_since.py:16-30` takes its world from eight other test modules.
- **Why it matters as the code grows.** A changed fixture in one feature's tests can break the tests of ten others, and a reader cannot tell from a file which world its tests run in. It also defeats choosing tests by changed file. Over 305 units I estimated the choice from the import graph: the median unit would still run 84% of the files and 92% of the seconds.
- **Recommended fix.** A package `tests/worlds/` for the shared builders (configuration, library, database, paired playlists, accounts), moved out of the five most imported files first. Then a guard that no `test_*` module imports another, with today's edges as a list that may only shrink, the pattern `tests/test_import_rules.py` already uses. Verify by the number of edges.
- **Effort:** M, one world at a time.
- **Risk of ignoring it:** every refactor of one feature's tests becomes a refactor of the suite.

### DX-8. 2,900 patches by module path hold the source layout in place

- **Severity:** MEDIUM
- **Status:** KNOWN AND ACCEPTED (`docs/DEVELOPING.md:297-330`, U300 and U329). Growth changes the sums.
- **Evidence.** 463 test files make 2,900 `monkeypatch.setattr` calls on 275 `cratekit` modules, over 928 names, 192 of them private (counted from the syntax trees). `core.rb_writer` alone takes 391. When that module was split, its parts had to read their neighbours back through it, `_writer().name`, so that a test's patch still bites. 98 such lookups stand in 13 files of `core`. A patch that stops biting fails silently: "Green, and weaker" (`docs/solutions/workflow-issues/a-part-split-from-a-module-must-read-its-patched-seams-through-the-module.md`).
- **Why it matters as the code grows.** Before a function can move, somebody must find every patch of its name, and the product carries code whose only reason is the tests. 20 source files are past the written bar of 1,500 lines, and no check holds that bar (R-2034, open).
- **Recommended fix.** Give the few real seams one object: processes, clock, database opener, provider client, file mover. Pass it in, and let `tests/conftest.py` supply the fake. New code takes its seams as arguments. Ratchet the number of patched names per module, falling only, starting with `core.rb_writer` and `core.preflight` (528 of the 2,900). Verify by the count and by removing the accessors from one family.
- **Effort:** L, spread over other work.
- **Risk of ignoring it:** splitting a large module stays dear, so large modules stay.

### DX-9. Nothing pins the environment that the proofs run in

- **Severity:** MEDIUM
- **Status:** KNOWN AND ACCEPTED for the missing lockfile ("the bounds are the lock", `docs/DEVELOPING.md:22`), KNOWN AND OPEN for ruff (R-2601, `docs/ledger/R-2282-R-2602.md:4972`).
- **Evidence.** The dev extra is four open bounds (`pyproject.toml:142`), and CI runs `pip install ruff` with no version (`.github/workflows/ci.yml:151`). A ruff release reddened every pull request on 2026-12-10 (R-2601). A new major version of rapidfuzz broke two tests on `main` from 12-19 to 12-21, behind a nightly that was red anyway. SQLAlchemy 2.1 in the container and 2.0 on the Mac read a refusal differently (R-2624). U1174 then bounded those two by hand (`pyproject.toml:49-59`).
- **Why it matters as the code grows.** The proof of a merge is one container's run. It says little about a machine that resolved other versions the same day.
- **Recommended fix.** One lockfile for development and CI, with hashes, used by the session hook, `ci.yml`, the macOS battery and the setup steps. Keep the bounds in `pyproject.toml` for people who install the tool. Add a weekly job that resolves the newest versions and runs the suite, so an upgrade arrives as one planned pull request. Verify that `pip freeze` is equal in the container, in CI and on the Mac.
- **Effort:** S.
- **Risk of ignoring it:** one more unplanned red day with each upstream release that matters.

### DX-10. The phone screen's 125 browser scenarios run only when somebody remembers

- **Severity:** MEDIUM
- **Status:** KNOWN AND ACCEPTED (`docs/DEVELOPING.md:99-108`), for a reason about the local suite that does not apply to a CI job.
- **Evidence.** `tests/browser/swipe_app.cjs` has 4,528 lines and lists 125 scenarios for the 3,597 lines of `src/cratekit/swipe/web/`, which 88 commits changed in the window. No workflow names the file and the suite does not collect it. `tests/test_swipe_web.py` reads the screen's files as text. The Swift app, in contrast, has a job on every change (`.github/workflows/app.yml`).
- **Why it matters as the code grows.** This screen sends the dislikes that later remove tracks. A person types the result into a record, and nothing says when a scenario last ran.
- **Recommended fix.** A Linux job like `app.yml`, for changes under `src/cratekit/swipe/web/`, `tests/browser/` and the contract file, that runs every scenario. As far as I know GitHub's Linux image carries Node and a Chromium browser (not verified here). Verify by breaking one selector on a branch.
- **Effort:** S.
- **Risk of ignoring it:** a broken phone screen reaches the owner's phone through a green pull request.

### DX-11. Most of the literal pins guard nothing

- **Severity:** LOW
- **Status:** KNOWN AND ACCEPTED (U125, U296, R-61 at `docs/ledger/R-0001-R-0067.md:3772`). They fixed the merge conflicts and left the pins.
- **Evidence.** `tests/ratchets/reserved_causes/` pins every kebab shaped string of 400 modules, 2,499 entries. 132 of them are one of the 35 reserved causes. The others are ordinary words, `utf-8` 92 times among them (`tests/ratchets/reserved_causes/core.py:6`). The check that catches the defect needs no list: it adds every literal in the tree to the key set and asserts that no offender appears (`tests/test_reserved_causes.py:3386-3396`). The pins only show that the population moved (`:3371`). 42% of the changes to source edit a pin file. 35 commits in the window edited nothing but pins or contract lists, and one changed product code "so no reserved cause pin moves" (`f809db266`). `CORE_NAMES_CEILING` was raised by one or two nine times since 2026-11-30, each time with a paragraph (`tests/test_import_rules.py:202`).
- **Why it matters as the code grows.** The cost is small each time and falls on almost every second unit. A pin that is always updated and never argued with teaches builders to update pins.
- **Recommended fix.** Keep the offender check and the pins of modules that hold a reserved cause. Drop the other 2,367 entries. For the ceiling, assert the list of approved names instead of its length, so the reason sits beside the name. Verify by planting one offender and seeing the test fail.
- **Effort:** S.
- **Risk of ignoring it:** friction only.

### DX-12. The test suite never runs on Python 3.13, and coverage is configured and never measured

- **Severity:** LOW
- **Status:** 3.13 is KNOWN AND ACCEPTED (R-115, `docs/ledger/R-0068-R-0156.md:2844`). Coverage is NEW.
- **Evidence.** `pyproject.toml:13` allows 3.13. CI installs on it and runs no test there, "a real loss" by its own words (`.github/workflows/ci.yml:119-135`). `[tool.coverage]` stands at `pyproject.toml:235-246`. No workflow, script or doc runs it, and `pytest-cov` is not in the dev extra. 41 of 522 modules (12,518 lines) are named by no test file. Most are parts reached through a parent, such as `src/cratekit/modules/outbound/ledger_reserve.py` (708 lines) and `tidal_reads.py` (595). I did not measure whether their lines run.
- **Recommended fix.** Run the check of DX-2 on 3.13 once a week. Run coverage with contexts once a week and keep the map from test to module. It shows which lines no test reaches, and it is the only sound base for running a change's own tests first, since the import graph cannot do it (DX-7).
- **Effort:** S.
- **Risk of ignoring it:** a user on 3.13 is the first to run most of the code there.

### DX-13. A second human developer would lose the first day to facts the repository does not state

- **Severity:** LOW
- **Status:** NEW.
- **Evidence.**
  - `README.md:11` and `:26` call the repository private. It is public (`gh api`).
  - On Linux the suite is red from the first run. Which tests are meant to fail is written nowhere, only counted in prose, and the count is old (`docs/METHOD.md:409` says 31, this run had 28).
  - The written time of a battery is "about twelve minutes" (`docs/METHOD.md:242`, `.claude/skills/cloud-unit/SKILL.md:163`). This run took 38, so from a clone to a first verdict is the better part of an hour.
  - `docs/METHOD.md:267` says no container compiles Swift. A solution file has said since 2026-12-08 that the engine and its tests do (`docs/solutions/workflow-issues/the-engines-swift-tests-run-in-a-cloud-container-with-a-linux-toolchain.md:19-24`). METHOD also calls the nightly's artifact out of a container's reach (`:273-274`). I read six of them from this one.
  - A dependency change leaves an old environment red until it is reinstalled, and the hooks need two hook types and an activated shell (`docs/DEVELOPING.md:10-24`).
  - The rules are spread over 12,000 words written for an automated builder. `docs/HANDOFF.md:3-7` says of itself that it is history and stays only because a test pins its name.
- **Recommended fix.** One page, `CONTRIBUTING.md`, under 600 words: setup on each system, the one command to run before a pull request, what fails on Linux and why, where the rules live. The tracked list of DX-2 and the lockfile of DX-9 remove the two largest surprises. Correct the stale lines.
- **Effort:** S.
- **Risk of ignoring it:** only the owner and the automated builders can continue the project.

## What breaks first at scale

1. **Landing.** It is a queue of one today, about 14 a day, with 20 units waiting (DX-3).
2. **The nightly and the release proof.** They pass their 90 minute limit in about three nights at the pace of the last five (DX-1).
3. **A unit's own battery.** 38 minutes a run here, two to four runs a unit. At twice the tests with the same mix it is 76 minutes a run on four cores (DX-1).
4. **A red `main`.** With more builders more merges carry a tree nobody ran, and one red merge stops everybody (DX-2).
5. **The prose.** Guide, ledger and mutation tables grow with units and not with features, and every whole tree check pays for them (DX-5, DX-6).
6. **Refactoring.** Patches by module path, test files as fixture libraries and no type check make each split dearer than the last (DX-4, DX-7, DX-8).

## The order I would do it in

| Step | What | Finding | Size |
|---|---|---|---|
| 1 | Land the open pair units in trains, one battery each | DX-3 | S |
| 2 | Read the rehearsal fingerprint once per test session, and split the macOS job before 2027-01-01 | DX-1 | S |
| 3 | Type check ratchet, and the two defects it found | DX-4 | S |
| 4 | Lockfile for development and CI, ruff pinned with it | DX-9 | S |
| 5 | Tracked Linux failures, the suite on pull requests, then required | DX-2 | M |
| 6 | `PairFacts` and `decide_pair`, tables, generated cases, a time budget per file | DX-1 | L |
| 7 | `scripts/land.py`, browser scenarios in CI, unused pins dropped | DX-3, DX-10, DX-11 | M |
| 8 | Decision tables out of the guide, reference pages generated | DX-5 | M |
| 9 | Compact kill sets, shared test worlds, fewer patched names | DX-6, DX-7, DX-8 | L, spread out |

**Prose that could be code:** the budget for a slow test (DX-1), the list of expected failures (DX-2), the landing steps (DX-3), the bar of 1,500 lines a file (DX-8). **Generated today:** schemas, app fixtures, mutation tables. **Could be generated:** the settings table, the verb and flag reference, the page of sync rules (DX-5).

**A rule for the test pyramid**, to go into METHOD and be held by the budget of step 6: a rule that decides is tested by calling the function that decides. A whole verb test proves that a path is wired, and a path gets about ten.

## Not checked

- Whether any uncovered line matters. No coverage was measured, only which modules a test file names.
- Whether the 28 Linux failures are the same on GitHub's own runner. Pool sizes and the process table may differ, so the list must be measured there once.
- GitHub's present prices, core counts, limits on parallel jobs and rules for exceptions to branch protection. What I say of them is general knowledge.
- The forecast for the nightly's limit rests on six nights, and one of them had a slower runner.
- Why U1178's own compare did not see the behaviour test it broke.
- The macOS side of the setup, the Swift tests and the browser scenarios. I read them and ran none of them.
- Of the 1,178 type errors I read about 200 messages and the code behind 20. More live defects may be among the rest.
- The share of time per function comes from 40 pair cases and 110 other whole verb cases, drawn at random, on a machine that other work shared.
