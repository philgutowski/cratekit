---
title: In a pair whose Tidal order is never written, a Tidal order made while a track did not read, or put back after a sync that skipped Tidal, is never taken into rekordbox
found: at the review of R-3113, #1931, 2026-12-26.
issue: no
---

**The mechanism.** Where the last sync left the sides in another order, rekordbox leads the next with neither changed (R-1404, `pair_merge.merge`). That is right where rekordbox's order led, which such a pair never sends to Tidal. It is wrong where the sides stand apart because a track that did not read was moved on Tidal, whose place no such pair follows, and after a sync that skipped Tidal, since rekordbox is held against the snapshot and not the order that sync left. Nothing kept says which it was.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, no row replaced: a pair outside GIG READY synced as 1, 2, 3. Tidal put to 3, 2, 1 while 3 has no title, and synced, rekordbox 2, 3, 1: once 3 reads it stays at 2, 3, 1, two syncs on. And Tidal put to 3, 1, 2 with Tidal skipped at its gate, rekordbox 3, 1, 2, then Tidal put back to 1, 2, 3: rekordbox stays at 3, 1, 2. The guide says a Tidal reorder is taken into rekordbox, and that the order made last leads after a skipped sync. No track is lost.

It is not R-1414 or R-1415, which begin with an order made in rekordbox.

**Closes when:** such a pair keeps which side led the order it left, and takes Tidal's where Tidal's was made last, both ways driven through `sync pair`, with an order made in rekordbox still standing (R-1404). Ledger only, by the board bar: it needs a track that does not read or a skipped sync, and no track is lost.
