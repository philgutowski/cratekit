---
title: A job whose verb was removed is refused as a defect to report, and two other verbs still send a person to that refusal
found: at the review of #1367, U1073, 2026-12-23.
issue: no
---

**The mechanism.** U1073 removed `crate sync labels`, so `crate job resume` on
a sweep it queued refuses with `internal-error`, "which this build does not
register", and the default remedy, report a defect. The removal was on purpose,
so that advice is wrong, and the way out, `crate job cancel JOB_ID`, is not
named. Two messages lead there: `crate account rebind`, held by a queued one,
offers `crate job resume` or `crate job cancel`, and `crate label import NAME
--job` on one says to resume it with `crate job resume`.

**Measured cost.** Driven on a queued and a failed job: one dead end step and a
wrong remedy, with nothing changed or spawned. Nobody is blocked, since the
cancel works, and a rebind got past its open work check after it. The two jobs
known to exist were dropped by Phillip, who was offered this refusal.

**Closes when:** the resume of a job this build does not register says its verb
may have been removed and names the cancel for an open one. Ledger only.
