# U1064, the gate window's summary guards, measured on the App workflow

No container compiles Swift, so `scripts/mutate.py` cannot measure the guards
the summary added under `app/Sources/CrateEngine/`. Each was reverted alone in
its own commit on the head `3f24ee2a`, pushed in turn to the one branch
`cloud/1352-mutants` (force pushed, so no stale branch is added per row, as
`u1041-mutation-branches-left-on-origin` asks), and read on the App
workflow's push run on that commit; a row is killed when the run failed at its
Test step, and the tests named are the ones the log reports as failed. Each
mutant differs from its head by its one textual change in one file, applied by
a script that asserted the old text occurs exactly once. The head itself is
green (run 47047914556).

A medium card that writes nothing, so a small table on the new guards: what
the window offers and what Return answers, the summary withheld from a screen
not kept, the vocals answer read off its line, the result's zeros and its other
warnings, the cut in Details, no count from a cut list, and the sentence that
withholds Apply. The Python change is fixtures and string checks alone and
carries no row.

Result: 9 of 9 killed. M3 first survived (run 47048026269, green): the only
missing screen fixture is not a landing, so no test reached a landing whose
screen was not kept. `testAGateWithNoMappingFallsBackToItsFacts` gained that
case at `11299597` (green, run 47048555673), and M3b, the same mutant on that
head, is killed.

| Row | The guard reverted | Commit | Run | Result | Killed by |
|---|---|---|---|---|---|
| M1 | a summarised gate offers every option, the unanswerable among them (`GateScreen.swift`) | `41fde2db` | 47047927325 | killed | `testAWritesLandingSaysSoAndOffersNoApply`, `testAnUnknownVerdictWordOffersNoApply`, `testEachLandingVerdictOffersApplyExactlyWhereTheEngineLetsTheAppApply`, `testTheSummaryLeavesWhatIsAnsweredAndSentAsItWas` |
| M2 | Apply is the default whether or not it can be answered (`GateScreen.swift`) | `b67c78bb` | 47047975628 | killed | `testAWritesLandingSaysSoAndOffersNoApply`, `testAnUnknownVerdictWordOffersNoApply`, `testEachLandingVerdictOffersApplyExactlyWhereTheEngineLetsTheAppApply` |
| M3 | a screen that was not kept is summarised (`GateScreen.swift`) | `82d49b54` | 47048026269 | survived | none, see above |
| M3b | the same, on `11299597` | `4dbf0df6` | 47048558701 | killed | `testAGateWithNoMappingFallsBackToItsFacts` |
| M4 | a vocals item is said without reading its yes or no (`GateSummary.swift`) | `8a738ba7` | 47048074883 | killed | `testEachSwipeKindIsSaidInWords` |
| M5 | the apply result keeps its clauses of only zeros (`GateSummary.swift`) | `25230759` | 47048122845 | killed | `testOnlyTheSwipeAppliedWarningHasAPlainResult`, `testTheApplyResultSaysWhatHappenedAndDropsTheZeros` |
| M6 | the apply result drops every other warning (`GateSummary.swift`) | `8eefe513` | 47048169729 | killed | `testOnlyTheSwipeAppliedWarningHasAPlainResult` |
| M7 | Details lose the cut marker (`GateScreen.swift`) | `d8147d8a` | 47048216889 | killed | `testDetailsKeepTheCutThePromptAndWhatTheGateIs` |
| M8 | a landing whose items were cut says no track gets the vocal tag (`GateSummary.swift`) | `ba625fff` | 47048263630 | killed | `testACutListSaysNoCountOfWhatItMayHaveLeftOut` |
| M9 | a landing the verdict forbids loses the sentence saying so (`GateSummary.swift`) | `e611e7cc` | 47048309523 | killed | `testAWritesLandingSaysSoAndOffersNoApply`, `testAnUnknownVerdictWordOffersNoApply`, `testEachLandingVerdictOffersApplyExactlyWhereTheEngineLetsTheAppApply` |

Not measured: the view's own layout (the bar below the scroll, Details closed,
capital labels), which no test target reaches; filed as
`docs/residuals/u1064-gate-window-view-requirements-read-not-run.md`.
