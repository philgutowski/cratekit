---
title: crate swipe playlists at a terminal prints each top level name alone, hiding the id a deal needs
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** `_review_item_line` prints an item's `name` alone when it has one, so `crate swipe playlists` at a terminal shows `Crates` with no id, kind, count or child; the id `swipe deal --playlist` takes is in the JSON output only. Main's since U986; this card moved the function only, and fixed the same shape for `swipe phones` by naming the key `label`.

**Measured cost.** Driven at a terminal. The JSON output carries every id, so a person can still find it.

**Closes when:** the review set listing shows an item's id beside its name. Ledger only.
