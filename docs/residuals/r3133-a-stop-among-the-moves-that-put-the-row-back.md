---
title: Where the sync that puts a row back before a track that reads again stops among its moves on Tidal, a move a person makes on Tidal after it is undone, as after any stopped order
found: at the merge review of R-3133, #1956, 2026-12-28.
issue: no
---

**The mechanism.** That sync sent Tidal no order before R-3133, so nothing of it could be left to finish. It sends one now, and the next sync finishes a stopped order over a later move there, by the rule every stopped order has.

**Measured cost.** Driven on fakes through `sync pair`, about 490 scripts: four end worse than without R-3133. In eleven more, stopped at a first move that never landed, the sides stay apart over the three syncs driven after it, rekordbox in the person's order and Tidal as the add left it, where before both ended in the wrong one. A pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; 1 reads again, the next sync stops after its first move, and 4 is put behind 2 on Tidal: both sides end 4, 3, 2, 6, 1, where they ended 3, 2, 4, 1, 6 before and 3, 2, 4, 6, 1 with every track read. With every track read all along, the same stops do both without this rule. No track is lost.

**Closes when:** a move made on Tidal after a stop among a sync's moves leads over the rest of that order. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.
