---
title: A night pass that stopped and names a pass to continue is not continued by the menu bar app's Sync
found: at the review of #1086, U967, 2026-12-01.
issue: no
---

**The mechanism.** The card asks Sync to pass `--pass-run` when the night record "names a pass to continue". `sync_night._continued` reads that from the record's `continue_pass`, on an outcome of `stopped`, but the glance's `night` carries only `outcome`, `line`, `gate_run`, `pass_run` and `staging` (`status_glance.NIGHT_FIELDS`). So `SyncAvailability.passToContinue` continues only a night pass `waiting-at-acknowledgment`, its `pass_run`; it does not guess from `pass_run` on a `stopped` record, since not every stopped pass continues.

**Measured cost.** Unmeasured on a real night: the record was built by hand. A Sync after such a night starts a fresh pass; the next night firing still continues the stopped one.

**Closes when:** the glance carries `continue_pass` and the app passes it. Ledger only, an engine change for a later card.
