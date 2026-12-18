# Mutation table: u1129-zeros

Measured by `scripts/mutate.py` on 2026-12-18 01:15 UTC, branch `cloud/1553-set-fetch-reuse` at `a36d028d1`. Pass kind: full.

Baseline: green, 27532 collected. pytest invocations for this batch: 5.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-18 01:15 UTC for commit `a36d028d1e96`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 174 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (35). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 27532 against 27532. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `K5_file_name_inside` | `src/cratekit/intake/fetch.py` | user | 4 file(s) | 151 | 1 | killed |
| `K16_sweep_no_link` | `src/cratekit/intake/fetch.py` | user | 4 file(s) | 27532 | 0 (promoted) | zero |

## Zero rows and what they owe

- `K16_sweep_no_link` (user facing): USER FACING ZERO WITH NO COMPOSITE: pair it or reclassify it

## Row definitions

### `K5_file_name_inside`

_reusable: drop the checks that the record names a plain name in its folder other than the record

- File: `src/cratekit/intake/fetch.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/intake/test_set_fetch_kept.py`, `tests/intake/test_set_fetch.py`, `tests/intake/test_set_progress.py`, `tests/intake/test_workers.py`
- Collected: 151 against a baseline of 151
- Kills: 1 (killed)
- Killed:
  - `tests/intake/test_set_fetch_kept.py::test_a_kept_mix_that_is_not_provably_the_same_is_fetched_again[_record_escapes]`

Old text:

```
    if not isinstance(name, str) or not name or Path(name).name != name or name == KEPT_NAME:

```

New text:

```
    if not isinstance(name, str) or not name:

```

### `K16_sweep_no_link`

_sweep_kept: follow a link in the scratch root

- File: `src/cratekit/intake/fetch.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/intake/test_set_fetch_kept.py`, `tests/intake/test_set_fetch.py`, `tests/intake/test_set_progress.py`, `tests/intake/test_workers.py`
- Collected: 27532 against a baseline of 27532
- Kills: 0 (zero)
- Promoted: subset killed 0, full suite killed 0
- Note: confirmed on the full suite

Old text:

```
            if one == own or one.is_symlink() or not one.is_dir():

```

New text:

```
            if one == own or not one.is_dir():

```

