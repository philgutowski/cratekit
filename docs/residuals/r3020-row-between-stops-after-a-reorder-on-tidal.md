---
title: A row put among a pair's tracks between two stopped syncs still goes last where a person's reorder on Tidal was settled between them
found: at the build of R-3020, #1836, 2026-12-23.
issue: no
---

**The mechanism.** Where the first stop's moves were sent and a person has since reordered the
playlist on Tidal, settled over several syncs (U234), the second sync takes that order and
finishes nothing, so its record names no write it finishes and is not read beside the first.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3020: the second
stop put 4 fourth of five in rekordbox, its add landed and raised, and the sync after the
next put it last on both sides. The person's order of the other tracks holds, and no track
is lost.

**Closes when:** a later stop that read the reorder as the person's is read for its order
too, while the account still stands in the order it read. Ledger only: it needs a stop among
the moves, a reorder on Tidal settled over at least three syncs, and then an add that landed and raised.
