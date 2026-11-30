---
title: The test of a completed backup on record with an empty root passes only because its own first backup marks the destinations
found: at the review of #1123, U984, 2026-11-30.
issue: no
---

**The mechanism.** `test_an_empty_root_with_a_completed_backup_on_record_refuses_and_moves_nothing` asserts `library-root-unproven`, and it passes because the first backup it makes also marks both destinations. A completed backup from before the markers, whose mirror is unmarked, gets `backup-destination-foreign` instead (the residual filed beside this one).

**Measured cost.** None directly: the case costing a person something has no pin of its own. The new test of U984 is the only test that holds the order of the ownership check ahead of the root proof, and none of U977's 35 tests does.

**Closes when:** the unmarked completed backup case is pinned with whichever order the other residual decides. Ledger only, a test that overclaims.
