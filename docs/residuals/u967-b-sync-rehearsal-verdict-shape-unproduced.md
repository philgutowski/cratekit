---
title: The menu bar app's rehearsal verdict is recorded from the real verb only as none
found: at the review of #1086, U967, 2026-12-01.
issue: no
---

**The mechanism.** `SyncEnding` reads `data.summary.rehearsal.verdict`, the object U964 (#1083) gave `sync land`'s summary. U964 landed while U967 was in review, and `sync_land_gate.json` was regenerated over it: the sync land suite's fakes land on the xml bridge, where no rehearsal runs, so the one verdict a fixture records is `none`. A matched or differing verdict is read by `SyncTests.testTheRehearsalsVerdictIsNamedWhenTheSummaryCarriesOne` from a summary changed by hand.

**Measured cost.** None driven: the menu names whatever word the summary carries. Only a native intake tree's verdict is untested from a recorded envelope.

**Closes when:** `tests/test_app_fixtures.py` records a gate fixture over a native intake tree with a rehearsal that ran. Ledger only; the gate view card (#1087) reads the same verdict.
