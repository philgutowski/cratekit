---
title: A sync pair served its old list after an add left not known with no failure records the pair without that track and loses the order owed
found: the build of R-3021, #1837, 2026-12-23.
issue: yes
---

**The mechanism.** R-2941 leaves a pair pending where an add's answer did not name a track and
the read back was from before the add. R-3021 doubts a later refusal only of a track whose
add failed, so this one is not doubted. If the next sync is served the old list under its old
count, the add asked again names nothing and the read back, as old, reads the track as refused.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3021. Three tracks in
the order 1, 3, 2 in rekordbox, 3 newly added; Tidal added it, left it out of its answer and
served the list from before. The next sync, served that list again, said the pair synced; the one
after, served right, put rekordbox back to 1, 2, 3. No track is lost.

**Closes when:** a track left not known by an add that was answered is held as one whose add
failed is. That also holds for up to six hours a pair whose track Tidal really refused beside
a stale read back, which the next sync settles today, so the card says which is wanted. An
issue: the pair is said to be synced and the order a person made is undone.
