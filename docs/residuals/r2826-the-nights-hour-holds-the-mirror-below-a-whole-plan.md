---
title: At the shipped night numbers no night firing can plan a whole account mirror, since the night's hour holds the mirror's ceiling to 600
found: at the review of #1646, R-2826, 2026-12-19.
issue: yes
---

**The mechanism.** `crate sync night` lowers the hour's budget to `[provider]
night_calls_per_hour`, 600, and `plan_mirror` holds the mirror's own ceiling
(`[provider] mirror_calls`, 1,000) to the hour's budget, so under a night the
mirror runs under 600 calls. A whole plan has measured 677 to 805 calls, paced
at one a second, so it falls inside one hour's window and cannot finish. R-2826
lets the mirror past one command's ceiling under a night and skips a firing
whose ceiling or remainder is below the last whole plan, so once a whole plan
is recorded a night firing spends nothing on it; the night still never plans
one whole.

**Measured cost.** Driven at round one on the branch's stand with the night
opened from the configuration as `sync night` opens it: before a whole plan is
recorded, each firing spent 150 calls (after a pass of 450) or 600 (after a
pass of none) on a mirror the hour stopped; after one is recorded, 0 calls and
a warn row. The card's goal, a night firing planning the whole mirror to its
gate, is unmet at the shipped numbers; the attended pass and the menu bar
app's Sync still plan it.

**Closes when:** Phillip decides between raising `[provider]
night_calls_per_hour` to at least a whole plan (about 1,000, under the
night's 1,200, an installation already setting 1,800 has it) so a night
firing plans the mirror, and leaving the mirror to the attended pass and the
app's Sync, with the GUIDE saying so. A budget number, so his call (the card
kept every budget number).
