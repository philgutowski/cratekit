---
title: A repair rows test assumes a temporary file's inode is above the renumber bound, which a container does not promise
found: at the battery of #1594, U1145, 2026-12-18.
issue: no
---

**The mechanism.** `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random` writes a file and records its own inode as the row's file id, expecting it above the 2,000,000 bound. On a cloud container whose temporary inodes are low it is within the bound, so the plan counts 3 within bound where the test expects 2.

**Measured cost.** Measured on this container: it passed in the baseline at `f0027c5a9` and failed later in the same session, alone, three times, and alone on an export of `origin/main` at `ed55d7afb`, so it moves with the machine, not with any branch. No user facing cost; a cloud battery can read it as a branch's failure.

**Closes when:** the test makes the inode it needs above the bound by construction, or skips the case when the filesystem hands out one below it. Ledger only.
