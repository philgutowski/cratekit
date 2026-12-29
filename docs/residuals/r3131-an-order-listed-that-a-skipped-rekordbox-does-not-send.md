---
title: Where a sync pair skips rekordbox, the account gate and the closing report list an order on Tidal, and count its calls, that the skip leaves unsent
found: at the review of R-3131, #1954, 2026-12-27.
issue: no
---

**The mechanism.** R-3131's order goes with an add only where rekordbox is written, and `apply_pair` takes the other order where it is not. The gate's items and the call estimate are read from the plan, which holds the first.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1 with 1 served with no title, 6 added in rekordbox before 1 and rekordbox skipped: the account gate and the final report list the order of 5 tracks and expect 8 calls, where they expected 5 before R-3131, and no move is sent. The sentence beside the item says where the row goes when rekordbox is skipped. No track is lost and nothing is misplaced.

**Closes when:** the account gate, asked after rekordbox's was skipped, lists the order that will be sent and counts its calls. Ledger only: it says more than is done, never less.
