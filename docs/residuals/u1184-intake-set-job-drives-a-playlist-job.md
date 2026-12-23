---
title: intake set --job drives a job crate intake playlist queued
found: at the build of #1686, U1184, 2026-12-23.
issue: no
---

**The mechanism.** The two verbs share one worker. `crate intake playlist --job` now refuses another intake verb's job by name (R-2857), and `intake_set` in `src/cratekit/intake/cli.py` still hands any intake job to `_resume` with no such check, so `crate intake set --job PLAYLISTJOB` drives the playlist's job.

**Measured cost.** Read in the source, not driven. The job is driven as its own source, so its result is the one its own verb gives; only the verb recorded on the run differs. No person was found typing it.

**Closes when:** `intake set --job` takes the same check, `_own_job_or_refuse`, naming the verb it is told to compare. Ledger only.
