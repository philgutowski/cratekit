---
title: Where a sync that skipped rekordbox added a row last on Tidal and the next one, adding a second row beside it, stops before its first move, both rows a person put in rekordbox just before a track Tidal lists with no title or artist go behind it on both sides
found: at the mutation table of R-3081, #1900, 2026-12-25.
issue: yes
---

**The mechanism.** The order that stop keeps has both rows in rekordbox's list and says only the first is owed its place there (`pairs.OrderLeft.owed`), the second being one its own order would have put right. The next sync sets that order aside (`pair_plan._put_before_unsent`) and asks `_put_before` for the first row alone; the second, neither owed nor unread, stands between it and the unread track and ends the run.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 5 added in rekordbox between 2 and 1 and rekordbox skipped, 6 added between 5 and 1, a sync that stops before its first move, and a whole one: both sides end 4, 3, 2, 1, 5, 6, where they end 4, 3, 2, 5, 6, 1 with every track read, with no stop, or with the stopped run continued. No track is lost.

Not `r3081-an-unread-track-that-reads-again-before-the-whole-sync`, where the word on the row is kept and no unread track is left to ask it.

**Closes when:** a sync that stops after its adds and before its first move keeps the word that each row it added is owed the place its order had for it, or the next one reads so, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.
