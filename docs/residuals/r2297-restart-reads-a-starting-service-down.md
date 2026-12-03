---
title: A Restart that worked can read the swipe service down until the menu opens again, since the read comes before the port answers
found: at the review of #1347, R-2297, 2026-12-03.
issue: no
---

**The mechanism.** `SwipePanel.restart()` reads `crate swipe serve --installed`
as soon as `--install` returns, and `--install` waits only for launchd to read
the item loaded, not for the new process to answer its port. A read that finds
it loaded and not yet answering sets `serviceDown`, so the row says Swipe
service is down with Install offered; the next menu open reads it up and clears
the line. `testARestartReadLoadedButSilentIsDown` holds the behaviour, which
the card's "not answering" asks for.

**Measured cost.** Not driven: the container has no launchd and cannot time
the service's start. At worst a false down line for one menu opening, never a
service left down.

**Closes when:** the attended Restart check reads three Restarts loaded and
answering with no down line, or the install's read waits briefly for the port.
Ledger only.
