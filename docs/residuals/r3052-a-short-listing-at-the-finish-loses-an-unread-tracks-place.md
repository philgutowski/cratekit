---
title: Where the sync that finishes a stopped sync pair which skipped rekordbox is served Tidal's list short, the place a person gave a track Tidal lists with no title or artist is lost on both sides
found: at the mutation table of R-3052, #1868, 2026-12-24.
issue: no
---

**The mechanism.** R-3052 places such a row at a finish only off a whole listing (`plan_pair`, the branch that asks `_finish_followed`). A finish off a short one still puts the rest of the stopped order in rekordbox, that row behind its neighbour there, and the next sync reads rekordbox as reordered since the stop. So the place is lost, where a sync with no stop to finish keeps it (R-3043).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` (`test_a_finish_off_a_short_listing_ends_as_it_did`): a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, rekordbox skipped and the sync stopped at its add; the next served one track fewer than Tidal counts. It leaves rekordbox at 4, 3, 5, 2, 1, and once 1 reads Tidal goes there too. No track is lost.

**Closes when:** a finish off a short listing leaves such a track the place the stopped order gave it, or leaves it to the sync served whole, driven through `sync pair`. No issue: a stop, an unread track and a short listing have to fall together.
