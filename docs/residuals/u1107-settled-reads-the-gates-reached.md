---
title: A pair run is read as settled when every pair gate it reached is answered, not both of its gates
found: at the review of #1474, U1107, 2026-12-10.
issue: no
---

**The mechanism.** `sync_pair_step.kind_of` calls a run settled when every pair gate it reached (offered, screened, answered or held open) holds an answer and one binds a moved offer. The brief says every gate. The review drove the real verb to the case: the rekordbox gate answered, then the plan moved before the account gate was reached. Such a run is now planned past under a new run instead of left, and its parametrized test name, `every_gate_answered`, overclaims for that case.

**Measured cost.** None found: the run's only answer binds a plan its next resume refuses as stale, so leaving it would block the pair step as sitting 125's run did; the pass names it with the command that clears it and writes nothing to it.

**Closes when:** the brief's wording or the test's name says the gates a run reached. Ledger only, a wording finding.
