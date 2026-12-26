---
title: A track that does not read is still carried on Tidal with the row it follows, where two rows that keep their place in rekordbox change places or that row was withdrawn and listed again
found: at the review of R-3114, #1932, 2026-12-26.
issue: no
---

**The mechanism.** Tidal's order written for a row that keeps its place leaves a track that does not read behind the one before it (`pair_plan.plan_pair`, `sent`). Where two such rows cross, `pair_merge.out_of_run` names one of them as moved, and an unread track behind the other goes with it. One Tidal withdrew and lists again (R-3099) is not among them, so a track behind it is carried as before.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 3 and 4 served with no title, rekordbox put to 1, 2, 4, 3 and synced; 5 added last on Tidal, one sync with rekordbox skipped; then 3 and 4 read and 5 does not, a sync of both, and every track reads: both sides end 1, 2, 4, 5, 3, where whole syncs with 5 reading throughout end 1, 2, 4, 3, 5. With 5 unread from the start whole syncs end 1, 2, 4, 5, 3 too, on `main` as well.

**Closes when:** an unread track nobody moved keeps the neighbour a person gave it, whichever row is written past it. Ledger only: whole syncs do the same by the standing rule that such a track stays behind the one listed before it.
