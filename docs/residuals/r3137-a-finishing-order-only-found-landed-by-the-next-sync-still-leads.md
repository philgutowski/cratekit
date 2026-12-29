---
title: Where the sync sending the rest of a stopped sync pair's order stops or is left pending with every move landed, the stopped order still leads over one made in rekordbox since for a track Tidal gave no title
found: at the build of R-3137, #1962, 2026-12-27.
issue: no
---

**The mechanism.** A sync keeps what a person moved before it asks Tidal for anything, since it may stop with
nothing landed and the move still there. Where it stops with every move landed, or is left pending as Tidal
still serves an older list at the read back, the next sync finds the order
finished and sends nothing, so R-3137's rule, which asks what the sync itself sent, is not asked, and the
person's move is still said to be owed though the sync before undid it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3137. A pair synced as 1, 2, 3, 4;
rekordbox put to 3, 1, 4, 2 and the sync stopped at its second move; track 2 served with no title and Tidal put
to 2, 1, 4, 3; a sync that skipped rekordbox sent the rest and stopped at its last move, which landed; two more
that skipped it; then 2 reads and rekordbox is put to 4, 1, 3, 2: both sides end 3, 1, 4, 2, the stopped order,
and the pair is said synced. The same with no second stop, where the sync that sent the rest was served 2, 1, 4, 3
still as it read back (at the review). No track is lost.

**Closes when:** a sync that finds such an order landed keeps no move that order undid, driven through `sync
pair`. Ledger only, by the board bar: it needs a stopped sync and a track with no title, and no track is lost.
