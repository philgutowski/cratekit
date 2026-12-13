# Mutation table: u1120-composites

Measured by `scripts/mutate.py` on 2026-12-12 23:49 UTC, branch `cloud/1523-an-archived-inbox-batch-is-kept` at `c0d9060a9`. Pass kind: light.

Baseline: green, 27012 collected. pytest invocations for this batch: 6.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-12 23:37 UTC for commit `c0d9060a9f53`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 2, each measured by this driver.

Known failures: 175 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 27012 against 27012. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `A13_archive_not_pinned_last` | `src/cratekit/intake/rotate.py` | user | 3 file(s) | 27012 | 0 (promoted) | zero |
| `C1_old_name_not_pinned` | `src/cratekit/intake/inbox_order.py` | user | 3 file(s) | 56 | 2 | killed |

## Zero rows and what they owe

- `A13_archive_not_pinned_last` (user facing): paired with `C1_old_name_not_pinned`, which killed 2

## Row definitions

### `A13_archive_not_pinned_last`

_orders: never pin Archive last in INBOX by its identifier

- File: `src/cratekit/intake/rotate.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_inbox_archive.py`, `tests/test_inbox_rotate.py`, `tests/test_inbox_rotate_order.py`
- Collected: 27012 against a baseline of 27012
- Kills: 0 (zero)
- Promoted: subset killed 0, full suite killed 0
- Note: confirmed on the full suite

Old text:

```
        return replace(one, role=inbox_order.LAST) if one.playlist_id == plan.archive_id else one
```

New text:

```
        return one
```

### `C1_old_name_not_pinned`

inbox_order.child: hold a folder named Old in its slot beside a folder pinned last by another name; with A13 the renamed Old keeps its place

- File: `src/cratekit/intake/inbox_order.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_inbox_archive.py`, `tests/test_inbox_rotate.py`, `tests/test_intake_land_inbox_order.py`
- Collected: 56 against a baseline of 56
- Kills: 2 (killed)
- Composite for: `A13_archive_not_pinned_last`
- Killed:
  - `tests/test_inbox_archive.py::test_an_old_beside_archive_reads_just_above_it_in_inbox`
  - `tests/test_intake_land_inbox_order.py::test_a_landing_reads_an_old_not_yet_renamed_last_and_one_beside_archive_just_above_it`

Old text:

```
        elif last is not None and last != LEGACY_OLD and name == LEGACY_OLD:
            role = BEFORE_LAST
```

New text:

```
        elif False:
            role = BEFORE_LAST
```

