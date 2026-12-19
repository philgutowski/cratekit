---
title: The night version read's 200 byte cut kills no test, since keeping the whole flood stays under the test's threshold
found: at the review of #1626, U1157, 2026-12-19.
issue: no
---

**The mechanism.** `schedule.crate_version` reads the agent's `crate --version` in chunks and keeps at most `VERSION_READ_LIMIT` bytes. Round two of the review drove the mutant that keeps every chunk: it survives `test_a_crate_that_floods_is_read_in_bounded_memory`, since copying a growing buffer slows the read enough that a half second of `yes` peaks at 6.8 MB, under the test's 50 MB.

**Measured cost.** About 32 MB held once at the real ten second timeout under a crate that floods, driven with a fake; no real crate floods. The communicate path the test does catch is gone.

**Closes when:** the test pins the kept bytes or the threshold is set low enough to kill the mutant without flaking. Ledger only.
