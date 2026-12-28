# The two sided playlist sync engine (`crate sync pair`): deep dive

Every line cited is at commit `2e6a81278`. File names without a folder are under `src/cratekit/sync/`, and `modules/`, `write/`, `cli/` and `core/` are under `src/cratekit/`. Words used here:

- **The account** is the streaming account. **A pair** is one playlist there and one in rekordbox.
- **Membership** is which tracks a playlist holds. **Order** is where they stand in it.
- **A stop** is a sync that ended part way through its write. **A skip** is a sync where one of the two gates was answered `skip`.
- **An unread track** is one the account lists with no title or no artist.
- **R-n** is a numbered finding in the project's ledger, **U-n** a unit of work.

**Verdict.** Which tracks stay is decided by a small pure function that held up under a random test, and every path that removes a track is guarded. Which order they stand in is guessed from many scraps of history, and that half does not settle: since 20 December each fix to the engine has filed 2.3 new findings on average. Make order changes visible and reversible this week, freeze the order rules, commit a simulation, split the planner, then replace the guessing with one declared rule.

## What is there today

### What it does, in plain words

1. **Read.** Each account playlist is read with its declared count, the date of each track and a second unpaged read to compare. A list that disagrees with itself holds the pair (`pair_plan.py:92-100`). A playlist the account shows as unchanged is planned from an earlier held read (`docs/GUIDE.md:3372-3380`).
2. **Match.** Each rekordbox row gets one key, from a recorded link, its ISRC, or a catalogue search (`pair_plan.py:110-229`).
3. **Choose the base.** What both sides held at the last whole sync, or what a stop left behind (`:235-308`, `:372-504`).
4. **Set aside the provider's own edits**, a release swapped for another or withdrawn (`:310-340`).
5. **Decide who changed the order** since then (`:531-775`), and where a row stands that cannot be judged (`:776-953`).
6. **Merge** (`pair_merge.py:418-526`). A track is kept when a side holds it and no side removed it since. Of an addition and a removal the later wins, and an unknown time keeps the track (`:17-27`). A first sync only adds (`:33`). Rekordbox leads the order when it alone changed it, the account leads otherwise (`:35-39`), and six paragraphs of exceptions follow (`:41-76`).
7. **Turn the result into writes** (`pair_plan.py:983-1122`): rows to add, remove and renumber, downloads to queue, account adds, removes and moves.
8. **Ask two gates**, one for each side, under one digest. The rekordbox half is rehearsed on a copy when the project's rule asks for it.
9. **Check.** Every list of every pair is read again, and one that moved refuses the whole write (`pair_check.py:244-714`).
10. **Write** pair by pair, then read each ordered playlist once, about 30 seconds after its last move (`pair_write.py:822`, `:1933-1995`).

The account's order is written only for pairs under one folder, `ORDER_FOLDER`, unless `outbound.pair_order_every_pair` is on (`pair_plan.py:2766-2777`, `core/config_schema.py:448`). Everywhere else rekordbox keeps its own order and nearly all of the order machinery is off (`judging`, `pair_plan.py:536`).

```mermaid
flowchart TD
    ACC["Account list<br/>ids, dates, count, unpaged read"] --> TRUST["pair_read and pair_held<br/>trust the list or hold the pair"]
    RB["rekordbox playlist rows"] --> PLAN
    TRUST --> PLAN["plan_pair<br/>1,257 lines"]
    REC[("Pair record<br/>snapshot and order history")] --> PLAN
    STEPS[("Steps kept from<br/>stopped runs")] --> PLAN
    PLAN <-->|"sides and bases in,<br/>kept and order out"| MERGE["pair_merge.merge<br/>pure"]
    PLAN -.->|"writes readings while planning"| REC
    PLAN --> GATES["Two gates, one digest<br/>rekordbox half rehearsed"]
    GATES --> CHECK["pair_check<br/>every list read again"]
    CHECK -->|"one list moved"| STALE["decision-stale<br/>nothing written for any pair"]
    CHECK --> WRITE["apply_pair<br/>one pair at a time"]
    WRITE -->|"each step before the next"| STEPS
    WRITE --> SETTLE["one reading, 30 s later"]
    SETTLE -->|"reads as planned"| REC
    SETTLE -->|"reads otherwise"| STEPS
```

### The states of one pair

The code has no state field. A state is read out of which optional facts are set, and that is part of finding PAIR-3.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> First: first approval
    First --> Synced: both sides written
    Synced --> Skipped: one gate skipped
    Skipped --> Synced: both sides written
    Synced --> Pending: order sent, read otherwise
    Pending --> Synced: served at last
    Pending --> Stopped: settled elsewhere
    Synced --> Stopped: ended part way
    Stopped --> Synced: finished
    Skipped --> Stopped: ended part way
    Stopped --> Skipped: one gate skipped
    Synced --> Released: one side gone
    Released --> [*]
```

- **Skipped** is `order_left` set (`modules/outbound/pairs.py:276`). **Stopped** and **Pending** are steps kept past their run (`held_plan.py:387-413`).
- **Held** is not a state. Each plan decides it afresh for a list that is old, short from its start, or in doubt, names the pair, and goes on with the others.
- Two readings agree when they show one order at least five minutes apart (`pair_plan.py:3023`).

### What the pair record keeps

`Pair` has 27 fields (`modules/outbound/pairs.py:215-297`). Seven say which pair it is, nine serve membership, and eleven exist only to judge order or the age of a list.

| Group | Field | Meaning |
|---|---|---|
| identity | `account_id`, `rekordbox_id`, `name`, `marked` | the two playlists, a name to show, when it was first approved |
| | `twin`, `made`, `folder` | the product made the rekordbox side, or the account side in that folder |
| membership | `synced`, `account`, `rekordbox` | the snapshot and its time, None for a side never recorded |
| | `links` | account track to rekordbox row, merged and never replaced |
| | `account_added`, `added_own` | when the account says each track was added, and which of those dates are our own guess |
| | `on_hold` | tracks a made playlist was created without |
| | `kept_off` | tracks the provider withdrew, kept in the base so they never read as removed |
| | `asked` | adds of our own that no snapshot shows yet |
| order and list age | `seen`, `seen_at` | the reading of a pending order, waiting for a second one |
| | `stop_seen` | up to two readings after a stop, each with its time |
| | `left`, `left_at` | what a write with no snapshot left on the account |
| | `order_left` | the order each side was left in by a skip or a stop, itself 14 fields (`:146-195`) |
| | `order_ways`, `read_past` | up to 40 ways the order went and 40 earlier readings (`:57`) |
| | `ways_before` | ways from before the snapshot that may still be served |
| | `returned` | withdrawn tracks listed again last, with no title |
| | `owed` | unread tracks whose rows stand elsewhere than the account has them |

Beside it, `StoppedWrite` rebuilds 24 fields from the kept steps (`pair_stopped.py:177-229`).

### The write order and the recovery

`apply_pair` (`pair_write.py:987`) marks the pair (`:1063`), commits the rekordbox half and reads it back (`:1078-1097`), keeps the order it left (`:1100`), queues downloads, records that the account write begins (`:1110`), then takes off, adds and moves (`:1116`). Every move is recorded before it is sent (`:1840-1867`), since a move is by position and must never be sent twice. The snapshot moves only when both sides were written and read back, nothing was withheld and no add of ours is in doubt (`:135-140`). A run that ends part way keeps its steps, and a continue starts at the first step not done.

### Size, growth and share of the work

Measured with `git show` on the last merge of each day, over 16 source files: the 13 `sync/pair_*.py`, `modules/outbound/pairs.py`, `write/playlist_pair.py` and `cli/sync_pair_step.py`. Complexity is every branch plus one for each top level definition, by my own count, so `plan_pair` reads 462 (461 branches) where the review's shared table says about 379.

| End of day | Source lines | Functions | Complexity | `plan_pair` lines | `plan_pair` complexity | Test files | Test lines |
|---|---|---|---|---|---|---|---|
| 12 Oct | 2,366 | 83 | 495 | 243 | 74 | 3 | 1,239 |
| 8 Nov | 9,291 | 258 | 1,896 | 677 | 197 | 19 | 11,951 |
| 6 Dec | 8,717 | 265 | 1,875 | 607 | 193 | 20 | 10,387 |
| 22 Dec | 10,973 | 335 | 2,401 | 658 | 209 | 30 | 14,065 |
| 24 Dec | 13,534 | 432 | 3,197 | 854 | 280 | 44 | 22,145 |
| 26 Dec | 15,300 | 489 | 3,854 | 1,137 | 414 | 54 | 29,986 |
| 28 Dec | 16,083 | 517 | 4,132 | 1,257 | 462 | 58 | 33,455 |

From 8 November to 22 December `plan_pair` stayed between about 600 and 680 lines. In the six days since, it nearly doubled.

| Week of | Commits touching `src` | On this engine | Share | Findings filed, all | Filed on it | Closed on it | Open on it after |
|---|---|---|---|---|---|---|---|
| 2 Nov | 198 | 82 | 41% | 272 | 93 | 16 | 83 |
| 9 Nov | 192 | 7 | 4% | 275 | 4 | 1 | 86 |
| 16 Nov | 292 | 21 | 7% | 184 | 4 | 0 | 90 |
| 23 Nov | 148 | 5 | 3% | 186 | 5 | 1 | 94 |
| 30 Nov | 327 | 1 | 0.3% | 436 | 1 | 0 | 95 |
| 7 Dec | 172 | 22 | 13% | 167 | 12 | 3 | 104 |
| 14 Dec | 135 | 8 | 6% | 127 | 6 | 0 | 110 |
| 21 Dec | 398 | 228 | 57% | 344 | 144 | 57 | 197 |
| 28 Dec, one day | 1 | 1 | | 2 | 1 | 2 | 196 |

- **December.** 260 of 977 source commits (27%) and 164 of 994 new findings (16.5%) were on this engine.
- **Fixes against features.** By commit prefix 220 `fix` to 103 `feat`, 2.1 to 1, over its whole life. By card, 265 commits for a finding to 116 for a unit, and 221 to 7 in the last week alone.
- **Open findings are not falling.** 110 were open on 22 December and 196 are now. 157 of them are ledger only and 39 earn an issue.
- **Tests.** Its 58 test files hold 3,838 of the suite's 33,976 cases (11%) and took 4,582 of its 8,837 test seconds (52%) in this review's Linux run. All of them passed.

## What is sound

- **The merge is pure, small and holds.** `merge` is 109 lines with no clock, file or network (`pair_merge.py:418-526`). I ran it on 219,583 random inputs, 878,332 merges, in 40 seconds. No order input ever changed which tracks were kept or removed, the order was always a permutation of the kept tracks, a first sync removed nothing, and a track held on both sides and in both bases was never removed.
- **Membership is decided apart from order.** The loop that fills `kept` (`:455-486`) ends before the leader is chosen (`:488-507`). Removals come from `kept` alone (`:521`, `:523`).
- **A missing thing is never read as removed.** Withheld, unread and withdrawn tracks are left out of the base (`pair_plan.py:388-404`), a short list plans no account removal (`:1078`), and an unreadable landing record is not read as no landing (`:1043-1048`).
- **The snapshot is honest.** It moves only when both sides were written and read back whole (`pair_write.py:130-140`). The project wrote this lesson down with its history in `docs/solutions/integration-issues/a-two-sided-sync-snapshot-moves-only-when-both-sides-were-written.md`.
- **It holds instead of guessing when a list is in doubt.** Such a pair is left out by name with its reason and the other pairs go on (`pair_plan.py:93-100`, `:526-528`). This is the right instinct. The order rules lost it.
- **The writes are careful.** Every row moved in rekordbox counts as a change, so an order is never written there without a rehearsal (`pair_cli.py:257-283`). The rekordbox write refuses unless the memberships still equal the plan (`write/playlist_pair.py:407-416`), touches membership rows only, commits through the guarded writer (`:447-449`) and is read back (`:467-480`). An account removal is never retried and its positions are proved first (`modules/outbound/tidal_account.py:1240-1301`).
- **Much of the complexity is real.** The provider serves old orders for minutes to hours, gives no operation id, swaps and withdraws releases, and always adds last. The rules for stale lists, own adds and swapped releases (families C, D and F below) answer things seen on the live account. `docs/cutover.md:2389-2390` records 32 of 182 orders left unfinished by one write.
- **The record keeping is unusually honest.** Each fix has a record, a table of mutations its tests kill, and often the result of a random search, including the cases it made worse (`docs/restart/r3106.md:59`). Of the 137 findings filed while fixing others, 103 say the same happened before the fix. They are mostly old holes found, not new damage.
- **The owner has already lowered the bar for order findings.** Since 27 December one that needs a stop, a skip or an unread track is ledger only (`docs/METHOD.md:104-108`). That slows the inflow and is a sensible first step.

## Findings

### PAIR-1. `plan_pair` is one 1,257 line decision that every change must edit

- **Severity:** CRITICAL, as a structure that already stops parallel work. It is not a data loss risk.
- **Status:** KNOWN AND OPEN for its length (R-1907, `docs/ledger/R-1793-R-2020.md:2551`, filed 22 November when it was 679 lines). NEW for the growth since and the contention.
- **Evidence:**
  - `pair_plan.py:46-1302`. By syntax tree it holds about 200 local names, 9 nested functions and calls to about 80 of the engine's own helpers. It ends in a `PairPlan` built with 63 keywords (`:1126`).
  - Fifteen flags and holders are set up at `:588-602`, and some are read 600 lines later (`:1188-1190`).
  - It asks the same few questions again and again: `short is None` or not 16 times, `judging` 20 times, `first_sync` 12 times.
  - All 20 open pull requests edit this function. GitHub reports 15 of them in conflict with `main` (read on 28 December at 17:53 UTC). Of the five it calls clean, a dry merge of 1944 with 1945 conflicts in `pair_plan.py`, `pair_write.py` and `docs/GUIDE.md`.
  - Three of them (1944, 1945, 1951) rewrite one statement, `pair_plan.py:792`, each in another way.
  - From 22 December, 229 of the 388 commits that touch `src` touch this engine (59%).
  - The project's own bar was no source file over 1,500 lines, met on 23 November (`docs/restart/u328.md:1-3`). `pair_plan.py` is at 3,023 and `pair_write.py` at 1,995. Only the command registry is held to that bar by a test (`tests/test_cli_contract.py:850-861`), and ruff's selection has no complexity rule (`pyproject.toml`, `select = ["E9", "F", "I"]`).
- **Why it matters as the code grows:** two people cannot change the sync at the same time, and a reviewer must hold about 27 conditions in mind to judge one line. Each merge costs a hand made join.
- **Recommended fix:** split it into stages that hand each other frozen records, keeping behaviour. It already runs in that order, so the seams exist:

| Stage | Lines today | Target module | Hands on |
|---|---|---|---|
| read both sides | 46 to 108 | `pair_observe.py` | `Observation` |
| match rows to tracks | 110 to 229 | `pair_match.py` | `Matched` |
| bases, provider edits, own adds | 231 to 530 | `pair_base.py` | `Bases` |
| who leads the order | 531 to 775 | `pair_order.py` | `OrderDecision` |
| where unjudged rows stand | 776 to 953 | `pair_place.py` | `Places` |
| merge | 954 to 973 | `pair_merge.py`, as now | `Merged` |
| writes and what the gate says | 975 to 1302 | `pair_plan.py` | `PairPlan` |

  First step: move the match stage, which reads nothing the later stages set. Two later places still change its dictionaries (`:333-335`, `:1018-1032`), and those hand on new values instead. Verify as laid out under What to do now. Then add a test that refuses a function over 300 lines in this package, with today's exceptions named. Pure stages can also be tested without driving the whole verb, which is what makes these tests half of the suite's time.
- **Effort:** M to L. **Risk of ignoring it:** the 20 open changes are joined by hand one after another, and every later feature that touches a pair waits behind them.

### PAIR-2. The order rules do not converge: each fix files more than it closes

- **Severity:** HIGH.
- **Status:** the lower bar for such findings is KNOWN AND ACCEPTED (`docs/METHOD.md:104-108`, 27 December). That the rule set itself does not settle is NEW.
- **Evidence** (counted from each ledger entry's `Found:` line and its unit record):
  - Since 20 December, 59 findings on the engine were fixed and 137 new ones about the engine filed while fixing them, 2.3 per fix. (Counting every finding those units filed, whatever it is about, gives 180 since 22 December.) Of the 59, 39 were about order or place and gave 105 (2.7 each). The other 20 gave 32 (1.6 each). 52 of the 59 filed at least one.
  - Chains run nine fixes deep, for example R-2996, R-3011, R-3020, R-3025, R-3038, R-3042, R-3049, R-3073, R-3104, R-3148.
  - 93 of the 137 name an earlier rule of this engine in their mechanism.
  - The 20 open pull requests close 20 findings and add 64 (new files under `docs/residuals/` in each).
  - The authors' own random searches say the same. After R-3110 was merged, 198 random histories met its rule: 90 better, 43 right before and after, 32 wrong before and after, 30 where the right end cannot be said, 3 worse (`docs/restart/r3110.md:27`).
  - One fix knowingly makes another case worse (`docs/restart/r3106.md:59`, filed as R-3167, `docs/residual-findings.md:71`).
- **The rules by family.** 123 distinct tags (81 R, 42 U) are cited 1,109 times in the 16 files. A branch is given to the nearest tag above it in its function, so read these as shares, not exact counts.

| Family | Tags | Branches | Share | In `plan_pair` |
|---|---|---|---|---|
| A. recovery of a stopped write | 22 | 623 | 17% | 57 |
| B. unread tracks | 25 | 685 | 18% | 215 |
| C. stale or short lists | 12 | 261 | 7% | 21 |
| D. whose add it was, own adds and dates | 13 | 333 | 9% | 42 |
| E. a skipped side, or an order never written | 5 | 117 | 3% | 17 |
| F. releases swapped, withdrawn or tied | 5 | 247 | 7% | 57 |
| G. matching, landing, downloads | 8 | 176 | 5% | 14 |
| H. pairing, discovery, folders | 16 | 363 | 10% | 7 |
| I. verb, gates, rehearsal, call budget | 15 | 230 | 6% | 4 |
| J. the plain merge | 2 | 11 | 0.3% | 9 |
| no tag | 0 | 703 | 19% | 18 |

  Families A to E answer one question, who moved this and is that still true. They hold 54% of all branches and 76% of those in `plan_pair`.
- **Why it matters as the code grows:** the rules multiply, they do not add. I count about 27 yes or no facts that feed the order decision, such as a stop on record, whether it wrote rekordbox, a skip since, a list younger than six hours, an unread track moved, or a row owed its place. Not all combine, but the space is far past what examples can cover (PAIR-4).
- **Recommended fix:** stop adding order rules now, then remove the need for them (PAIR-3 and What to do now). **Effort:** S to freeze, L to replace. **Risk of ignoring it:** at this rate the engine keeps taking half of all source work without the open count falling.

### PAIR-3. Four concepts are missing, so each rule stores one more fact of its own

- **Severity:** HIGH.
- **Status:** NEW. No record I found names the cause.
- **Evidence.** The record grew one field per finding. `OrderLeft` did not exist on 23 December, had 7 fields on the 24th, 10 on the 25th, 12 on the 26th and 14 on the 27th (`modules/outbound/pairs.py:146-195`). Three chains show how one fix makes the next:
  - **Is this list from before our last write?** R-3038 keeps the order a sync left. R-3041 adds `finished`, the 40 ways and the 40 readings. R-3061 adds `finished_at`. R-3084 adds `sent_at`. R-3085 adds `ways_before`, since a snapshot had cleared the rest. R-3086 adds `may_stand` and `added`. R-3143 is still open, for an order of which one track is new. Seven findings, one question.
  - **Whose move was it?** R-3042 keeps the unread tracks a write could not place. R-3049 finds that a later stop does not know of them, R-3073 that a stop with no skip before it does not either, and R-3060 and R-3074 that our own moves then read as a person's. R-3096, R-3102 and R-3104 follow, and R-3148 is open.
  - **Is there a stop?** R-3079 changed two rules from no stop on record to none left to finish. R-3081 did so again and sets the stop aside. R-3099 tried the same, found that it undid an order a person had made, and kept the first form (`docs/restart/r3099.md:24`). R-3114 reads it off the stop itself because of R-3081. So `plan_pair` now asks it in six ways: `stopped_write` (`pair_plan.py:539`, `:892`), `based_on` (`:805`, `:811`), `stopped` (`:792`, `:859`, `:912`), `passed_here` (`:794`), `finishing_still` (`:733`) and `ended` (`:670`).
- **The four concepts:**
  1. **An observation**, a list with its quality in one value: whole, short, may be old, has unread tracks, read when. Today these are separate variables asked again by each rule.
  2. **One place record per track and side**, who put it there and when: a person, this engine, the provider, or not known. Today it is spread over `OrderLeft.owed`, `OrderLeft.returned`, `OrderLeft.unseen`, `Pair.owed`, `Pair.returned`, `Pair.kept_off` and `row_order`.
  3. **One journal of the engine's own operations**, added to and never edited. Today the same history lies in about ten records, each cleared or replaced on its own condition (`modules/outbound/pairs.py:823-841`).
  4. **One arbiter of order.** `merge` picks the leader (`pair_merge.py:488-507`), but over five inputs that some 400 lines of `plan_pair` worked out before it.
- **Why it matters as the code grows:** a fact kept by one rule is not known to the next, so each new history needs its own field, its own condition and its own time to live.
- **Recommended fix:** introduce the observation and the journal as records first, filled beside the present fields, then let `pair_order.py` read only those. **Effort:** L. **Risk of ignoring it:** the next odd history adds the next field.

### PAIR-4. The simulation that finds the holes is written, thrown away and never committed

- **Severity:** HIGH.
- **Status:** NEW.
- **Evidence:**
  - The 58 files `tests/test_sync_pair*.py` hold 33,455 lines and 1,851 test functions. None uses `random` or a property testing library. The only exhaustive tests walk the orders of four tracks (`tests/test_sync_pair_stopped.py:32`, `:69`).
  - 48 of the 87 unit records from r29xx to r31xx mention a random search or a fuzz. No commit in this clone holds one (`git log --all`). `docs/METHOD.md`, `docs/DEVELOPING.md` and the build skill never ask for one.
  - Coarse coverage, by a keyword search of each test: of the 512 combinations of nine conditions (stop, skip, unread, stale, withdrawn, short, first sync, reorder on each side), the tests name 167. Only 20 test functions combine six or more, though the open findings live there.
  - The 17 scenarios under `tests/behaviour/` hold one stop, one late order, one skip and one short list, and none with an unread track.
- **Why it matters as the code grows:** every author rebuilds the tool, checks one rule with it and discards it, so nothing guards the next join. The cost is small. The review's own prototype drove 288 random histories of twelve steps through the real verb. Each took about two seconds of one core, so the whole set ran in four minutes in three processes. Eight ended wrong, none lost a track ([report](../architecture-review-report.md), ARCH-004).
- **Recommended fix:** commit a seeded walk (say `tests/test_sync_pair_sim.py`) of edits on both sides, skips, a stop at every step, and old, short, unread and withdrawn lists, and check:
  1. no track is lost that no person removed, at any step and not only at the end
  2. a removed track does not come back
  3. once edits stop and lists are true, a few syncs make both sides equal and the next plan is empty
  4. the final order is one side's order with the other's additions put in, never one nobody made
  5. with the account untouched, an order made in rekordbox survives any stop, skip or old list
  6. a stop, a skip or a bad list may delay the end but never change it
  7. planning twice at one moment gives one digest

  Seed it with the histories already written in the ledger. Run 50 on each pull request and thousands at night. **Effort:** M. **Risk of ignoring it:** PAIR-1 and PAIR-3 cannot be done safely.

### PAIR-5. Two fixes are joined by hand after the last review, and no gate runs the tests on the join

- **Severity:** HIGH.
- **Status:** the round cap (`docs/METHOD.md:86`) and a CI without the suite (`.github/workflows/ci.yml:3-18`, R-115) are KNOWN AND ACCEPTED. Their effect on one shared function is NEW.
- **Evidence:**
  - 13 records say in words that no reviewer read a merge or a join in this engine, for example `docs/restart/r3041.md:21`, `r3053.md:21`, `r3079.md:19`, `r3081.md:16`, `r3106.md:19`, `r3110.md:27`, `r3114.md:22` and `r3118.md:21`. Before the merge the author's own battery is the only check. The nightly run on a Mac comes after it.
  - Two joins changed another card's rule: `r3079.md:19` and `r3081.md:16` widened the condition on a stop.
  - A clean textual merge proves little here. 1943 and 1934 merge without conflict, yet 1934 changes which rows count as moved (`pair_plan.py:891`) while 1943 changes the function that computes them.
  - The project's own lesson says two changes to one function are to be run against each other's tests before either lands (`docs/solutions/integration-issues/a-two-sided-sync-snapshot-moves-only-when-both-sides-were-written.md:204`). No check enforces it.
  - The reason CI runs no suite is that parts of it need a Mac (`ci.yml:11-14`). These parts do not: all 3,838 pair cases passed on Linux in this review's run.
- **Why it matters as the code grows:** the more changes wait on one function, the more of the final code is written in joins.
- **Recommended fix:** land changes to `plan_pair` one at a time, each merged with `main` first, with the pair tests and the simulation required on the merged head in Linux CI (about 20 minutes on four cores today). **Effort:** S. **Risk of ignoring it:** a join undoes a rule and only a later random search finds it.

### PAIR-6. An order is replaced without being shown, and nothing puts one playlist's order back

- **Severity:** HIGH, for a cheap fix. The harm is a set's order lost, never a track.
- **Status:** NEW. The same gap for rows kept in place was found (R-2651) and closed (`docs/restart/u1186.md:41-45`). That entry says "nothing is written that the window does not show" (`docs/ledger/R-2603-R-2898.md:882-889`), which is not so for an order.
- **Evidence:**
  - A change of order reaches the gate as one item that holds only the length of the whole playlist (`pair_screen.py:690-691`, `:704-705`). None of the plan's 24 totals counts it (`:780-814`), and the message of a finished run names tracks added, taken off and queued, never an order changed (`pair_cli.py:1161-1182`).
  - The rehearsal alone says how many places moved, as one sum over all pairs (`pair_cli.py:376-382`). It is not a small number: one sync in December moved 419 places and another 176 (`docs/cutover.md:3981`, `:4014`).
  - The counts the menu bar app reads leave orders out too (`per_pair`, `pair_screen.py:967-986`). So when only the order changes, its approval window opens on "No track changes in rekordbox; approving records 1 playlist pair as synced on this side" and lists the pair with "no track changes on this side" (`app/Sources/CrateEngine/GateSummary.swift:268-269`, `:296-298`, `:327`). Approving it rewrites the order. The account gate has the same words. A closed Details section holds the bare item and which side leads (`app/Sources/CrateEngine/GateScreen.swift:203-227`, `pair_screen.py:1105`). No fixture in the app's tests holds a change of order. I read this and did not run the app.
  - Both earlier orders are in the held plan, which is deleted as the run ends (`pair_cli.py:1187`, `held_plan.py:205-211`), and the snapshot in the pair record is replaced. rekordbox goes back only as a whole database, "discarding everything after it" (`cli/registry_state.py:239-250`). The record keeps the account's earlier order for its own use, to know a late list by (`ways_before`, `pair_write.py:639-652`), and no verb puts it back.
- **Why it matters as the code grows:** the gate is the last brake on a wrong order, and by a search of their words 43 of the 88 open findings since R-2900 end in an order or a place undone. The brake does not say what it would catch.
- **Recommended fix:** count the tracks that change place on each side and name them, in the item, the totals and `per_pair`. The plan already holds every moved rekordbox row with its old and new place (`held_moves`, `pair_model.py:732-734`), so that side needs only to be shown. Say it in the app. Keep both earlier orders of every pair written, for 30 days, in a file of their own. Then add `crate sync pair --undo RUN`, which plans from that file and asks the same gates. Verify with an order only fixture in the app's tests and a behaviour scenario. **Effort:** S for the first three, M for the undo. **Risk of ignoring it:** a hand made order is lost with a person's approval on record.

### PAIR-7. Nearly half of the planner serves a case the records show once, and that once was the product's own reading mistake

- **Severity:** MEDIUM.
- **Status:** NEW as a cost. The records say openly that the case was never measured (R-1264, `docs/ledger/R-1100-R-1335.md:3328-3331`).
- **Evidence:** family B, unread tracks, holds 215 of the 461 branches in `plan_pair` and 25 rule tags. 57 of the 145 findings filed since 22 December are about such a track. In the sitting records I found one listing that named no title, on 5 November. It was a title written wholly in brackets, which our own reader dropped (`docs/cutover.md:1863-1864`), and U213 mended it the same day. The unit that began the family says the live producer "is unmeasured on the account" (`docs/restart/r1264.md:104-108`). At least eight later records say nothing live was asked for (for example `docs/restart/r3043.md:30`), and the sitting of 28 December met no such case (`docs/cutover.md:4373`).
- **Why it matters as the code grows:** it is the largest single family, and it multiplies with every other one.
- **Recommended fix:** measure first. Every plan already counts these tracks (`unread` in its totals, `pair_screen.py:809-810`), so one look at the runs on the Mac, or at the next sync, says whether they exist. Whatever the answer, keep R-1264's rule that such a track is never removed, and give up on its order: its row keeps the place rekordbox has, and the gate says so. **Effort:** S to measure, M to simplify. **Risk of ignoring it:** half the effort goes on a case that may not exist.

### PAIR-8. One moved list refuses every pair, after a check whose cost grows with every playlist

- **Severity:** MEDIUM today, and the first thing to break at 10x the data.
- **Status:** KNOWN AND OPEN (R-2784 for the full read, R-1242 for pairs with nothing to write). `docs/restart/u1144.md` keeps the refusal of the whole write as a conservative call.
- **Evidence:**
  - `check` reads each unfinished pair's account list and then raises once for all (`pair_check.py:305-316`, `:712-713`). On 28 December that was 978 calls for 240 pairs, about four each, with 15 tracks to write in all (`docs/cutover.md:4357`).
  - Of the eight syncs of every pair recorded from 18 to 28 December, three were refused whole after 852, 865 and 964 calls because one to six playlists had moved (`docs/cutover.md:4075`, `:4124`, `:4264`).
  - The default budget is 1,500 calls an hour (`core/config_schema.py:514`), which the check alone fills at about 370 pairs. The live setting was raised to 5,000 (`docs/cutover.md:4206`), filled at about 1,200.
- **Why it matters as the data grows:** 2,400 pairs need about 9,800 calls for the check alone, two hours at the live setting. Three of eight syncs were already refused at a tenth of that size, so most would be then.
- **Recommended fix:** check and write pair by pair. Leave a moved pair out by name, as the plan already does for one it holds, and let the digest cover each pair so a gate still approves exactly what is written. Skip the read for a pair with nothing to write whose snapshot already stands. **Effort:** M. **Risk of ignoring it:** more refused passes as pairs are added.

### PAIR-9. Planning writes state and reads the clock, so a plan cannot be replayed

- **Severity:** MEDIUM.
- **Status:** NEW.
- **Evidence:** `plan_pair` and its helpers write the pair record while planning at ten places (`pair_plan.py:1543`, `:2483`, `:2648`, `:2652`, `:2657`, `:2659`, `:2665`, `:2676`, `:2755`, `:2761`), read the clock at six (`:1536`, `:1544`, `:2082`, `:2658`, `:2672`, `:2748`) and hold a pair by raising from deep inside. Three of the engine's time windows are described as choices, not measurements (`pair_write.py:819-833`). 11 of the 58 test files must patch the clock.
- **Why it matters as the code grows:** a rehearsal, a second plan or a bug report cannot be rerun from its inputs, and a simulation has to patch the clock in several modules.
- **Recommended fix:** pass `now` in, and return the readings to keep as part of the plan, written by the caller. **Effort:** M, best done with the split. **Risk of ignoring it:** faults that show only at certain hours stay hard to reproduce.

### PAIR-10. After a stop, a skip or an old list, membership can still be wrong for one sync

- **Severity:** MEDIUM.
- **Status:** KNOWN AND OPEN (R-3143, `docs/ledger/R-2899-R-3162.md:4734`, pull request 1979, and five more below).
- **Evidence:** 22 of the 145 findings filed since 22 December are about which tracks a side holds. All needed a stop, a skip, a failed request or an old list. 17 are closed, among them the three that took a right track off both sides (R-2942, R-2995, R-2996). In the five still open (R-3010, R-3033, R-3034, R-3062, R-3091) a track comes back, is recorded as missing, or has to be added or taken off once more, and each entry says no track is lost.
  Membership and order are apart inside `merge`, but not in what feeds it. After a stop the membership base is read from the stop's order record (`pair_plan.py:278-292`, `:409-413`, `pair_stopped.py:684-727`). R-3143 drives the case: an old list taken for the landing of a stopped order "also takes 5 out of rekordbox, and the next brings it back. No track is lost in the end" (`docs/ledger/R-2899-R-3162.md:4740`).
- **Every path that can remove a track, and its guard:**

| Path | Guards |
|---|---|
| the merge names it | not on a first sync, not when withheld, unread or withdrawn, not when added later (`pair_merge.py:455-486`) |
| the plan passes it on | rekordbox only from `remove_rekordbox` (`pair_plan.py:1061-1063`), the account only from a whole list (`:1078-1088`) |
| a person approves it | counted and named on the gate, bound to a digest, the rekordbox half rehearsed |
| just before the write | every list read again (`pair_check.py:244`), and one put back by hand refuses (`:725-743`) |
| the rekordbox write | memberships must equal the plan (`write/playlist_pair.py:407-416`), one guarded commit. The row stays in the collection |
| the account write | positions proved from past the start, sent once, read back (`modules/outbound/tidal_account.py:1240-1301`) |
| the order writes | `renumber` keeps every membership it was not told about (`write/playlist_pair.py:299-322`), an account move changes a place only (`tidal_account.py:1186`) |

- **The worst realistic result of an order fault** is an order made by hand replaced on one or both sides, or a half done order copied into rekordbox and the pair called synced. For a set prepared for a night that is real harm (PAIR-6), though no track or file is lost. Nothing in the engine caps how many tracks one sync may take off, so the counts on the gate are the only brake there.
- **Recommended fix:** land 1979. Take the membership base after a stop from the journal of adds and removes, never from an order. Refuse a pair that would lose more than, say, half of its tracks unless it is named. **Effort:** S, then part of the split. **Risk of ignoring it:** small, and seen in the next sync.

### PAIR-11. A person cannot learn the order rules or steer them

- **Severity:** MEDIUM.
- **Status:** NEW.
- **Evidence:** the guide's section on this verb is 528 lines and 7,918 words (`docs/GUIDE.md:3208-3735`). `CONCEPTS.md` defines the pair and its snapshot (`:491`, `:523`) but not a leading side, a stopped order, an order left, or a place owed. The gate needs a 208 line function to state its facts and a 349 line one for its warnings (`pair_screen.py:1019`, `:1230`). No option lets a person say which side leads, though the engine often cannot know. One sentence of many shows the size of the contract: "Where no later sync finished with a side skipped, the order made last in rekordbox still leads where you put rekordbox in the order Tidal stands in, or stood in before that sync wrote there, or where you have since taken out of rekordbox the track you moved, or every one it passed, that it held at the last sync that wrote both sides" (`docs/GUIDE.md:3431-3435`).
- **Why it matters as the code grows:** a rule nobody can predict cannot be checked by the person it serves, and each new rule adds a sentence to the guide.
- **Recommended fix:** `crate sync pair ID --order rekordbox` or `--order account` for one run, as the first piece of the declared rule. **Effort:** S to M. **Risk of ignoring it:** a wrong order is noticed late and rebuilt by hand.

### PAIR-12. Costs that grow with the square of the data: the pair record, the order walks, the database copies

- **Severity:** LOW today, MEDIUM at 10x the data.
- **Status:** NEW, except the size of the copies, which is KNOWN AND OPEN (R-2721, `docs/ledger/R-2603-R-2898.md:2084-2090`).
- **Evidence:**
  - `_write` serialises every pair at each change (`modules/outbound/pairs.py:702-736`). Measured on made up data, on a busy machine: 240 pairs of 50 tracks are 2.1 MB and one change takes 0.1 s. 2,400 pairs, a tenth of them holding 40 ways, are 45 MB, 2.6 s a change and 0.8 s a read. A pair with nothing to write still costs two reads and one change, so a sync of 2,400 pairs would spend close to three hours on this file.
  - `passed` builds every order between two orders (`pair_stopped.py:927-939`). Asking 40 ways of a 600 track playlist takes 0.9 s.
  - Each pair whose rekordbox half is written opens its own session with its own whole copy of the database (`write/playlist_pair.py:432-438`, `write/trees.py:686-696`), 0.29 GB in the measured library. R-2721 counts all pairs of a sync as one write. A sync that writes 50 pairs copies about 15 GB.
- **Recommended fix:** one row per pair in SQLite, one write per pair per run, and one database copy for the whole rekordbox half. The quadratic walk goes with the order rules. **Effort:** M. **Risk of ignoring it:** little this year at 240 pairs.

### PAIR-13. An older copy silently drops the fields that now decide who leads

- **Severity:** LOW.
- **Status:** KNOWN AND ACCEPTED (`modules/outbound/pairs.py:17-20`), on a reason that no longer holds.
- **Evidence:** `PAIRS_VERSION` is still 2 (`:41`). The docstring says a copy that drops an unknown field "costs a pair read by time, never a playlist made twice". Since then the dropped fields came to decide which side's order wins. `_pair` ignores keys it does not know (`:526`) and `_write` rewrites every pair, so one change by an older copy strips the newer facts from all of them. An installed release and a checkout do work on one library in one sitting (`docs/cutover.md:4044`).
- **Recommended fix:** keep unknown keys and write them back, or raise the version so an older copy refuses. **Effort:** S. **Risk of ignoring it:** one order lost after an old copy runs.

### PAIR-14. `merge` does not assert what it needs from its caller

- **Severity:** LOW. **Status:** NEW.
- **Evidence:** the leading order is `account.listed or account.keys` (`pair_merge.py:508-515`). If `listed` leaves out a track only the account holds, the track is neither in the order nor named as an addition, with nothing said. I drove this once. `plan_pair` keeps the promise (`pair_plan.py:927-930`, `:946-953`), and nothing checks it.
- **Recommended fix:** assert that the final order holds every kept track, and raise otherwise. **Effort:** S. **Risk of ignoring it:** a later edit of the 178 lines that build `listed` drops an addition in silence.

## What to do now

### The 20 open pull requests

All 20 edit `plan_pair`. Together they add 969 lines to `pair_plan.py` and remove 155, and add 5,644 lines of tests.

| PR | Finding | What it is about | Lines in `pair_plan.py` | New findings | Merges with `main` |
|---|---|---|---|---|---|
| 1979 | R-3143 | old list taken for a landed order, can take a row out for one sync | +22 -8 | 2 | yes |
| 1946 | R-3113 | a replaced row goes back when moved, no stop, skip or unread track needed | +53 -10 | 5 | no |
| 1967 | R-3140 | the message of a pair left out names the wrong age | +2 -1 | 2 | no |
| 1934 | R-3111 | unread track moved while the plan waits at its gate | +200 -28 | 4 | yes |
| 1957 | R-3121 | unread track moved after a stop | +107 -11 | 4 | no |
| 1989 | R-3148 | order undone after a stop and then a skip | +87 -0 | 2 | no |
| 1988 | R-3150 | withdrawn track loses its place after a skip and then a stop | +73 -13 | 4 | no |
| 1966, 1961, 1960 | R-3130, R-3133, R-3132 | three forms of a row placed before an unread track | +146 -25 | 12 | no |
| 1964 | R-3126 | an old list after a skip undoes rekordbox's order | +69 -0 | 4 | no |
| 1987 | R-3151 | withdrawn track first missed by a skip goes last | +60 -13 | 4 | no |
| 1943, 1944, 1945 | R-3115, R-3117, R-3116 | whose place an unread track stands in after a skip or stop | +80 -20 | 9 | yes |
| 1951, 1947 | R-3120, R-3108 | an unread track or a new order put back after a skip | +33 -11 | 6 | no |
| 1958, 1959, 1968 | R-3124, R-3123, R-3137 | a second stop, a finish from an old list, the wrong leader | +37 -15 | 6 | no |

18 of the 20 need a stop, a skip or an unread track first. Filed today, all of those but perhaps R-3143 would be ledger only. Landing all 20 would close 20 findings and file 64.

### Options

| | What | Cost | For | Against |
|---|---|---|---|---|
| a | freeze the order rules, land a few, close the rest as ledger only | S | stops the growth at once | the known odd orders stay |
| b | split `plan_pair` into stages, same behaviour | M to L | ends the contention, makes the rules readable | keeps every rule |
| c | one declared order rule and a journal, after a and b | L | removes most of families A, B and E, about 60% of the function's branches at most | some reorders wait for a tap |
| d | rewrite as a pure state machine driven by the simulation | L or more | cleanest | risks the good half, and nothing yet proves it equal |

**I recommend a, the simulation, b and then c, in that order.** Not d first. The safe parts of this engine were paid for with live sittings, and a rewrite would put them in play again.

1. **This week.** Do the first three parts of PAIR-6, so a wrong order is seen before it is approved and the old one is on file to put back. That takes most of the pressure off every order finding still open.
2. **At the same time, freeze.** Land 1979, 1946 and 1967. Close the other 17 as ledger only and keep each driven history as a seed for step 3. This departs from the sentence that cards already filed are finished (`docs/METHOD.md:108`), so it is the owner's to decide.
3. **Then a few days for the simulation** of PAIR-4, run on `main`. Its failures by family are the real size of the problem.
4. **Then the split** of PAIR-1. Prove behaviour kept with four checks: the 58 test files, `scripts/behaviour_compare.py` between base and head after adding about ten scenarios it lacks (unread, a skip and then a stop, a late list after a skip), `scripts/killset.py rows --after` and `check` over the recorded kills, and the same simulation seeds giving the same plan digests on both.
5. **Then the rule.** For an ordered pair one side owns the order, rekordbox unless the pair says otherwise. A reorder on the other side is taken only when the last sync was whole, this list is whole and settled, every track reads and the owner's side did not change. In any other case tracks sync, the owner's order stands, and the gate offers the other order as one choice.
   - After a stop there is then nothing to infer. The next sync reads the account, compares it with the owner's order and sends the moves that are left. A list that may be old still waits, as now.
   - Run the new rule beside the old one for a few sittings, print where they differ, and only then switch.
   - Delete `order_left`, `order_ways`, `read_past`, `ways_before`, `returned` and `owed`, raise `PAIRS_VERSION`, and make older copies refuse.

**What the owner would have to accept.** The guide promises today that the order made last leads, on whichever side, also after a skip or a stop (`docs/GUIDE.md:3406-3410`). The new rule keeps that promise for the ordinary case only. After a stopped or skipped sync a reorder made on the account waits for a tap instead of being taken, and a track with no title keeps rekordbox's place. The recorded direction makes rekordbox the editor for what the product derives and keeps custom playlists equal on both sides (`docs/plans/2026-10-15-1330-feat-rekordbox-tidal-parity-plan.md:26`). I found no decision that says whose order must win after a stop, so this one is open to make.

## What breaks first at scale

1. **Parallel work on `plan_pair`.** Already broken: 15 of 20 open changes conflict (PAIR-1, PAIR-5).
2. **The count of order rules.** 5x the present rules cannot be reviewed or covered by examples, and their tests already take half of the suite's time (PAIR-2, PAIR-4).
3. **The check at 10x the pairs.** About 9,800 calls, two hours, and one moved list throws it all away (PAIR-8).
4. **The pair record and the database copies at 10x the pairs.** Hours of rewriting one document, and a copy of the whole database for each pair written (PAIR-12).
5. **A person's grasp of the rules.** 528 lines of guide today, no way to say which side should lead, and an approval window that does not mention order (PAIR-6, PAIR-11).

## Not checked

- I ran none of the project's tests and no `crate` command. The figures on test time and results come from the review's own full run on Linux, on a machine other work was using.
- The simulation speed is from the review's own prototype, not mine.
- The app was read, not run.
- Nothing was checked on a live account or in rekordbox. That an unread track was met only once is read from the records, not from an account.
- The family table follows the nearest tag above each branch. A branch under the wrong comment is counted wrongly, and 19% carry no tag.
- The chain counts trust the `Found:` line of each ledger entry. 107 of 3,175 entries had no date I could read and are left out of the weekly table. Which entries end in an order undone, and which are about membership, was sorted by their words.
- The 27 conditions are my count by reading. I did not work out how many combinations can really occur.
- I tried two pairs of the open pull requests for conflicts, not all 190.
- Timings were taken once or twice while the test suite used every core, so read them as orders of size.
- I did not measure how much of family A could go with the declared rule. The 60% in option c is a ceiling from the branch counts of families A, B and E.
