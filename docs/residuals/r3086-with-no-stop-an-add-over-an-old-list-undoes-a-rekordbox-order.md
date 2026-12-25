---
title: With no stopped sync, a sync pair that skips rekordbox and adds a track to Tidal over an old list still has the next sync undo the order made in rekordbox
found: at the build of R-3086, #1904, 2026-12-25.
issue: yes
---

**The mechanism.** R-3086 is this after a stop, closed; R-3088 is another reading the same rule judges. What Tidal's order is known to have been is asked only after a stop whose moves were sent (`pair_plan._since_finished`). With none, any order Tidal reads in but the one last kept leads at once, with no second reading. A sync that skipped rekordbox and only added a track over an old list keeps that list's order, so the order Tidal held all along, the track last in it, leads at the next sync.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3086 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and a sync that skipped rekordbox sent it; rekordbox put to 2, 1, 3, 4, 5 with 5 new, and one sync that skipped rekordbox served 2, 1, 3, 4 until its add landed: the next sync leaves both sides 4, 3, 2, 1, 5 and says it synced. No track is lost. It needs the old list at every offset.

**Closes when:** an order Tidal is known to have stood in, or may have been left in by such an add, is not read as a person's reorder of a pair no sync stopped on, within the hours the provider may serve it; driven through `sync pair`. An issue: an order made in rekordbox is undone and the pair said synced.
