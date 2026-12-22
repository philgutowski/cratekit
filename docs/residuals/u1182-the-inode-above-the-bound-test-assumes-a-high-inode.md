---
title: test_an_id_above_the_bound_that_is_the_files_inode_is_not_random assumes a temporary file's inode is above the two million bound, so it fails on a filesystem that hands out lower ones
found: at the battery of #1684, U1182, 2026-12-22.
issue: no
---

**The mechanism.** `tests/test_repair_rows.py`'s test writes a row whose file id is its file's own inode and expects the plan to read it as past the bound (`bound=2000000`) and matched. On a cloud container whose temporary filesystem gave inodes near 712,000, the id is within the bound, so the plan counts three within bound and none matched, and the test fails alone and in the suite. It passed at the base's baseline on the same container an hour earlier, and neither the test nor `src` changed between the two runs: the inode numbers moved.

**Measured cost.** None to a DJ: the planner is right, the fixture's premise is the machine's. A cloud battery reads it as newly failing when the container's inodes fall below the bound.

**Closes when:** the test makes a file id above the bound that equals what the planner reads as the file's inode (by faking the stat it reads, or choosing a bound under the fixture's inode), so it no longer depends on where the filesystem is in its inode table. Ledger only.
