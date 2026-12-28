---
title: The warning of a sync pair that skipped rekordbox says where rows with no place in Tidal's order go, though nothing was written there
found: at the review of R-3106, #1921, 2026-12-26.
issue: no
---

**The mechanism.** `pair_screen` says a row that could not be placed "goes behind the nearest track before it in rekordbox that stays" of the plan, whichever side the sync skipped, as it does the clause on rows that go where Tidal lists them.

**Measured cost.** Driven on fakes: 3 served with no title, rekordbox 1, 3, 2, 4 synced, Tidal put to 2, 1, 4, 3, and two syncs that skipped rekordbox. Each said so, and rekordbox was not touched.

**Closes when:** both clauses say the row will go there once rekordbox is synced. Ledger only: a wording.
