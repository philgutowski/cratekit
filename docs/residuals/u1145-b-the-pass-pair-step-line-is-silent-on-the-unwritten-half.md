---
title: The pass's pair step names a pair run answered in part without saying its approved rekordbox half is unwritten
found: at the review of #1594, U1145, 2026-12-18.
issue: no
---

**The mechanism.** `crate sync land --pairs`, which the night pass and the menu bar app's Sync run, finds a pair run waiting at `sync.pair.account` with `sync.pair.rekordbox` answered `apply` and says it waits answered in part and is left as it is (`src/cratekit/cli/sync_pair_step.py`, the `PAIRS_ANSWERED` line). Nothing in that line says the approved half has not been written; U1145 put that on the gate's screen, the stop's warning and `crate status`, and left the pass's step alone since #1593 changes the same file.

**Measured cost.** Driven at round one on fixtures: the pass's summary line reads as a run left for an answer, true, but a reader of the night's report alone is not told the rekordbox half is unwritten.

**Closes when:** the pass's answered in part line names a rekordbox half approved and unwritten, as `crate status` does. Ledger only: a wording gap in a report.
