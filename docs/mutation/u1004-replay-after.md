# Mutation table: u1004-replay-after

Measured by `scripts/mutate.py` on 2026-12-01 15:28 UTC, branch `cloud/1199-crate-status-imports-only-what-it-uses` at `21354a64`. Pass kind: replay.

A replay pass measures again rows a table under `docs/mutation/` already recorded, so it has no row cap and chooses no rows: every row below names the table and the id it came from. One full baseline and one null control serve the batch, and each row ran on its own subset (U297).

Baseline: green, 24780 collected. pytest invocations for this batch: 21.

Full baseline: READ, not measured by this driver; read from the battery's verdict, `.cloud-battery/verdict.json`, written by `cloud_battery.py compare` at 2026-12-01 15:28 UTC for commit `21354a64b35c`: the same commit on a clean tree, the same machine, checkout and interpreter, and the same known failures file. The null control below ran the full suite in this driver's own environment and was held to that collected count (U271).

Subset baselines: 5, each measured by this driver.

Known failures: 248 node ids whose failure is this machine's and not the tree's, read from `.cloud-battery/baseline.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 24780 against 24780. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `r1255.D2_status_names_the_log` | `src/cratekit/cli/status.py` | user | 1 file(s) | 430 | 1 | killed |
| `r1255.D3_status_guard_precise` | `src/cratekit/cli/status.py` | user | 1 file(s) | 430 | 1 | killed |
| `u170.D1_kept_folded` | `src/cratekit/cli/status.py` | user | 5 file(s) | 1881 | 1 | killed |
| `u170.D2_status_week` | `src/cratekit/cli/status.py` | user | 5 file(s) | 1881 | 1 | killed |
| `u170.D3_open_runs_short` | `src/cratekit/cli/status.py` | user | 5 file(s) | 1881 | 1 | killed |
| `u170.D4_line_dropped` | `src/cratekit/cli/status.py` | user | 5 file(s) | 1881 | 3 | killed |
| `u184.D8_check_unlisted` | `src/cratekit/cli/doctor.py` | user | 1 file(s) | 430 | 6 | killed |
| `u303.D3_offered_ignores_required` | `src/cratekit/cli/doctor.py` | user | 1 file(s) | 430 | 6 | killed |
| `u303.D4_run_ignores_probes` | `src/cratekit/cli/doctor.py` | user | 2 file(s) | 1553 | 114 | killed |
| `r372-b.B5_doctor_opens_the_live_path` | `src/cratekit/cli/doctor_model.py` | user | 3 file(s) | 507 | 5 | killed |
| `u159.M10_unread_reads_none_published` | `src/cratekit/cli/doctor_model.py` | user | 1 file(s) | 430 | 1 | killed |
| `u181.D7_scored_probe_false` | `src/cratekit/cli/doctor_model.py` | user | 1 file(s) | 430 | 1 | killed |
| `u224.M8_default_probe_empty` | `src/cratekit/cli/doctor_model.py` | user | 1 file(s) | 430 | 1 | killed |
| `u27-reports-round-2.D1_probe_creates` | `src/cratekit/cli/doctor_model.py` | user | 1 file(s) | 430 | 1 | killed |
| `u328.S3_a_part_imported_past_the_registry` | `src/cratekit/cli/doctor.py` | maintainer | 1 file(s) | 57 | 1 | killed |

## Row definitions

### `r1255.D2_status_names_the_log`

status _source_findings: never name an unlisted log, so a refused source reads as none in flight

- File: `src/cratekit/cli/status.py`
- Source: `r1255.json`, row `D2_status_names_the_log`
- Moved: the same text, now in src/cratekit/cli/status.py, was in src/cratekit/cli/doctor.py
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_doctor.py`
- Collected: 430 against a baseline of 430
- Kills: 1 (killed)
- Killed:
  - `tests/test_doctor.py::test_status_names_a_session_log_it_cannot_list_and_still_reports_the_rest`

Old text:

```
    if session.log_unlisted(unreadable, cfg):
        # A log nobody could list is reported, never read as no source in
```

New text:

```
    if False:
        # A log nobody could list is reported, never read as no source in
```

### `r1255.D3_status_guard_precise`

status _source_findings: name any unread entry as an unlisted log, so one damaged record hides every source

- File: `src/cratekit/cli/status.py`
- Source: `r1255.json`, row `D3_status_guard_precise`
- Moved: the same text, now in src/cratekit/cli/status.py, was in src/cratekit/cli/doctor.py
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_doctor.py`
- Collected: 430 against a baseline of 430
- Kills: 1 (killed)
- Killed:
  - `tests/test_doctor.py::test_status_reads_one_damaged_record_as_a_record_not_as_an_unlisted_log`

Old text:

```
    if session.log_unlisted(unreadable, cfg):
        # A log nobody could list is reported, never read as no source in
```

New text:

```
    if unreadable:
        # A log nobody could list is reported, never read as no source in
```

### `u170.D1_kept_folded`

status: fold every old gate, the kept ones too

- File: `src/cratekit/cli/status.py`
- Source: `u170.json`, row `D1_kept_folded`
- Moved: the same text, now in src/cratekit/cli/status.py, was in src/cratekit/cli/doctor.py
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_run_retire.py`, `tests/test_doctor.py`, `tests/test_cli_contract.py`, `tests/test_config.py`, `tests/test_run_decide_continue.py`
- Collected: 1881 against a baseline of 1881
- Kills: 1 (killed)
- Killed:
  - `tests/test_run_retire.py::test_an_old_gate_the_command_would_keep_is_listed_and_never_collapsed`

Old text:

```
            if aged is not None and aged.retirable:
```

New text:

```
            if aged is not None:
```

### `u170.D2_status_week`

status: threshold fixed at seven days, not the file's

- File: `src/cratekit/cli/status.py`
- Source: `u170.json`, row `D2_status_week`
- Moved: the same text, now in src/cratekit/cli/status.py, was in src/cratekit/cli/doctor.py
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_run_retire.py`, `tests/test_doctor.py`, `tests/test_cli_contract.py`, `tests/test_config.py`, `tests/test_run_decide_continue.py`
- Collected: 1881 against a baseline of 1881
- Kills: 1 (killed)
- Killed:
  - `tests/test_run_retire.py::test_status_reads_the_threshold_from_the_file`

Old text:

```
    runs, folded = _run_report(timedelta(days=cfg.reports.open_gate_stale_days))
```

New text:

```
    runs, folded = _run_report(timedelta(days=7))
```

### `u170.D3_open_runs_short`

status: open_runs leaves the folded gates out

- File: `src/cratekit/cli/status.py`
- Source: `u170.json`, row `D3_open_runs_short`
- Moved: the same text, now in src/cratekit/cli/status.py, was in src/cratekit/cli/doctor.py
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_run_retire.py`, `tests/test_doctor.py`, `tests/test_cli_contract.py`, `tests/test_config.py`, `tests/test_run_decide_continue.py`
- Collected: 1881 against a baseline of 1881
- Kills: 1 (killed)
- Killed:
  - `tests/test_run_retire.py::test_status_collapses_old_gates_into_one_line_and_lists_new_ones_as_before`

Old text:

```
            "open_runs": sum(1 for f in findings if f.key.startswith("run.")) + folded,
```

New text:

```
            "open_runs": sum(1 for f in findings if f.key.startswith("run.")),
```

### `u170.D4_line_dropped`

status: fold the gates and print no line for them

- File: `src/cratekit/cli/status.py`
- Source: `u170.json`, row `D4_line_dropped`
- Moved: the same text, now in src/cratekit/cli/status.py, was in src/cratekit/cli/doctor.py
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_run_retire.py`, `tests/test_doctor.py`, `tests/test_cli_contract.py`, `tests/test_config.py`, `tests/test_run_decide_continue.py`
- Collected: 1881 against a baseline of 1881
- Kills: 3 (killed)
- Killed:
  - `tests/test_run_retire.py::test_status_collapses_old_gates_into_one_line_and_lists_new_ones_as_before`
  - `tests/test_run_retire.py::test_status_reads_the_threshold_from_the_file`
  - `tests/test_run_retire.py::test_the_collapsed_line_names_the_dates_it_spans_and_reaches_a_person`

Old text:

```
    if old and older_than is not None:
```

New text:

```
    if False:
```

### `u184.D8_check_unlisted`

CHECKS: drop the new check, so doctor never shows the acknowledgment

- File: `src/cratekit/cli/doctor.py`
- Source: `u184.json`, row `D8_check_unlisted`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_doctor.py`
- Collected: 430 against a baseline of 430
- Kills: 6 (killed)
- Killed:
  - `tests/test_doctor.py::test_an_acknowledgment_that_cannot_be_understood_is_a_failure`
  - `tests/test_doctor.py::test_doctor_names_when_an_acknowledgment_lapsed`
  - `tests/test_doctor.py::test_doctor_says_when_no_acknowledgment_is_on_record`
  - `tests/test_doctor.py::test_doctor_shows_the_acknowledgments_expiry_beside_the_two_backup_ages`
  - `tests/test_doctor.py::test_every_check_key_and_its_place_in_the_run_order_is_written_out`
  - `tests/test_doctor.py::test_no_acknowledgment_is_claimed_absent_off_a_volume_nobody_read`

Old text:

```
    Check("backup.acknowledgment", _check_backup_acknowledgment),
```

New text:

```
(empty)
```

### `u303.D3_offered_ignores_required`

doctor.offered: a credential a switched on verb declares is not offered by setup

- File: `src/cratekit/cli/doctor.py`
- Source: `u303.json`, row `D3_offered_ignores_required`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_doctor.py`
- Collected: 430 against a baseline of 430
- Kills: 6 (killed)
- Killed:
  - `tests/test_doctor.py::test_a_credential_offer_accepted_and_left_empty_is_the_same_note_as_a_no`
  - `tests/test_doctor.py::test_a_credential_offer_that_could_not_be_read_still_fails`
  - `tests/test_doctor.py::test_a_credential_that_cannot_be_read_and_one_that_cannot_be_stored_differ`
  - `tests/test_doctor.py::test_the_wizard_notes_an_index_that_refuses_the_write_rather_than_dying`
  - `tests/test_doctor.py::test_the_wizard_notes_an_unreadable_credential_index_rather_than_dying`
  - `tests/test_doctor.py::test_the_wizard_offers_every_credential_the_profile_needs_and_records_it`

Old text:

```
    if requires_check(key, membership):
```

New text:

```
    if False:
```

### `u303.D4_run_ignores_probes`

doctor.run: a caller's probes are dropped for the real machine's

- File: `src/cratekit/cli/doctor.py`
- Source: `u303.json`, row `D4_run_ignores_probes`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_cli_contract.py`, `tests/test_doctor.py`
- Collected: 1553 against a baseline of 1553
- Kills: 114 (killed)
- Killed:
  - `tests/test_cli_contract.py::test_conformance_8_every_declared_precondition_can_pass_and_can_refuse`
  - `tests/test_doctor.py::test_a_backup_folder_that_cannot_be_read_is_said_as_unread_and_does_not_fail`
  - `tests/test_doctor.py::test_a_backup_folder_whose_stat_is_refused_is_unread_never_no_push`
  - `tests/test_doctor.py::test_a_backup_recorded_in_the_future_is_refused_rather_than_treated_as_fresh`
  - `tests/test_doctor.py::test_a_binary_that_is_simply_absent_still_says_install_it`
  - `tests/test_doctor.py::test_a_broken_trash_is_informational_when_no_verb_this_profile_needs_it`
  - `tests/test_doctor.py::test_a_clone_with_no_configuration_is_told_the_floor`
  - `tests/test_doctor.py::test_a_commit_hook_that_is_present_and_is_not_text_is_reported`
  - `tests/test_doctor.py::test_a_commit_msg_hook_installed_for_another_stage_is_refused`
  - `tests/test_doctor.py::test_a_commit_msg_hook_on_another_configuration_is_refused`
  - `tests/test_doctor.py::test_a_committed_unverified_session_is_reported_before_the_next_write`
  - `tests/test_doctor.py::test_a_commondir_that_is_present_and_is_not_text_is_reported_too`
  - `tests/test_doctor.py::test_a_configuration_that_does_not_parse_is_not_read_as_one_hook_type`
  - `tests/test_doctor.py::test_a_configured_commit_msg_stage_with_no_hook_is_refused`
  - `tests/test_doctor.py::test_a_configured_template_that_ships_nowhere_is_refused`
  - ... and 99 more, see the JSON sidecar

Old text:

```
    inputs = _Inputs(cfg, error, probes or Probes())
```

New text:

```
    inputs = _Inputs(cfg, error, Probes())
```

### `r372-b.B5_doctor_opens_the_live_path`

_survey_paths: open the configured database itself rather than a copy

- File: `src/cratekit/cli/doctor_model.py`
- Source: `r372-b.json`, row `B5_doctor_opens_the_live_path`
- Moved: the guard moved from src/cratekit/cli/doctor.py to src/cratekit/cli/doctor_model.py when the doctor was split
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_paths_resolved.py`, `tests/test_metadata_cli.py`, `tests/test_doctor.py`
- Collected: 507 against a baseline of 507
- Kills: 5 (killed)
- Killed:
  - `tests/test_paths_resolved.py::test_doctor_fails_paths_resolved_over_a_majority_off_a_copy`
  - `tests/test_paths_resolved.py::test_doctor_reports_a_copy_it_could_not_open_as_unknown_rather_than_good`
  - `tests/test_paths_resolved.py::test_doctor_reports_a_minority_as_a_note_and_a_clean_collection_as_ok`
  - `tests/test_paths_resolved.py::test_doctor_reports_an_empty_database_path_under_the_same_cause`
  - `tests/test_paths_resolved.py::test_setup_end_to_end_writes_the_rule_and_ends_on_a_doctor_that_reads_it`

Old text:

```
    with rb_writer.read_only_copy(source, cfg=cfg) as db:
        return metadata_cli.resolution_totals(cfg, db)
```

New text:

```
    db = rb_writer.open_db(source, check_app_version=False, cfg=cfg)
    try:
        return metadata_cli.resolution_totals(cfg, db)
    finally:
        rb_writer.close_db(db)
```

### `u159.M10_unread_reads_none_published`

_release_tags: a refused read answers no tags, so doctor says none is published

- File: `src/cratekit/cli/doctor_model.py`
- Source: `u159.json`, row `M10_unread_reads_none_published`
- Moved: the guard moved from src/cratekit/cli/doctor.py to src/cratekit/cli/doctor_model.py when the doctor was split
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_doctor.py`
- Collected: 430 against a baseline of 430
- Kills: 1 (killed)
- Killed:
  - `tests/test_doctor.py::test_the_release_read_parses_ls_remote_and_refuses_on_failure`

Old text:

```
    if done.returncode != 0:
        return None
    tags = []
```

New text:

```
    if done.returncode != 0:
        return ()
    tags = []
```

### `u181.D7_scored_probe_false`

doctor _vocals_scored: never see the recorded calibration

- File: `src/cratekit/cli/doctor_model.py`
- Source: `u181.json`, row `D7_scored_probe_false`
- Moved: the guard moved from src/cratekit/cli/doctor.py to src/cratekit/cli/doctor_model.py when the doctor was split
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_doctor.py`
- Collected: 430 against a baseline of 430
- Kills: 1 (killed)
- Killed:
  - `tests/test_doctor.py::test_a_library_has_scored_when_a_vocal_calibration_is_recorded`

Old text:

```
    return config.state_path(metadata_cli.STATE_KEY_VOCAL_CALIBRATION, cfg).is_file()
```

New text:

```
    return False
```

### `u224.M8_default_probe_empty`

Probes: the install probe's default answers nothing, the regression that re-creates the bug

- File: `src/cratekit/cli/doctor_model.py`
- Source: `u224.json`, row `M8_default_probe_empty`
- Moved: the guard moved from src/cratekit/cli/doctor.py to src/cratekit/cli/doctor_model.py when the doctor was split
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_doctor.py`
- Collected: 430 against a baseline of 430
- Kills: 1 (killed)
- Killed:
  - `tests/test_doctor.py::test_a_real_probes_value_asks_the_installed_probe`

Old text:

```
    deadca7_installed: Callable[[], tuple[Path, ...]] = _deadca7_installed
```

New text:

```
    deadca7_installed: Callable[[], tuple[Path, ...]] = lambda: ()
```

### `u27-reports-round-2.D1_probe_creates`

Round 1 zero, re-run against the replacement guard: take the creating default

- File: `src/cratekit/cli/doctor_model.py`
- Source: `u27-reports-round-2.json`, row `D1_probe_creates`
- Moved: the guard moved from src/cratekit/cli/doctor.py to src/cratekit/cli/doctor_model.py when the doctor was split
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_doctor.py`
- Collected: 430 against a baseline of 430
- Kills: 1 (killed)
- Killed:
  - `tests/test_doctor.py::test_the_trash_check_cannot_pass_by_having_run`

Old text:

```
    return trash.probe(path, create=False)
```

New text:

```
    return trash.probe(path, create=True)
```

### `u328.S3_a_part_imported_past_the_registry`

cli/doctor.py imports a part's tuple directly, so its rows are read past cli.registry, where the suite patches the table

- File: `src/cratekit/cli/doctor.py`
- Source: `u328.json`, row `S3_a_part_imported_past_the_registry`
- Moved: U1004 took gates out of cli/doctor.py's import line when crate status moved to cli/status.py; anchored by hand on the line that is left
- Surface: maintainer
- Subset: explicit subset from the row
- Ran: `tests/test_import_rules.py`
- Collected: 57 against a baseline of 57
- Kills: 1 (killed)
- Killed:
  - `tests/test_import_rules.py::test_no_package_crosses_a_seam_beyond_its_allowance`

Old text:

```
from cratekit.cli import output, registry, render

```

New text:

```
from cratekit.cli import output, registry, render
from cratekit.cli.registry_later import LATER_VERBS  # noqa: F401

```

