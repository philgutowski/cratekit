---
title: Three docstrings outside the job engine say every attempted item failing always raises
found: at the review of R-2190, #1170, 2026-12-01.
---

**The mechanism.** Since R-2190 a run that fails every item it claims, after
an earlier run of the same job landed one, returns the job failed rather than
raising `no-evidence`. `cli/handlers.py` (`run_job`), `cli/__init__.py`
(`Context.run_job`) and a comment in `label/cli.py` still say the engine
raises whenever every attempted item failed. `jobs_drive.drive`'s own
docstring was corrected; these three are outside that unit's files.

**Measured cost.** None at the command line: every caller of `run_job` calls
`raise_for_state` after the drive, so no verb exits OK. A reader of the code
is told something the engine no longer always does.

**Closes when:** the three say a total failure reads every run of the job.
Ledger only.
