---
title: Where a sync pair stopped as it added a row and the next, finishing it, adds a second row put in rekordbox just before a track Tidal lists with no title or artist, moving the second on Tidal takes the unread track along behind it
found: at the review of R-3131, #1954, 2026-12-27.
issue: no
---

**The mechanism.** A sync that finishes a stopped order takes the unread track where that order was taking it, and `plan_pair` puts no row it adds itself before the track while a stop is on record. The new row goes last on Tidal, behind it, and the sides are recorded apart there as R-3131 has it. Taking that guard out does not cure it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3131: a pair synced as 4, 3, 2, 1 with 1 served with no title; rekordbox made 3, 4, 2, 6, 1 with 6 new, and a sync whose add fails and never lands; 5 added between 6 and 1, a sync, 5 put to the head on Tidal, and a sync: both sides end 5, 1, 3, 4, 2, 6, where they end 5, 3, 4, 2, 6, 1 with every track read. Where the first add had landed they end right. No track is lost.

**Closes when:** a row added by the sync that finishes a stopped order goes before the track it was put before, on Tidal too, driven through `sync pair`. Ledger only, by the board bar: it needs a stopped sync and a track with no title before it, and no track, row or file is lost.
