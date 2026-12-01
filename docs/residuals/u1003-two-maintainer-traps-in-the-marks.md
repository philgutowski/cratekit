---
title: A marked dislike is known only by its reason text, and the no route test reads the contract rather than the service's routes
found: at the review of #1168, U1003, 2026-12-01.
issue: no
---

**The mechanism.** `marks.marked_before` knows a dislike was marked by its
settled reason equalling `plan.MARKED_WHY` exactly, so rewording that sentence
would take every earlier marked track out of Disliked. And
`test_no_route_changes_a_cap_or_a_setting_and_the_deal_says_what_swipes_do`
walks the routes in `web/contract.json`, a list kept by hand, rather than the
service's own route table; all eight served routes are in it today.

**Measured cost.** Maintainer facing, not driven.

**Closes when:** the marked state has its own column or state, and the route
walk reads the service's table. Ledger only.
