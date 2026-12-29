---
title: Where the last unattended apply waited on something, the phone does not read the Mac's status again after the next one, which waits a minute to start, so its line can stay a sync behind
found: at the build and review of #2011, U1229, 2026-12-29.
issue: no
---

**The mechanism.** The page reads the status again every five seconds only
while the Mac says `applying`. While a run waits for the answers to stop and
the reason is anything but `none`, or a blocker holds, the Mac says false, so the page keeps offering
its Approve, and nothing tells the page to look again once that run ends. R-2388 is the same missing read after a refused
Approve.

**Measured cost.** Driven by the review on the page's own functions in node, not
in a browser: a run waited on the volume, it came back, a favourite was sent and
both answers were applied, and the line stayed `2 answers waiting on the Mac`
until the next sync, start or reconnect. An Approve tapped on the older counts
is refused, as stale or as nothing waiting, and writes nothing.

**Closes when:** the status reply says a run is asked for as well as under way,
and the page reads again on either. Ledger only.
