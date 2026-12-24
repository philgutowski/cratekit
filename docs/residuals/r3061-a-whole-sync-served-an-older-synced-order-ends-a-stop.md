---
title: A whole sync pair after a stop, served an old list in the order the stop was moving Tidal to, records it as synced, and the half done order then goes into rekordbox
found: at the review of R-3061, #1875, 2026-12-24.
issue: yes
---

**The mechanism.** A list in the order a stop's moves end in is taken as their landing, since no lag can serve it before every move did (`pair_plan._pending`). An order Tidal had stood in before, and was put back from, is served by a lag. The sync records it as the snapshot, which ends the stop, and Tidal's half done order then reads as a person's.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3061 and after: a pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and the sync stopped at its first move, Tidal at 2, 1, 3, 4; the next sync served 4, 3, 2, 1 from the list's start; the one after writes 2, 1, 3, 4, an order nobody made, into rekordbox. No track is lost.

**Closes when:** such a list, within six hours of the last move sent, waits for a second reading or for a read that is not paged to agree, driven through `sync pair`, with an order that did land still finished by the next sync. An issue: an order a person made is undone and the pair said synced.
