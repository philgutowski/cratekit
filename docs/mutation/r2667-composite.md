# Mutation table: r2667-composite

Measured by `scripts/mutate.py` on 2026-12-12 02:16 UTC, branch `cloud/1514-owned-whole-gates` at `1f6ae3e7a`. Pass kind: full.

Baseline: green, 26856 collected. pytest invocations for this batch: 8.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-12 02:16 UTC for commit `1f6ae3e7af7e`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 1, each measured by this driver.

Known failures: 175 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 26856 against 26856. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `O4_not_waiting_reused` | `src/cratekit/cli/sync_owned_step.py` | user | 2 file(s) | 27 | 2 | killed |
| `O15_same_as_waiting` | `src/cratekit/cli/sync_owned_step.py` | user | 2 file(s) | 27 | 1 | killed |
| `O16_any_gate_waits` | `src/cratekit/cli/sync_owned_step.py` | user | 2 file(s) | 27 | 1 | killed |
| `O4C_finished_run_resumed` | `src/cratekit/cli/sync_owned_step.py` | user | 2 file(s) | 27 | 3 | killed |
| `O15C_quiet_twin_rehearsed` | `src/cratekit/cli/sync_owned_step.py` | user | 2 file(s) | 27 | 2 | killed |
| `O16C_other_gate_waits_unexplained` | `src/cratekit/cli/sync_owned_step.py` | user | 2 file(s) | 27 | 2 | killed |

## Row definitions

### `O4_not_waiting_reused`

waiting_runs: a finished run counts as waiting, so the pass re-dispatches it, measured again after the tests added for it

- File: `src/cratekit/cli/sync_owned_step.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_land_owned_gates.py`, `tests/test_owned_whole_twins.py`
- Collected: 27 against a baseline of 27
- Kills: 2 (killed)
- Killed:
  - `tests/test_sync_land_owned_gates.py::test_a_finished_run_of_the_same_job_is_not_taken_as_waiting`
  - `tests/test_sync_land_owned_gates.py::test_waiting_runs_takes_only_the_verbs_run_waiting_at_its_own_gate`

Old text:

```
        if waits is not None and waits.gate == GATES[verb]:
            found.append(Waiting(state.run_id, waits.gate, bool(state.decisions)))
```

New text:

```
        found.append(Waiting(state.run_id, GATES[verb], bool(state.decisions)))
```

### `O15_same_as_waiting`

read: a clean answer reads as waiting, measured again after the tests added for it

- File: `src/cratekit/cli/sync_owned_step.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_land_owned_gates.py`, `tests/test_owned_whole_twins.py`
- Collected: 27 against a baseline of 27
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_land_owned_gates.py::test_read_tells_a_quiet_answer_and_another_gate_from_its_own_gate_waiting`

Old text:

```
                verb, job_id, SAME,
```

New text:

```
                verb, job_id, WAITING,
```

### `O16_any_gate_waits`

read: a gate stop at any gate reads as this verb's gate waiting, measured again after the tests added for it

- File: `src/cratekit/cli/sync_owned_step.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_land_owned_gates.py`, `tests/test_owned_whole_twins.py`
- Collected: 27 against a baseline of 27
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_land_owned_gates.py::test_read_tells_a_quiet_answer_and_another_gate_from_its_own_gate_waiting`

Old text:

```
    if cause.get("reason") == tail.GATE_STOP and detail.get("gate") == gate:
```

New text:

```
    if cause.get("reason") == tail.GATE_STOP:
```

### `O4C_finished_run_resumed`

composite of O4 and O10: a finished run counts as waiting and any run found is reused in place, so a pass resumes a run already answered

- File: `src/cratekit/cli/sync_owned_step.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_land_owned_gates.py`, `tests/test_owned_whole_twins.py`
- Collected: 27 against a baseline of 27
- Kills: 3 (killed)
- Composite for: `O4_not_waiting_reused`
- Killed:
  - `tests/test_sync_land_owned_gates.py::test_a_finished_run_of_the_same_job_is_not_taken_as_waiting`
  - `tests/test_sync_land_owned_gates.py::test_a_mark_run_whose_answer_moved_is_named_and_a_fresh_one_planned`
  - `tests/test_sync_land_owned_gates.py::test_waiting_runs_takes_only_the_verbs_run_waiting_at_its_own_gate`

Old text:

```
        if waits is not None and waits.gate == GATES[verb]:
            found.append(Waiting(state.run_id, waits.gate, bool(state.decisions)))
    return found, unread


def plan_owned(chain: tail.Chain, rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Plan each owned whole playlist's mark and twin under their own runs, answering nothing."""
    planned: list[dict[str, Any]] = []
    unread: list[str] = []
    for row in rows:
        job_id = str(row.get("job") or "")
        if not job_id:
            continue
        for verb, done in ((MARK, row.get("marked")), (TWIN, row.get("paired"))):
            if done:
                continue
            record, missed = _plan(chain, verb, job_id)
            unread.extend(one for one in missed if one not in unread)
            planned.append({"playlist": row.get("playlist"), "name": row.get("name"), **record})
    if planned:
        _said(chain, planned, unread)
    return planned


def _plan(chain: tail.Chain, verb: str, job_id: str) -> tuple[dict[str, Any], list[str]]:
    """One verb for one job planned to its gate, in place when a run of it waits unanswered."""
    found, unread = waiting_runs(verb, job_id)
    s
... truncated ...
```

New text:

```
        found.append(Waiting(state.run_id, GATES[verb], bool(state.decisions)))
    return found, unread


def plan_owned(chain: tail.Chain, rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Plan each owned whole playlist's mark and twin under their own runs, answering nothing."""
    planned: list[dict[str, Any]] = []
    unread: list[str] = []
    for row in rows:
        job_id = str(row.get("job") or "")
        if not job_id:
            continue
        for verb, done in ((MARK, row.get("marked")), (TWIN, row.get("paired"))):
            if done:
                continue
            record, missed = _plan(chain, verb, job_id)
            unread.extend(one for one in missed if one not in unread)
            planned.append({"playlist": row.get("playlist"), "name": row.get("name"), **record})
    if planned:
        _said(chain, planned, unread)
    return planned


def _plan(chain: tail.Chain, verb: str, job_id: str) -> tuple[dict[str, Any], list[str]]:
    """One verb for one job planned to its gate, in place when a run of it waits unanswered."""
    found, unread = waiting_runs(verb, job_id)
    stale = [one for one in found if one.answered]
    reuse = next(
... truncated ...
```

### `O15C_quiet_twin_rehearsed`

composite of O15 and O13: a quiet answer reads as waiting and the twin is rehearsed whatever it answered

- File: `src/cratekit/cli/sync_owned_step.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_land_owned_gates.py`, `tests/test_owned_whole_twins.py`
- Collected: 27 against a baseline of 27
- Kills: 2 (killed)
- Composite for: `O15_same_as_waiting`
- Killed:
  - `tests/test_sync_land_owned_gates.py::test_a_twin_refused_is_a_warning_row_and_the_pass_ends_as_it_did`
  - `tests/test_sync_land_owned_gates.py::test_read_tells_a_quiet_answer_and_another_gate_from_its_own_gate_waiting`

Old text:

```
    if record["state"] == WAITING and verb == TWIN:
        record = rehearse(chain, record)
    if stale:
        record = _stale(record, stale)
    return record, unread


def _dispatch(chain: tail.Chain, argv: Sequence[str]) -> tuple[int, dict[str, Any]]:
    """Run one command through the pass's dispatcher, said and kept as the pass's commands are."""
    command = "crate " + shlex.join(argv)
    chain.say(sync_pair_step.PAIR, command, command=command)
    chain.summary["commands"].append(["crate", *argv])
    return tail.dispatch(list(argv))


def read(verb: str, job_id: str, code: int, envelope: Mapping[str, Any]) -> dict[str, Any]:
    """What ``sync mark --job`` or ``sync twins --job`` answered, as one entry of the summary."""
    raw = envelope.get("cause")
    cause = raw if isinstance(raw, dict) else None
    gate = GATES[verb]
    command = "crate " + shlex.join(argv_of(verb, job_id))
    if cause is None:
        if code == int(ExitCode.OK) and envelope.get("outcome") in ("ok", "no_op"):
            return _record(
                verb, job_id, SAME,
```

New text:

```
    if verb == TWIN:
        record = rehearse(chain, record)
    if stale:
        record = _stale(record, stale)
    return record, unread


def _dispatch(chain: tail.Chain, argv: Sequence[str]) -> tuple[int, dict[str, Any]]:
    """Run one command through the pass's dispatcher, said and kept as the pass's commands are."""
    command = "crate " + shlex.join(argv)
    chain.say(sync_pair_step.PAIR, command, command=command)
    chain.summary["commands"].append(["crate", *argv])
    return tail.dispatch(list(argv))


def read(verb: str, job_id: str, code: int, envelope: Mapping[str, Any]) -> dict[str, Any]:
    """What ``sync mark --job`` or ``sync twins --job`` answered, as one entry of the summary."""
    raw = envelope.get("cause")
    cause = raw if isinstance(raw, dict) else None
    gate = GATES[verb]
    command = "crate " + shlex.join(argv_of(verb, job_id))
    if cause is None:
        if code == int(ExitCode.OK) and envelope.get("outcome") in ("ok", "no_op"):
            return _record(
                verb, job_id, WAITING,
```

### `O16C_other_gate_waits_unexplained`

composite of O16 and O18: a stop at another gate reads as this gate waiting and a refusal keeps no reason

- File: `src/cratekit/cli/sync_owned_step.py`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_land_owned_gates.py`, `tests/test_owned_whole_twins.py`
- Collected: 27 against a baseline of 27
- Kills: 2 (killed)
- Composite for: `O16_any_gate_waits`
- Killed:
  - `tests/test_sync_land_owned_gates.py::test_a_twin_refused_is_a_warning_row_and_the_pass_ends_as_it_did`
  - `tests/test_sync_land_owned_gates.py::test_read_tells_a_quiet_answer_and_another_gate_from_its_own_gate_waiting`

Old text:

```
    if cause.get("reason") == tail.GATE_STOP and detail.get("gate") == gate:
        run_id = str(detail.get("run_id") or "") or None
        return _record(
            verb, job_id, WAITING, run=run_id, gate=gate,
            message=(
                f"{command} waits at {gate} under run {run_id}, nothing answered; Approve it "
                f"in the menu bar app's approval window, or answer it as the crate-sync skill says"
            ),
        )
    reason = str(cause.get("reason") or "unknown")
    said = str(cause.get("message") or "")
    return _record(
        verb, job_id, UNPLANNED, reason=reason,
```

New text:

```
    if cause.get("reason") == tail.GATE_STOP:
        run_id = str(detail.get("run_id") or "") or None
        return _record(
            verb, job_id, WAITING, run=run_id, gate=gate,
            message=(
                f"{command} waits at {gate} under run {run_id}, nothing answered; Approve it "
                f"in the menu bar app's approval window, or answer it as the crate-sync skill says"
            ),
        )
    reason = str(cause.get("reason") or "unknown")
    said = str(cause.get("message") or "")
    return _record(
        verb, job_id, UNPLANNED,
```

