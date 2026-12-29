---
title: Where a sync that stopped before its first move added a row on Tidal beside one owed its place before a track listed with no title or artist, and one of the two is then moved on Tidal, or a move there changes nothing while that track does not read, the other goes before the track as rekordbox has it, where with every track read Tidal's order stands
found: at the build and reviews of R-3132, #1955, 2026-12-28.
issue: no
---

**The mechanism.** `pair_plan._added_last` takes each row the stop added as still owed the place it has in rekordbox unless that row itself moved on Tidal since (R-3081's rule for the first row, and R-3132's for those beside it). With every track read, a person's move on Tidal after the stop makes Tidal's order lead whole, the rows behind the track among them. A move past the track alone that leaves Tidal's list as it was cannot be seen at all.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1 with 3 and 1 served with no title; 5 added in rekordbox just before 1 and rekordbox skipped, 6 added between them, a sync that stops before its first move, then 5 put after 4 on Tidal: both sides end 4, 5, 3, 2, 6, 1, where they ended 4, 5, 3, 2, 1, 6 before R-3132 and do with every track read. Of 810 random histories at R-3132's build and review, 175 end right with its change alone and 16 without it alone; of 760 more beside what landed since, 100 and 20. All 36 are of these two kinds, after a second stop as after one. The place kept is one the person gave the row in rekordbox, and no track is lost.

**Closes when:** which of the two orders a person means for a row they did not move is settled, and both rows follow it, driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.
