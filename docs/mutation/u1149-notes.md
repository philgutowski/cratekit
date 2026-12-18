# Mutation table u1149: notes

The table was measured at `b9b953b35` with a copy of `.cloud-battery/baseline.txt` (174 ids, measured by `cloud_battery.py baseline` at `f0027c5a9`) with two ids appended, each with its measurement as a comment; the measured file itself was not edited.

- `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random` killed the null control of the first batch, the trap `docs/solutions/workflow-issues/an-inode-bound-test-passes-once-on-linux-so-the-baseline-misses-it-and-the-null-control-dies.md` names. It failed alone 4 of 4 on the branch and 2 of 2 on the base `f0027c5a9`; a fresh file got an inode of 600,000 to 720,000 under `/tmp`, `/var/tmp` and the checkout, under the bound of 2,000,000.
- `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal` then failed in the driver's own measured full baseline twice, which the copied file made it measure. It passed in the battery's compare at `b9b953b35`, alone 2 of 2, and alone under a sandbox like the driver's. Its scenarios reach `crate sync land` only through its help and the config refusal, which this unit does not change. No row's subset collects it.

With both subtracted the baseline was green, 27856 collected, and the null control killed 0.
