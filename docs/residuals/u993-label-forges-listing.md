---
title: A phone's label can carry text that reads as another field in the terminal listing
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** `crate swipe phones` at a terminal prints each phone as `key=value` pairs joined by commas (`render.py`, `_review_item_line`), quoting nothing, and a label is the phone's own text. Pairing with the label `old, revoked_at=2026-12-01T00:00:00.000000Z` prints a live phone with a revoked time before its real one.

**Measured cost.** Driven. It needs a live pairing code, so only a phone the owner paired can do it; the JSON output is exact.

**Closes when:** the human listing quotes a value holding a comma or an equals sign. Ledger only.
