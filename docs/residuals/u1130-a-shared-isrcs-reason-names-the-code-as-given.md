---
title: A shared ISRC's reason names the code as given, not the folded code the provider was asked
found: at the review of #1554, U1130, 2026-12-17.
issue: no
---

**The mechanism.** `Reads.match_track` passes the row's code as given (hyphens and case kept) to `_among`, which uses it only in the reason line "the ISRC X names N provider tracks", while `_isrc_tracks` now asks the provider the folded code (U1130).

**Measured cost.** Cosmetic: the reason names a spelling the provider was not asked in. Driven by reading the one use; no decision reads it.

**Closes when:** `match_track` folds the code once and passes the fold to both. Ledger only.
