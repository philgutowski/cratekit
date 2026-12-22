---
title: Two halves of an account playlist served from before and after a change are still joined into one listing where only the unpaged read is stale, or where a stale first page is full
found: while building R-2926, #1749, by the review's round one, 2026-12-22.
issue: yes
---

**The mechanism.** The unpaged read of `acquire/listing.py` walks on from the end
of its first answer and joins what it finds. R-2926 stops that walk where the
paged read ended at the same short place. Two shapes are left. One: the paged
read is right and short by its lag, and the unpaged read alone starts stale, so
its old start and the current tail are joined, counted whole and planned from.
Two: past 100 tracks, with a track truly withheld, the old first page is full, so
no short page is there to ask past, and the joined list is called withheld.

**Measured cost.** On made up histories against the stand in, 20,000 of each: the
first planned from a joined list in 416, the same as on the base; the second in
849, against 4,216 on the base. Neither shape was seen live, and the second plans
no removal and no order, as for any withheld track.

**Closes when:** a walk takes the current tail only when it follows the answer it
continues, by asking from one track before the end and finding that track first.
That is a request more on every playlist the account serves by the unpaged read,
so the call estimate moves with it. Earns an issue: the first shape can plan
from a list the account never held. It is the same function as `r2926-a`'s other
readers and `r2926-d`'s whole listing, and one unit could take all three.
