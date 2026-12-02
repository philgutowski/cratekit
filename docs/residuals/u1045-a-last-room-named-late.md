---
title: The tracks a full pack lets go to make room are named only on a later deal, so a reload before it leaves them held fourteen days
found: at the review of #1311, U1045, 2026-12-02.
issue: no
---

**The mechanism.** `Pack.makeRoom` (`swipe/web/pack.js`) lets go the oldest
unanswered tracks outside the chosen source after a deal's clips load, and
adds them to `released`, which only the next deal sends. The last room a top
up or a Fill now makes waits in the page's memory until the deck asks again;
an app iOS kills, or a reload, loses the list, and the Mac holds those rows
for `swipe.unanswered_days`. On `main` before U1045 the first deal after a
switch named them, so the window is now longer.

**Measured cost.** Driven in the review (`r_lost_release`): two rows let go
and never named. Those tracks are not dealt to that phone for fourteen days;
nothing is lost.

**Closes when:** the list is kept in the pack's database, or makeRoom runs
before the deal that names it. Ledger only.
