---
title: The swipe apply rehearsal witnesses the live database, not the installation state
found: at review round one of #1155, U991, 2026-12-01.
issue: no
---

**The mechanism.** `swipe/apply.py: rehearse` witnesses the live database file set before and after, as `crate intake land --rehearse` does, but not the installation state the redirection (`intake/rehearsal.py: redirected`) points away from. With the redirection made a no op, the rehearsal's removal wrote `rekordbox_versions.json` into the live installation state and the witness passed.

**Measured cost.** None as shipped: the redirection is in place, and the only new file up to the gate is the run record (driven). A guard that kills no test.

**Closes when:** the rehearsal module witnesses the installation state too, for every verb that rehearses. Ledger only.
