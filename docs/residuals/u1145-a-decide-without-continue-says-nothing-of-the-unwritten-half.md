---
title: A pair run's account gate answered by run decide without --continue says nothing of the rekordbox half it has not written
found: at the review of #1594, U1145, 2026-12-18.
issue: no
---

**The mechanism.** `crate run decide RUN sync.pair.account skip` with no `--continue` records the answer and runs no verb, so nothing is written. Its envelope carries no warning that the approved rekordbox half is still unwritten, the run then has no open gate, and `crate status` and the pass's `sync_pair_step.pair_runs()` no longer list it. The pass's own `OpenRun.clears` command has this form, on purpose, to clear a run.

**Measured cost.** Driven at round one on fixtures: exit 0, no warning, no status line, nothing written. The next pass plans afresh and offers the same adds again, so nothing is lost; a person who expected the half written is told nothing either way. The crate-sync skill and the guide answer with `--continue`.

**Closes when:** `run decide` on `sync.pair.account` without `--continue`, over a run whose rekordbox half is approved, says that nothing was written and names the continue. Ledger only: a wording gap, no false claim.
