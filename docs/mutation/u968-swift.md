# U968, the gate window's Swift guards, measured on the App workflow

No container compiles Swift, so `scripts/mutate.py` cannot measure the guards
the gate window added under `app/Sources/CrateEngine/`. Each was reverted alone
in its own commit on the fix head `645929e5`, pushed in turn to the one branch
`cloud/1087-mutants` (force pushed, so U967's fifteen stale branches are not
repeated, `u967-f`), and read on the App workflow's push run on that commit; a
row is killed when the run failed at its Test step, and the tests named are the
ones the log reports as failed. Each mutant differs from `645929e5` by its one
textual change in one file, applied by a script that asserted the old text
occurs exactly once. The head itself is green (run 46728911530, 97 XCTests).

The rows are the card's guards: the confirmation and what it binds, the
landing's verdict and the options it holds back, a missing screen, the answer's
digest, actor and continuation, the moved and the stale reload, nothing
answered twice, the latest load shown, and the acknowledgment's actor, refusal
and continuation. The Python change is fixtures and their tests alone, so it
carries no row. Result: 22 of 22 killed, no zero row.

| Row | The guard reverted | Commit | Run | Result | Killed by |
|---|---|---|---|---|---|
| M1 | a confirmation is taken whatever screen it was given on (`GateSession.swift`) | `0cd49069` | 46729301308 | killed | `testAConfirmationGivenOnAnotherScreenAsksAgainAndSendsNothing` |
| M2 | no option asks a confirmation (`GateSession.swift`) | `e0c770be` | 46729318618 | killed | `testAConfirmationGivenOnAnotherScreenAsksAgainAndSendsNothing`, `testAnExplicitGateNeedsTheConfirmation` |
| M3 | an explicit gate's no answer asks no confirmation (`GateScreen.swift`) | `39c7115b` | 46729332222 | killed | `testAnExplicitGateNeedsTheConfirmation` |
| M4 | a gate that is not explicit asks no confirmation for apply (`GateScreen.swift`) | `44cc3c8f` | 46729349194 | killed | `testAnExplicitGateNeedsTheConfirmation` |
| M5 | the app may apply over a rehearsal that differs in writes (`GateScreen.swift`) | `b12d16f0` | 46729364956 | killed | `testALandingAtEachVerdictEnablesApplyOnlyForEqualAndPaths`, `testALandingWhoseVerdictIsNotShownAppliesNothing`, `testApplyOnAWritesLandingIsRefusedAndSendsNothing` |
| M6 | the app may not apply over a rehearsal that differs only in paths (`GateScreen.swift`) | `13f9d915` | 46729379977 | killed | `testALandingAtEachVerdictEnablesApplyOnlyForEqualAndPaths` |
| M7 | abort is held back with apply on a landing the app may not apply (`GateScreen.swift`) | `a92527fc` | 46729396413 | killed | `testALandingAtEachVerdictEnablesApplyOnlyForEqualAndPaths`, `testALandingWhoseVerdictIsNotShownAppliesNothing` |
| M8 | no option is held back by the verdict (`GateScreen.swift`) | `830e898c` | 46729414557 | killed | `testALandingAtEachVerdictEnablesApplyOnlyForEqualAndPaths`, `testALandingWhoseVerdictIsNotShownAppliesNothing`, `testApplyOnAWritesLandingIsRefusedAndSendsNothing` |
| M9 | a landing whose verdict is not shown reads as equal (`GateScreen.swift`) | `7f7e28b8` | 46729431108 | killed | `testALandingWhoseVerdictIsNotShownAppliesNothing` |
| M10 | a gate with no screen to show offers its options (`GateScreen.swift`) | `d3cd1a15` | 46729447658 | killed | `testAMissingScreenOffersNoAnswer` |
| M11 | the answer names no digest (`GateSession.swift`) | `233d995d` | 46729464380 | killed | `testATapSendsTheDigestShownAndTheAppActor` |
| M12 | the answer is recorded as session, not app (`GateSession.swift`) | `b62ad97c` | 46729480808 | killed | `testATapSendsTheDigestShownAndTheAppActor` |
| M13 | the answer does not continue the run (`GateSession.swift`) | `17802a3b` | 46729502822 | killed | `testATapSendsTheDigestShownAndTheAppActor` |
| M14 | a stale continuation is shown as an ending, not reloaded (`GateSession.swift`) | `a2aef4a6` | 46729513958 | killed | `testAStaleAnswerFromTheContinuedVerbReloadsTooAndSendsNothingMore` |
| M15 | a moved offer is shown as an ending, not reloaded (`GateSession.swift`) | `1076e523` | 46729532828 | killed | `testAStaleRefusalReloadsTheScreenAndSendsNothingMore` |
| M16 | an answered gate stays answerable from the view (`GateSession.swift`) | `5b9dc7d2` | 46729551049 | killed | `testATapSendsTheDigestShownAndTheAppActor` |
| M17 | a late load replaces the screen opened after it (`GateSession.swift`) | `aaf3e45e` | 46729566385 | killed | `testALateLoadNeverReplacesTheScreenOpenedAfterIt` |
| M18 | a refused acknowledgment continues the pass (`GateSession.swift`) | `837fd2e1` | 46729582813 | killed | `testTheTooOldRefusalShowsItsRemedyAndContinuesNothing` |
| M19 | the pass continued is not the stop's (`GateSession.swift`) | `ec1cdc36` | 46729595783 | killed | `testTheAckFixtureContinuesThePassWithItsPassRun` |
| M20 | the pass continues while the glance allows none (`GateSession.swift`) | `0aeca702` | 46729614050 | killed | `testTheAckFixtureContinuesThePassWithItsPassRun` |
| M21 | the acknowledgment is minted as session, not app (`GateSession.swift`) | `19e0a62f` | 46729629672 | killed | `testTheAckFixtureContinuesThePassWithItsPassRun` |
| M22 | a refused acknowledgment is not read as refused, with its remedy (`GateSession.swift`) | `451e916b` | 46729644942 | killed | `testTheTooOldRefusalShowsItsRemedyAndContinuesNothing` |
