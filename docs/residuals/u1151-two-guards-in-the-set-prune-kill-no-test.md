---
title: Two guards in export set's prune kill no test, its failure clause's empty case and plan_set's own prunable layer
found: at the review of #1608, U1151, round two, 2026-12-19.
issue: no
---

**The mechanism.** `set_cli._set_failed` says "and N track(s) taken off" only
when something was taken off; mutated to say it always, 175 tests pass, so a
failure after the adds alone would say "and 0 track(s) taken off".
`sets.plan_set` asks `prunable` again behind `plan_from_wanted`, its only
caller with `take_off`; deleting that layer kills nothing, and `prune.apply`
asks the ledger again before any removal.

**Measured cost.** Neither has a reachable user cost: the first is cosmetic,
the second is covered by the layer before it and the one after.

**Closes when:** a test drives a removal that fails before any chunk lands and
asserts the clause is absent, and a direct `plan_set(take_off=True)` call on no
set asserts the refusal. Ledger only.
