---
title: The repair rows test of an id above the inode bound fails on a container whose temporary files take inodes under two million
found: at the battery of #1351, U1063, 2026-12-03.
issue: no
---

**The mechanism.** `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random`
stores a fresh temporary file's own inode as the row's id and expects it to
read as above the fixture's bound of 2,000,000. On ext4 an inode is whatever
the filesystem hands out, so the test passes only while fresh files take
inodes over that number.

**Measured cost.** On this cloud container every temporary location gave
inodes near 650,000 to 690,000 by 02:00 UTC, and the test failed alone at
main's 718164c1e and on the branch; it passed in the baselines at 3eed2a8d0
and 951b84387, measured when the inodes ran higher. So `cloud_battery.py
compare` can name it newly failing on a branch that touches nothing it reads.
No user pays.

**Closes when:** the test builds its file's inode into the fixture's bound,
or sets the bound under the inode it reads. Ledger only, maintainer facing.
