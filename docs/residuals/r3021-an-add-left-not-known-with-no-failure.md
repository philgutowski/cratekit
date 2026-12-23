---
title: A sync pair served its old list after an add that was answered and left not known records the pair without that track and loses the order owed
found: the build of R-3021, #1837, 2026-12-23.
issue: yes
---

**The mechanism.** R-3021 doubts a later refusal only of a track whose add request was sent and
never answered. Three adds were answered, leave a track not known and are not doubted: one that
did not name it, its read back from before the add (R-2941); one whose read back failed
(R-2982); and one that landed, raised and was answered on its retry, which names nothing. Where
the old list is then served under its old count, the read back reads the track as refused.

**Measured cost.** The first was driven on fakes through `sync pair`, the same before R-3021.
Three tracks in the order 1, 3, 2 in rekordbox, 3 newly added; Tidal added it, left it out of its
answer and served the list from before. The next sync, served that list again, said the pair
synced; the one after, served right, put rekordbox back to 1, 2, 3. No track is lost. The other
two were not driven.

**Closes when:** such a track is held as one whose add was never answered is. That also holds for
up to six hours a pair whose track Tidal really refused, which the next right reading settles
today and the suites on R-2982 pin, so the card says which is wanted. An issue: the pair is said
to be synced and the order a person made is undone.
