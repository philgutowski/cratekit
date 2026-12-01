---
title: U1006's mutation row A2, the write probe's mode bit check, kills no test on Linux
found: at the review of #1201, U1006, 2026-12-01.
issue: no
---

**The mechanism.** Row `A2_write_probe_mode_bits` in `docs/mutation/u1006.md` drops the `os.access` write check in `core/cause.py`'s write probe. The one test that pins it, `tests/test_doctor.py::test_the_write_probe_classifies_every_way_a_write_is_refused`, still fails on Linux because it runs `chflags`, which only macOS has, so the row is a zero on Linux.

**Measured cost.** Maintainer facing: the guard is pinned on the Mac, not in the cloud. The reviewer drove the mutation against the three named files and the seventeen files holding every converted test, and none fails.

**Closes when:** the test's `chflags` step has a Linux counterpart or the macOS table reads the row killed. Ledger only.
