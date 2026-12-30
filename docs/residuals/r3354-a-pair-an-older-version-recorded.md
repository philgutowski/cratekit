---
title: In a paired playlist last synced by a version from before 2026-12-29, another row of the same recording put in after its track was taken off Tidal is still taken out
found: at the review of R-3354, #2089, 2026-12-30.
issue: yes
---

**The mechanism.** Such a pair's record names no row beside a track (`pairs.Pair.matched` is empty), so nothing on record tells a row put in after the track went from one a sync has already seen as its. `pair_plan._another_put_in` reads only a track that record names, and leaves the rest as they were.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3354: a pair with no such record, `t3` taken off Tidal, row 3 taken out of rekordbox and 9, of its recording, put in. The next sync takes 9 out, and neither playlist has the track; its file and its row in the collection stay. A whole sync with nothing to write does not end the state, nor one that skipped a side or stopped. A whole sync that writes does, or one that finishes what such a sync began.

**Closes when:** a whole sync records which rows it read beside their tracks though it writes nothing else, so one ordinary sync brings an older pair up to date. An issue: every pair last written before that version is in this state, and no skipped or stopped sync has to come before it.
