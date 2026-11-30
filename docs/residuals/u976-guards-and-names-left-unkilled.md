---
title: U976 guards no test kills, and tests whose names claim more than they assert
found: at the review of #1106, U976, 2026-11-30.
issue: no
---

**The mechanism.** After round one's tests, these survive mutation, none on a
path that writes: doctor's provider compare, `ask_account`'s unreadable answer,
the seen note's provider, and the three string conditions of `_id`.
`test_every_login_in_the_product_is_followed_by_the_check` compares file names,
and `test_every_verb_that_opens_the_account_hands_its_library` that an argument
is present. `test_catalogue_lookups_under_the_app_are_not_checked` drives
`catalogue_client`, which never read the binding. The restore scenario asserts
the record's role and path; no restore is driven. Round two added: the re-raise
of a refusal that is not the binding's, in `acquire/cli.py::_acquire`, which no
test drives with such a refusal; and an unreadable record over held state
released by `assert_unheld`, which only a person at the rebind gate reaches.

**Measured cost.** None to a person; a later change can remove a guard with a
green suite.

**Closes when:** each has a test that fails without it. Ledger only.
