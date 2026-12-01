---
title: No browser scenario holds the phone app's shell unanswered, so the worker's three second wait is held by no test
found: at the review of #1160, U996, 2026-12-01.
issue: no
---

**The mechanism.** `sw.js` serves the cached shell when the Mac has not
answered in three seconds, and keeps the late answer for next time. The
scenarios reach the cache only through an offline browser, which fails at
once, so reverting the wait passes every one of them.

**Measured cost.** Round two drove a hang: with the wait the app opened from
its cache in about nine seconds, each module import level waiting again;
without it, not at all within twenty. Not driven on a phone over a slow
tailnet.

**Closes when:** a scenario holds every shell request unanswered and reads the
app open, and one level of waiting serves the rest of that load from the cache.
Ledger only.
