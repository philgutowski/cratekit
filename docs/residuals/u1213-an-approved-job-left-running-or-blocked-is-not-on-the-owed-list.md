---
title: An approved job a dead driver left running, or one that is blocked, is not on the owed list
found: at the round one review of #1972, U1213, 2026-12-27.
issue: no
---

**The mechanism.** The `approved-not-run` kind of `crate status --owed` lists queued jobs alone, as card #1972 asks. A driver killed inside its item leaves the job `running` until the next resume moves it, and a job that stopped for a refusal a person can clear is `blocked`. Neither is listed, though each still holds an approval nobody finished.

**Measured cost.** Read, not driven on a library. `crate job list` shows both, and the same resume command finishes the first.

**Closes when:** the kind reads every open job that carries a gate run, saying which state it is in, without naming one a live driver holds. Ledger only.
