# Mutation table: u1126-zeros

Measured by `scripts/mutate.py` on 2026-12-17 04:52 UTC, branch `cloud/1543-sift-answers-peak-energy-beside` at `b9d0fe0e1`. Pass kind: light.

Baseline: green, 27412 collected. pytest invocations for this batch: 4.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-17 04:52 UTC for commit `b9d0fe0e18b5`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 173 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (26). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 27412 against 27412. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `E5_peak_unreadable` | `src/cratekit/swipe/energies.py` | user | 7 file(s) | 172 | 1 | killed |
| `E11_no_tree_covers_peak` | `src/cratekit/swipe/energies.py` | user | 7 file(s) | 172 | 1 | killed |

## Row definitions

### `E5_peak_unreadable`

plan_energies: a Peak mark that cannot be read no longer leaves the answer waiting

- File: `src/cratekit/swipe/energies.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_swipe_apply_peak.py`, `tests/test_peak_swipe.py`, `tests/test_swipe_apply_energy.py`, `tests/test_swipe_energy.py`, `tests/test_swipe_web.py`, `tests/test_tag_peak.py`, `tests/test_organize_mirror_edits_peak.py`
- Collected: 172 against a baseline of 172
- Kills: 1 (killed)
- Killed:
  - `tests/test_swipe_apply_peak.py::test_a_peak_mark_that_cannot_be_read_leaves_the_answer_waiting`

Old text:

```
            if mark is None or peaked is None:
```

New text:

```
            if mark is None:
```

### `E11_no_tree_covers_peak`

plan_energies: a routing tree that cannot be read leaves only band answers waiting

- File: `src/cratekit/swipe/energies.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_swipe_apply_peak.py`, `tests/test_peak_swipe.py`, `tests/test_swipe_apply_energy.py`, `tests/test_swipe_energy.py`, `tests/test_swipe_web.py`, `tests/test_tag_peak.py`, `tests/test_organize_mirror_edits_peak.py`
- Collected: 172 against a baseline of 172
- Kills: 1 (killed)
- Killed:
  - `tests/test_swipe_apply_peak.py::test_a_routing_tree_that_cannot_be_read_leaves_a_peak_answer_waiting`

Old text:

```
                replace(one, answer=plan.LEFT, why=NO_TREE) if one.arrival in asked or one.arrival in marking
```

New text:

```
                replace(one, answer=plan.LEFT, why=NO_TREE) if one.arrival in asked
```

