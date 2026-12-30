---
title: Another row of a recording a person adds beside the first after their track was taken off Tidal is taken out too where a sync that skipped Tidal or stopped comes next
found: at the review of R-3354, #2089, 2026-12-30.
issue: no
---

**The mechanism.** The first row is read as the track and the added one as a row of none, so the plan makes no call that names it, and `pair_write` keeps it in the pair's record among the rows seen beside the track (`PairStore.saw_rows`). The next plan reads it as standing before the track went.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3354: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal; 9, of 3's recording, added with 3 still there; a sync that skipped Tidal, which takes 3 out. The next whole sync takes 9 out, and neither playlist has the track. With no such sync between, or one that skipped rekordbox, both keep it.

**Closes when:** a row of a track a person is known to have taken off is not named there. The review drove that in a tree of its own over 12 scripts, and not over the suite. Ledger only, as the card's brief asks of a rare finding that a skipped or stopped sync has to come before. METHOD's bar as written would give it an issue, since the track is left on neither playlist; its file and its row in the collection stay.
