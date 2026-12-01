# Mutation table: u993-composite

Measured by `scripts/mutate.py` on 2026-12-01 09:50 UTC, branch `cloud/1157-crate-swipe-serve` at `b08cfaa0`. Pass kind: light.

Baseline: green, 24607 collected. pytest invocations for this batch: 5.

Full baseline: measured by this driver (--measure-baseline was passed).

Subset baselines: 1, each measured by this driver.

Known failures: 248 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 24607 against 24607. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `C1_cache_containment_whole` | `src/cratekit/swipe/service.py` | user | 1 file(s) | 73 | 3 | killed |
| `C2_web_containment_whole` | `src/cratekit/swipe/service.py` | user | 1 file(s) | 73 | 2 | killed |

## Row definitions

### `C1_cache_containment_whole`

cached: composite of M15 and M16, the bare name and the parent check both removed, so an index name is followed anywhere

- File: `src/cratekit/swipe/service.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_swipe_service.py`
- Collected: 73 against a baseline of 73
- Kills: 3 (killed)
- Killed:
  - `tests/test_swipe_service.py::test_an_index_naming_a_file_outside_the_cache_is_refused[../outside.m4a]`
  - `tests/test_swipe_service.py::test_an_index_naming_a_file_outside_the_cache_is_refused[linked.m4a]`
  - `tests/test_swipe_service.py::test_an_index_naming_a_file_outside_the_cache_is_refused[sub/inner.m4a]`

Old text:

```
    if not isinstance(named, str) or not named or Path(named).name != named:
        return None
    try:
        root = folder.resolve(strict=True)
        target = (root / named).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if target.parent != root or not target.is_file():
        return None
```

New text:

```
    if not isinstance(named, str) or not named:
        return None
    try:
        root = folder.resolve(strict=True)
        target = (root / named).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not target.is_file():
        return None
```

### `C2_web_containment_whole`

_web: composite of M17 and M18, the name pattern and the parent check both removed

- File: `src/cratekit/swipe/service.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_swipe_service.py`
- Collected: 73 against a baseline of 73
- Kills: 2 (killed)
- Killed:
  - `tests/test_swipe_service.py::test_a_web_path_outside_the_apps_folder_is_refused[/.hidden.js]`
  - `tests/test_swipe_service.py::test_a_web_path_outside_the_apps_folder_is_refused[/app.js/]`

Old text:

```
        kind = _WEB_TYPES.get(Path(name).suffix) if _WEB_NAME.fullmatch(name) else None
        if kind is None:
            return _error(404, NOT_FOUND, "there is no such file")
        try:
            root = self.web_root.resolve(strict=True)
            target = (root / name).resolve(strict=True)
        except (OSError, RuntimeError):
            return _error(404, NOT_FOUND, "there is no such file")
        if target.parent != root or not target.is_file():
```

New text:

```
        kind = _WEB_TYPES.get(Path(name).suffix)
        if kind is None:
            return _error(404, NOT_FOUND, "there is no such file")
        try:
            root = self.web_root.resolve(strict=True)
            target = (root / name).resolve(strict=True)
        except (OSError, RuntimeError):
            return _error(404, NOT_FOUND, "there is no such file")
        if not target.is_file():
```

