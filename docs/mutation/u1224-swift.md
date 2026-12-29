# U1224, the approval window's order lines, measured with a Linux Swift toolchain

`scripts/mutate.py` drives pytest, so the Swift guard, `GateSummary.orderChange` in
`app/Sources/CrateEngine/GateSummary.swift`, was measured apart, on a fenced copy of `app/` with
a Swift 6.0.3 toolchain in the container
(`docs/solutions/workflow-issues/the-engines-swift-tests-run-in-a-cloud-container-with-a-linux-toolchain.md`).
For each row its one textual change, asserted to occur exactly once, was applied alone, the tests
were built and the whole suite run, and the failing cases were read off the log. The checkout was
never edited. Baseline: 335 tests, none failing. The Python rows are `u1224.md`.

Result: 4 of 4 killed; the null control killed 0.

| Row | The guard reverted | Result | Killed by |
|---|---|---|---|
| NULL_CONTROL | a comment added | survived, 0 | none |
| S1_counted_as_none | a counted move reads as no change | killed, 2 | `testAnOrderMadeInRekordboxSaysHowManyAccountTracksMove`, `testAnOrderMadeOnTidalSaysHowManyRekordboxTracksMoveNeverNoTrackChanges` |
| S2_uncounted_as_none | an older plan's order with no count reads as no change | killed, 1 | `testAnOlderPlanWithAnOrderAndNoCountSaysTheOrderChanges` |
| S3_unknown_as_none | an order a cut screen may have left out reads as no change | killed, 1 | `testAnOlderPlanCutShortSaysTheOrderIsNotShownNeverNoTrackChanges` |
| S4_wrong_side | the account's gate reads rekordbox's count | killed, 2 | `testAnOlderPlanWithAnOrderAndNoCountSaysTheOrderChanges`, `testAnOrderMadeInRekordboxSaysHowManyAccountTracksMove` |
