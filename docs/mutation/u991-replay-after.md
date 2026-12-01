# Mutation table: u991-replay-after

Measured by `scripts/mutate.py` on 2026-12-01 09:00 UTC, branch `HEAD` at `cf53c67a`. Pass kind: replay.

A replay pass measures again rows a table under `docs/mutation/` already recorded, so it has no row cap and chooses no rows: every row below names the table and the id it came from. One full baseline and one null control serve the batch, and each row ran on its own subset (U297).

Baseline: green, 24557 collected. pytest invocations for this batch: 44.

Full baseline: measured by this driver (the battery's verdict was not read: no battery verdict at `.cloud-battery/verdict.json`).

Subset baselines: 4, each measured by this driver.

Known failures: 248 node ids whose failure is this machine's and not the tree's, read from `/tmp/claude-0/-home-user-cratekit/27239070-d731-5047-bddb-913c302880ef/scratchpad/known.txt` and subtracted from every run, the baselines and the rows alike. The baseline is green net of them, and a death among them is not counted. This is a Linux measure of a macOS suite; the full battery is owed on a Mac.

Temporary files: on disk, the place the known failures were measured in, each run given a fresh directory there as `TMPDIR` (U273).

Environment: inherited from the calling shell, then added to. Added: PYTHONDONTWRITEBYTECODE=1; PYTHONPATH (the plugin's temp directory, prepended); MUTATE_REPORT_PATH (the plugin's output file); TMPDIR, with a known failures file only (a fresh directory in the place its baseline was measured in, or on disk for the tests rerun there, U273); the installation state sandbox: CRATEKIT_CONFIG_DIR, CRATEKIT_PROVIDER_GATE_DIR, CRATEKIT_STATE_DIR, HOME, USERPROFILE, XDG_CACHE_HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_STATE_HOME (all pointed inside the run's workspace, R-343). Removed: PYTEST_ADDOPTS (an inherited value would edit the command after the driver built it); PYTEST_XDIST_WORKER (the reporting plugin reads it to tell a worker from the controller, so a driver started from inside a parallel worker would hand its child a controller that believes it is a worker and writes no report; xdist sets it afresh in each worker the child starts); PYTEST_XDIST_WORKER_COUNT (the same inherited worker identity, scrubbed with it); PYTEST_XDIST_TESTRUNUID (the same inherited worker identity, scrubbed with it). Nothing else was scrubbed, because a hand built environment is how a missing binary reddens a baseline and every row after it.

Installation state: the watched roots are unchanged. Fingerprinted before the first child this run started and after every one of them: ~/.config/cratekit (0 entries); ~/.local/state/cratekit (0 entries); the names directly under / (25). A change would have stopped the batch at the child that was running. Every child ran with its own throwaway installation state, so a test that undoes the suite's isolation lands there rather than on this machine (R-343). Only those roots, and the names directly under the filesystem root (R-1917), are watched; the sandbox also redirects HOME and the data root, and a child reaching one of those is not seen by this guard.

Null control `NULL_CONTROL`: killed 0, collected 24557 against 24557. The control is a semantically empty change, so a zero here is what makes every other number in this table believable.

## Summary

| id | file | surface | subset | collected | kills | status |
| --- | --- | --- | --- | --- | --- | --- |
| `r1716.K22_store_never_read` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 141 | 13 | killed |
| `r1830.M18_plan_counts_nothing` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 3 | killed |
| `r1830.M19_digest_omits_the_count` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 1 | killed |
| `r1830.M22_applied_message_counts_nothing` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 1 | killed |
| `u287-m11.M11_gone_offers_nothing` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 3 | killed |
| `u287.M10_gone_on_one_read` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 5 | killed |
| `u287.M13_folder_separator` | `src/cratekit/sync/removed.py` | maintainer | 1 file(s) | 84 | 1 | killed |
| `u287.M14_twin_is_own_filing` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 32 | killed |
| `u287.M16_gone_holds_what_was_recorded` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 3 | killed |
| `u287.M17_gone_with_no_record_is_not_whole` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 2 | killed |
| `u287.M18_set_aside_rows_count` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 1 | killed |
| `u287.M19_old_prefix_is_synced` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 1 | killed |
| `u287.M1_partial_read_stops_offers` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 8 | killed |
| `u287.M20_unreadable_record_is_not_whole` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 1 | killed |
| `u287.M2_held_by_isrc` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 3 | killed |
| `u287.M3_held_by_recording` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 2 | killed |
| `u287.M4_held_before_the_pass` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 2 | killed |
| `u287.M5_not_this_pass_file` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 2 | killed |
| `u287.M6_on_another_synced` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 8 | killed |
| `u287.M7_in_a_playlist_of_yours` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 3 | killed |
| `u287.M8_empty_read_untrusted` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 1 | killed |
| `u287.M9_short_read_untrusted` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 1 | killed |
| `u288.M16_stale_digest` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 2 | killed |
| `u288.M17_only_the_offered` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 8 | killed |
| `u288.M18_unmeasured_kept` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 1 | killed |
| `u288.M19_first_position` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 1 | killed |
| `u288.M20_read_back_refusal` | `src/cratekit/sync/removed.py` | user | 1 file(s) | 84 | 1 | killed |
| `u320-m5.M5_retired_holds` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 133 | 1 | killed |
| `u320.M10_reopened_keeps_its_retirement` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 133 | 2 | killed |
| `u320.M13_withheld_bound_widened` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 133 | 1 | killed |
| `u320.M18_opened_and_refused_is_unopened` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 133 | 1 | killed |
| `u320.M4_withheld_hearts_hold_nothing` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 133 | 2 | killed |
| `u320.M6_any_failure_is_a_sighting` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 133 | 4 | killed |
| `u320.M7_outage_forgets_the_record` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 133 | 1 | killed |
| `u320.M8_retirement_never_applies` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 133 | 5 | killed |
| `u320.M9_relisted_keeps_its_retirement` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 133 | 2 | killed |
| `u990-composite.C1_bridge_names_nothing` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 116 | 4 | killed |
| `u990.M5_in_yours_keeps` | `src/cratekit/sync/removed.py` | user | 2 file(s) | 116 | 50 | killed |

## Row definitions

### `r1716.K22_store_never_read`

read_account: the held read is never used, so every run reads every playlist again (R-1716 itself)

- File: `src/cratekit/sync/removed.py`
- Source: `r1716.json`, row `K22_store_never_read`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed_kept.py`, `tests/test_sync_removed.py`
- Collected: 141 against a baseline of 141
- Kills: 13 (killed)
- Killed:
  - `tests/test_sync_removed_kept.py::test_a_continuation_after_a_write_reads_the_changed_playlist_again_and_only_it`
  - `tests/test_sync_removed_kept.py::test_a_large_account_finishes_in_the_hours_its_calls_need_reading_each_playlist_once[600-2-2]`
  - `tests/test_sync_removed_kept.py::test_a_large_account_finishes_in_the_hours_its_calls_need_reading_each_playlist_once[717-3-3]`
  - `tests/test_sync_removed_kept.py::test_a_plan_from_kept_reads_is_the_plan_from_fresh_reads`
  - `tests/test_sync_removed_kept.py::test_a_playlist_whose_stamp_or_count_moved_is_read_again[count]`
  - `tests/test_sync_removed_kept.py::test_a_playlist_whose_stamp_or_count_moved_is_read_again[stamp]`
  - `tests/test_sync_removed_kept.py::test_a_playlist_written_lately_is_read_on_every_run_until_its_stamp_settles`
  - `tests/test_sync_removed_kept.py::test_a_read_past_its_hours_or_of_a_playlist_with_no_stamp_is_read_again`
  - `tests/test_sync_removed_kept.py::test_a_run_stopped_at_its_ceiling_and_continued_reads_no_playlist_twice`
  - `tests/test_sync_removed_kept.py::test_a_stop_on_a_moving_clock_counts_the_reads_of_the_run_that_stopped`
  - `tests/test_sync_removed_kept.py::test_retire_reads_through_the_same_store`
  - `tests/test_sync_removed_kept.py::test_the_gate_line_counts_the_synced_playlists_and_the_held_ones_apart`
  - `tests/test_sync_removed_kept.py::test_the_gate_says_the_plan_took_playlists_from_held_reads`

Old text:

```
        held = kept.get(account, shown) if kept is not None else None
```

New text:

```
        held = None
```

### `r1830.M18_plan_counts_nothing`

plan_removed: count no renumbering, so the screen shows none

- File: `src/cratekit/sync/removed.py`
- Source: `r1830.json`, row `M18_plan_counts_nothing`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 3 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_renumbering_that_moved_between_the_gate_and_the_write_refuses_as_stale`
  - `tests/test_sync_removed.py::test_a_track_only_marked_out_of_a_playlist_renumbers_none_of_its_live_members`
  - `tests/test_sync_removed.py::test_apply_takes_out_exactly_the_offered_rows_and_every_row_naming_them`

Old text:

```
        renumbered=len(rb_writer.CollectionRemoval.renumbering(db, offered)) if offered else 0,
```

New text:

```
        renumbered=0,
```

### `r1830.M19_digest_omits_the_count`

identity: leave the renumbering count out of the digest

- File: `src/cratekit/sync/removed.py`
- Source: `r1830.json`, row `M19_digest_omits_the_count`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_renumbering_that_moved_between_the_gate_and_the_write_refuses_as_stale`

Old text:

```
        "renumbered": plan.renumbered,
    }
```

New text:

```
    }
```

### `r1830.M22_applied_message_counts_nothing`

apply_removed: the result counts no renumbered membership, so the applied message says none

- File: `src/cratekit/sync/removed.py`
- Source: `r1830.json`, row `M22_applied_message_counts_nothing`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_apply_takes_out_exactly_the_offered_rows_and_every_row_naming_them`

Old text:

```
        renumbered=len(removal.renumbered),
```

New text:

```
        renumbered=0,
```

### `u287-m11.M11_gone_offers_nothing`

removals: read a playlist not read whole as removing every track, measured again after the zero of the first table was given a test

- File: `src/cratekit/sync/removed.py`
- Source: `u287-m11.json`, row `M11_gone_offers_nothing`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 3 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_synced_playlist_not_read_whole_offers_nothing_from_any_playlist[empty]`
  - `tests/test_sync_removed.py::test_a_synced_playlist_not_read_whole_offers_nothing_from_any_playlist[short]`
  - `tests/test_sync_removed.py::test_a_synced_playlist_not_read_whole_offers_nothing_from_any_playlist[unreadable]`

Old text:

```
        if one.account in reads and reads[one.account].state == READ
```

New text:

```
        if one.account in reads
```

### `u287.M10_gone_on_one_read`

read_one: read a playlist the account's list omits as gone without opening it by its id

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M10_gone_on_one_read`
- Moved: the same assignment of the playlist's name in read_one, rewritten in place since U287 measured it to fall back to the name Cratekit or the not found record gives an unlisted playlist (U320); the row reverts the same guard on the text as it reads now
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 5 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_damaged_job_of_another_playlist_never_refuses_the_verb[False]`
  - `tests/test_sync_removed.py::test_a_gone_downloaded_playlist_holds_what_its_pass_recorded`
  - `tests/test_sync_removed.py::test_a_gone_playlist_a_pass_swept_and_never_landed_holds_what_it_recorded`
  - `tests/test_sync_removed.py::test_a_playlist_the_account_list_omits_and_its_id_opens_is_read_and_keeps_its_tracks`
  - `tests/test_sync_removed.py::test_a_synced_playlist_nothing_records_that_neither_read_finds_offers_nothing`

Old text:

```
    name = (
        shown.name
        if shown is not None
        else (names or {}).get(account) or (prior.name if prior is not None else "")
    )

```

New text:

```
    name = (
        shown.name
        if shown is not None
        else (names or {}).get(account) or (prior.name if prior is not None else "")
    )
    if shown is None:
        return Listing(account=account, name=name, state=GONE, why="")

```

### `u287.M13_folder_separator`

_under: compare the folder as a bare prefix, so a sibling folder sharing its name's start reads as the pass's

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M13_folder_separator`
- Surface: maintainer
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_path_is_under_a_folder_only_past_a_separator_and_in_one_unicode_form`

Old text:

```
        if root and (held.startswith(root + "/") or held.startswith(root + "\\")):
```

New text:

```
        if root and held.startswith(root):
```

### `u287.M14_twin_is_own_filing`

plan_removed: leave the recorded twins out of the pass's own filing, so the landing's own twin keeps a track

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M14_twin_is_own_filing`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 32 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_commit_that_lands_and_then_raises_still_records_every_row`
  - `tests/test_sync_removed.py::test_a_damaged_job_of_another_playlist_never_refuses_the_verb[False]`
  - `tests/test_sync_removed.py::test_a_damaged_job_of_another_playlist_never_refuses_the_verb[True]`
  - `tests/test_sync_removed.py::test_a_genre_playlist_of_a_native_routing_tree_keeps_nothing`
  - `tests/test_sync_removed.py::test_a_gone_downloaded_playlist_holds_what_its_pass_recorded`
  - `tests/test_sync_removed.py::test_a_gone_playlist_a_pass_swept_and_never_landed_holds_what_it_recorded`
  - `tests/test_sync_removed.py::test_a_new_track_taken_off_is_offered_and_an_owned_one_is_kept_as_held_before`
  - `tests/test_sync_removed.py::test_a_plan_that_moved_before_the_write_refuses_with_nothing_written`
  - `tests/test_sync_removed.py::test_a_playlist_the_account_list_omits_and_its_id_opens_is_read_and_keeps_its_tracks`
  - `tests/test_sync_removed.py::test_a_playlist_the_account_says_holds_none_is_read_empty_and_every_new_track_offered`
  - `tests/test_sync_removed.py::test_a_position_the_pass_holds_is_kept_and_the_collection_not_walked`
  - `tests/test_sync_removed.py::test_a_read_back_that_disagrees_refuses_as_unverified`
  - `tests/test_sync_removed.py::test_a_refused_removal_gives_the_deletion_pass_no_position`
  - `tests/test_sync_removed.py::test_a_removed_row_the_database_holds_again_is_not_offered_by_delete_review`
  - `tests/test_sync_removed.py::test_a_renumbering_that_moved_between_the_gate_and_the_write_refuses_as_stale`
  - ... and 17 more, see the JSON sidecar

Old text:

```
            own = own_nodes.union(
                *(made.get(account, frozenset()) for account in held.accounts),
            )
```

New text:

```
            own = own_nodes
```

### `u287.M16_gone_holds_what_was_recorded`

Listing.holds: a gone playlist holds nothing, so a track its pass recorded on it can be offered

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M16_gone_holds_what_was_recorded`
- Moved: the same guard in Listing.holds, rewritten in place since U287 measured it as the set HOLDING when U320 added WITHHELD beside READ and GONE; the row takes GONE out of the set as it did then
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 3 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_gone_downloaded_playlist_holds_what_its_pass_recorded`
  - `tests/test_sync_removed.py::test_a_gone_playlist_a_pass_swept_and_never_landed_holds_what_it_recorded`
  - `tests/test_sync_removed.py::test_a_listing_holds_a_track_by_any_of_three_tests_and_only_a_read_or_gone_one_holds`

Old text:

```
        if self.state not in HOLDING:
```

New text:

```
        if self.state not in HOLDING - {GONE}:
```

### `u287.M17_gone_with_no_record_is_not_whole`

read_one: read a playlist neither read finds and nothing records as gone, holding nothing, rather than not read whole

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M17_gone_with_no_record_is_not_whole`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 2 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_damaged_job_of_another_playlist_never_refuses_the_verb[False]`
  - `tests/test_sync_removed.py::test_a_synced_playlist_nothing_records_that_neither_read_finds_offers_nothing`

Old text:

```
            if not known:
                return Listing(
```

New text:

```
            if False:
                return Listing(
```

### `u287.M18_set_aside_rows_count`

read_one: leave the reader's set aside rows out of the identity sets

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M18_set_aside_rows_count`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_row_the_reader_set_aside_keeps_a_track_by_its_isrc`

Old text:

```
        for one in readable.unread.values()
    )
```

New text:

```
        for one in ()
    )
```

### `u287.M19_old_prefix_is_synced`

synced: leave a playlist still titled with the retired swept prefix out of the synced set

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M19_old_prefix_is_synced`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_playlist_still_titled_with_the_old_prefix_is_synced`

Old text:

```
                    if playlists.is_swept_name(one.name)
```

New text:

```
                    if False
```

### `u287.M1_partial_read_stops_offers`

plan_removed: never read a synced listing as partial, so an unreadable, short or empty playlist or hearts no longer stops any offer

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M1_partial_read_stops_offers`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 8 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_damaged_job_of_another_playlist_never_refuses_the_verb[False]`
  - `tests/test_sync_removed.py::test_a_synced_playlist_not_read_whole_offers_nothing_from_any_playlist[empty]`
  - `tests/test_sync_removed.py::test_a_synced_playlist_not_read_whole_offers_nothing_from_any_playlist[short]`
  - `tests/test_sync_removed.py::test_a_synced_playlist_not_read_whole_offers_nothing_from_any_playlist[unreadable]`
  - `tests/test_sync_removed.py::test_a_synced_playlist_nothing_records_that_neither_read_finds_offers_nothing`
  - `tests/test_sync_removed.py::test_hearts_not_read_whole_offer_nothing[empty]`
  - `tests/test_sync_removed.py::test_hearts_not_read_whole_offer_nothing[short]`
  - `tests/test_sync_removed.py::test_hearts_not_read_whole_offer_nothing[unreadable]`

Old text:

```
    partial = any(one.state in NOT_WHOLE for one in listings)
```

New text:

```
    partial = False
```

### `u287.M20_unreadable_record_is_not_whole`

recorded_contents: read a gone playlist whose job reports cannot be read as holding nothing recorded, refusing the verb

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M20_unreadable_record_is_not_whole`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_damaged_job_of_another_playlist_never_refuses_the_verb[False]`

Old text:

```
        except CratekitError:
            return None
        return tuple(found) or None
```

New text:

```
        except ZeroDivisionError:
            return None
        return tuple(found) or None
```

### `u287.M2_held_by_isrc`

Listing.holds: drop the ISRC test, so a track relisted under another id with its ISRC reads as removed

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M2_held_by_isrc`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 3 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_listing_holds_a_track_by_any_of_three_tests_and_only_a_read_or_gone_one_holds`
  - `tests/test_sync_removed.py::test_a_row_the_reader_set_aside_keeps_a_track_by_its_isrc`
  - `tests/test_sync_removed.py::test_a_track_still_on_another_synced_playlist_is_kept_by_id_isrc_and_recording`

Old text:

```
        if wanted.isrc and wanted.isrc.strip().upper() in self.isrcs:
```

New text:

```
        if False and wanted.isrc and wanted.isrc.strip().upper() in self.isrcs:
```

### `u287.M3_held_by_recording`

Listing.holds: drop the folded recording test, so a relinked track with its artist and title reads as removed

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M3_held_by_recording`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 2 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_listing_holds_a_track_by_any_of_three_tests_and_only_a_read_or_gone_one_holds`
  - `tests/test_sync_removed.py::test_a_track_still_on_another_synced_playlist_is_kept_by_id_isrc_and_recording`

Old text:

```
        return recording(wanted) in self.recordings
```

New text:

```
        return False
```

### `u287.M4_held_before_the_pass`

_answer: drop the held before the pass keep, so a track the library owned when the job ran can be offered

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M4_held_before_the_pass`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 2 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_new_track_taken_off_is_offered_and_an_owned_one_is_kept_as_held_before`
  - `tests/test_sync_removed.py::test_a_playlist_the_account_says_holds_none_is_read_empty_and_every_new_track_offered`

Old text:

```
    if not held.carried:
        return replace(shown, why=HELD_BEFORE)
```

New text:

```
    if False:
        return replace(shown, why=HELD_BEFORE)
```

### `u287.M5_not_this_pass_file`

_answer: drop the filed folder keep, so a hand brought file the match found can be offered

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M5_not_this_pass_file`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 2 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_file_another_pass_filed_is_not_this_pass_s_file`
  - `tests/test_sync_removed.py::test_a_match_on_a_file_the_pass_did_not_file_is_kept`

Old text:

```
    if not held.brought:
        return replace(shown, why=NOT_THIS_PASS)
```

New text:

```
    if False:
        return replace(shown, why=NOT_THIS_PASS)
```

### `u287.M6_on_another_synced`

_answer: drop the still on another synced playlist keep

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M6_on_another_synced`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 8 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_gone_downloaded_playlist_holds_what_its_pass_recorded`
  - `tests/test_sync_removed.py::test_a_gone_playlist_a_pass_swept_and_never_landed_holds_what_it_recorded`
  - `tests/test_sync_removed.py::test_a_playlist_a_later_pass_swept_and_never_landed_still_keeps_its_tracks`
  - `tests/test_sync_removed.py::test_a_playlist_still_titled_with_the_old_prefix_is_synced`
  - `tests/test_sync_removed.py::test_a_playlist_the_account_list_omits_and_its_id_opens_is_read_and_keeps_its_tracks`
  - `tests/test_sync_removed.py::test_a_row_the_reader_set_aside_keeps_a_track_by_its_isrc`
  - `tests/test_sync_removed.py::test_a_track_hearted_on_the_account_is_kept_by_the_hearts`
  - `tests/test_sync_removed.py::test_a_track_still_on_another_synced_playlist_is_kept_by_id_isrc_and_recording`

Old text:

```
    if still:
        return replace(shown, why=ON_ANOTHER, kept_by=still)
```

New text:

```
    if False:
        return replace(shown, why=ON_ANOTHER, kept_by=still)
```

### `u287.M7_in_a_playlist_of_yours`

_answer: drop the playlist of yours keep, so a track in a hand made playlist or All Favorites can be offered

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M7_in_a_playlist_of_yours`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 3 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_genre_playlist_of_a_native_routing_tree_keeps_nothing`
  - `tests/test_sync_removed.py::test_a_plan_that_moved_before_the_write_refuses_with_nothing_written`
  - `tests/test_sync_removed.py::test_a_track_in_a_playlist_of_yours_is_kept_and_its_own_filing_keeps_nothing`

Old text:

```
    if yours:
        return replace(shown, why=IN_YOURS, kept_by=yours)
```

New text:

```
    if False:
        return replace(shown, why=IN_YOURS, kept_by=yours)
```

### `u287.M8_empty_read_untrusted`

read_one: trust an empty read with an unknown count, so a provider fault reads every track removed

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M8_empty_read_untrusted`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_synced_playlist_not_read_whole_offers_nothing_from_any_playlist[empty]`

Old text:

```
    if not readable.order and (shown is None or shown.tracks != 0):
```

New text:

```
    if False:
```

### `u287.M9_short_read_untrusted`

read_one: trust a listing short of its declared count

- File: `src/cratekit/sync/removed.py`
- Source: `u287.json`, row `M9_short_read_untrusted`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_synced_playlist_not_read_whole_offers_nothing_from_any_playlist[short]`

Old text:

```
    if readable.short is not None:
        block = readable.short.block()
```

New text:

```
    if False:
        block = readable.short.block()
```

### `u288.M16_stale_digest`

apply_removed: never refuse a plan that moved between the gate and the write

- File: `src/cratekit/sync/removed.py`
- Source: `u288.json`, row `M16_stale_digest`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 2 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_plan_that_moved_before_the_write_refuses_with_nothing_written`
  - `tests/test_sync_removed.py::test_a_renumbering_that_moved_between_the_gate_and_the_write_refuses_as_stale`

Old text:

```
    if again.digest != plan.digest:
```

New text:

```
    if False:
```

### `u288.M17_only_the_offered`

apply_removed: take out every answered row that has one, kept rows included, not only the offered

- File: `src/cratekit/sync/removed.py`
- Source: `u288.json`, row `M17_only_the_offered`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 8 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_commit_that_lands_and_then_raises_still_records_every_row`
  - `tests/test_sync_removed.py::test_a_removed_row_the_database_holds_again_is_not_offered_by_delete_review`
  - `tests/test_sync_removed.py::test_a_row_a_my_tag_names_is_kept_and_never_offered_and_the_rest_is_removed`
  - `tests/test_sync_removed.py::test_a_track_only_marked_out_of_a_playlist_renumbers_none_of_its_live_members`
  - `tests/test_sync_removed.py::test_apply_takes_out_exactly_the_offered_rows_and_every_row_naming_them`
  - `tests/test_sync_removed.py::test_delete_review_after_the_apply_offers_the_removed_file_and_none_other`
  - `tests/test_sync_removed.py::test_the_removal_writes_no_beat_grid_and_no_tempo`
  - `tests/test_sync_removed.py::test_the_session_record_names_every_row_removed_and_restore_list_reads_it`

Old text:

```
    offered = plan.offered
    if not offered:
```

New text:

```
    offered = tuple(one for one in plan.answers if one.content_id)
    if not offered:
```

### `u288.M18_unmeasured_kept`

_answer: drop the keep of a row an unmeasured table names, so a vox tagged track is offered and then refuses the apply

- File: `src/cratekit/sync/removed.py`
- Source: `u288.json`, row `M18_unmeasured_kept`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_row_a_my_tag_names_is_kept_and_never_offered_and_the_rest_is_removed`

Old text:

```
    if unmeasured:
        return replace(shown, why=UNMEASURED, kept_by=tuple(sorted(unmeasured)))
```

New text:

```
    if False:
        return replace(shown, why=UNMEASURED, kept_by=tuple(sorted(unmeasured)))
```

### `u288.M19_first_position`

apply_removed: give the deletion pass no first position, so a first delete review accepts the removal as history

- File: `src/cratekit/sync/removed.py`
- Source: `u288.json`, row `M19_first_position`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_delete_review_after_the_apply_offers_the_removed_file_and_none_other`

Old text:

```
        first = _first_deletion_position(cfg, db)
```

New text:

```
        first = None
```

### `u288.M20_read_back_refusal`

apply_removed: report a read back that disagrees as success

- File: `src/cratekit/sync/removed.py`
- Source: `u288.json`, row `M20_read_back_refusal`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed.py`
- Collected: 84 against a baseline of 84
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_read_back_that_disagrees_refuses_as_unverified`

Old text:

```
        violations = removal.read_back()
        if violations:
```

New text:

```
        violations = removal.read_back()
        if False:
```

### `u320-m5.M5_retired_holds`

Listing.holds: count a retired playlist among the holding states

- File: `src/cratekit/sync/removed.py`
- Source: `u320-m5.json`, row `M5_retired_holds`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed_gone.py`, `tests/test_sync_removed.py`
- Collected: 133 against a baseline of 133
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed_gone.py::test_a_retired_listing_holds_nothing_whatever_it_carries`

Old text:

```
HOLDING = frozenset({READ, GONE, WITHHELD})
```

New text:

```
HOLDING = frozenset({READ, GONE, WITHHELD, RETIRED})
```

### `u320.M10_reopened_keeps_its_retirement`

read_one: a playlist that opens again keeps its entry, so its retirement survives

- File: `src/cratekit/sync/removed.py`
- Source: `u320.json`, row `M10_reopened_keeps_its_retirement`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed_gone.py`, `tests/test_sync_removed.py`
- Collected: 133 against a baseline of 133
- Kills: 2 (killed)
- Killed:
  - `tests/test_sync_removed_gone.py::test_a_retired_playlist_that_opens_again_is_read_again_and_the_retirement_cleared`
  - `tests/test_sync_removed_gone.py::test_retire_writes_every_reads_answer_with_the_retirement`

Old text:

```
        state=READ,
        refs=frozenset(str(one) for one in readable.order),
```

New text:

```
        state=READ,
        noted=prior,
        refs=frozenset(str(one) for one in readable.order),
```

### `u320.M13_withheld_bound_widened`

WITHHELD_AT_MOST: read the hearts whole when short by up to half their count, so a dropped window reads as withheld

- File: `src/cratekit/sync/removed.py`
- Source: `u320.json`, row `M13_withheld_bound_widened`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed_gone.py`, `tests/test_sync_removed.py`
- Collected: 133 against a baseline of 133
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed_gone.py::test_hearts_short_by_more_than_a_tenth_of_their_count_stay_partial[over-a-tenth]`

Old text:

```
WITHHELD_AT_MOST = 0.10
```

New text:

```
WITHHELD_AT_MOST = 0.5
```

### `u320.M18_opened_and_refused_is_unopened`

read_one: read a playlist that opened and whose rows the reader refused as unlisted and unopened, so it keeps its retirement

- File: `src/cratekit/sync/removed.py`
- Source: `u320.json`, row `M18_opened_and_refused_is_unopened`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed_gone.py`, `tests/test_sync_removed.py`
- Collected: 133 against a baseline of 133
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed_gone.py::test_a_retired_playlist_whose_id_opens_and_whose_rows_are_refused_is_cleared`

Old text:

```
        if shown is None and exc.cause.reason != SERVED_UNREADABLE:
```

New text:

```
        if shown is None:
```

### `u320.M4_withheld_hearts_hold_nothing`

Listing.holds: leave the withheld hearts out of the holding states, so a hearted track they served is offered

- File: `src/cratekit/sync/removed.py`
- Source: `u320.json`, row `M4_withheld_hearts_hold_nothing`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed_gone.py`, `tests/test_sync_removed.py`
- Collected: 133 against a baseline of 133
- Kills: 2 (killed)
- Killed:
  - `tests/test_sync_removed_gone.py::test_hearts_short_by_the_withheld_count_hold_every_heart_served`
  - `tests/test_sync_removed_gone.py::test_hearts_short_only_by_what_the_provider_withholds_read_whole_and_still_keep_a_heart`

Old text:

```
HOLDING = frozenset({READ, GONE, WITHHELD})
```

New text:

```
HOLDING = frozenset({READ, GONE})
```

### `u320.M6_any_failure_is_a_sighting`

read_one: record a sighting for any failure of an unlisted playlist, an outage included

- File: `src/cratekit/sync/removed.py`
- Source: `u320.json`, row `M6_any_failure_is_a_sighting`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed_gone.py`, `tests/test_sync_removed.py`
- Collected: 133 against a baseline of 133
- Kills: 4 (killed)
- Killed:
  - `tests/test_sync_removed.py::test_a_downloaded_playlist_gone_from_the_account_is_named_and_offers_nothing`
  - `tests/test_sync_removed_gone.py::test_a_playlist_that_failed_any_other_way_twice_a_day_apart_is_never_retired`
  - `tests/test_sync_removed_gone.py::test_pythons_own_not_found_classes_are_no_sighting_and_never_retire[file-not-found]`
  - `tests/test_sync_removed_gone.py::test_pythons_own_not_found_classes_are_no_sighting_and_never_retire[module-not-found]`

Old text:

```
                if said_none
                else prior
```

New text:

```
                if True
                else prior
```

### `u320.M7_outage_forgets_the_record`

read_one: an unlisted playlist whose id failed some other way drops its entry, a retirement included

- File: `src/cratekit/sync/removed.py`
- Source: `u320.json`, row `M7_outage_forgets_the_record`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed_gone.py`, `tests/test_sync_removed.py`
- Collected: 133 against a baseline of 133
- Kills: 1 (killed)
- Killed:
  - `tests/test_sync_removed_gone.py::test_a_retired_playlist_whose_id_now_fails_another_way_stops_offers_this_run_and_stays_retired`

Old text:

```
                if said_none
                else prior
```

New text:

```
                if said_none
                else None
```

### `u320.M8_retirement_never_applies`

read_one: never read a retired entry as retired

- File: `src/cratekit/sync/removed.py`
- Source: `u320.json`, row `M8_retirement_never_applies`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed_gone.py`, `tests/test_sync_removed.py`
- Collected: 133 against a baseline of 133
- Kills: 5 (killed)
- Killed:
  - `tests/test_sync_removed_gone.py::test_a179s_shape_offers_the_track_once_the_gone_playlist_answers_not_found_a_day_apart`
  - `tests/test_sync_removed_gone.py::test_a_retired_downloaded_playlist_offers_none_of_its_tracks_and_holds_none_of_them`
  - `tests/test_sync_removed_gone.py::test_a_retired_playlist_whose_id_now_fails_another_way_stops_offers_this_run_and_stays_retired`
  - `tests/test_sync_removed_gone.py::test_retire_answered_retire_records_the_playlist_and_the_next_run_offers_past_it`
  - `tests/test_sync_removed_gone.py::test_the_control_taken_off_one_of_two_synced_playlists_is_kept_naming_the_other`

Old text:

```
            if said_none and noted is not None and noted.is_retired:
```

New text:

```
            if False:
```

### `u320.M9_relisted_keeps_its_retirement`

read_one: a playlist the account lists again keeps its entry, so its retirement survives

- File: `src/cratekit/sync/removed.py`
- Source: `u320.json`, row `M9_relisted_keeps_its_retirement`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_sync_removed_gone.py`, `tests/test_sync_removed.py`
- Collected: 133 against a baseline of 133
- Kills: 2 (killed)
- Killed:
  - `tests/test_sync_removed_gone.py::test_a_retired_playlist_the_account_lists_again_stops_every_offer_again`
  - `tests/test_sync_removed_gone.py::test_a_retired_playlist_whose_id_opens_and_whose_rows_are_refused_is_cleared`

Old text:

```
        return Listing(account=account, name=name, state=UNREADABLE, why=exc.cause.message)
```

New text:

```
        return Listing(account=account, name=name, state=UNREADABLE, why=exc.cause.message, noted=prior)
```

### `u990-composite.C1_bridge_names_nothing`

tree_nodes: composite of M9, the bridge check gone and the root found by the tree's display name rather than the anchored record, so a tree on the bridge names its nodes as Cratekit's

- File: `src/cratekit/sync/removed.py`
- Source: `u990-composite.json`, row `C1_bridge_names_nothing`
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

### `u990.M5_in_yours_keeps`

in_yours: a membership in Cratekit's own nodes is a person's too

- File: `src/cratekit/sync/removed.py`
- Source: `u990.json`, row `M5_in_yours_keeps`
- Surface: user
- Subset: explicit subset from the row
- Ran: `tests/test_swipe_plan.py`, `tests/test_sync_removed.py`
- Collected: 116 against a baseline of 116
- Kills: 50 (killed)
- Killed:
  - `tests/test_swipe_plan.py::test_a_favourite_also_in_a_hand_made_playlist_is_kept`
  - `tests/test_swipe_plan.py::test_a_favourite_in_all_favorites_its_month_and_genre_favorites_only_is_offered`
  - `tests/test_swipe_plan.py::test_a_favourites_home_that_cannot_be_resolved_names_nothing`
  - `tests/test_swipe_plan.py::test_a_playlist_beside_all_favorites_that_is_not_dated_is_a_persons`
  - `tests/test_swipe_plan.py::test_a_playlist_marked_removed_keeps_nothing_and_a_missing_playlist_row_keeps`
  - `tests/test_swipe_plan.py::test_a_removed_membership_naming_no_row_is_counted_and_refuses_nothing`
  - `tests/test_swipe_plan.py::test_a_routing_root_that_is_gone_keeps_the_row`
  - `tests/test_swipe_plan.py::test_a_routing_tree_on_the_bridge_keeps_the_row`
  - `tests/test_swipe_plan.py::test_a_row_a_table_the_removal_never_measured_names_is_kept`
  - `tests/test_swipe_plan.py::test_a_row_also_in_a_hand_made_playlist_is_kept_and_the_playlist_named`
  - `tests/test_swipe_plan.py::test_a_row_in_a_label_year_playlist_is_kept`
  - `tests/test_swipe_plan.py::test_a_row_in_a_recorded_twin_only_is_offered_and_an_unrecorded_copy_keeps`
  - `tests/test_swipe_plan.py::test_a_row_only_in_its_genre_folder_is_offered`
  - `tests/test_swipe_plan.py::test_a_row_only_under_a_native_intake_root_is_offered`
  - `tests/test_swipe_plan.py::test_the_digest_is_stable_and_moves_when_a_membership_moves`
  - ... and 35 more, see the JSON sidecar

Old text:

```
    return tuple(dict.fromkeys(name or playlist_id for playlist_id, name in held_by if playlist_id not in own))
```

New text:

```
    return tuple(dict.fromkeys(name or playlist_id for playlist_id, name in held_by if playlist_id in own))
```

