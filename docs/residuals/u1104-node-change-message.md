---
title: The node change check's refusal says changed for track rows added or gone and sorts their keys as text, and two other writers name no row at all
found: at the review of #1465, U1104, 2026-12-10.
issue: no
---

**The mechanism.** `rb_nodes.node_change_violations` lists the track rows a
node change touched as "N djmdContent row(s) changed", whether a row changed,
was added or is gone, and sorts their keys as text, so row 10 reads before
row 2. `favorites/spine.py` and `intake/redate.py` name no row. U1104 gave
the twins check the count, the wording and the numeric order; the siblings
keep the old shape.

**Measured cost.** Wording only: driven with row 1 gone and rows 2 to 13
added, the node change check said "13 djmdContent row(s) changed ... 1, 10,
11, 12, 13, 2, 3, 4, 5, 6". Every such refusal rolls back with nothing
written.

**Closes when:** the siblings share the twins check's wording and order.
Ledger only.
