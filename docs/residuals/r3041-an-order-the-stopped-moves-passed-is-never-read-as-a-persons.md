---
title: After a sync finished a stopped sync pair's moves with a side skipped, a Tidal order a person makes that Tidal stood in earlier is still undone
found: at the build of R-3041, #1853, 2026-12-24.
issue: yes
---

**The mechanism.** Once such a sync finished the order, another order on Tidal is a person's, except one Tidal is known to have stood in before: where the stopped moves began, one they or a later sync's moves passed through, the snapshot's, or one read before that sync. Tidal can serve any of those again, and nothing in a list says which it is (`pair_plan._since_finished`).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, but where syncs that wrote nothing had read the stopped playlist settled off its way first, when `main` takes the order. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its first move and a sync that skipped rekordbox finished it; Tidal put to 2, 1, 3, 4 or 3, 2, 1, 4: the next sync that writes leaves both sides 4, 3, 2, 1. Put to 1, 2, 3, 4 the pair is left out and nothing is written, as before. No track is lost, and any other order leads.

**Closes when:** a list says when it is from, or six hours past the finishing sync such an order is read as a person's, driven through `sync pair`. An issue: the order a person made is undone and the pair said synced. Until then an old order is never read as a person's, which #1853 asked for.
