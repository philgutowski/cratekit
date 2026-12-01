---
title: On a GitHub macOS runner the loudest window of the clip start lands at 68.5 seconds, not 60
found: by the nightly macOS run's first full run on the U1005 branch, 2026-12-01.
issue: no
---

**The mechanism.** `tests/test_swipe_clip_start.py::test_the_loudest_window_is_the_loud_stretch_of_the_middle` reads 68.5 where it expects 60 plus or minus 1. The runner had ffmpeg 9.0.2_1 from Homebrew; why it differs from the Mac was not measured.

**Measured cost.** One failing id in every nightly verdict, run https://github.com/philgutowski/cratekit/actions/runs/46663587985. Not driven further.

**Closes when:** the fixture or the window search is read against the runner's ffmpeg and the difference named. Ledger only.
