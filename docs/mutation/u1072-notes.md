# u1072 mutation notes

The first run at `3a2e22fff` was refused as INVALID: its null control killed
`tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random`,
the inode bound test `docs/solutions/workflow-issues/an-inode-bound-test-passes-once-on-linux-so-the-baseline-misses-it-and-the-null-control-dies.md`
describes. It failed alone 4 of 4 on the base `28c61ade1`, a fresh file's
inode near 640,000 under the 2,000,000 bound (`/var/tmp` gave the same), and
nothing in this unit touches it. The table was measured against a scratch copy
of `.cloud-battery/baseline.txt` with that one id appended and its measurement
as a comment; the baseline file itself is unchanged.
