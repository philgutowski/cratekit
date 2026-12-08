---
title: The plain words walk reads the window's sections and the menu, not the lines the window appends from the app's own models
found: at the review of #1409, U1083, 2026-12-08.
issue: no
---

**The mechanism.** `PlainWordsTests.testEveryFixtureIsPlainOutsideDetailsAndKeepsEveryIdUnderIt`
walks `DetailSections.of` over every status fixture, with a good reading and
after a failed one, and every menu title. The Cratekit window also appends
lines the views build from the app's own models, the schedule's, the sync
pass's progress and ending, the swipe service's, the stuck apply's, the phone
reach sentences and the last Dismiss, and the approval window shows the sync
lines at the backup check; those are tested where they are made, not by this
walk, so a new string there is not held to the vocabulary.

**Measured cost.** None driven; a coverage gap in a test, maintainer facing.

**Closes when:** the window's appended lines are built in the engine as one
list per section and the walk reads that list. Ledger only.
