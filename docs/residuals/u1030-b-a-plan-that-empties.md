---
title: A mytags-vocals run whose plan empties after its gate keeps reading as waiting at that gate
found: at the review of #1268, U1030, 2026-12-01.
issue: no
---

**The mechanism.** `metadata mytags-vocals --apply` returns before the gate when the plan adds no value. A run stopped at the gate whose plan then empties (a vocal reading lowered) continues OK with nothing to write, but the run record keeps `open_gate` and its kept screen, and an answered `apply` stays recorded and binds a later equal plan. Since the fix round, a plan that a hand No empties after its `apply` answer also returns OK with nothing written, where round one's head refused it `decision-stale`: the early return sits before `ctx.gate.require`, so the digest is never compared.

**Measured cost.** `run show` and the sibling warning name a gate the verb no longer asks. No write is wrong. Driven at the review.

**Closes when:** the verb settles the open gate when it returns early over an empty plan. Ledger only.
