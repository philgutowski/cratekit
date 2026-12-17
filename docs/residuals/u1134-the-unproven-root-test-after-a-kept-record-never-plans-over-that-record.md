---
title: The unproven root test after a failed quick run never plans over the record it kept, so a kept record relaxing the root proof would go unseen
found: at the review of #1558, U1134, 2026-12-17.
issue: no
---

**The mechanism.** `test_an_empty_root_after_a_failed_quick_run_kept_its_record_unsettled_still_refuses` in `tests/test_backup_unproven_root.py` unmounts the library after the failed run. The files fact lives in the library's state folder, so it leaves with the volume, and the plan at the empty root is a full check that never reads the kept record: the census alone refuses it. The review made the refusal skip any plan holding an unsettled record and the test still passed.

**Measured cost.** None today: with the fact on the volume, as on the machine, no input reaches a plan that reads an unsettled record over an empty root. A later change letting a kept record bypass the root proof would pass this test.

**Closes when:** a case drives a plan that reads an unsettled record over a root it cannot prove and asserts the refusal. Ledger only.
