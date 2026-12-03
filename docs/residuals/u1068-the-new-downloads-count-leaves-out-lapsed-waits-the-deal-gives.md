---
title: The New downloads count leaves out a track whose wait has lapsed, which its deal still gives
found: at the review of #1362, U1068, 2026-12-03.
issue: no
---

**The mechanism.** `deal_cli.new_downloads` counts live rows in the window with a clip and no standing swipe from any phone, the brief's "unanswered tracks". The deal itself follows `deck.order` as every source does, so it also deals a row this phone skipped whose wait has lapsed, and with several phones a row another phone answered, regrouped last.

**Measured cost.** Driven at review: a row added 3 days ago and skipped with a phone time 32 days back read `count: 0` while `source=new` dealt it. The count is what CONTRACT.md says it is; the sheet undercounts by the lapsed rows, never promises a track it cannot deal.

**Closes when:** the count is the deck's own (`deck.order` over the window for the asking phone), if Phillip wants lapsed waits counted. Ledger only.
