# Mutation table: u1089-composite

Measured by `scripts/mutate.py` on 2026-12-09 20:42 UTC, branch `cloud/1427-a-sync-keeps-every-paired-custom-play` at `180ed8956`. Pass kind: light.

Baseline: green, 25972 collected. pytest invocations for this batch: 6.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-09 19:36 UTC for commit `180ed8956d32`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 176 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 25972 against 25972. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `U1_account_base_unread` | `src/cratekit/sync/pair_screen.py` | user | 7 file(s) | 25972 | 1 (promoted) | killed |
| `U1C_both_bases_unread` | `src/cratekit/sync/pair_screen.py` | user | 7 file(s) | 25972 | 3 (promoted) | killed |

## Row definitions

### `U1_account_base_unread`

_settled: the recorded account side is not compared, so a track added on both sides leaves the base without it

- File: `src/cratekit/sync/pair_screen.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_pair.py`, `tests/test_sync_pair_waiting.py`, `tests/test_sync_twins_hold.py`, `tests/test_sync_pair_back.py`, `tests/test_sync_pair_tie.py`, `tests/test_sync_pair_unread.py`, `tests/test_app_pair_fixtures.py`
- Collected: 25972 against a baseline of 25972
- Kills: 1 (killed)
- Promoted: subset killed 0, full suite killed 1
- Killed:
  - `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random`

Old text:

```
    if kept.account is None or tuple(x for x in kept.account if x not in unread) != held:
```

New text:

```
    if kept.account is None:
```

### `U1C_both_bases_unread`

_settled: composite of U1 and U2, neither recorded side compared, so a track added on both sides leaves the base without it and a later removal on one side is read back as an add

- File: `src/cratekit/sync/pair_screen.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_pair.py`, `tests/test_sync_pair_waiting.py`, `tests/test_sync_twins_hold.py`, `tests/test_sync_pair_back.py`, `tests/test_sync_pair_tie.py`, `tests/test_sync_pair_unread.py`, `tests/test_app_pair_fixtures.py`
- Collected: 25972 against a baseline of 25972
- Kills: 3 (killed)
- Promoted: subset killed 0, full suite killed 3
- Composite for: `U1_account_base_unread`
- Killed:
  - `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal`
  - `tests/test_sync_pair_hold.py::test_a_pair_with_nothing_to_write_on_the_account_is_not_listed_again`
  - `tests/test_sync_pair_root_order.py::test_a_rekordbox_reorder_outside_gig_ready_stays_sync_after_sync`

Old text:

```
    if kept.account is None or tuple(x for x in kept.account if x not in unread) != held:
        return False
    rows = tuple((member.content_id, member.row_id) for member in kept.rekordbox or ())
    if kept.rekordbox is None or rows != tuple(tuple(row) for row in one.rekordbox_before):
```

New text:

```
    if kept.account is None:
        return False
    rows = tuple((member.content_id, member.row_id) for member in kept.rekordbox or ())
    if kept.rekordbox is None:
```


## Reading

`U1_account_base_unread` was measured again here only because the driver
measures a composite beside the row it pairs with. Its one death in this batch
is `tests/test_repair_rows.py::test_an_id_above_the_bound_that_is_the_files_inode_is_not_random`,
a test that reads a file's inode and touches nothing in the pair code, so the
row stays a zero, as `u1089.md` measured it. The composite's two pair deaths,
`test_sync_pair_hold.py` and `test_sync_pair_root_order.py`, are the evidence:
the account comparison alone is shadowed by the rekordbox one, since a track
that moves on the account side alone is planned as a change, and both together
are held.
