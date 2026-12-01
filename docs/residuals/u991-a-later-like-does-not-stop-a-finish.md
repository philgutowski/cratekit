---
title: A like given after a stopped swipe pass does not stop that pass being finished
found: at review round two of #1155, U991, 2026-12-01.
issue: no
---

**The mechanism.** A row a stopped pass removed is finished by the answer its removal names while that answer waits (`swipe/apply.py: plan_apply`), whatever answer stands on the row since. A like from another phone stays waiting, the file goes to the Trash and the version is tombstoned; the gate shows the row only as to finish. An undo of the dislike itself stops the finish.

**Measured cost.** Driven: the like stays waiting and the row is finished. By decision 10 the latest answer wins, which this reading departs from for a row already out of the collection.

**Closes when:** a person decides whether a later like on a removed row stops the finish. Ledger only.
