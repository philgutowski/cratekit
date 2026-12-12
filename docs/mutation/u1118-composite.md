# Mutation table: u1118-composite

Measured by `scripts/mutate.py` on 2026-12-12 19:35 UTC, branch `cloud/1520-a-sync-never-offers-the-label-pl` at `5492fb8a0`. Pass kind: full.

Baseline: green, 26947 collected. pytest invocations for this batch: 5.

Full baseline: measured by this driver (the battery's verdict was not read: it is for commit `9dc786e215ba`, and this tree is at `5492fb8a0972`).

Subset baselines: 1, each measured by this driver.

Known failures: 175 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 26947 against 26947. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `L3_label_folder_name` | `src/cratekit/intake/label_filing.py` | user | 1 file(s) | 26 | 1 | killed |
| `L10_only_under_a_records_top` | `src/cratekit/intake/label_filing.py` | user | 1 file(s) | 26 | 1 | killed |

## Row definitions

### `L3_label_folder_name`

filed_folders: take a label folder of another name as the year's label folder

- File: `src/cratekit/intake/label_filing.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_pair_catalog.py`
- Collected: 26 against a baseline of 26
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_pair_catalog.py::test_a_year_playlist_under_a_folder_of_another_name_makes_no_top_a_catalogue`

Old text:

```
        if folder is None or not _of_kind(folder, folder=True) or named(folder) != _folded(label):
```

New text:

```
        if folder is None or not _of_kind(folder, folder=True):
```

### `L10_only_under_a_records_top`

filed_folders: take a followed label's folder under any top, not only one a landing's record names

- File: `src/cratekit/intake/label_filing.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_pair_catalog.py`
- Collected: 26 against a baseline of 26
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_pair_catalog.py::test_a_followed_label_is_no_label_folder_under_a_top_no_landing_named`

Old text:

```
        if str(getattr(row, "ParentID", "") or "") in tops
        and _of_kind(row, folder=True)
```

New text:

```
        if _of_kind(row, folder=True)
```

