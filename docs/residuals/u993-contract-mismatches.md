---
title: The genres reply names the configured template while its genres come from the active copy, and the pairing limit is not exact under load
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** `taxonomy` in the genres reply is `cfg.taxonomy.template` while the genres come from the active copy on the volume (`service.py`, `_genres`). The pairing limit counts failures after the store is read, so concurrent wrong posts pass the count before it is reached: of 96 concurrent wrong posts on 16 threads, 25 answered 403 before 429 began.

**Measured cost.** None measured: the phone shows the name only, and the store's five tries per code held, one phone paired from 96 posts of the right code.

**Closes when:** the genres reply names the copy it read, and the limit is taken before the store is read. Ledger only.
