---
title: After a sync pair that skipped a side with rekordbox's order owed, a place rekordbox gave a track with no title or artist stands over a later move of it on Tidal where a track that reads was moved there too
found: at review round one of R-3110, #1928, 2026-12-26.
issue: no
---

**The mechanism.** The rule since R-3043 and R-3053: a place rekordbox gave such a track, still owed to Tidal, is kept where Tidal's order leads, unless only such tracks were moved on Tidal (`pair_plan._unread_followed`). A track that reads moved beside it, so Tidal leads for the rest and rekordbox for this one. The guide says it, and two cases of `test_a_place_rekordbox_gave_it_at_a_sync_that_skipped_rekordbox_is_owed_the_same` pin it. R-3110 kept it as it was, and knows more than the rule did: where `pair_plan._listed_since` says the move is the later one, the place could follow it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3110: a pair synced as 1, 2, 3, 4 with 3 served with no title; Tidal put to 1, 3, 2, 4 and Tidal skipped; rekordbox put to 1, 4, 3, 2 and Tidal skipped; Tidal put to 3, 2, 1, 4; then a sync, and 3 reads. Both sides end 2, 1, 4, 3. With every track read they end 3, 2, 1, 4. R-3110 reaches it from one more history, one of 920 random ones: with rekordbox put to 4, 1, 3, 2 and that sync stopped at the job queue before all this, `main` undid the move to 1, 3, 2, 4 at the first skip and came out right by it. Another, with 1 and 4 served with no title, the same on `main` without R-3110 and its mechanism not traced: Tidal put to 4, 1, 2, 3 and synced, then to 1, 2, 3, 4 and rekordbox skipped, then to 2, 3, 4, 1 with rekordbox put to 2, 1, 4, 3 and rekordbox skipped again; a sync. Both sides end 2, 1, 4, 3, and with every track read 2, 3, 4, 1. No track is lost.

**Closes when:** such a place gives way to a move of that track known to be later than the sync that kept it, whatever else moved on Tidal, driven through `sync pair`, and one nobody moved since still stands. Ledger only: the end is the rule as decided and the guide says it.
