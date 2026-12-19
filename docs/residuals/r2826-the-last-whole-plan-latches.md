---
title: The night's skip measures against the last whole plan only, which a night never re-measures, and does nothing before one is recorded
found: at the review of #1646, R-2826, 2026-12-19.
issue: no
---

**The mechanism.** `mirror_whole` is written only by a plan that reaches its
gate, has nothing to write or is withdrawn with no folder refused. A night
firing the skip passes over never plans, so one large whole plan (805 calls,
say) skips every night whose line is below it until an attended pass or the
app's Sync records a smaller one. And before any whole plan is recorded,
which is every installation's state when this lands, nothing is skipped: each
night firing plans the mirror and the hour or the night stops it, a stop that
is not recorded, so the next firing plans it again.

**Measured cost.** Round two drove three firings an hour apart with no whole
plan recorded at the shipped hour of 600: 150 calls each after a pass of 450,
nothing recorded. The latch was read, not driven.

**Closes when:** a stop at the hour or the night while the mirror's ceiling
was held to that line is recorded as the plan's floor, or the skip reads a
measure that ages, decided with the night numbers in the residual beside this.
