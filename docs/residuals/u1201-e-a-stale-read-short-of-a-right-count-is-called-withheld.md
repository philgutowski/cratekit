---
title: A sync pair reading that is stale and short of a right count is called withheld, and its empty plan could record the pair as synced with an order still owed
found: measured on the live account by an attended session and put on #1711, U1201, 2026-12-22.
issue: yes
---

**The mechanism.** The provider's count and its tracks go stale separately.
A read from offset 0 can serve the tracks from before a run's additions, for
the window and the unpaged read alike, while the count is right and a read
from a later offset serves the rest. The paged walk ends there, its one page
short and its next offset past the count, and the unpaged walk refuses a page
longer than its first. The plan then reads the shortfall as tracks the
provider withholds, so it removes and reorders nothing and says so.

**Measured cost.** Live, two hours after the write: 58 declared and 8 read,
eight readings running, and on one open playlist a read of 50 from offset 8
served the other 50, five readings running. `crate sync pair` said the account
withheld 50 tracks and planned nothing; its gate was answered `skip`, so what
an approved empty plan records was read from that sitting's note and not
driven. U1201 orders and removes nothing in that state (driven on the fake
provider), but it still calls the tracks unplayable, as before. Related:
R-1431 and R-1331, the other costs of a short listing.

**Closes when:** a short listing is asked again from the offset where it ended.
Tracks served there make it a stale read, said as that, with nothing planned
or recorded for the pair; none served there leaves it withheld, as now.
Earns an issue: the product says something false about tracks that are there.
