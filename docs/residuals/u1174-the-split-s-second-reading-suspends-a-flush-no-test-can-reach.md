---
title: The favourites split's second reading suspends a flush that no test can reach, so its no_autoflush kills nothing
found: at the review of #1689, U1174, 2026-12-22.
issue: no
---

**The mechanism.** U1174 moved the retirements' reading before in
`favorites/split.py` ahead of `_unemptied`, inside `db.session.no_autoflush`.
That point always follows the additions' commit, or, when nothing was added,
`spine.confined`'s own flush, so the session holds no pending work there and
suspending the flush changes nothing today.

**Measured cost.** Maintainer facing: the review instrumented the point over
`tests/test_favorites_split.py` and `tests/test_inbox_split.py`, 17 passes,
and found the session's new and dirty sets empty every time; deleting the
`no_autoflush` alone kills 0 of 35 tests. Moving the reading back after
`_unemptied` is killed by the new retirement test. No producer of work
pending at that point was found.

**Closes when:** a change puts work on the handle between the additions and
the retirements, and a test holds the suspension then; or the block is kept
as the twins' shape on purpose and this is read as an equivalent mutant.
Ledger only.
