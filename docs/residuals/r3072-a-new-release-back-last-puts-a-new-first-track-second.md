---
title: Where a new release of a track Tidal withdrew is back last with no title or artist and its row is first in rekordbox, a track put first on Tidal ends second on both sides
found: at the build of R-3072, #1884, 2026-12-25.
issue: yes
---

**The mechanism.** R-3051 leaves such a row where it is by leaving its key out of the order the merge is given, and the merge puts a row the account's order lacks straight behind its neighbour in rekordbox, or first where it has none, ahead of a track new on Tidal that stands there. R-3072 gives the same release back last its place behind such a track; its card kept a new release as it was.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t1` withdrawn and synced, then Tidal at 5, 2, 3, 4 and a new release of 1, that one with no title. Rekordbox was left at 1, 5, 2, 3, 4, and once it read Tidal was put to the same. No track is lost.

**Closes when:** a new release held to the record's place goes behind a track new on Tidal listed ahead of it, as the same release does, driven through `sync pair`. An issue: a place a person gave a track on Tidal is undone and the pair said synced.
