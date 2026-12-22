---
title: intake playlist --job compares a named source only against its own verb's jobs, and no test holds that guard
found: at the review of #1663, U1170, 2026-12-22.
issue: no
---

**The mechanism.** `intake/cli.py` `_same_source_or_refuse` returns early for a job whose handler is not `intake.playlist`, so `crate intake playlist X --job SETJOB` passes an `intake.set` job straight to `_resume`, which drives any intake job as before. Removing the early return leaves the suite green: the same command would then compare X with the set's frozen recording and refuse it.

**Measured cost.** Not driven. The only cost of a regression is a refusal on a command that mixes two verbs, which already drives the wrong verb's job; no person was found typing it.

**Closes when:** a test drives `intake playlist URL --job` on a set job and reads that the source is not compared, or the verb refuses another intake verb's job by name. Ledger only.
