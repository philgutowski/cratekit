---
title: Where a row was put in rekordbox ahead of a track Tidal lists first with no title or artist, a later move on Tidal of another such track takes Tidal's place for both, and the row goes back behind the first
found: at the review of the merge of R-3131, #1954, 2026-12-29.
issue: no
---

**The mechanism.** The row passes the unread track alone, so no order is sent and Tidal goes on listing that track first. A move on Tidal of another unread track alone then has every unread row follow Tidal, the first among them, which nobody moved.

**Measured cost.** Driven on fakes through `sync pair`, the same without R-3131: a pair synced as 1, 2, 4, 3 with 1 and 2 served with no title; 3 put to the head in rekordbox, a sync, 2 put last on Tidal, a sync: both sides end 1, 3, 4, 2, where they end 3, 1, 4, 2 with every track read. Of 270 random histories with no stop and no skip, 1 ends right only without R-3131, by this shape, and 48 only with it. No track is lost.

**Closes when:** a move on Tidal of one unread track moves no other whose place rekordbox gave it, driven through `sync pair`. Ledger only, by the board bar: it needs a track with no title before it, and no track, row or file is lost.
