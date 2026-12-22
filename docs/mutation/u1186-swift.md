# U1186, the app's gate answers, measured with a Linux Swift toolchain

No Python source changed, so `scripts/mutate.py`, which drives pytest, has no row here. The
guards are Swift, in `app/Sources/CrateEngine/GateScreen.swift`, `GateSummary.swift` and
`ScheduleReading.swift`. They were measured on a fenced copy of `app/` with a Swift 6.0.3
toolchain in the container
(`docs/solutions/workflow-issues/the-engines-swift-tests-run-in-a-cloud-container-with-a-linux-toolchain.md`).
For each row:

- its one textual change, asserted to occur exactly once, was applied to a fresh copy alone;
- `swift build --build-tests` and `swift test --skip-build` were run;
- the failing test cases were read off the log.

The checkout was never edited. Row M1 also ran `tests/test_app_never_applies.py`'s check,
`held(never_applied(text))`, over the mutated source. Code as at `f787a255a`, the review fix
commit. Baseline: 327 tests, none failing.

A medium card that writes nothing, so a table of about ten rows on the new guards:

- the never applies set, its unavailable line and its offered options;
- the pair gate's verdict read, its narrower rule and its refusal of no rehearsal;
- the kept rows' count, their cut list and their listing;
- the retry's unknown reading.

Result: 10 of 10 killed; the null control killed 0.

| Row | The guard reverted | Result | Killed by |
|---|---|---|---|
| NULL_CONTROL | a comment added, a semantically empty change | survived, 0 | none |
| M1_unland_not_in_set | `appNeverApplies` no longer names `intake.unland.confirm`, so the app offers Apply there again | killed, 1, and the Python check | `testAFalseMatchRemovalOffersAbortAloneAndNamesTheTerminalCommand`; `held` raised |
| M2_never_applied_answerable | `unavailable`: a gate the app never applies lets every option be answered | killed, 2 | `testAFalseMatchRemovalOffersAbortAloneAndNamesTheTerminalCommand`, `testTheSummaryLeavesWhatIsAnsweredAndSentAsItWas` |
| M3_never_applied_offers_all | `offeredOptions`: a gate the app never applies still shows Apply, disabled | killed, 2 | `testAFalseMatchRemovalOffersAbortAloneAndNamesTheTerminalCommand`, `testTheSummaryLeavesWhatIsAnsweredAndSentAsItWas` |
| M4_pair_reads_no_verdict | `verdictGates` back to the landing's gate alone, so the pair gate reads no verdict | killed, 3 | `testAPairGateApprovesOnlyOverAnEqualRehearsalOrOneNotRequired`, `testARehearsedPairGateWithKeptRowsCountsThemAndListsEachUnderItsPlaylist`, `testTheRekordboxPairGateSaysEachTwinsTracksAddedTakenOffAndQueued` |
| M5_pair_takes_paths | `mayApply`: the pair gate takes the landing's verdicts, `differs-in-paths` among them | killed, 1 | `testAPairGateApprovesOnlyOverAnEqualRehearsalOrOneNotRequired` |
| M6_pair_takes_none | `pairMayApply` allows a plan with no rehearsal kept | killed, 2 | `testAPairGateApprovesOnlyOverAnEqualRehearsalOrOneNotRequired`, `testTheRekordboxPairGateSaysEachTwinsTracksAddedTakenOffAndQueued` |
| M7_kept_not_counted | `pairs`: the headline never counts the kept rows | killed, 1 | `testARehearsedPairGateWithKeptRowsCountsThemAndListsEachUnderItsPlaylist` |
| M8_kept_cut_read_as_none | `pairs`: a kept count off a cut items list is said as it reads | killed, 1 | `testAKeptCountOffACutItemsListIsSaidAsNotShownNeverAsNone` |
| M9_kept_not_listed | `pairs`: the kept tracks are not listed under their playlist | killed, 1 | `testARehearsedPairGateWithKeptRowsCountsThemAndListsEachUnderItsPlaylist` |
| M10_retry_unread_as_none | `NightRetry`: a missing retry key reads as none pending | killed, 1 | `testARetryThatCannotBeReadIsSaidNotShownNeverNone` |

`CrateRunnerTests.testAnEnvelopeOnStdoutIsDecoded` also failed on M2's run. It does not touch
the row's code; it is the pipe timing the solutions entry names. The row is killed by its gate
tests alone.

The driver's Python check ran on M10 by a prefix match, over a file it does not read. That
result is left out of `u1186-swift.json`.
