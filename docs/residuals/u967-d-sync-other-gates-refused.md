---
title: The menu bar app shows sync land's own vocals gate as a refusal it cannot continue
found: at the review of #1086, U967, 2026-12-01.
issue: no
---

**The mechanism.** On a profile with the vocals module, `sync land` can stop at its own gate (`sync.land.without-vocals`), exit 10, outcome `blocked`, resumable. `SyncEnding` reads any refusal as `refused`, showing the cause's message and `remedy: answer-decision`, with no run id, and Sync then starts a fresh pass, which asks the gate again.

**Measured cost.** Driven by the round one reviewer on the full profile. Phillip is told the pass was refused, and Sync alone cannot get past the gate; the session's `crate run decide` and `crate --run` do, as before.

**Closes when:** the gate view card (#1087) shows and answers that gate and continues the pass with `--run`. Ledger only.
