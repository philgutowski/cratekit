---
title: The menu bar app reads the rehearsal's verdict from a summary shape main does not yet write
found: at the review of #1086, U967, 2026-12-01.
issue: no
---

**The mechanism.** `SyncEnding` reads `data.summary.rehearsal.verdict`, the object U964 (#1083) adds to `sync land`'s summary. On `main` when U967 landed, U964 had not landed: the gate's summary carries no `rehearsal` key, and `tail.rehearse` writes a digest string. `SyncTests.testTheRehearsalsVerdictIsNamedWhenTheSummaryCarriesOne` builds the object by hand.

**Measured cost.** Until U964 lands, the menu names no verdict at the landing gate, which is what the summary says. Once it lands, the verdict line is read from a shape the tests invented rather than one a fixture recorded.

**Closes when:** U964 is on `main`, `tests/test_app_fixtures.py` is regenerated so `sync_land_gate.json` carries the real verdict, and the Swift test reads it from the fixture. Ledger only: the gate view card (#1087) depends on both and regenerates the fixtures.
