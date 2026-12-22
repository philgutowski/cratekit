---
title: A release workflow run with nothing landed since the last tag spends the whole macOS battery before the cut refuses
found: at the review of #1693, U1181, 2026-12-22.
issue: no
---

**The mechanism.** `release.py plan` says nothing landed and exits 0, since that is a true plan, so the release workflow's battery job starts. With the `cut` input true, `cut` then refuses, as it always has.

**Measured cost.** Up to 90 minutes of a free macOS runner, and nothing written. The plan's exit code was driven on a throwaway repository; the run was not. The release skill says to dispatch nothing when the plan says so.

**Closes when:** the workflow's plan job stops a run whose plan lists nothing. Ledger only.
