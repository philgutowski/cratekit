---
title: A track Tidal withdrew that a sync skipping a side was the first to miss is taken out of rekordbox once Tidal offers it again and does not list it
found: building R-3151, #1977, 2026-12-27.
issue: yes
---

**The mechanism.** A whole sync records which tracks the service withdrew (`pairs.Pair.kept_off`), and no later one asks the catalogue about them: each row stays until its track is listed again or a person takes the row out. A sync that skips a side records none, so the next asks again, and a track offered by then and not on the playlist reads as one a person took off.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t3` withdrawn, one sync with rekordbox skipped, then `t3` offered again and not listed: the next sync takes 3 out of the rekordbox playlist. With no side skipped it stays. The gate shows the removal.

**Closes when:** the next sync keeps such a row, without keeping one whose track Tidal listed again and a person then took off, or that end is chosen and the guide says so. R-3151 left it, since its card asks for the row's place alone. An issue: a row leaves a playlist nobody took it out of.
