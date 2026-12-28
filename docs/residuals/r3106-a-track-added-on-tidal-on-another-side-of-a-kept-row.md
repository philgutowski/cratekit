---
title: Where Tidal's order leads a sync pair and a track added on Tidal cannot stand on both Tidal's side of a row kept in rekordbox's place and of the tracks both sides hold, it goes on another side of that row than Tidal has it, nothing names it, and once the row's track reads Tidal is put so too
found: at the review of R-3106, #1921, 2026-12-26.
issue: no
---

**The mechanism.** `pair_merge.standing_as` holds a row that keeps rekordbox's place to rekordbox's side of every track rekordbox has, and Tidal's order to the rest. A track only Tidal has can then fall on the other side of that row than Tidal lists it, where a track both hold has changed sides between them. The row has its place beside every track rekordbox has, so it is not one the plan says it could not place.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3106: synced as 1, 2, 3, 4 with 3 served with no title, rekordbox put to 1, 2, 4, 3, a whole sync, then Tidal put to 2, 1, 3, 5, 4 with 5 added. Rekordbox was written 2, 1, 5, 4, 3, where Tidal has 5 behind 3, and neither the gate nor the warning names 3. Since R-3106 it can happen where no other such track follows Tidal: past three stopped syncs, rekordbox 1, 6, 3, 2, 7, 4 and Tidal 2, 7, 1, 5, 3, 6, 4 with 7 served with no title, rekordbox was written 2, 1, 5, 3, 6, 7, 4, with 5 ahead of 7, where `main` left it in Tidal's order. No track is lost.

**Closes when:** such a row is named at the gate and in the warning, in words true of it, driven through `sync pair`. Ledger only, by the board bar: it needs a track Tidal lists with no title or artist, and no track is lost.
