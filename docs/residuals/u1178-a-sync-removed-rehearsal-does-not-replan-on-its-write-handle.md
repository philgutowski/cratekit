---
title: A sync removed rehearsal calls commit_removal on the frozen rows and never runs apply_removed's replan on the write handle
found: at the review of #1681, U1178, 2026-12-22.
issue: no
---

**The mechanism.** The brief asks the rehearsal to call no account, and the
live replan needs the account's reads, which the frozen plan does not hold.
So `rehearse_removed` takes the frozen rows out of the copy with
`commit_removal`, and the apply's replan and its digest check on the write
handle run only at the live apply.

**Measured cost.** Not driven. A defect in that replan would first show at
the live apply after an `equal` verdict; the apply still refuses with
nothing written (`decision-stale`).

**Closes when:** the frozen plan carries what the replan reads, so the
rehearsal runs `apply_removed` itself. Ledger only.
