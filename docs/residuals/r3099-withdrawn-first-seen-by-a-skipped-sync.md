---
title: A track Tidal withdrew that a sync skipping a side was the first to miss goes last in rekordbox once it is back last
found: building R-3099, #1917, 2026-12-26.
issue: yes
---

**The mechanism.** A row keeps its place where the record says the service withdrew its track (`pairs.Pair.kept_off`), and only a sync that writes both sides records that. Where the first sync after the withdrawal skipped a side, the record still has the track at its old place, so back last it reads as moved there by a person, and Tidal's order leads.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t3` withdrawn, one sync with rekordbox skipped, then `t3` back last, read or not: both sides end 1, 2, 4, 3. With no side skipped they end 1, 2, 3, 4. No track is lost.

**Closes when:** a sync that skips a side keeps which tracks it found withdrawn, driven through `sync pair`. An issue: an order in rekordbox is undone and the pair said synced.
