---
title: A track a person took off Tidal, a sync with Tidal skipped took out of rekordbox, and the person then put back on Tidal is taken off there again
found: building R-3151, #1977, 2026-12-27.
issue: yes
---

**The mechanism.** A sync that skips a side records no snapshot, and nothing it keeps says it took the row out of rekordbox itself. The next one finds the track in the snapshot, on Tidal and not in rekordbox, and reads that as a person taking the row out there since, whatever date Tidal gives the track. With rekordbox skipped instead, or no side skipped, the track is kept.

**Measured cost.** Driven on fakes through `sync pair`, on `main` at `f78c7e27d`: a pair synced as 1, 2, 3, 4, `t3` taken off Tidal by a person, one sync with Tidal skipped, `t3` put back last on Tidal and dated a minute after that sync: the next sync takes it off Tidal, and neither playlist has it. The gate shows the removal. R-3090 is the same row over an old list from Tidal, where it comes back.

**Closes when:** the next sync keeps a track Tidal dates later than the sync that took its row out, driven through `sync pair`. An issue: a track a person put back leaves both playlists.
