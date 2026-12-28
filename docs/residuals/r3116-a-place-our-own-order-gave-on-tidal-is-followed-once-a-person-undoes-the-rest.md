---
title: Where our own order carried a track Tidal lists with no title or artist to another place there, and a person then puts the tracks that read back as they stood at the last whole sync, the next sync reads the untitled one as moved by them and rekordbox takes that place
found: at the review of R-3116, #1936, 2026-12-28.
issue: no
---

**The mechanism.** `_unread_followed` in `pair_plan` compares Tidal's order with the one the last whole sync kept. A sync that skipped rekordbox wrote rekordbox's order there, which carried the untitled track along. Once the tracks that read stand as they did before that write, only the untitled one stands elsewhere, and it is taken for the one a person moved. R-3115 is another fault of that function, where rekordbox is the side put back in the order of the last whole sync.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4 with 1 served with no title; Tidal put to 2, 1, 3, 4 and a sync skipped rekordbox; rekordbox put to 3, 1, 4, 2 and a sync skipped it again; Tidal put to 2, 3, 4, 1. The next whole sync ends both sides so. Since R-3116 it is reached after a sync that stopped among its moves too: rekordbox put to 3, 1, 4, 2 and the sync stopped at its first move, Tidal put to 4, 2, 1, 3 and then to 2, 1, 3, 4, a sync skipped rekordbox, and Tidal put to 2, 3, 4, 1. Both sides end 2, 3, 4, 1, as with every track read, where before R-3116 they ended 2, 3, 1, 4, the place rekordbox was owed. 2 of 480 random histories aimed at such rules differ so, and none of 1,440 others. No track is lost.

**Closes when:** a place one of our own orders gave such a track is told from one a person gave it. Ledger only: a `sync pair` finding about song order that needs a skipped sync and an untitled track first earns no issue (METHOD).
