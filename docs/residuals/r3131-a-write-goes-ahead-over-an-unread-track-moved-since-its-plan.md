---
title: Where a sync pair continued after a stop, or waiting at its gate, holds a plan with an order to send, a move made on Tidal since of a track it lists with no title or artist is written over, where a move of one that reads refuses the write as stale
found: at the reviews of R-3131, #1954, 2026-12-27 and 2026-12-29.
issue: no
---

**The mechanism.** The check before a write reads a move of an unread track alone only where rekordbox's order leads (R-3111) or the plan follows the track. A continue applies the plan the stopped run held, and an approved gate its own, and where neither holds the order in it goes ahead. R-3131 gives a run that adds a row before such a track an order to send, where before there was often none, so the move is undone at once and not at a later sync.

**Measured cost.** Driven on fakes through `sync pair`. A continue: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox before 1, a sync that stops at the add, 1 put to the head on Tidal, and the run continued: both sides end 4, 3, 2, 6, 1, with R-3131 and without it, where a continue with every track read refuses and the next sync ends 1, 4, 3, 2, 6. A gate: a pair synced as 4, 3, 1, 2 with 1 and 2 served with no title; rekordbox put to 4, 3, 2, 1 and a sync; 6 added before 2, the plan shown, Tidal put to 1, 4, 3, 2 and both gates approved: Tidal is written 4, 3, 1, 6, 2, and was left 1, 4, 3, 2, 6 without R-3131. Both trees end 4, 3, 6, 2, 1 once every track reads; with every track read the write is refused and they end 1, 4, 3, 6, 2. 3 of 30 histories written to reach it are written over so, and 7 beside them without R-3131 too. No track is lost.

**Closes when:** a write that sends an order is refused as stale where an unread track stands elsewhere on Tidal than its plan read it, at a gate and at a continue, driven through `sync pair`. Ledger only, by the board bar: it needs a track with no title before it, and no track, row or file is lost.
