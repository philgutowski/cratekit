---
title: A second row claiming a disliked row's file in another case or spelling is not seen, and the row is offered
found: at the round one review of #1154, U990, 2026-12-01.
issue: no
---

**The mechanism.** The two rows check is the shared resolver, `set_playlist.collection_rows`, which compares paths in one Unicode form only.

**Measured cost.** Driven on Linux: row 2's path set to row 1's file in upper case, with the name in another case, with a double slash and with a dot segment; row 1 `offered` each time. A file URL spelling is caught. On the Mac's case insensitive volume the first two name one file; unmeasured there.

**Closes when:** the resolver folds what the volume folds, measured on the Mac. Ledger only: the resolver is shared and not this unit's.
