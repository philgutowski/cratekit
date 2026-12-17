# Mutation table: u1124-composites

Measured by `scripts/mutate.py` on 2026-12-17 00:28 UTC, branch `cloud/1541-backup-exclude` at `b883db13e`. Pass kind: light.

Baseline: green, 27181 collected. pytest invocations for this batch: 4.

Full baseline: measured by this driver (the battery's verdict was not read: it is for commit `a38370cb5173`, and this tree is at `b883db13e988`).

Subset baselines: 1, each measured by this driver.

Known failures: 175 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 27181 against 27181. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `C1_folder_holding_the_database_both_layers` | `src/cratekit/core/config_validate.py` | user | 1 file(s) | 43 | 3 | killed |

## Row definitions

### `C1_folder_holding_the_database_both_layers`

validator: refuse neither a folder holding the database nor one holding the share, so `db` is accepted and the database folder is left out of the files mirror

- File: `src/cratekit/core/config_validate.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_backup_exclude.py`
- Collected: 43 against a baseline of 43
- Kills: 3 (killed)
- Killed:
  - `tests/test_backup_exclude.py::test_a_name_in_another_unicode_form_is_refused_as_the_same_folder`
  - `tests/test_backup_exclude.py::test_the_validator_refuses_what_could_leave_out_the_library_itself[DB-database]`
  - `tests/test_backup_exclude.py::test_the_validator_refuses_what_could_leave_out_the_library_itself[db-database]`

Old text:

```
            if _covers(folder, database) or folder.startswith(database):
                return (
                    "names the rekordbox database fileset or a folder holding it, "
                    "which the backup must always carry"
                )
            if _covers(folder, share) or _covers(share, folder):
```

New text:

```
            if folder.startswith(database):
                return (
                    "names the rekordbox database fileset or a folder holding it, "
                    "which the backup must always carry"
                )
            if _covers(share, folder):
```

