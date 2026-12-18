---
title: Four of the six proved moved flags on the pair check kill no test
found: at the review of #1593, U1144, 2026-12-18.
issue: no
---

**The mechanism.** `sync/pair_check.py::check` flags a moved account list `listed=True` on six branches so its held read is let go. Only the branch for a list read with other tracks is driven by a test. The withheld and unread branches, on a plain pair and on one part written by this run, and the branch for a part written list holding more than its own write, are not: the fixture world (`tests/test_sync_pair_discover.py::LivePlaylist`) has no knob for a shortfall or unread tracks at an unchanged stamp, and no test stops a write part way between the gates in the held reads world. The review's mutants on those flags survived the pair suites.

**Measured cost.** None today; the branches behave as designed. A later change that dropped one would leave that list's held read trusted, so the next plan would refuse again at about 850 calls a check.

**Closes when:** the fixture world serves a shortfall and unread tracks at a pinned stamp, and a test drives each branch to a let go. Ledger only.
