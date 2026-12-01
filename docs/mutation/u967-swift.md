# U967, the Swift guards, measured on the App workflow

No container compiles Swift, so `scripts/mutate.py` cannot measure the guards
the Sync item added under `app/Sources/CrateEngine/`. Each was reverted alone
in its own commit on the fix head `3e7b8865`, pushed as its own branch
`cloud/1086-mut-mN`, and read on the App workflow's push run on that commit;
a row is killed when the run failed at its Test step, and the tests named are
the ones the log reports as failed. Every row differs from `3e7b8865` by its
one change in one file (`git diff --stat` checked for each by the pushing
script). The branch itself, at `3e7b8865`, is green (run 46714903698). The
mutation branches could not be deleted from this container (`u967-f`).

The rows are the card's guards: the process group, one pass at a time, an
unavailable Sync starting nothing, an unreadable line counted and never shown,
crate's closing text after `end` ignored, the schema checked, no envelope never
a success, the exit status checked, only the landing's gate read as the landing
gate, a waiting pass continued, the night record's pass passed, and each
blocking glance state. The Python change is fixtures and their test alone, so
it carries no row.

| Row | The guard reverted | Commit | Run | Result | Killed by |
|---|---|---|---|---|---|
| M1_no_process_group | the pass starts in the app's process group (`PassRunner.swift`) | `809db004` | 46715438531 | killed | `testAPassRunsInItsOwnProcessGroupSoQuittingTheAppLeavesItRunning` |
| M2_second_pass_starts | a second click while a pass runs starts another (`SyncPass.swift`) | `4f66ec4c` | 46715449480 | killed | `testASecondClickDuringARunStartsNothing` |
| M3_unavailable_starts | an unavailable Sync starts a pass (`SyncPass.swift`) | `6027a5e0` | 46715459895 | killed | `testAnUnavailableSyncStartsNothing` |
| M4_skipped_uncounted | an unreadable line is not counted (`Progress.swift`) | `34b94ba4` | 46715477920 | killed | `testAnUnparseableLineIsSkippedAndCountedNeverShownAsProgress` |
| M5_after_end_counted | crate's closing text after end is read as progress (`Progress.swift`) | `cf53c90d` | 46715496656 | killed | `testAPassStreamsItsStepsInOrderAndEndsAtTheGate` |
| M6_schema_unchecked | an event of another schema is read as progress/1 (`Progress.swift`) | `d34eba91` | 46715509865 | killed | `testAnUnparseableLineIsSkippedAndCountedNeverShownAsProgress` |
| M7_no_envelope_success | a crate with no envelope reads as nothing to land (`SyncPass.swift`) | `f2713e17` | 46715522834 | killed | `testACrateThatExitsWithoutAnEnvelopeIsAFailureNamingItsStatusAndLastEvent` |
| M8_status_unchecked | a successful envelope with a non zero exit reads as nothing to land (`SyncPass.swift`) | `5b0e3477` | 46715530970 | killed | `testASuccessfulEnvelopeWithAnotherExitStatusIsNeverASuccess` |
| M9_any_gate_is_landing | any step's gate reads as the landing gate (`SyncPass.swift`) | `14d94ee2` | 46715540933 | killed | `testAnEarlierStepsGateIsThatStepsWithItsStepsNeverTheLandingGate` |
| M10_ack_not_continued | a pass stopped at the acknowledgment is not continued (`SyncPass.swift`) | `214b6813` | 46715551716 | killed | `testThePassAnAcknowledgmentStopLeftIsContinuedByTheNextSync` |
| M11_night_unread | the night record's waiting pass is not passed (`SyncPass.swift`) | `f4d6c5ce` | 46715558907 | killed | `testPassRunIsPassedWhenTheNightRecordWaitsAtTheAcknowledgment` |
| M12_gates_ignored | a waiting gate leaves Sync available (`SyncPass.swift`) | `87d59208` | 46715570560 | killed | `testSyncIsUnavailableForEachBlockingGlanceStateWithItsReason` |
| M13_rekordbox_unknown_ok | rekordbox unknown leaves Sync available (`SyncPass.swift`) | `3b360257` | 46715573777 | killed | `testSyncIsUnavailableForEachBlockingGlanceStateWithItsReason` |
| M14_backup_due_at_limit | a backup exactly five days old is not due (`SyncPass.swift`) | `407df22a` | 46715584017 | killed | `testSyncIsUnavailableForEachBlockingGlanceStateWithItsReason` |
| M15_jobs_ignored | a running job leaves Sync available (`SyncPass.swift`) | `e2af1c08` | 46715590031 | killed | `testSyncIsUnavailableForEachBlockingGlanceStateWithItsReason` |

**15 of 15 killed.**
