---
title: A review export does not carry the pass that raised an item, so an imported item lists with no pass
found: at the review of #1566, U1141, 2026-12-17.
issue: no
---

**The mechanism.** U1141 records the sync pass that first raised a review
item in the additive `review_raised` table. `review export` writes the
`review_set/1` item fields and `core/review_exchange.py` inserts an imported
item directly, so neither carries that row. An item exported from one machine
and imported on another lists as `pass: null`, and `review list --pass` on
the second machine leaves it out.

**Measured cost.** Not driven. Export and import move queues between
machines rarely, and an imported item is still listed by `--since` and by a
plain `review list`; the sync pass's step 5 still answers it as a question no
pass raised.

**Closes when:** the export carries the pass and the import writes it only
when it inserts the item, or a pass is never needed across machines. Ledger
only.
