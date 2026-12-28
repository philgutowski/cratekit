---
title: Where a sync that skipped rekordbox added a row on Tidal and moved it up its list behind a track Tidal lists with no title or artist, and a list served short comes before the whole sync, or such a track was moved on Tidal before the row was added, the row goes behind it on both sides
found: at the second review of R-3130, #1953, 2026-12-27.
issue: no
---

**The mechanism.** The kept order then holds a guess at where a track not listed stands, or a move no sync took as where the track stands, and names it (`pairs.OrderLeft.unseen`). It cannot say whether a person moved the row, the unread track or neither, so `pair_plan.plan_pair` asks R-3130's rule only where it names none, and leaves every other row to R-3081's, which puts back only one still last on Tidal. Judging from where each track was last known to stand was tried at R-3130 and undid moves a person had made on Tidal, in four ways.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 1, 3, 2 with 1 served with no title; 6 added in rekordbox between 4 and 1, rekordbox skipped, then a sync served without 2, then a whole one: both sides end 4, 1, 6, 3, 2, where they end 4, 6, 1, 3, 2 with no short list. And 5 added before 1, rekordbox skipped, 1 put just before 3 on Tidal, 6 added before 1, rekordbox skipped, then a whole sync: both end 4, 5, 1, 6, 3, 2, where they end 4, 5, 6, 1, 3, 2 with every track read. One moved on Tidal is undone so too, by R-3081's rule on both: synced as 4, 3, 2, 1, 5 and 6 added before 1, rekordbox skipped, a sync served without 2, then 1 put between 5 and 6 on Tidal: both end 4, 3, 2, 5, 6, 1, where they end as Tidal has them with no short list. No track is lost.

Neither R-3132, a stop before its first move, nor R-3133, an unread track that reads again, whose rows are last on Tidal.

**Closes when:** the kept order says of each unread track and each row owed its place whether a person moved it since the row was added, a list served short included, and the rule asks that, driven through `sync pair`. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.
