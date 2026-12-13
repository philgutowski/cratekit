# Mutation table: u1121-composite

Measured by `scripts/mutate.py` on 2026-12-13 00:11 UTC, branch `cloud/1524-favourites-and-label-releases-skip-inbox` at `5b03baf65`. Pass kind: light.

Baseline: green, 27005 collected. pytest invocations for this batch: 4.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-13 00:11 UTC for commit `5b03baf65c6a`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 175 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (27). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 27005 against 27005. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `H11_home_playlists_labels` | `src/cratekit/intake/native.py` | user | 4 file(s) | 116 | 1 | killed |
| `H11C_no_home_proof` | `src/cratekit/intake/native.py` | user | 4 file(s) | 116 | 3 | killed |

## Row definitions

### `H11_home_playlists_labels`

_home_playlists: leave out the label year playlists, measured again after the test added for it

- File: `src/cratekit/intake/native.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_intake_land_homed_native.py`, `tests/test_intake_land_hearts_native.py`, `tests/test_intake_land_labels_native.py`, `tests/test_delete_landed_removed.py`
- Collected: 116 against a baseline of 116
- Kills: 1 (killed)
- Killed:
  - `tests/test_intake_land_homed_native.py::test_a_label_pass_whose_files_all_carry_a_year_makes_no_inbox_playlist`

Old text:

```
        found.extend(one.playlist_id for one in labels.years)
    return tuple(found)
```

New text:

```
        pass
    return tuple(found)
```

### `H11C_no_home_proof`

composite of H11 and H10: neither the months nor the label years the landing made join its proof, so a homes only landing that made them reads as made of nothing

- File: `src/cratekit/intake/native.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_intake_land_homed_native.py`, `tests/test_intake_land_hearts_native.py`, `tests/test_intake_land_labels_native.py`, `tests/test_delete_landed_removed.py`
- Collected: 116 against a baseline of 116
- Kills: 3 (killed)
- Composite for: `H11_home_playlists_labels`
- Killed:
  - `tests/test_intake_land_homed_native.py::test_a_favourites_pass_whose_hearts_are_all_placed_makes_no_inbox_playlist`
  - `tests/test_intake_land_homed_native.py::test_a_label_pass_whose_files_all_carry_a_year_makes_no_inbox_playlist`
  - `tests/test_intake_land_homed_native.py::test_a_landing_that_joins_a_batch_already_there_keeps_the_month_it_made_as_its_proof`

Old text:

```
        found.extend(playlist_id for _month, playlist_id, _count in placed.months)
    if labels is not None:
        found.extend(one.playlist_id for one in labels.years)
```

New text:

```
        pass
    if labels is not None:
        pass
```

