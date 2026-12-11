---
title: A sync removed or swipe unlist run opened before a pair run drops the pair's held field, and a carried field outlives its own week
found: at the second review round of #1510, U1115, 2026-12-11.
issue: no
---

**The mechanism.** `SyncedReads.keep` carries another verb's fields only from the entries its run loaded when it opened the store, and `flush` takes the later entry whole. A `sync removed` or `swipe unlist` run opened before a `sync pair` run, keeping the same playlist after it, writes the entry without the `pair` field. The carry over also stamps the carried field with the later read's `read_at`, so a pair read kept under an unchanged mark can be taken more than `MARKED_FOR` after the pair itself read it.

**Measured cost.** Calls only: the pair reads that playlist again on its next run. Driven by the review at function level (two `SyncedReads` interleaved); no scheduler was found running the verbs side by side, so reachability at verb level is unmeasured. The carried field is the playlist the account still lists under the same count and stamp, so its age costs nothing while the mark is honest.

**Closes when:** `flush` merges another verb's fields from the document it reads back, and a carried field keeps its own read time, or the ledger records the cost as accepted.
