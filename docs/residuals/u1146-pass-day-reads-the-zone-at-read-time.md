---
title: A pass's day is read in the zone the machine has when its landing plans, not the zone it began in
found: at the review of #1595, U1146, 2026-12-18.
issue: no
---

**The mechanism.** `batch_name.pass_day` turns the UTC instant a pass's name carries into a local day with `astimezone()` when the landing plans, so a machine whose zone changes between the pass's start and its gate's answer (travel) reads another day for the same pass.

**Measured cost.** Driven by the round one review: a pass begun at 01:08Z reads the 17th in New York and the 18th in Berlin. The landing then plans other names, its gate reads `decision-stale` and the pass rehearses again, as before U1146. Nothing is lost or written wrongly.

**Closes when:** the pass's local day is recorded once when the pass begins and read back by its landing. Ledger only.
