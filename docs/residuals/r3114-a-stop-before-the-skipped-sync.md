---
title: A sync that stops before one that skips a side loses the place rekordbox gave a track Tidal lists with no title, once it reads
found: at the review of R-3114, #1932, 2026-12-26.
issue: no
---

**The mechanism.** A place is held once the track reads only while no stopped write is on record (`pair_plan.plan_pair`, `given`), and a stop stays there until a whole sync. A sync that skips a side past one with nothing left to finish does say which places are owed since R-3079, but not whether a person moved the track on Tidal since the stop, and R-3099 (#1917) tried holding rows there and found such an order undone. So Tidal's order leads once the track reads. One sync finishing the stop says nothing of it at all (R-3117).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced; 5 added in rekordbox after 1, a sync stopped at its add, one with rekordbox skipped, then 4 reads: both sides end 1, 5, 2, 3, 4. With whole syncs they end 1, 5, 4, 2, 3. No track is lost.

**Closes when:** a sync past such a stop leaves the row where rekordbox has it, but for a track a person moved on Tidal since, driven through `sync pair`. R-3099's own residual on a stop closes the same way, for a row Tidal withdrew, so one change may mend both. Ledger only: it needs a skipped sync and a track Tidal lists with no title before it, and no track, row or file is lost.
