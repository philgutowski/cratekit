---
title: The menu bar app's Sync shows a clean "nothing to land" over a no_op pass whose rows failed or warned
found: at the review of #1086, U967, 2026-12-01.
issue: no
---

**The mechanism.** `SyncEnding` in `app/Sources/CrateEngine/SyncPass.swift` maps every `sync land` envelope that ends `no_op` with exit 0 to `nothingToLand`, and the menu shows the step it ended at and nothing else. A pass whose every download was refused ends `no_op` with a failing `sync.land.download` row and the `sync-land-download-refused` warning, and a pass with nothing new and one intake job left open ends `no_op` with a failing `sync.land.left-open` row; neither the failing rows nor the warnings reach the menu.

**Measured cost.** Driven by the round one reviewer over the sync land fakes: both read as "Sync found nothing to land". Phillip is not told that tracks were refused or a job was left open, though the envelope says so. Not BLOCKING, since the verb's own outcome is `no_op`.

**Closes when:** the ending shows each failing check row and each warning under "nothing to land". Ledger only: wording in the app, and the gate view card (#1087) reads the same envelopes.
