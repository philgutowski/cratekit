# U1083, the plain words guards, measured with a Linux Swift toolchain

No Python guard changed, so `scripts/mutate.py`, which drives pytest, has no row here. The
guards are Swift, under `app/Sources/CrateEngine/`, and were measured on a fenced copy of
`app/` with a Swift 6.0.3 toolchain in the container
(`docs/solutions/workflow-issues/the-engines-swift-tests-run-in-a-cloud-container-with-a-linux-toolchain.md`):
each row's one textual change, asserted to occur exactly once, applied to the copy alone,
`swift build --build-tests` and `swift test --skip-build` run, the failing test cases read off
the log, and the file restored and checked byte for byte; git was never invoked on the tree.
Head `e1f3d7828`. Baseline: 231 tests, none failing; after the last row, none failing. W10, the guard the second fix round added, was measured on `22d41ca8c` (after main was merged in), with its own null control: baseline 249 tests, none failing, none after.
The views (`CratekitBar`) cannot build on Linux and carry no row: the Revoke alert, the Details
disclosure and the confirm's buttons are held by CI's macOS App job and by reading.

A medium card that writes nothing, so a small table on the new guards: the Approve label, the
confirm's database sentence, Revoke asking first, an unread count, an id kept under Details, an
unread phones list, the vocabulary rule itself, a refused answer, the backup check's refusal, and a no answer's words.

Result: 10 of 10 killed; the null control killed 0 at both heads.

| Row | The guard reverted | Result | Killed by |
|---|---|---|---|
| NULL_CONTROL | a comment added, a semantically empty change (`PlainWords.swift`) | survived, 0 | none |
| W1_apply_label | PlainWords.label: apply keeps its own word, Apply, not the phone's Approve (`PlainWords.swift`) | killed, 4 | `testTheSummaryLeavesWhatIsAnsweredAndSentAsItWas`, `testEachOptionIsLabelledAndWhatIsSentStaysTheOption`, `testTheConfirmSaysTheActAndWhatHappensAndNoIdOrDigest`, `testAStaleDigestTapOnTheSwipeGateRefusesAndReloads` |
| W2_confirm_says_it_writes | GateScreen.confirmation: a gate that writes the database no longer says it changes the rekordbox library (`GateScreen.swift`) | killed, 4 | `testTheSummaryLeavesWhatIsAnsweredAndSentAsItWas`, `testAnExplicitGateNeedsTheConfirmation`, `testTheConfirmSaysTheActAndWhatHappensAndNoIdOrDigest`, `testAStaleDigestTapOnTheSwipeGateRefusesAndReloads` |
| W3_revoke_cancel_runs_nothing | SwipePanel.revoke: the confirm is asked and its answer ignored, so Cancel revokes (`SwipePanel.swift`) | killed, 1 | `testRevokeRunsNothingUntilTheConfirmsRevoke` |
| W4_revoke_unread_count | RevokeQuestion: a count that could not be read is said as no swipes waiting (`Phones.swift`) | killed, 2 | `testAnEnvelopeOnStdoutIsDecoded`, `testRevokeRunsNothingUntilTheConfirmsRevoke` |
| W5_gate_run_id_kept | StatusMenu.gateLine: an approval's run id is dropped from Details rather than moved there (`StatusReading.swift`) | killed, 3 | `testTheWindowHoldsEveryLineTheOldMenuShowed`, `testEveryFixtureIsPlainOutsideDetailsAndKeepsEveryIdUnderIt`, `testTheMenuListsEachSourceInOrder` |
| W6_phone_unread_not_unpaired | StatusMenu.phoneName: a phones list not read yet reads as a phone no longer paired (`StatusReading.swift`) | killed, 3 | `testTheSwipesAreNamedByThePhonesLabelOrItsIdSaidAsSuch`, `testTheSwipesWaitingFixtureSaysWhatWaitsWhyAndTheLastApply`, `testSwipeFactsShowEachPhoneWhyTheyWaitAndTheLastApply` |
| W7_is_plain_engine_words | PlainWords.isPlain: the engine's own words (gate, run, digest, verb, actor, acknowledgment, answers) pass (`PlainWords.swift`) | killed, 1 | `testTheWordsTheMenuForbidsAreCaught` |
| W8_refused_answer_says_done | GateResult.opening: an answer the engine refused opens with Done. (`GateSummary.swift`) | killed, 1 | `testAnAnswerOpensWithAPlainSentenceAndKeepsTheEnvelopeForDetails` |
| W9_too_old_said | AcknowledgmentOutcome.lines: a refusal over a backup five days old is said as could not be checked (`GateSession.swift`) | killed, 1 | `testTheBackupCheckSaysConfirmedAndTheAgesInTheLibrarysWords` |
| W10_no_answer_says_the_plan | GateScreen.confirmation: a no answer says the plan's sentence, round one's defect, over an answer that writes nothing this approval plans (`GateScreen.swift`) | killed, 2 | `testAnExplicitGateNeedsTheConfirmation`, `testTheConfirmSaysTheActAndWhatHappensAndNoIdOrDigest` |

W4 also failed `CrateRunnerTests.testAnEnvelopeOnStdoutIsDecoded`, a process test that reads a pipe and
is not touched by the row; it counts among the kills as the driver read it, and the row is killed
by `testRevokeRunsNothingUntilTheConfirmsRevoke` alone in any case.
