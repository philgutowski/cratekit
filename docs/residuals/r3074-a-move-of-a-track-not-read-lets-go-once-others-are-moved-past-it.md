---
title: After a stopped sync pair, a person's move on Tidal of a track Tidal does not name no longer leads once they move two or more others past it before a sync skips a side
found: at round two of the review of R-3074, #1892, 2026-12-25.
issue: no
---

**The mechanism.** After a stop with no skipped sync before it, a track not read counts as moved by a person
only where the fewest moves from an order the stop can have left need it to have moved (`pair_write._unseen`,
R-3074). A person who moves it alone, and then moves others past it, leaves a list that fewer moves explain by
the others alone. The syncs in between, ending ok, record nothing about the track. R-3050 is of the same function with no stop among its syncs, and R-3060's
residual of a move that reads as unmoved against the older order; neither is this one.

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3, 4; 4 served with no title;
rekordbox put to 3, 2, 1, 4 and the sync stopped at its third move; Tidal put to 3, 2, 1, 4 and synced, then to
1, 4, 2, 3 and synced; rekordbox put to 4, 1, 2, 3 and Tidal skipped; rekordbox put to 2, 1, 3, 4 and 4 read
again: both sides end 2, 1, 3, 4, where before R-3074 they ended 1, 4, 2, 3. No track is lost. With every track
named the same history ends 2, 1, 3, 4 before and after, as do 120 of 120 such histories replayed so.

**Closes when:** a sync that ends ok beside a stopped write records which tracks it could not read stood moved,
driven through `sync pair`. Not an issue: what it ends as is what the pair does with every track named, and the
order is one move to put right.
