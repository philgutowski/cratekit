---
title: Where a person is needed, the phone does not read the Mac's status again after the unattended apply that waited a minute, so its line can stay a sync behind
found: at the build of #2011, U1229, 2026-12-29.
issue: no
---

**The mechanism.** The page reads the status again every five seconds only
while the Mac says `applying`. While a run waits for the answers to stop and
the reason is `needs_person`, the Mac says false, so the page keeps offering
its Approve, and nothing tells the page to look again once that run ends. R-2388 is the same missing read after a refused
Approve.

**Measured cost.** Not driven in a browser. The count in Stats can be older
than the run until the next sync, start or reconnect. An Approve tapped on the
older counts is refused as stale and shows the new ones, so nothing wrong is
applied.

**Closes when:** the status reply says a run is asked for as well as under way,
and the page reads again on either. Ledger only.
