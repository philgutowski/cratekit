---
title: A request method the service does not route answers the standard library's HTML 501, not the contract's JSON error
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** `_Handler` defines only `do_GET` and `do_POST`, so HEAD, PUT, DELETE, OPTIONS, PATCH, TRACE and CONNECT answer `http.server`'s HTML 501. A lone surrogate in an answer's title answered 500 with nothing recorded.

**Measured cost.** Driven with raw sockets. U995's client sends only GET and POST, so no phone sees it.

**Closes when:** every method answers the contract's error shape. Ledger only.
