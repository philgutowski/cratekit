---
title: Several guards of the flight pack are held by no browser scenario, so removing one passes the suite
found: at the review of #1238, U1022, 2026-12-01.
issue: no
---

**The mechanism.** Round two removed each guard of the fix alone and ran all 38 scenarios: the clip's delete beside its row in `Pack.update`, `take`'s missing clip guard, the upgrade's delete of a clipless row and its `bytes`, `if (choosing)`, the reset of `reachable` after a failed choice, the outbox's immediate follow on after a full send of 200, the genre list's lead line and the non zero status genres note each survived. Under the first, a read back leaves the clip held (11 rows, 12 clips).

**Measured cost.** None at the head; a later change can drop any of them unseen. The browser's real quota refusal over two stores was also not produced (Chromium's quota override did not take), only the scripted one.

**Closes when:** scenarios open the `media` store beside the rows and time the follow on sends. Ledger only.
