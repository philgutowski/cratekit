# Mutation table u1162: notes

Sized large, 20 rows: every guard the unit added on the landing's naming, the write's free name check, the record reader, the account numbering and redate's batch reading, plus one existing redate guard (`E1`). Under the cap of 25; nothing was dropped.

**The first pass**, `docs/mutation/u1162.md`, at `ad5a2d9ae` against `.cloud-battery/baseline.txt` as measured, the full baseline read from the battery's verdict on that commit, null control 0: **18 of 20 killed**.

- `B4_set_not_a_batch` read zero on its full run: no test landed a plain batch under a set landing's folder name. `test_a_plain_landing_never_joins_a_set_s_playlist_recorded_under_its_folder_name` was added at `9cb8a91a7` and the row measured again alone, `docs/mutation/u1162-b4.md`: **killed, 1**.
- `C5_one_name_per_plan` reads zero, maintainer facing: the refusal of a plan naming its batch and an account playlist alike is a backstop `C4` keeps unreachable (C4 is killed by the account playlist test). The review's round two drove the backstop live with C4 reverted: it refused at the rehearsal with nothing written.

**The second pass** at `9cb8a91a7` ran first against the measured file and the null control killed 2, so the batch was invalid and its files discarded: `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random` failed alone on the branch and twice alone on the base `11702556a` (1.2 s, 1.0 s), the ext4 inode trap `docs/solutions/workflow-issues/an-inode-bound-test-passes-once-on-linux-so-the-baseline-misses-it-and-the-null-control-dies.md` records; `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal` passed alone, intermittent. The pass was run again against a scratch copy of the known failures with the first id appended under a comment giving that measurement; the measured file was not edited. Its own measured full baseline was green, 28155 collected, and its null control killed 0.

Final: **19 of 20 killed**, the one zero a maintainer facing backstop.
