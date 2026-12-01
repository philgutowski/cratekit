---
title: Two services on one port are refused on Linux only by the kernel, unmeasured on macOS
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** The server keeps the standard library's reuse of an address in TIME_WAIT, so a restart binds at once. On Linux a second live `crate swipe serve` on the same port is refused `swipe-serve-unavailable`, "Address already in use"; no test drives it, and BSD's rule on the Mac was not measured.

**Measured cost.** None on Linux. On the Mac a second service on the port would answer some requests, both over one store, which serialises its writes.

**Closes when:** the first attended card (#1161) starts the service twice on the Mac. Ledger only.
