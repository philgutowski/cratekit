---
title: The capture comparison test fails now and then, because an adoption revert walks its records in the text order of their inode numbers
found: at the battery of #1779, U1212, 2026-12-23.
issue: no
---

**The mechanism.** `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal` runs every scenario twice and compares what they wrote. In `adopt/revert_after_an_apply_that_wrote_tags` the ledger's records are sorted by `_key` in `src/cratekit/adopt/revert_record.py`, whose first part is the text `dev-ino:<device>:<inode>`, and a revert takes them in that order. So the order of the lines in `state/cratekit/tag_writes.jsonl` follows the inode numbers the disk gave out, as text. Measured on two records: inodes 998 and 999 sort first then second, 999 and 1000 sort second then first.

**Measured cost.** One red battery at `ed6a1c2dc`, whose branch changes no file under `src`, then one failure in three runs of the test alone, run side by side: the two captures held the same lines in another order. That the disk's own inode numbers produced that failure was not read, since the captures do not keep them; twelve captures of that scenario alone on the base `6096cf497` were equal. The notes of U1150 and U1209 record the same test failing in passing, with no cause. A person pays nothing: every record is restored, whatever the order.

**Closes when:** the revert takes its records in an order the disk does not decide, such as by path, or the scenario's comparison reads those lines without their order. Ledger only, since only a maintainer's battery pays.
