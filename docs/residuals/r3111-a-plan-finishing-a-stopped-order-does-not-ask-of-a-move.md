---
title: A sync pair plan that finishes a stopped order does not see a move on Tidal of a track with no title or artist, where another sync finished that order while its gate waited
found: at the review of R-3111, #1929, 2026-12-28.
issue: no
---

**The mechanism.** A plan that finishes a stopped order counts no such move (R-3054), so it holds nothing for the check to ask of (`pair_model.PairPlan.unread_move`). Where another sync finishes that order first, a plan made now would count one, and the check does not.

**Measured cost.** Two of the reviewer's random histories on fakes through `sync pair`, with the same end as on `main`: a sync stopped at an add, the plan that finishes it shown, another sync finished it whole, then the track with no title moved on Tidal and the old gate approved. The write goes ahead and that move is undone. No track is lost.

**Closes when:** the check asks of such a move once the stopped order is finished by another sync, driven through `sync pair`. Ledger only, by METHOD's rule on song order findings: a stopped sync and a track with no title come before it.
