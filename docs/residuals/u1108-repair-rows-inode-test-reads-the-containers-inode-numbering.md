---
title: A repair rows test needs its temp file's inode above two million, so it fails wherever the filesystem numbers lower
found: at the final battery of #1475, U1108, 2026-12-11.
issue: no
---

**The mechanism.** `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random` writes a file under the test's temporary folder and gives its row that file's own inode as the file id, expecting it past the plan's bound of 2,000,000. Whether it is past the bound is the filesystem's numbering, not the test's: once this cloud container's temporary folders numbered new files near 713,000, the plan counted the row within the bound (`within_bound` 3, `matched` 0) and the test failed. It passed at the same code earlier in the same session.

**Measured cost.** Driven: the test fails alone three times at U1108's head and at the base commit `23c6252db` in a fresh worktree, and a new file in `/tmp`, the home folder, `/var/tmp` and the scratch folder each got an inode between 640,000 and 713,000. Maintainer facing: a cloud battery reads it as newly failing on a branch that did not touch it. APFS numbers files far higher, so the Mac is not expected to see it.

**Closes when:** the test builds an inode past the bound it is about, or a bound below the inode it was given, rather than relying on the filesystem. Ledger only.
