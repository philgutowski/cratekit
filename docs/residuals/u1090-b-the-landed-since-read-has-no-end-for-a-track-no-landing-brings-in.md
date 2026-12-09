---
title: The pair's read of rows landed since a job has no end while the job's track never lands
found: at the review of #1428, U1090, 2026-12-09.
issue: no
---

**The mechanism.** `_Reader.landed_since` reads the file of every live row standing landings made since the earliest pair job holding a lacking track was queued. A succeeded job whose track no store sells stays in `pair_jobs`, so each later `sync pair` reads the files of every row landed since that job, a set that only grows, since the native landing leaves the ISRC column empty.

**Measured cost.** Driven at review: six landings after one held job meant six file reads in one plan. Each file is read once per plan. The time on the real library, a few hundred files after months, is unmeasured.

**Closes when:** the native landing writes the ISRC it read into the row's column (and a backfill), so `by_isrc` answers and no file is read, or the window ends at a bound such as the job's own final state. Ledger only.
