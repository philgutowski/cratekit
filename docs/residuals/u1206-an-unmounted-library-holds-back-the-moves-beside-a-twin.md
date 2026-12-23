---
title: With the library volume away, one track to look for in the files refuses the whole twins backfill, its moves included
found: at the review of #1752, U1206, 2026-12-23.
issue: no
---

**The mechanism.** `track_rows.TrackRows` refuses `library-volume-unmounted` for the first track the database names nowhere, and the refusal ends the run, so a twin that only moves to its home, which reads no file, is not offered either. `sync twins --moves` (U1204) plans the moves alone and opens no file, so it still offers them.

**Measured cost.** Driven on a fixture with the music folder removed: a move planned beside a playlist of one unfound track is not shown. Mounting the volume and running again shows both. The same walk is made twice for one job by hand, once by the job's check and once by the plan, the second served from what the process remembers of each unchanged file; its time on a large volume was not measured.

**Closes when:** a playlist whose tracks could not be looked for is left by name and the rest of the plan stands. Ledger only: the cure is to mount the drive, and nothing is written meanwhile.
