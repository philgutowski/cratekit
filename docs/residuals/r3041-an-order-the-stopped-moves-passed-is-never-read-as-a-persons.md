---
title: After a sync finished a stopped sync pair's moves with a side skipped, a Tidal order a person makes that Tidal stood in earlier is still undone
found: at the build of R-3041, #1853, 2026-12-24.
issue: yes
---

**The mechanism.** Once such a sync finished the order, another order on Tidal is a person's, except one Tidal is known to have stood in since the last whole sync: the snapshot's, where any stop's moves or a later sync's began, went and passed through, or one a sync read there before a later one wrote or took another. Tidal can serve any of those again, and nothing in a list says which it is (`pair_plan._since_finished`).

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its first move and a sync that skipped rekordbox finished it; Tidal put to 2, 1, 3, 4 or 3, 2, 1, 4: the next sync that writes leaves both sides 4, 3, 2, 1, as before #1853. Put to 1, 2, 3, 4 the pair is left out and nothing is written, as before. New with #1853: finished as 1, 3, 4, 2 instead, which passes 4, 2, 1, 3 and 3, 4, 2, 1, Tidal put to either was taken once syncs that skipped Tidal had read it settled, and is now undone. No track is lost, and an order Tidal is not known to have stood in leads.

**Closes when:** a list says when it is from, or six hours past the finishing sync such an order is read as a person's, driven through `sync pair`. An issue: the order a person made is undone and the pair said synced. Until then an old order is never read as a person's, which #1853 asked for.
