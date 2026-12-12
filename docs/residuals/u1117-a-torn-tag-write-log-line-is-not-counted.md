---
title: The backfill ignores the tag write log's unreadable line count
found: at review round two of #1518, U1117, 2026-12-12.
issue: no
---

**The mechanism.** `genre_backfill.read_records` reads `tag_write_log.read().rows` and drops `.unreadable`, so a torn line, which could have named a write or a copy, is counted nowhere and the plan does not say it could not read it.

**Measured cost.** Read, not driven. The session record is the copy check that matters and is read whole, so a lost log line costs fewer offers, not a wrong one.

**Closes when:** the plan counts the log's unreadable lines and says so beside the counts. Ledger only.
