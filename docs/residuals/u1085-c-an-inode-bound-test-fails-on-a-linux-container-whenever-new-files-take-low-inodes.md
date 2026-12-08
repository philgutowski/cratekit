---
title: A repair test asserts a fresh file's inode is above the two million bound, and fails on a Linux container whenever new files take low inodes
found: at the build of #1416, U1085, 2026-12-08.
issue: no
---

**The mechanism.** `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random`
writes a file and stores its real inode as the row's file id, then expects the
plan to read it as above the volume's bound of 2,000,000. On the cloud
container's disk, new temporary files take whatever inodes the allocator hands
out: about 712 thousand at the time of this build, so the id is within the
bound and the test fails. It passed in the baseline and in two full battery
runs of the same session, and failed alone, in the mutation driver's null
control and in the final battery, on this branch's tree and on `origin/main`'s
alike; nothing the branch touches is imported by it.

**Measured cost.** Maintainer facing: a cloud battery or a mutation batch
reports it newly failing, or refuses the batch, for a reason that is the
machine's. The `cloud_battery.py` calibration cannot list it, since it passes
when it was measured.

**Closes when:** the test makes its file's inode stand above the bound by
construction (a patched `stat` or an inode chosen for the check) rather than
reading what the disk allocated. Ledger only.
