---
title: Where a sync after a stopped sync pair was finished only added a track to Tidal over a right list, putting Tidal back to the order before, that track last, ahead of the next sync is undone
found: at the review of R-3086, #1904, 2026-12-25.
issue: no
---

**The mechanism.** The price of R-3086. Until a list that holds the new track is read and kept, Tidal in the order last kept for it, the track last, reads just as it does where the add was made over an old list and Tidal stood there all along. It is taken as nobody's, and the order made in rekordbox stands.

**Measured cost.** Driven on fakes through `sync pair`. Finished as 4, 3, 2, 1; Tidal and rekordbox both put to 2, 1, 3, 4 with 5 new in rekordbox; a sync that skipped rekordbox added 5; Tidal then put to 4, 3, 2, 1, 5 with no sync between: the next sync leaves both sides 2, 1, 3, 4, 5, where before R-3086 the order on Tidal led. With a plain sync between that read Tidal, or one that skipped rekordbox alone, it leads. A sync with both sides skipped keeps nothing of a list in the order the stopped moves ended in, so after one it can still be undone: stopped on the way to 4, 3, 2, 1, finished as 1, 3, 4, 2, both sides put back to 4, 3, 2, 1 with 5 added, both sides skipped once, then Tidal put to 1, 3, 4, 2, 5 ends 4, 3, 2, 1, 5. An order Tidal had not stood in just before the add leads as it did.

**Closes when:** the write reads Tidal back once after such an add, one more request than it makes today, which the card declined. Ledger only: it takes an order made on both sides and then put back on one, between two syncs.
