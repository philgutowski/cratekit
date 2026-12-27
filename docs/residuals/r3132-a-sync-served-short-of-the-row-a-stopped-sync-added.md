---
title: Where a sync that stopped before its first move added a row on Tidal beside one owed its place before a track listed with no title or artist, and a sync that skips a side is then served a list short of that row, both rows go behind that track on both sides
found: at the second review of R-3132, #1955, 2026-12-27.
issue: yes
---

**The mechanism.** `pair_plan._added_unsent` reads what the stopped sync added from that stop's record only until a sync since keeps an order, since a row that order lacks may be one a person took off. One served short of the row keeps an order that lacks it too, though it says the row is still owed its place (`pairs.OrderLeft.owed`).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 5 added in rekordbox between 2 and 1 and rekordbox skipped, 6 added between 5 and 1 and a sync that stops before its first move, a sync with Tidal skipped whose list counts 6 and leaves it out, and a whole one: both sides end 4, 3, 2, 1, 5, 6, where they end 4, 3, 2, 5, 6, 1 with every track read. The same with rekordbox skipped by the short sync where the stop had written it; right where the stop had skipped it too. No track is lost.

**Closes when:** a row the order kept since lacks and still says is owed is read from the stop, and one it lacks and does not owe is not, driven through `sync pair`. The review tried that on 60 scripts and it held, after the last review round this unit had. An issue: an order a person made in rekordbox is undone and the pair said synced.
