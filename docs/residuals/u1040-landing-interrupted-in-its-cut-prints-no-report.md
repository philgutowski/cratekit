---
title: A landing interrupted during its phone clip cut prints no report of what it landed
found: at the review of #1301, U1040, 2026-12-02.
issue: no
---

**The mechanism.** `intake.land_cli._land_native` cuts the added rows' clips after the landing has written and filed, before it answers with its envelope. An interrupt during the cut (a keyboard interrupt, a signal) ends the verb with the rows landed and staging empty, but the landing's report and its warnings are never printed.

**Measured cost.** Driven at the round two review with a keyboard interrupt in the cut: both rows landed, a rerun answered `no_op` with no items, and the first run's report was lost. The window existed before U1040 and the cut widens it by the cut's length, a second or so a track. What a `sync land --pass-run` continuation reads after it is unmeasured.

**Closes when:** the landing's report is printed or recorded before the cut, or an interrupt in the cut still answers with it, with a test.
