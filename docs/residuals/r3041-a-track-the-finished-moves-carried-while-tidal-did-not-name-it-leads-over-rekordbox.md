---
title: A track the finished moves of a stopped sync pair carried while Tidal gave it no title is read as moved by a person, and an order made in rekordbox since is undone
found: at the merge of R-3042 into R-3041, #1853, 2026-12-24.
issue: yes
---

**The mechanism.** A sync that skips a side judges a track it could not read by where Tidal lists it against the order kept before (R-3042, `pair_write._unseen`). Where that sync finishes a stopped write's order, the moves between the two were our own, the stop's or that sync's, and nothing there says so: a track they carried is kept as moved by a person. Once it reads, Tidal's order leads for it. R-3050 is of the same function, by another path: tracks not read at several skipped syncs, and no stop.

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3, 4; rekordbox put to 2, 4, 1, 3, the sync stopped at its first move, and track 4 served with no title while a sync that skipped rekordbox finished it; then 4 reads and rekordbox is put to 2, 1, 4, 3: the next sync leaves both sides 2, 4, 1, 3. Over 56 such histories with the order made in rekordbox, 32 end so with #1853, and the same 32 on `main` before it, whether or not Tidal served an older list between. With the order made on Tidal instead, all 56 end right with #1853 and none did before. No track is lost.

**Closes when:** a track not read at the sync that finishes a stopped order is kept as moved only where it stands off the way those moves went, driven through `sync pair`, and a move a person made of it off that way still leads. An issue: the order a person made is undone and the pair said synced.
