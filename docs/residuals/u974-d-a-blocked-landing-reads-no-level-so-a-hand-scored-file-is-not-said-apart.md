---
title: A landing whose vox My Tag is blocked reads no level, so its vocal levels total cannot tell a hand scored row from the rest
found: at the review of #1103, U974, 2026-12-03.
issue: no
---

**The mechanism.** `intake/native_plan.py` `_vox_plan` reads no file's level when the vox My Tag is blocked: no calibration, an unreadable calibration, or no My Tag category. So `NativePlan.vox_unscored()` answers nothing on such a library. Since U974's two fix rounds, `with_vocal_levels` says instead that every added row gets no vox My Tag at this landing, as `vox-not-written` says, and that a level a file does not carry yet comes from rekordbox through adopt after the visit.

**Measured cost.** Driven in `tests/test_intake_land_vox_native.py` over each of the three blocked states, and in `tests/test_intake_land_native.py` and `tests/test_intake_writers_native.py`. Nothing false is said, and review round two's probe of a hand level of 60 on a blocked library reads true under this wording. The count does not separate the rows whose file carries a level from the rest.

**Closes when:** the blocked plan reads each added row's level, as an unblocked plan does, and the total separates the two. Ledger only: a wording refinement.
