---
title: A track sync pair downloaded whose landing a restore undid waits with no verb named to land it again
found: at the review of #2002, U1220, 2026-12-29.
issue: yes
---

**The mechanism.** `sync pair` queues a track the library lacks once, and reads its job as holding it for as long as the job did not fail, since a finished job is one downloaded and perhaps not landed yet. A restore to before the landing takes its row out of the collection and leaves the job finished, so every later sync says the track is queued and not in the library yet.

**Measured cost.** Driven in the review with the row and the job set by hand: after `crate restore run`, two syncs planned nothing for the track. It stays on Tidal and in no rekordbox playlist. Since U1220 the restore, the sync and the guide say it waits until it is landed again. How to land it again was not driven, nor whether its file is still where the landing took it from.

**Closes when:** the restore or the sync names each such track with the command that lands it again, or the sync queues again one whose landing the log says was undone. Earns an issue, since a sync cannot finish the pair by itself.
