---
title: The nightly macOS run installs no analysis extra, so it skips the analysis tests the Mac runs
found: at the review of #1200, U1005, 2026-12-01.
issue: no
---

**The mechanism.** `.github/workflows/macos-battery.yml` installs `.[dev]`, as the brief asked, so librosa, scipy and soundfile are absent and eight analysis test files skip.

**Measured cost.** 13 skipped on the runner against the Mac's 1; the 12 extra are those files, six of them whole modules. METHOD and METHOD-local now say so. The cache hit path of the venv cache has not run on a runner yet either.

**Closes when:** the workflow installs `.[dev,analysis]` and a run reads the skips down to the Mac's, or Phillip decides the nightly run need not cover analysis. Ledger only.
