---
title: More than six hours after a sync, an account playlist's old start is still planned from beside a stale low count, where it carries its own old version tag or both reads are longer than the count
found: at the review of R-2943, #1772, round two, 2026-12-23.
issue: no
---

**The mechanism.** The unpaged read of `acquire/listing.py` proves its first answer
by a request from the second track. Two refusals of that proof still leave the
old list planned from, each only beside a count that is stale and low. One: a later
page on another version tag refuses the proof, and the answer is kept whole, since
the later page may be the old one, so an old start as long as the count reads as the
playlist. Two: both reads serve the same old start, longer than the count, and the
two agree. Both are the whole stale list of R-2942 rather than a join, and its
`listing.start_is_stale` holds them for six hours after the pair's last write.

**Measured cost.** Driven through `crate sync pair` on the stand in before R-2942
landed: each took one track off the rekordbox playlist that the account still holds.
With it merged in, both are left out as served stale. The first is the same
as before R-2943, 770 of 9,000 made up histories with a tag per moment. The second
was held before R-2943 where the walk happened to join a tail, 17 of 2,500, while
581 that were planned from are now held. A low count and a stale start were each
measured live, two hours apart, never together.

**Closes when:** a listing that does not match what the pair's last write left is
asked for again however long ago that was, as R-2964 waits on, or the version tag is read live and told
to show the moment. A shorter answer for every refused proof was tried and holds 44
of 2,500 right reads with a withheld track. Ledger only: a playlist served stale
that long after a write was not seen.
