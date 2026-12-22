---
title: A stale start as long as the declared count, or longer, is still planned from, so a sync pair can take a track off both sides that was only just added
found: while building R-2926, #1749, by the review's round one, 2026-12-22.
issue: yes
---

**The mechanism.** R-2926 asks again only where a listing is short of its count.
After a sync that adds as many tracks as it removes, the start of the list served
from before the change holds as many tracks as the new count, so the listing
reads as whole and nothing is asked. `crate sync pair` then plans from the old
list: what the pass just added reads as taken off on Tidal, and what it just
removed reads as put back.

**Measured cost.** Driven through the verb on the stand in: a pair of three, one
taken off and one added, synced, then the start served as the old three with
three declared. The next sync took the added track out of the rekordbox playlist
and put the removed one back. The same on the base this unit was built from. The
gate shows both changes, and the pair's two sides still agree, so it is found by
reading the screen alone. Never seen live: the one stale reading measured was
short.

**Closes when:** a whole listing is told from a stale one without a request on
every playlist of every pass, such as by the version tag the write's own answer
carried, or by asking once more only for a pair whose last write is minutes old.
Earns an issue: a playlist loses a track that nobody removed. A297's readings say
first whether the version tag differs. Beside the front track of
`r2926-b`, which the same reading would settle.
