---
title: After a sync pair stopped at its add with an order still owed to Tidal, a person's move there of the added track alone is undone by the next sync
found: at review round one of R-3044, #1856, 2026-12-24.
issue: yes
---

**The mechanism.** Whether a stop's add landed is not known, so where it owed Tidal an order the next plan sets that track aside when it asks whether Tidal still stands as the stop left it. A Tidal order that moves only that track then reads as no change, and the owed order is sent. An add lands at the end of a Tidal playlist, so one found anywhere else, with no move sent, was put there by a person, which nothing asks. A stop that owed no order keeps where each side was left (R-3044), so the same move leads there.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3044. A pair synced as 1, 2, 3; 4 added and rekordbox put to 3, 4, 2, 1; the add of 4 landed and the sync stopped there, rekordbox applied or skipped; Tidal put to 1, 4, 2, 3 or to 4, 1, 2, 3: the next sync left both sides 3, 4, 2, 1. No track is lost.

**Closes when:** a track a stopped sync was adding, listed on Tidal anywhere but after every track that sync read there, reads as moved by a person where that sync sent no move, driven through `sync pair` beside an add that never landed and two adds of which one did. An issue: the pair is said to be synced and the order a person made is undone.
