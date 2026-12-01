---
title: a swipe service that cannot start restarts under KeepAlive into a log nothing rotates
found: at the review of #1203, U1008, 2026-12-01.
issue: no
---

**The mechanism.** The login item's plist sets `KeepAlive` with no
`ThrottleInterval`, and `swipe/serve.log` in installation state is append
only. A start that fails, most likely because a terminal `crate swipe serve`
still holds the port, writes about 330 bytes and exits, and launchd starts it
again.

**Measured cost.** One failed start measured at 332 bytes. launchd's restart
rate was not driven; at its documented ten second default that is about
2.9 MB a day until someone looks.

**Closes when:** a start that fails on a held port is throttled or stops
being retried, or the log is bounded. Ledger only.
