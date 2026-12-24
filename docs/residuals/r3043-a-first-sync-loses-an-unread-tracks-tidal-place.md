---
title: A pair's first sync that takes Tidal's order leaves the row of a track Tidal lists with no title or artist where rekordbox had it, and once it reads both sides are put in rekordbox's order
found: at the build of R-3043, #1855, 2026-12-24.
issue: yes
---

**The mechanism.** R-3043 places such a row where Tidal lists it only where a past sync's link already names it, as its card asks. A first sync has no link: the row is matched by its ISRC in the same plan, takes no part in the order Tidal leads, and stays behind its neighbour in rekordbox (`plan_pair`, `_unread_followed`). The snapshot then holds the two orders apart on it, which reads as a place rekordbox gave it. A row relinked to an unread release the service swapped in is left the same way at the sync that relinks it, and followed from the next.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: rekordbox at 1, 2, 3, 4 paired by hand with a Tidal playlist at 4, 2, 1, 3, track 4 served with no title. The first sync left rekordbox at 2, 1, 3, 4. With 4 read again the next put Tidal to 2, 1, 3, 4. No track is lost.

**Closes when:** a first sync Tidal's order leads places a row it matched by ISRC to such a track where Tidal lists it, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
