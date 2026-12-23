---
title: An order of newly added tracks alone, made in rekordbox after a sync pair whose only add landed and raised with no order owed, is undone
found: a fuzz of the stopped write at the build of R-3011, #1828, 2026-12-23.
issue: no
---

**The mechanism.** A first add request that fails with no order owed keeps nothing, as #1828
asks. A track of it that landed is then new on both sides, so where a person moves only such
tracks in rekordbox before the next sync, the tracks both bases hold stand as they did and the
account leads.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3011: 6 added last
beside 2, 4 and 1, the add landed and raised, 6 then moved to second in rekordbox, and the
next sync put it back last. Any other move of the playlist's tracks holds, and moving it again
after a whole sync holds.

**Closes when:** what a stopped write sent is kept with no order owed too, so its tracks are
read as that write's. Ledger only: it needs a request that landed and raised, and a person's
move of those tracks alone before the next sync, and no track is lost.
