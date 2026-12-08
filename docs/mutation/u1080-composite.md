# Mutation table: u1080-composite

Measured by `scripts/mutate.py` on 2026-12-08 02:08 UTC, branch `cloud/1398-every-swipe-blocker` at `360bfc90f`. Pass kind: light.

Baseline: green, 25811 collected. pytest invocations for this batch: 4.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-08 02:08 UTC for commit `360bfc90fe41`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 176 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (2 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 25811 against 25811. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `C1_state_guard_alone` | `src/cratekit/swipe/status.py` | user | 3 file(s) | 126 | 1 | killed |
| `C2_M4_with_the_state_guard` | `src/cratekit/swipe/status.py` | user | 3 file(s) | 126 | 2 | killed |

## Row definitions

### `C1_state_guard_alone`

_away: a refusal naming no state is read by its state, so a root it could not examine reads known away

- File: `src/cratekit/swipe/status.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_swipe_blockers.py`, `tests/test_swipe_status.py`, `tests/test_status_glance.py`
- Collected: 126 against a baseline of 126
- Kills: 1 (killed)
- Killed:
  - `tests/test_swipe_blockers.py::test_a_root_that_could_not_be_examined_is_the_volume_unknown`

Old text:

```
    if found is None:
        # A root that could not be examined names no state: which volume it is on is unknown.
        return False
```

New text:

```
(empty)
```

### `C2_M4_with_the_state_guard`

_away: neither the reason nor a missing state is checked, so a permission refusal reads the volume known away

- File: `src/cratekit/swipe/status.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_swipe_blockers.py`, `tests/test_swipe_status.py`, `tests/test_status_glance.py`
- Collected: 126 against a baseline of 126
- Kills: 2 (killed)
- Killed:
  - `tests/test_swipe_blockers.py::test_a_root_that_could_not_be_examined_is_the_volume_unknown`
  - `tests/test_swipe_blockers.py::test_a_root_this_account_cannot_open_is_the_volume_unknown`

Old text:

```
    if not isinstance(exc, CratekitError) or exc.cause.reason not in _VOLUME_REFUSALS:
        return False
    found = (exc.cause.detail or {}).get("state")
    if found is None:
        # A root that could not be examined names no state: which volume it is on is unknown.
        return False
```

New text:

```
    if not isinstance(exc, CratekitError):
        return False
    found = (exc.cause.detail or {}).get("state")
```

