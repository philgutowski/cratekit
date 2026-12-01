---
title: A destination through a symlink loop is now an internal error where it was a permission refusal
found: at the review of #1133, R-2150, 2026-12-01.
issue: no
---

**The mechanism.** `preflight.away_slot` resolves the path, and Python raises `RuntimeError` on a symlink loop. Every site moved onto `config.mkdir_mounted` now asks it first, so U982's residual over state folders widens to destinations.

**Measured cost.** Driven with the real binary: `skills install` into a folder that links to itself exits 1, "internal-error ... this is a defect; report it", where the base exits 30 `path-permission-denied`. The loop was hand made; whether a real library holds one is unmeasured.

**Closes when:** `away_slot` reads a loop as a path it cannot judge and lets the mkdir answer, with a test. Ledger only.
