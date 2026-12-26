---
title: Where Tidal's order leads and a sync that skipped rekordbox added a row last on Tidal behind a track it listed with no title or artist, and that track reads again by the next sync, the row a person put in rekordbox just before it goes behind it on both sides
found: at the build of R-3081, #1900, 2026-12-25.
issue: yes
---

**The mechanism.** R-3081 keeps such a row before a track Tidal still lists with no title. Once the track reads it is merged as any other, and Tidal's order, which leads as the skipped sync left it, has the row last. The order that sync kept says the row's place in rekordbox is still owed (`pairs.OrderLeft.owed`, R-3053), and only a track not read asks it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; then 1 read again, and a whole sync: both sides end 4, 3, 2, 1, 6, where they end 4, 3, 2, 6, 1 had it read all along, or not yet. No track is lost.

**Closes when:** a row the kept order says is owed rekordbox's place, last on Tidal as the skipped sync added it, is put before the track it was put before whether that one reads yet or not, and Tidal is written the order, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.
