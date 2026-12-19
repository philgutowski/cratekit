# Mutation table u1150: notes

The table was measured at `60d7d2e2c` with a copy of `.cloud-battery/baseline.txt` (176 ids, measured by `cloud_battery.py baseline` at `51358ef58`) with two ids appended, each with its measurement as a comment; the measured file itself was not edited.

- `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random` was the one test `cloud_battery.py compare` named newly failing at `60d7d2e2c`, and so reddened the battery's verdict the driver first read. It failed alone 4 of 4 on the branch and 1 of 1 on the base `51358ef58`; a fresh file got an inode near 712,000, under the bound of 2,000,000, the trap `docs/solutions/workflow-issues/an-inode-bound-test-passes-once-on-linux-so-the-baseline-misses-it-and-the-null-control-dies.md` names.
- `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal` then failed in the driver's own measured full baseline twice, as it did for U1149. It passed in the battery's compare at `60d7d2e2c` and alone 2 of 2. Its scenarios do not reach the account client; no row's subset collects it.

With both subtracted the baseline was green, 27919 collected, and the null control killed 0. A first driver run was cut by a container restart; the null control line it left in `tidal_account.py` was restored with `git checkout` before the runs above.

Sized small: five rows on the new branch and the existing one beside it, every row killed, so no zero needs a composite.
