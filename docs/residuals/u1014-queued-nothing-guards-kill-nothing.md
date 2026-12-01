---
title: Seven guards of sync land's read of sync all's refusal kill no test alone
found: at the review and mutation table of #1209, U1014, 2026-12-01.
issue: no
---

**The mechanism.** `_queued_nothing` in `cli/sync_land.py` checks the refusal's reason, that it carries a report, refusals and warnings, that a source is held and nothing queued, and puts the report on a stop named from another refusal. Rows M2 to M7 and M11 of `docs/mutation/u1014.md` remove each alone and no test fails: the guards cover one another, and the refusals and failing row reads after them decide every state `sync all` produces.

**Measured cost.** None. Round two drove seven states and nine doctored details through it; every one ends as the stop naming the export or the right named stop, never a clean report. No composite was measured.

**Closes when:** a test drives each guard alone, or the redundant ones are folded into one. Ledger only.
