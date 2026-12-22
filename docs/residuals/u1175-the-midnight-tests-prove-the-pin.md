---
title: The midnight tests prove the day pin holds, not a write made after midnight
found: at the review of #1690, U1175, 2026-12-22.
issue: no
---

**The mechanism.** The midnight tests in `tests/test_swipe_apply_energy.py`, `tests/test_swipe_apply_peak.py` and `tests/test_tag_peak.py` read a stand in clock at 23:59:59 through `tests/_today.py`, which replaces `date` in the modules that stamp a hand mark, so the write can never see 00:00:01. What kills a reader that leaves the pin is the mark asserted at 2026-12-11: the review made `peak.py` and `energies.py` each read `datetime.now()` and the matching tests failed with today's date.

**Measured cost.** None to a user: a test only seam. The guard is lost on a run made on a real 2026-12-11.

**Closes when:** the stamping modules take the day through a seam a test can advance between the read and the write, or the tests pin a day no run can fall on. Ledger only.
