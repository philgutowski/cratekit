---
title: The guard in missing_cli._answered for a review queue never made kills no test
found: at the review of #1677, U1188, 2026-12-22.
issue: no
---

**The mechanism.** `crate status --owed` reads held back rows through
`missing_cli.held_back`, whose `_answered` now takes a reader that yields None
for a review queue never made. The guard `items is not None` keeps an offered
row unanswered there. Reverting it left every test of `test_status_owed.py`,
`test_sync_held_back.py` and `test_sync_mark.py` green: no test reaches an
offered held row while the review queue file is absent.

**Measured cost.** None to a person: without the guard the call raises inside
the held back reader, which is reported as an unreadable `held-back` entry, a
conservative answer and not a false one. The producer, a review queue removed
after a worker offered a row, was not driven, so its reachability is
unmeasured.

**Closes when:** a test offers a held row, removes the review queue and reads
`status --owed`'s `held-back` count. Ledger only, a maintainer facing guard.
