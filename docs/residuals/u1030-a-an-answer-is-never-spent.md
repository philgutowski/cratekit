---
title: A mytags-vocals apply answer is never spent, so the same run writes again with no new answer
found: at the review of #1268, U1030, 2026-12-01.
issue: no
---

**The mechanism.** The confirm gate's digest covers the cut and the planned items, never what the library already holds, so it is equal before and after its own apply. Continuing the same run again after the tags were taken off writes them back with no new answer, and a second session record. `gates.record` lets a later answer replace a recorded `abort` on any gate, this one included.

**Measured cost.** Driven with a SQL delete standing in for a hand in rekordbox, then the same run continued: exit 0, 2 written. Replaying an old run is a deliberate act, and a fresh run would show the same screen and write the same rows, so the reachability through a person is unmeasured.

**Closes when:** an applied gate is spent, so a later continue of the same run asks again. Ledger only.
