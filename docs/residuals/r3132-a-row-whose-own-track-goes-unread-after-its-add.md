---
title: Where Tidal's order leads and a sync that skipped rekordbox added a row last on Tidal, the row a person put in rekordbox just before a track Tidal lists with no title or artist goes behind it on both sides if the row's own track is listed with no title or artist by the next sync
found: at the review of R-3132, #1955, 2026-12-26.
issue: yes
---

**The mechanism.** `pair_plan._put_before` moves only a row whose track reads. One that stops reading between its add and the next sync is an unread track itself, followed to where Tidal lists it, which is last as the add left it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 5 added in rekordbox between 2 and 1, rekordbox skipped; then 5 served with no title too, and a whole sync: both sides end 4, 3, 2, 1, 5, and stay so once both read, where they end 4, 3, 2, 5, 1 had 5 read all along. After a stop before the first move that added 6 beside 5, with 6 then not read, 5 is kept before 1 and 6 is not: 4, 3, 2, 5, 1, 6. No track is lost.

Not R-3133, where the track the row was put before is the one whose reading changes.

**Closes when:** a row owed rekordbox's place and still last on Tidal as its add left it is put before such a track though its own does not read, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.
