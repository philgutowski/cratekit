---
title: Seven of U1189's guard tests reach their guard through a seam rather than a state a verb produces
found: at the review of #1678, U1189, 2026-12-22.
issue: no
---

**The mechanism.** U1189 holds each guard its card names with a test that fails with that guard alone removed, but seven of them hand the guard its input instead of building it. `tests/test_filing_rehearsal.py`'s tests for rows A1, A2 and A4 replace `genre_favorites.refresh_additive` with a fixed adds only refusal and wrap `apply_cli._write_memberships` to report a skipped row, rather than drive the guarded writer's refusal and a tree that cannot place a row on the copy. `tests/test_adopt_vox_filing.py`'s rows D4 and D5 edit the resort check's report (an unmatched file, a missing entry pointed at another row) rather than build a second active row for one file, which the fixture's library reads as ambiguous and so never reaches the final branch. `tests/test_u135_set_inbox_join.py`'s row A9 hands `native.apply_rows` a set plan with every row homed, since no verb produces one (two candidates driven, a set whose only file is held in staging and a set whose files an account playlist claims, and neither does). `tests/test_intake_missing.py`'s row B3 calls `_earlier_copy_kept` with an empty list directly, and `tests/test_sync_pair_let_go.py`'s part written cases mark the pair's account step in the run by hand rather than stop a write between its gates.

**Measured cost.** Maintainer facing: each test is tied to the shape of the seam it patches, so a refactor of that seam can leave the guard unheld with the test still green. No user cost; the guards behave as designed.

**Closes when:** each of those tests builds its input through the fixture library or the verb, or the record of the unit that does so names the seam as the only producer. Ledger only.
