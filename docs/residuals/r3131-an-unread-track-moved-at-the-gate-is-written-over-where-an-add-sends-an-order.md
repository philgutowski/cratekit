---
title: Where a track Tidal lists with no title or artist is still owed a place given it in rekordbox and is moved on Tidal while a sync pair that adds a row before another such track waits at its gate, the write goes ahead over the move
found: at the review of the merge of R-3131, #1954, 2026-12-29.
issue: no
---

**The mechanism.** The check before the write asks after an unread track moved since the plan only where rekordbox's order leads (R-3111) or the plan follows the track. Neither holds here, and since R-3131 the plan has an order to send with the add, so the move is written over at once, where before no order was sent and it was undone at the sync that read the track.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 1, 2 with 1 and 2 served with no title; rekordbox put to 4, 3, 2, 1 and a sync; 6 added before 2, the plan shown, Tidal put to 1, 4, 3, 2 and both gates approved: Tidal is written 4, 3, 1, 6, 2, where it was left 1, 4, 3, 2, 6 without R-3131. Both end 4, 3, 6, 2, 1 once every track reads, with it and without; with every track read the write is refused as stale and they end 1, 4, 3, 6, 2. 3 of 30 histories written to reach it are written over so, and 7 beside them are without R-3131 too. No track is lost.

**Closes when:** a write that sends an order is refused as stale where an unread track stands elsewhere on Tidal than its plan read it, driven through `sync pair`. Ledger only, by the board bar: it needs a track with no title before it, and no track, row or file is lost.
