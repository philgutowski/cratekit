---
title: The nightly macOS run's verdict reads red on a test bound to Phillip's Mac
found: at the review of #1200, U1005, 2026-12-01.
issue: no
---

**The mechanism.** `tests/test_hardware_fixtures.py::test_committed_calibration_loads` reads the timing calibration captured on Phillip's Mac (11 CPUs) and fails on a GitHub macOS runner (3 CPUs) by design. The workflow may add no skip, so `.github/workflows/macos-battery.yml` reads red on every night until that test answers a machine that is not the calibrated one.

**Measured cost.** One failing id in every nightly line, read off run 46660859121 on the branch. A reader must read the line failure by failure, as METHOD-local now says, rather than take its colour.

**Closes when:** the calibration test tells a machine with no calibration of its own from a broken calibration, or Phillip decides at a sitting that the nightly verdict does not stand in for the standing battery. Ledger only: the line names the failure and nothing is decided by its colour yet.
