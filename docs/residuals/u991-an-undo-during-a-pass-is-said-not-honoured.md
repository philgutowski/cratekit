---
title: A dislike undone on the phone after its row left is said, and the row stays out
found: at review round two of #1155, U991, 2026-12-01.
issue: no
---

**The mechanism.** Once a `crate swipe apply` removal commits, an undo of that dislike recorded by `crate swipe record` (while the pass runs, or after a pass stopped part way) cannot take the removal back. `store.settle_pass` leaves the undone answer as the undo settled it, and the pass, and every later run while the answer stands, names the row and the session whose restore brings it back (`swipe-apply-undone-after-removal`). The file stays where the pass left it, in the Trash or on disk, and its tombstone, when written, stands. `crate swipe plan` (U990) says nothing of such a row.

**Measured cost.** Driven with a seam forcing the moment, as the review did: the row stays out of the collection, its removal is reported with its session, and the phone's reply said the undo took. The natural width of the window on a real library was not measured. The warning repeats on every run after a restore brought the row back, since it reads the answers and the records and not the database.

**Closes when:** the phone service (U993, U994) refuses an undo for a row a pass has taken, or a pass restores the row itself. Ledger only.
