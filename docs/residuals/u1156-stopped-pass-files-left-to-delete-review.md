---
title: An intake unland that stops between the removal and the file move leaves its files to delete review
found: at the review of #1613, U1156, 2026-12-19.
issue: no
---

**The mechanism.** `crate intake unland` takes the rows out through `commit_removal`, then moves each file through `deletion.run.finish_removed`. A pass that stops between the two, by a kill or by a volume or Trash refusal the check before the gate did not see, says which session removed the rows. A rerun then reads each row as already removed, since this verb's own record names it, and plans nothing. `crate swipe apply` instead finishes such rows on its next pass (`finishing`).

**Measured cost.** Driven by the review with `finish_removed` patched to refuse after the commit: the file stays where it is with no tombstone, and `crate delete review` offers it as any removed row's file (driven), so nothing is lost. If the person then declines the file there, its version is never tombstoned. No real producer was driven.

**Closes when:** a gone row this verb's own removal record names, with no tombstone yet, is answered as finishing and handed to `finish_removed`, as swipe apply does. Ledger only: nothing is lost and the refusal says what to do.
