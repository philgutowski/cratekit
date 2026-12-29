---
title: The first files backup after upgrading can fail between archiving an older mirror's store log and sending the whole copy
found: at the review of #2013, U1231, 2026-12-29.
issue: no
---

**The mechanism.** A mirror written before U1231 holds a store as a database and
its log. The first run after archives the log, then sends the whole copy, since a
log left beside the new copy would be replayed over it. If the send fails, the
mirror's copy lacks what its log held until the next run.

**Measured cost.** Driven with the send made to fail: the run says it failed, no
age is published, the log is whole in the dated archive, and the next run sends
the store whole. It can happen once per library.

**Closes when:** the failure names the log it archived, or once no mirror from
before U1231 is left. Ledger only.
