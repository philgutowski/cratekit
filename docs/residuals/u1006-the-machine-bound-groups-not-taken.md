---
title: The Linux machine bound groups U1006 did not take, besides rclone
found: at the census of #1201, U1006, 2026-12-01.
issue: no
---

**The mechanism.** After U1006 the Linux baseline still holds, besides the rclone group, small groups bound to the Mac for real: `hdiutil` volume proofs (`tests/test_hardware_fixtures.py`, `tests/test_adoption_hardware.py`, part of `tests/test_doctor.py`), `chflags`, a read only system volume, the timing calibration pinned to one Mac and the CPU count (`tests/test_analysis_workers.py`, `tests/test_pool_sizing.py`), pyrekordbox refusing Linux, and tests whose refusal happens in a child process root launches, which regains its overrides at `execve`. The record of U1006 counts each.

**Measured cost.** Maintainer facing: each stays in every cloud baseline, read against the base.

**Closes when:** a card takes a group by giving its tests what they need without a skip. Ledger only.
