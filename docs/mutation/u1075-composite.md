# Mutation table: u1075-composite

Measured by `scripts/mutate.py` on 2026-12-08 00:14 UTC, branch `cloud/1385-keep-folder-stray-space` at `e59f84fc1`. Pass kind: light.

Baseline: green, 25777 collected. pytest invocations for this batch: 3.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-08 00:14 UTC for commit `e59f84fc12e2`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 176 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 25777 against 25777. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `K3C_casefold_both_keys` | `src/cratekit/sync/removed.py` | user | 5 file(s) | 330 | 4 | killed |

## Row definitions

### `K3C_casefold_both_keys`

_keep_key and _shadow_key: match regardless of case in both, so 'wip' resolves as WIP; the composite of K3, whose keep key layer alone the shadow key covers

- File: `src/cratekit/sync/removed.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_swipe_plan.py`, `tests/test_sync_removed.py`, `tests/test_sync_removed_gone.py`, `tests/test_sync_removed_kept.py`, `tests/test_swipe_apply.py`
- Collected: 330 against a baseline of 330
- Kills: 4 (killed)
- Killed:
  - `tests/test_swipe_plan.py::test_a_keep_folder_differing_in_case_or_inner_spaces_refuses_naming_the_near_miss[wip ]`
  - `tests/test_swipe_plan.py::test_a_keep_folder_is_named_as_written_and_only_at_the_root`
  - `tests/test_swipe_plan.py::test_doctor_names_each_keep_folder_it_cannot_find_and_the_verbs_it_stops`
  - `tests/test_swipe_plan.py::test_every_unnamed_keep_folder_is_listed_from_one_read`

Old text:

```
    return unicodedata.normalize("NFC", str(name or "")).strip()


def _shadow_key(name: Any) -> str:
    """The keep key with invisible format marks gone, a zero width space say (U1075).

    Root nodes are gathered by it, so a name one mark away from a keep folder is
    its twin and refuses, never a second folder the match passes over.
    """
    shown = unicodedata.normalize("NFC", str(name or ""))
    return "".join(one for one in shown if unicodedata.category(one) != "Cf").strip()
```

New text:

```
    return unicodedata.normalize("NFC", str(name or "")).strip().casefold()


def _shadow_key(name: Any) -> str:
    """The keep key with invisible format marks gone, a zero width space say (U1075).

    Root nodes are gathered by it, so a name one mark away from a keep folder is
    its twin and refuses, never a second folder the match passes over.
    """
    shown = unicodedata.normalize("NFC", str(name or ""))
    return "".join(one for one in shown if unicodedata.category(one) != "Cf").strip().casefold()
```

