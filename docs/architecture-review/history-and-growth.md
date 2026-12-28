# History, growth and hidden coupling: deep dive

Read at commit `2e6a81278f50d96cbfc9ad34b21ce3b0594d7d41`, over the full history (12,044 commits since
1 August 2026). The pull requests, branch settings and workflow runs were read over GitHub's REST interface on
28 December 2026. Nothing was posted. How each number was made is at the end.

A **unit** is one planned piece of work, a **card** is its issue on the board, a **residual** is a numbered
finding in the ledger, and a **build session** is the autonomous session that takes one card and merges it.

**The short version.** The product grew by 26 percent in December and the project keeps a remarkable record of
itself. Three things grow faster than the code: the tests of one engine, the shared documents every change must
edit, and the evidence files kept in the tree. Each of them already slows the next change.

## Size today

| Part | Files | Lines |
|---|---|---|
| Product, `src/cratekit` without the vendored tree | 549 | 273,128 |
| Vendored downloader, `src/cratekit/_vendor/` | 21 | 5,070 |
| Tests, `tests/` | 787 | 403,293 |
| Scripts, `scripts/` | | 12,327 |
| Everything tracked | 7,854 | |

The product by package, in lines: core 40,956, cli 37,850, intake 33,155, sync 27,439, modules 20,624, tagging
17,051, write 15,841, label 13,095, acquire 12,584, swipe 9,987, adopt 8,382, analysis 7,855, organize 7,483,
favorites 5,291, setbuilder 3,924, deletion 3,920, export 3,517, session 1,487, backup 984, vocals 929.

Functions are small in general. Of 10,719 functions the median is 11 lines and 95 in 100 are under 56. The
outliers matter more than the average: 123 are over 100 lines, 10 are over 200, and one is 1,257
(`plan_pair`, `src/cratekit/sync/pair_plan.py:46`).

## Growth

| End of day | Product lines | Pair engine lines | Test files | `docs/GUIDE.md` bytes | Files under `docs/mutation` | Ledger entries |
|---|---|---|---|---|---|---|
| 1 December | 216,876 | 7,529 | 436 | 234,998 | 4,061 | 2,454 |
| 14 December | 236,306 | 8,897 | 483 | 335,953 | 4,361 | 2,711 |
| 21 December | 251,713 | 9,162 | 527 | 389,684 | 4,526 | 2,848 |
| 24 December | 270,279 | 11,763 | 613 | 455,784 | 4,816 | 3,071 |
| 28 December | 273,128 | 13,972 | 630 | 470,757 | 4,926 | 3,175 |

The pair engine is the files `src/cratekit/sync/pair_*.py`. It grew by half in the week from 21 December, while
the rest of the product grew by 7 percent. `docs/GUIDE.md` doubled in four weeks.

What the work was, by week, merges left out:

| ISO week | Commits | `feat` | `fix` | `docs` and `record` | `test` | `refactor` | Commits touching `src` | Product lines added | Test lines added |
|---|---|---|---|---|---|---|---|---|---|
| 49, from 30 November | 1,063 | 140 | 251 | 490 | 164 | 0 | 267 | 26,504 | 38,483 |
| 50 | 571 | 73 | 130 | 267 | 93 | 1 | 169 | 21,723 | 43,465 |
| 51 | 407 | 56 | 84 | 201 | 61 | 0 | 132 | 18,193 | 19,629 |
| 52, to 27 December | 1,321 | 139 | 278 | 667 | 226 | 4 | 396 | 28,926 | 54,790 |

- **Five refactoring commits in four weeks**, against 743 fixes and 408 features. The code is kept clean by its
  guards and by reviews inside a unit. Nobody is given the job of changing the shape of what is there, so shape
  only changes when a feature needs it to.
- **In the last week a fix was twice as common as a feature.** Of the 114 merges of that week that touch the
  source, 61 touch the pair engine. The week carried 49 units and 79 repairs of recorded findings, and 57 of the
  79 were in that engine.

## Files that every change must edit

Commits of the last 30 days that touch the file, merges left out, 3,376 commits in all:

| File | Commits | What it is |
|---|---|---|
| `docs/GUIDE.md` | 707 | the user's guide, 81,470 words in one file |
| `docs/residual-findings.md` | 485 | the findings ledger |
| `CONCEPTS.md` | 152 | shared vocabulary |
| `src/cratekit/sync/pair_plan.py` | 145 | the pair planner |
| `src/cratekit/sync/pair_write.py` | 111 | the pair writer |
| `.claude/skills/crate-sync/SKILL.md` | 111 | the operator's sync procedure |
| `tests/browser/swipe_app.cjs` | 74 | the browser scenarios of the phone page |
| `src/cratekit/sync/pair_model.py` | 62 | the pair records |
| `src/cratekit/cli/sync_land.py` | 53 | the sync pass |
| `src/cratekit/cli/registry_later.py` | 53 | part of the verb registry |
| `tests/ratchets/reserved_causes/core.py` | 47 | pinned populations of failure words |
| `src/cratekit/core/cause.py` | 44 | the closed list of failure words |
| `src/cratekit/core/state_files.py` | 33 | the closed list of state files |

Since 21 December, 115 of the 117 merges that touch the source also touch `docs/GUIDE.md`. The rule behind this is
a good one, every change corrects the documents it makes untrue (`CLAUDE.md`, Standing constraints). The cost is
in the shape of the document and not in the rule: it explains how each decision is made and not only what a person
does, so two repairs of the same rule meet in the same paragraph.

The median merged unit since then changes 18 files: 5 of source, 3 of tests and 9 of documents.

### Hidden coupling

Files in different packages that change in the same commit, over 60 days:

| Pair | Commits together | Share of the rarer file's commits |
|---|---|---|
| `modules/outbound/pairs.py` with `sync/pair_write.py` | 33 | 63% |
| `modules/outbound/pairs.py` with `sync/pair_plan.py` | 27 | 52% |
| `modules/outbound/mirror.py` with `organize/account_mirror.py` | 20 | 56% |
| `modules/outbound/tidal_account.py` with `sync/pair_cli.py` | 17 | |
| `cli/sync_land.py` with `sync/mark_cli.py` | 13 | |

The first two say that the pair's stored record is not an interface: the record lives in one package, and its
meaning in another. The third says the same of the account mirror. In both cases the store would be better owned
by the engine that gives it meaning ([modularity](modularity.md), [data layer](data-layer.md)).

## Conflicts, measured by replaying merges

Counting conflict markers in history shows nothing, because a conflict is gone once it is resolved. So I replayed
every merge commit since 28 November and asked the merge tool what it could not join.

- **1,173 merges replayed: 426 landings on `main`, all clean, and 747 where a branch took in `main` first.** 177 of the
  747 had a real conflict (24 percent), 113 of them in a source file.
- By file: `docs/GUIDE.md` 57, `src/cratekit/sync/pair_plan.py` 39, `docs/residual-findings.md` 25,
  `src/cratekit/sync/pair_write.py` 18, `src/cratekit/sync/pair_stopped.py` 11, `CONCEPTS.md` 11,
  `src/cratekit/modules/outbound/pairs.py` 10, `tests/test_swipe_web.py` 10.

The guide or the planner is in 79 of the 177, 45 percent. 17 merges had to join both.

### The open pull requests on 28 December

20 were open, all repairs of recorded findings about playlist order, and all of them change the one function
`plan_pair`.

| | |
|---|---|
| Lines they add to `pair_plan.py` | 969 |
| Source lines added, all files | 1,732 |
| Test lines added | 5,644 |
| New residuals they file while closing 20 | 64 |
| In conflict with the pinned `main` | 15 of 20 |
| Pairs of them that conflict with each other | 155 of 190, 113 in source |

They can only land one after another, and each landing makes the others stale again.

## The nightly battery: red for three weeks, then close to its time limit

The whole suite runs once a night on a macOS runner (`.github/workflows/macos-battery.yml`). No pull request runs
it ([testing and developer experience](testing-dx.md)).

**1 to 22 December: every one of the 28 completed runs failed**, and in those days 303 merges landed on `main`. Four of
the failures were bound to the runner and came back every night. Inside that steady red, other failures passed
unseen: one run of 19 December had 11 failures where the night before had 4. The unit of 22 December that repaired
the runner's own failures also gave the run a line naming what is new, which is the right repair (U1175).

**Since 23 December every completed run is green, and each takes longer:**

| Night | Tests passed | Suite time | Tests of the pair engine, files and lines at the end of that day |
|---|---|---|---|
| 21 December | 28,389 (6 failed) | 15.5 min | 29 files, 13,571 lines |
| 23 December | 30,851 | 29.5 min | 40 files, 19,847 lines |
| 24 December | 31,757 | 38.3 min | 47 files, 25,456 lines |
| 25 December | 32,557 | 44.9 min | 54 files, 28,915 lines |
| 26 December | 33,184 | 50.5 min | 56 files, 31,600 lines |
| 27 December | 33,564 | 56.6 min | 58 files, 33,455 lines |
| 28 December, the reviewed commit | 34,134 | 67.4 min | 58 files, 33,455 lines |

The last row is the run on exactly the commit of this review. About half of its extra eleven minutes is new tests of the
pair engine, and the rest is a runner that was some 9 percent slower than the night before.

The job has a limit of 90 minutes (`.github/workflows/macos-battery.yml:37`). It used 58.6 on 27 December and 70.3 on the
28th. At the pace of those five nights, seven and a half minutes a night, it reaches the limit in about three more. The
pace is likely to ease, since the owner lowered the priority of these findings on 27 December (`docs/METHOD.md`, The
board bar). Landing the 20 open pull requests alone would still add several minutes. When the job is cut off there
is no verdict, and the release workflow calls the same job (`.github/workflows/release.yml`), so a release would
stop with it.

My own run on Linux says where the time goes:

| | Files | Tests | Share of test time | Time for one test |
|---|---|---|---|---|
| Pair engine, `tests/test_sync_pair*.py` | 58 | 3,838 | 52% | 1.19 s |
| Everything else | 581 | 30,138 | 48% | 0.14 s |

One engine of 13 files takes half of the time of the whole suite, because each of its tests drives the whole verb,
gates and rehearsal included, to ask one question of a planner. A planner that is a pure function could answer the
same question in under a millisecond ([the pair engine](sync-pair-engine.md)).

## Evidence kept in the tree

`docs/mutation` holds 4,926 of the 7,854 tracked files, 63 percent, and 253 of the 301 MB of a checkout. It held
17 MB on 15 October and 238 MB on 1 December. The largest single file is 10.6 MB
(`docs/mutation/u337-replay/survey-after.json`). The files are proof that each new test kills a fault, and one
script reads them again (`scripts/killset.py:4`, `:326`), so they are not waste. They are generated, append only,
and never read by a person in the course of a change, and every clone and every build session pays for them. The
git store itself is 119 MB.

## What I would do about it

1. Take the decision rules out of `docs/GUIDE.md` and generate its reference parts. Splitting the file alone would not
   help: all 57 conflicts were inside one recipe on both sides ([testing and developer experience](testing-dx.md), DX-5).
2. Give the pair planner a shape in which two changes can live side by side ([the pair engine](sync-pair-engine.md)).
3. Split the nightly battery into parallel jobs before it is cut off, and give the pair engine's tests a faster
   way in.
4. Move the mutation evidence older than one release out of the working tree, to a release asset or a second
   repository, and keep a digest and the script's index here.
5. Keep one card in every ten for shape: a named refactoring with a number that must go down.

## How each number was made

- **Lines and functions**: a syntax tree walk over `src/cratekit` without `_vendor`, plus the project's own
  `scripts/refactor_measure.py`.
- **Growth by day**: `git show` on the last first parent commit of each day in the owner's time zone.
- **Commit kinds**: the word before the first bracket or colon of each subject, merges left out.
- **Conflicts**: `git merge-tree --write-tree` over the two parents of every merge commit since 28 November, in a
  scratch object store. The open pull requests were joined the same way, with `main` and with each other.
- **Battery**: the job logs of every run of that workflow since 1 December, read over REST.
- **Suite shares**: the junit report of one whole run on this commit, on Linux with four processes: 33,935 passed,
  28 failed or could not start, 13 skipped, in 37 minutes 59 seconds. All 28 fail the same way when run alone.
  They need macOS (disk images, its Trash, file flags) or read this container's hardware, and the project's own
  method lists them as such (`docs/METHOD.md`, 31 on 22 December).

## Not checked

- Whether the pace of the last week will hold. It was a week of repairs in one engine.
- Time to review or wait, since most cards are built and merged by sessions within hours.
- Branches deleted after merging. Only what reached `main`, and what was open on the day, was counted.
