---
title: Continuing a stopped sync pair undoes a move made on Tidal since of a track it lists with no title or artist, where the stopped run had yet to send its order
found: at the review of R-3131, #1954, 2026-12-27.
issue: no
---

**The mechanism.** A fresh sync reads the move and follows it. A continue applies the plan the stopped run held: with every track read it is refused as stale, and a move of an unread track alone is not read as one.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox before 1, a sync that stops at the add, 1 put to the head on Tidal, and the run continued: both sides end 4, 3, 2, 6, 1, before R-3131 and after it, where a continue with every track read refuses and the next sync ends 1, 4, 3, 2, 6. R-3131 gives the run an order to send, so a stop between the add and the first move is a second place to continue from, and ends the same. No track is lost.

**Closes when:** a continue whose Tidal list shows such a track moved since the stop is refused as one with a moved track that reads is, driven through `sync pair`. Ledger only, by the board bar: it needs a stopped sync and a track with no title before it, and no track, row or file is lost.
