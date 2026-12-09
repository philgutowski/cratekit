---
title: A pair job cancelled after its track landed by another route lets sync pair queue the track again
found: at the review of #1428, U1090, 2026-12-09.
issue: no
---

**The mechanism.** The new step (U1090) is asked only for a track some pair job still holds, a job that has not failed or been cancelled. A track landed by a route other than its job's, whose job is then cancelled before the next `sync pair`, is held by no job, read by no step if its landing named no INBOX playlist, and queued again. `sync land`'s left open check recommends cancelling stale jobs.

**Measured cost.** Driven at review: cancelling the job after such a landing gave `queued ['t40']`, the same on `main` before U1090. Whether the new job downloads the track again, or `intake missing` calls it owned, is unmeasured. The left open line now says to leave the job open until the next `sync pair`.

**Closes when:** the step also reads tracks a cancelled pair job held, or a cancel names the tracks a landing since already brought in. Ledger only.
