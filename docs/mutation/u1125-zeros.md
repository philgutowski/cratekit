# Mutation table: u1125-zeros

Measured by `scripts/mutate.py` on 2026-12-17 02:32 UTC, branch `cloud/1542-a-peak-band-above-high-in-every` at `881041587`. Pass kind: light.

Baseline: green, 27315 collected. pytest invocations for this batch: 5.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-17 02:32 UTC for commit `881041587fb8`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 175 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (1 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 27315 against 27315. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `M16_stale_file` | `src/cratekit/organize/mirror_edits.py` | user | 1 file(s) | 35 | 1 | killed |
| `M21_made_read_back` | `src/cratekit/organize/mirror_edits.py` | user | 1 file(s) | 35 | 1 | killed |
| `M25_stale_plan` | `src/cratekit/tagging/peak_cli.py` | user | 1 file(s) | 35 | 1 | killed |

## Row definitions

### `M16_stale_file`

mirror_edits._write_peak: a file whose mark moved since the plan is written all the same

- File: `src/cratekit/organize/mirror_edits.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_tag_peak.py`
- Collected: 35 against a baseline of 35
- Kills: 1 (killed)
- Killed:
  - `tests/test_tag_peak.py::test_a_file_whose_mark_moved_since_the_plan_is_not_written_and_does_not_take`

Old text:

```
    if hand_marks.read_mark(path, "peak") != change.peak_was:
        return False

```

New text:

```
    if False:
        return False

```

### `M21_made_read_back`

mirror_edits.assert_read_back: a track missing from the playlist the write made is vouched for

- File: `src/cratekit/organize/mirror_edits.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_tag_peak.py`
- Collected: 35 against a baseline of 35
- Kills: 1 (killed)
- Killed:
  - `tests/test_tag_peak.py::test_the_read_back_refuses_a_track_missing_from_the_playlist_the_write_made`

Old text:

```
            if (made or {}).get((folder_id, playlist), "") not in found

```

New text:

```
            if False

```

### `M25_stale_plan`

tagging.peak_cli.assert_unchanged: a plan that moved between the gate and the write is written

- File: `src/cratekit/tagging/peak_cli.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_tag_peak.py`
- Collected: 35 against a baseline of 35
- Kills: 1 (killed)
- Killed:
  - `tests/test_tag_peak.py::test_a_library_that_moves_after_the_gate_read_it_is_refused_on_the_write_handle`

Old text:

```
    if again.digest == approved.digest:
        return
    from cratekit.intake import rehearsal  # noqa: PLC0415 - only to name the lines that differ

```

New text:

```
    if True:
        return
    from cratekit.intake import rehearsal  # noqa: PLC0415 - only to name the lines that differ

```

