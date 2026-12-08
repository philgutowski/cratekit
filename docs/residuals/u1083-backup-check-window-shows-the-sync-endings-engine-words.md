---
title: The backup check window still shows the sync ending's own lines in view, acknowledgment, pass and a terminal command among them
found: at the review of #1409, U1083, 2026-12-08.
issue: no
---

**The mechanism.** U1083 rewords the backup check in the approval window
(`GateView.acknowledgmentView`): its heading, its sentence, its button and the
check's result. Below them the window shows `sync.lines` in view, the
`SyncEnding.lines` of the stop, which read `Sync stopped at the backup
acknowledgment`, that the pass waits on the backup acknowledgment, and the
engine's steps naming `crate session ack`. The brief asks that window to stop
saying acknowledgment and pass. `SyncEnding.lines` is U1082's (#1408), whose
brief moves the ending's ids, exit status and the engine's steps under a
Details disclosure.

**Measured cost.** Driven by the review with the `sync_land_acknowledgment`
fixture: the words are shown, nothing false is said and nothing is lost. A
wording gap only.

**Closes when:** the ending's lines read in plain words with the engine's
steps under Details, which U1082 does; the backup check window then shows
them as they are. Ledger only.
