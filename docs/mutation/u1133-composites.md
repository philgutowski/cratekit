# Mutation table: u1133-composites

Measured by `scripts/mutate.py` on 2026-12-18 02:24 UTC, branch `cloud/1557-twin-lands-in-matching-folder` at `c51bee4cb`. Pass kind: light.

Baseline: green, 27465 collected. pytest invocations for this batch: 10.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-18 02:24 UTC for commit `c51bee4cb61c`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 3, each measured by this driver.

Known failures: 174 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (2 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 27465 against 27465. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `C1_case_fold_both_layers` | `src/cratekit/sync/removed.py` | user | 4 file(s) | 27465 | 0 (promoted) | zero |
| `C2_H17_landing_recheck_again` | `src/cratekit/sync/twins.py` | user | 2 file(s) | 27465 | 1 (promoted) | killed |
| `C3_H18_moves_only_twins_again` | `src/cratekit/sync/twins.py` | user | 2 file(s) | 113 | 1 | killed |
| `C4_H23_confined_move_columns_again` | `src/cratekit/sync/twins.py` | user | 2 file(s) | 113 | 1 | killed |

## Zero rows and what they owe

- `C1_case_fold_both_layers` (user facing): USER FACING ZERO WITH NO COMPOSITE: pair it or reclassify it

## Row definitions

### `C1_case_fold_both_layers`

root_named and same_name: fold case in the gathering and the compare, so a rekordbox Toolbox is the home of the account folder TOOLBOX

- File: `src/cratekit/sync/removed.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_twin_homes_move.py`, `tests/test_twin_homes_landing.py`, `tests/test_sync_removed.py`, `tests/test_swipe_plan.py`
- Collected: 27465 against a baseline of 27465
- Kills: 0 (zero)
- Promoted: subset killed 0, full suite killed 0
- Note: confirmed on the full suite

Old text:

```
    tree = _read_tree(db)
    return tuple((node, tree.names[node]) for node in tree.roots.get(key, ()))


def root_keys(db: Any) -> frozenset[str]:
    """The live root nodes' names as :func:`root_named` gathers them (U1133)."""
    return frozenset(_read_tree(db).roots)


def same_name(name: Any, folder: Any) -> bool:
    """Whether ``name`` is ``folder`` as a keep folder is matched (U1075, U1133)."""
    return _keep_key(name) == _keep_key(folder)
```

New text:

```
    tree = _read_tree(db)
    return tuple(
        (node, tree.names[node])
        for found, held in tree.roots.items()
        if found.casefold() == key.casefold()
        for node in held
    )


def root_keys(db: Any) -> frozenset[str]:
    """The live root nodes' names as :func:`root_named` gathers them (U1133)."""
    return frozenset(_read_tree(db).roots)


def same_name(name: Any, folder: Any) -> bool:
    """Whether ``name`` is ``folder`` as a keep folder is matched (U1075, U1133)."""
    return _keep_key(name).casefold() == _keep_key(folder).casefold()
```

### `C2_H17_landing_recheck_again`

recheck_landing: drop the folder comparison, so a second TOOLBOX made after the gate is written into, measured again against the test that reaches it alone

- File: `src/cratekit/sync/twins.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_twin_homes_landing.py`, `tests/test_intake_land_twins.py`
- Collected: 27465 against a baseline of 27465
- Kills: 1 (killed)
- Promoted: subset killed 0, full suite killed 1
- Killed:
  - `tests/test_twin_homes_move.py::test_the_landings_own_recheck_refuses_a_home_doubled_or_taken_since_its_plan`

Old text:

```
        now = _refind(db, folder)
        if now.folder_id != folder.folder_id or now.why != folder.why:
```

New text:

```
        now = _refind(db, folder)
        if False:
```

### `C3_H18_moves_only_twins_again`

plan_moves: move a pair made by hand too, not only a twin the product made, measured again against the test that reaches it alone

- File: `src/cratekit/sync/twins.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_twin_homes_move.py`, `tests/test_sync_twins.py`
- Collected: 113 against a baseline of 113
- Kills: 1 (killed)
- Killed:
  - `tests/test_twin_homes_move.py::test_the_move_planner_itself_passes_over_a_pair_not_marked_twin`

Old text:

```
        if not getattr(pair, "twin", False):
            continue
```

New text:

```
(empty)
```

### `C4_H23_confined_move_columns_again`

addition_violations: let a moved row change any column, its kind or removal marker included, measured again against the test that reaches it alone

- File: `src/cratekit/sync/twins.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_twin_homes_move.py`, `tests/test_sync_twins.py`
- Collected: 113 against a baseline of 113
- Kills: 1 (killed)
- Killed:
  - `tests/test_twin_homes_move.py::test_the_confinement_refuses_a_moved_row_changing_any_column_its_move_does_not_name`

Old text:

```
        if key in moves:
            if changed - _MOVED:
```

New text:

```
        if key in moves:
            if False:
```

