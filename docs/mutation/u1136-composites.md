# Mutation table: u1136-composites

Measured by `scripts/mutate.py` on 2026-12-18 00:22 UTC, branch `cloud/1561-set-gate-counts-held-rows` at `842192377`. Pass kind: light.

Baseline: green, 27425 collected. pytest invocations for this batch: 4.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-18 00:22 UTC for commit `842192377e14`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 173 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 27425 against 27425. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `C1_write_dedupes_nothing` | `src/cratekit/intake/set_playlist.py` | user | 9 file(s) | 1516 | 3 | killed |
| `C2_read_back_refuses_nothing` | `src/cratekit/intake/set_playlist.py` | user | 9 file(s) | 1516 | 1 | killed |

## Row definitions

### `C1_write_dedupes_nothing`

write_members: ask for the row of every member with no dedupe, so a repeat is asked for and counted twice

- File: `src/cratekit/intake/set_playlist.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_u1136_set_held_count.py`, `tests/test_set_inspiration_playlist.py`, `tests/test_r2689_set_part_rehearsal.py`, `tests/test_u135_set_inbox_join.py`, `tests/test_inbox_refill.py`, `tests/test_write_session.py`, `tests/test_rehearsal_rule.py`, `tests/test_cli_contract.py`, `tests/test_intake_writers_native.py`
- Collected: 1516 against a baseline of 1516
- Kills: 3 (killed)
- Killed:
  - `tests/test_set_inspiration_playlist.py::test_two_rows_of_the_set_resolving_to_one_track_are_one_member`
  - `tests/test_u1136_set_held_count.py::test_a_backfill_naming_one_owned_track_twice_shows_and_writes_one`
  - `tests/test_u1136_set_held_count.py::test_a_landing_with_two_heard_versions_of_one_staged_file_counts_one`

Old text:

```
    distinct = tuple(dict.fromkeys(held for one in plan.held if (held := row_of(one))))
```

New text:

```
    distinct = tuple(held for one in plan.members if (held := row_of(one)))
```

### `C2_read_back_refuses_nothing`

assert_read_back: find nothing missing and check no order, so a read back the database does not hold is vouched for

- File: `src/cratekit/intake/set_playlist.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_u1136_set_held_count.py`, `tests/test_set_inspiration_playlist.py`, `tests/test_r2689_set_part_rehearsal.py`, `tests/test_u135_set_inbox_join.py`, `tests/test_inbox_refill.py`, `tests/test_write_session.py`, `tests/test_rehearsal_rule.py`, `tests/test_cli_contract.py`, `tests/test_intake_writers_native.py`
- Collected: 1516 against a baseline of 1516
- Kills: 1 (killed)
- Killed:
  - `tests/test_set_inspiration_playlist.py::test_a_filled_playlist_holding_a_row_it_found_still_reads_back_in_set_order`

Old text:

```
    missing = [one for one in wanted if one not in live]
    filled = written.added == len(wanted)
    named = set(wanted)
    in_order = [one for one in written.read_back if one in named] == wanted
    if missing or (filled and not in_order):
```

New text:

```
    missing = []
    filled = written.added == len(wanted)
    named = set(wanted)
    in_order = [one for one in written.read_back if one in named] == wanted
    if missing:
```

