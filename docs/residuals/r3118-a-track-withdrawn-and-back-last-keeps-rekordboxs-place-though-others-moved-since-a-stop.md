---
title: A track Tidal withdrew and lists again last with no title or artist keeps the place rekordbox has it in where Tidal's later order leads a sync pair, so once it reads both sides end in an order Tidal never had
found: at the review of R-3118, #1938, 2026-12-26.
issue: no
---

**The mechanism.** The record keeps a withdrawn track last, where nobody put it, so one listed there again is read as not moved, and rekordbox's place for it stands (R-3072). Where the other tracks were reordered on Tidal since, the row of it is still judged owed that place (`_unread_followed` in `pair_plan`), though with every track read Tidal's whole order would lead.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3118 and with a sync that skipped Tidal in the stop's place: a pair synced as 1, 2, 3, 4; 2 withdrawn and synced, then listed again last with no title; rekordbox put to 1, 2, 4, 3, the sync stopped before its first move; Tidal put to 4, 1, 3, 2, then a whole sync. It left rekordbox at 4, 1, 2, 3 and Tidal at 4, 1, 3, 2, and with 2 read again the next put Tidal to 4, 1, 2, 3. With every track read both end 4, 1, 3, 2. No track is lost, and the guide says a track back at the end cannot be told from one put there.

**Closes when:** it is decided whether a track back last is to follow Tidal once others were reordered there by a person. Ledger only: no place a person is known to have given is undone.
