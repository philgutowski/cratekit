---
title: Four of the six proved moved flags on the pair check kill no test
found: at the review of #1593, U1144, 2026-12-18.
issue: no
---

**The mechanism.** `sync/pair_check.py::check` flags a moved account list `listed=True` on six branches so its held read is let go. The branch for a list read with other tracks, and the branch for a part written list holding more than its own write, are driven by a test (rows C6 and C9 of `docs/mutation/u1144.md` killed). The withheld and unread branches, on a plain pair (rows C7 and C8, zero) and on one part written by this run (the review's mutants, which survived), are not: the fixture world (`tests/test_sync_pair_discover.py::LivePlaylist`) has no knob for a shortfall or unread tracks at an unchanged stamp, and no test stops a write part way between the gates in the held reads world.

**Measured cost.** None today; the branches behave as designed. A later change that dropped one would leave that list's held read trusted, so the next plan would refuse again at about 850 calls a check.

**Closes when:** the fixture world serves a shortfall and unread tracks at a pinned stamp, and a test drives each branch to a let go. Ledger only.
