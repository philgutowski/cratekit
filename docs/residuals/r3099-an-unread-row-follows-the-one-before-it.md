---
title: A row left in rekordbox for a track with no title follows the row before it, so one new on both sides carries it along
found: at the review of R-3099, #1917, 2026-12-26.
issue: yes
---

**The mechanism.** `pair_plan._with_rows_left` puts the row of a track that does not read behind the row before it in rekordbox. Where that one stands elsewhere on the account, as a track added on both sides in different places does, the row goes there with it. A row that reads goes by every row the last sync held since R-3099; one that does not was left as it was, since that card changed nothing where no side is skipped.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, no side skipped: a pair synced as 1, 2, 3, 4, `t4` withdrawn and synced, then back last with no title; 5 put before 4 in rekordbox and first on Tidal. The sync leaves rekordbox at 5, 4, 1, 2, 3 and, once 4 reads, Tidal too. Nobody moved 4. No track is lost.

**Closes when:** such a row is placed by every row the last sync held, as `pair_plan._least_apart` places one that reads, driven through `sync pair`. An issue: the order of a playlist changes on both sides to one nobody made, and the pair is said synced.
