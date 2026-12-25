---
title: A sync pair that adds a track to Tidal over an old list keeps that list's order as where Tidal stands, and Tidal's true order then undoes one made in rekordbox
found: at the review of R-3061, #1875, 2026-12-24.
issue: yes
---

**The mechanism.** A sync that skips rekordbox and only adds a track sends no move, and is answered with the list its plan read, the track after it. Served an old one, `pair_write.order_left` keeps that order, the track in it, as where Tidal stands. Tidal's own order, the track now in it too, is then none Tidal is known to have stood in, since every order kept lacks that track (`pair_plan._since_finished`), so two readings make it a person's.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3061 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its first move and a sync that skipped rekordbox finished it; rekordbox put to 2, 1, 3, 4, 5 with 5 new, and one sync that skipped rekordbox served 2, 1, 3, 4 until its add landed: the next two syncs leave both sides 4, 3, 2, 1, 5. After a second stop, its half done order goes into rekordbox so. No track is lost. It needs the old list served at every offset, not from its start alone.

**Closes when:** the order kept after an add with no move sent is read back from Tidal, or a list that differs from what is known only by a track that sync added itself is judged with that track left out; driven through `sync pair`, with a track the finishing sync added and a person moved since still leading. An issue: an order made in rekordbox is undone and the pair said synced.
