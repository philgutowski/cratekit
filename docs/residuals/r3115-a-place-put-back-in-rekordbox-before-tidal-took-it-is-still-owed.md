---
title: Where a person moved one of two tracks Tidal lists with no title or artist in rekordbox, a sync skipped rekordbox, and they put it back, the place is still counted as owed, and an order made on Tidal after is undone
found: at the build of R-3115, #1935, 2026-12-26.
issue: no
---

**The mechanism.** The order a skipped sync keeps says every row that stands apart from Tidal where rekordbox's order led, and each write after says it again until one puts the row where Tidal lists it. A person putting the row back where both sides had it, before any write gave Tidal the place, ends nothing: where Tidal's order leads the next sync, `_unread_followed` in `src/cratekit/sync/pair_plan.py` holds the row at rekordbox's place, though no place there was ever owed any more.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced whole as 3, 4, 2, 1 with 4 and 1 served with no title; rekordbox put to 3, 4, 1, 2 and a sync skipped rekordbox; rekordbox put back to 3, 4, 2, 1 and Tidal to 4, 2, 1, 3. The next whole sync leaves rekordbox at 4, 2, 3, 1, and once both read Tidal is put there too, where with every track read, or with the first move never made, both end 4, 2, 1, 3. The same on `main` before R-3115. Where the sync that first reads Tidal's order skips rekordbox, `main` ended 4, 2, 1, 3, right, only because rekordbox stood in the last whole sync's order, and since R-3115 it ends as the rest do. With 4 read, neither goes wrong. Seen in one of 434 random scripts, and in one of 522 on the landing tree. It is one of the 12 histories, of 274 that reached R-3115's rule, that no longer end as with every track read, where 32 now do; of those from scripts not drawn to the card's shape it is 1 against 1. In seven more the rule keeps a place rekordbox gave over a later order on Tidal, as R-3053 has it.

**The other four.** Rekordbox was put back at a sync that skipped Tidal, so nothing was moved there around the track, and no place is owed. R-3115 reads that off the kept order, but a sync Tidal's order led came next, and the order it kept says the row is owed and not that Tidal never took it. Each ends in Tidal's last order without the rule:
- 1, 3, 4, 2 with 4 not read: rekordbox to 3, 4, 1, 2 and a stop; a sync that skips rekordbox; rekordbox back and Tidal skipped; Tidal to 4, 1, 2, 3 and rekordbox skipped; a whole sync. Both sides end 1, 2, 3, 4.
- 3, 1, 2, 4 with 3 not read: rekordbox to 3, 2, 4, 1, Tidal to 2, 3, 1, 4 and a stop; rekordbox back and Tidal skipped; Tidal to 2, 3, 4, 1 and rekordbox skipped; a whole sync. Both end 3, 2, 4, 1.
- 1, 3, 4, 2 with 3 not read: rekordbox to 4, 2, 1, 3 and Tidal skipped; rekordbox to 3, 4, 2, 1, Tidal to 1, 2, 3, 4 and two stops; rekordbox back and Tidal skipped; Tidal to 2, 3, 4, 1 and rekordbox skipped; a whole sync. Both end 2, 4, 1, 3.
- 1, 4, 2, 3 with 3 and 2 not read: Tidal to 2, 1, 4, 3 and Tidal skipped; a stop; rekordbox to 2, 4, 1, 3 and a stop; rekordbox back and Tidal skipped; Tidal to 4, 2, 1, 3 and rekordbox skipped; a whole sync. Both end 4, 1, 2, 3.

R-3082 names the same function for another cause, a stop before the reorder.

**Closes when:** a row a person put back in rekordbox before a write gave Tidal its place is owed none, nor one named by a sync that never wrote Tidal, driven through `sync pair`. Ledger only, by METHOD's rule on song order findings: a skipped sync and a track with no title come before it, and no track is lost.
