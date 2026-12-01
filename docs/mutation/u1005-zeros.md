# Mutation table: u1005-zeros

Measured by `scripts/mutate.py` on 2026-12-01 15:27 UTC, branch `cloud/1200-a-nightly-macos-runner` at `dc90cb2b`. Pass kind: full.

Baseline: green, 24792 collected. pytest invocations for this batch: 4.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-01 15:27 UTC for commit `dc90cb2b36ff`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 248 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 24792 against 24792. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `M1_unreadable_report_reads_counts` | `scripts/macos_battery_summary.py` | user | 1 file(s) | 19 | 1 | killed |
| `M3_failing_tests_ignored_by_green` | `scripts/macos_battery_summary.py` | user | 1 file(s) | 19 | 1 | killed |

## Row definitions

### `M1_unreadable_report_reads_counts`

read_report: a parse error escapes instead of reading as no report

- File: `scripts/macos_battery_summary.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_macos_battery_workflow.py`
- Collected: 19 against a baseline of 19
- Kills: 1 (killed)
- Killed:
  - `tests/test_macos_battery_workflow.py::test_a_truncated_report_reads_as_no_report`

Old text:

```
    except (OSError, ET.ParseError):
```

New text:

```
    except OSError:
```

### `M3_failing_tests_ignored_by_green`

summary: green whatever the report's failures

- File: `scripts/macos_battery_summary.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_macos_battery_workflow.py`
- Collected: 19 against a baseline of 19
- Kills: 1 (killed)
- Killed:
  - `tests/test_macos_battery_workflow.py::test_a_failing_test_reads_red_even_when_every_step_says_success`

Old text:

```
    green = (ruff, suite, scan) == ("success",) * 3 and not failing and counts["tests"] > 0
```

New text:

```
    green = (ruff, suite, scan) == ("success",) * 3 and counts["tests"] > 0
```

