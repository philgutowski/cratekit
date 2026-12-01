---
title: A phone's Approve holds its request open for the whole apply, rehearsal included
found: at the build of #1205, U1010, 2026-12-01.
issue: no
---

**The mechanism.** `POST /api/v1/approve` runs the apply in the request's own thread, under the one apply lock, and answers when it ends, rehearsal on a copy included. A phone that locks its screen or loses the connection meanwhile gets no reply; the apply carries on and is kept as the last run, and the status reads `applying` while the lock is held, then the last apply, so the next status read says what happened.

**Measured cost.** Not driven on a real phone. On a large library a phone may show "The Mac did not answer." for an apply that then succeeded.

**Closes when:** the Approve is answered at once with the run started, as the unattended runner is kicked, and the phone follows `applying` to the end. Ledger only.
