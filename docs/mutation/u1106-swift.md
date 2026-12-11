# U1106, the settled sync ending's guards, measured with a Linux Swift toolchain

No Python guard changed, so `scripts/mutate.py`, which drives pytest, has no row here. The
guards are Swift, in `app/Sources/CrateEngine/SyncSettled.swift`, and were measured on a fenced
copy of `app/` with a Swift 6.0.3 toolchain in the container
(`docs/solutions/workflow-issues/the-engines-swift-tests-run-in-a-cloud-container-with-a-linux-toolchain.md`):
each row's one textual change, asserted to occur exactly once, applied to the copy alone,
`swift build --build-tests` and `swift test --skip-build` run, the failing test cases read off
the log, and the file restored and checked byte for byte; git was never invoked on the tree.
Code as at `b89f91156`, the review fix commit. Baseline: 317 tests, none failing.

A small card that writes nothing, so a small table on the new guards: the runs the app is
answering, an unreadable record, round one's refused answer, the exit status, Dismiss, the pair
sentence, a moved offer and when `Last sync` is dated.

Result: 8 of 8 killed; the null control killed 0.

| Row | The guard reverted | Result | Killed by |
|---|---|---|---|
| NULL_CONTROL | a comment added, a semantically empty change | survived, 0 | none |
| M1_answering_read_as_answered | reread: a run the app is answering counts as not listed | killed, 1 | `testAReadingWhileTheAppsAnswerRunsLeavesItsGateAndPairs` |
| M2_unreadable_record_read_as_answered | reread: a run whose record cannot be read counts as answered | killed, 1 | `testARunWhoseRecordCannotBeReadIsNotReadAsAnswered` |
| M3_refused_read_as_elsewhere | reread: a gate gone after a refused answer reads as answered elsewhere | killed, 1 | `testARefusedApproveStaysRefusedWhenItsGateIsGoneAtTheNextRead` |
| M4_nonzero_exit_landed | answered: an ok envelope exiting non zero reads as landed | killed, 1 | `testAnEnvelopeThatIsNotASuccessOrExitsNonZeroIsNeverLanded` |
| M5_dismiss_reads_landed | answered: a Dismiss reads as landed | killed, 1 | `testADismissReadsAsNothingWritten` |
| M6_pair_sentence_kept | reread: a pair step no longer listed keeps its sentence | killed, 3 | `testAPairStepDroppedKeepsWhatItHoldsForYourChoice`, `testAReadingWhileTheAppsAnswerRunsLeavesItsGateAndPairs`, `testThePairSentenceIsDroppedOnceNoPairGateWaits` |
| M7_moved_offer_refused | answered: a moved offer is named as a refusal | killed, 1 | `testAMovedOfferOrTheRunsNextGateChangesNothing` |
| M8_settled_never_dated | SyncShown.show: Last sync keeps the pass's time when the landing settles | killed, 2 | `testAReadingWhileTheAppsAnswerRunsLeavesItsGateAndPairs`, `testARefusedApproveStaysRefusedWhenItsGateIsGoneAtTheNextRead` |

`CrateRunnerTests.testOutputLargerThanAPipeBufferIsReadWhole` (M3, M7) and
`testAnEnvelopeOnStdoutIsDecoded` (M3) also failed on those runs while the Python battery ran
beside the driver; neither touches the rows' code, both are the pipe timing the solutions entry
names, and each row is killed by its `SyncSettledTests` case alone.
