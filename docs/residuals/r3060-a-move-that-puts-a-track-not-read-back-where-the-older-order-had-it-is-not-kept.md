---
title: A move a person makes of a track Tidal gives no title, between a stopped sync pair and the sync that finishes it, is not kept where it reads as unmoved against the older order
found: at the build of R-3060, #1874, 2026-12-24.
issue: yes
---

**The mechanism.** At the sync that finishes a stopped order with a side skipped, a track not read is kept as
moved only where it stands elsewhere than in the order last kept, by the fewest moves (`pair_write._unseen`,
R-3042). R-3060 takes a move away from a person where the stop's own moves explain it, and never adds one. So a
move made off the way those moves went, to a place that reads as unmoved against that older order, is still not
kept, though the stopped moves say that a person made it. R-3050 is of the same function by another path, a
track not read at several skipped syncs and no stop.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3060. A pair synced as 1, 2,
3, 4; rekordbox put to 3, 1, 4, 2 and the sync stopped once every move had landed; track 2 served with no title
and Tidal put to 2, 3, 1, 4, off that way; a sync that skipped rekordbox finished the order; then 2 reads and
rekordbox is put to 4, 1, 2, 3: both sides end 4, 1, 2, 3, where Tidal's order, 2, 3, 1, 4, should lead as both
sides had changed. Four of 90 random histories end so, on `main` and on the branch alike. Without the
later order in rekordbox nothing is lost. No track is lost.

**Closes when:** a track off the way those moves went, while the ones that read are on it, is kept as moved, and no
older list Tidal serves again reads so, driven through `sync pair`. An issue: the order a person made on Tidal
is undone and the pair said synced.
