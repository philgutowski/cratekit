---
title: swipe unlist takes the identity of the first download report naming a file, where sync removed leaves a file two rows claim
found: at the review of #1165, U1001, 2026-12-01.
issue: no
---

**The mechanism.** `versions` (`swipe/unlist.py`) keeps the first report row
whose resolved paths name the disliked file. If two reports name one file
with different provider ids, the second is never matched.

**Measured cost.** Not driven. At worst a version stays on a playlist under
the second id, which errs toward keeping.

**Closes when:** a file two reports name is matched by every id they carry,
or is said. Ledger only.
