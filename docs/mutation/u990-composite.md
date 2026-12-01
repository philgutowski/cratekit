# Mutation table: u990-composite

Measured by `scripts/mutate.py` on 2026-12-01 07:31 UTC, branch `cloud/1154-swipe-plan` at `564703b3`. Pass kind: light.

Baseline: green, 24499 collected. pytest invocations for this batch: 3.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-01 07:31 UTC for commit `564703b39776`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 248 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 24499 against 24499. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `C1_bridge_names_nothing` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 116 | 4 | killed |

## Row definitions

### `C1_bridge_names_nothing`

tree_nodes: composite of M9, the bridge check gone and the root found by the tree's display name rather than the anchored record, so a tree on the bridge names its nodes as Cratekit's

- File: `src/cratekit/sync/removed.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_swipe_plan.py`, `tests/test_sync_removed.py`
- Collected: 116 against a baseline of 116
- Kills: 4 (killed)
- Killed:
  - `tests/test_swipe_plan.py::test_a_routing_root_that_is_gone_keeps_the_row`
  - `tests/test_swipe_plan.py::test_a_routing_tree_on_the_bridge_keeps_the_row`
  - `tests/test_swipe_plan.py::test_a_row_only_under_a_native_intake_root_is_offered`
  - `tests/test_sync_removed.py::test_a_genre_playlist_of_a_native_routing_tree_keeps_nothing`

Old text:

```
    if not registry.is_database_native(tree_id):
        return frozenset()
    try:
        root = tree_registry.anchored_root(
            tree_id, registry, root_exists=lambda root_id: db.get_playlist(ID=root_id) is not None
        )
    except CratekitError:
        return frozenset()
```

New text:

```
    found = [row for row in db.get_playlist() if str(getattr(row, "Name", "")) in ("BY GENRE + ENERGY", tree_id)]
    if not found:
        return frozenset()
    root = str(found[0].ID)
```

