---
title: The status line's open account gate condition for a pair run's unwritten half kills no test
found: at the review of #1594, U1145, 2026-12-18.
issue: no
---

**The mechanism.** `_pair_unwritten` in `src/cratekit/cli/status.py` says the rekordbox half is unwritten only when the run's open gate is `sync.pair.account`. Removed, the suite still passes: the run it keeps out is a pair run listed for a pending action or another gate after both pair answers, which no test drives, and a part way park on the call ceiling was not produced on the fake account at the review.

**Measured cost.** Not driven: no producer of a pair run listed by status with both answers recorded was found among the candidates tried. Maintainer facing.

**Closes when:** a test drives a pair run that status lists after both pair gates are answered and reads no unwritten line on it. Ledger only.
