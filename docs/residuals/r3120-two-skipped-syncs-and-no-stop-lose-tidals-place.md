---
title: Where rekordbox had given a track Tidal lists with no title or artist a place, and it was then moved on Tidal, two sync pairs in a row that skip rekordbox give the track back to rekordbox's place
found: at the build of R-3120, #1941, 2026-12-26.
issue: no
---

**The mechanism.** The first sync that skips rekordbox follows the track to where Tidal has it, writes nothing there, and says it is still owed rekordbox's place, since a move no write has taken may be put back. It also says the track was moved on Tidal (R-3042). The next sync reads that second word only where rekordbox was reordered since the last whole sync, so once another track is moved on Tidal the first word wins. R-3120 is the same loss after a stopped sync, whose own order for rekordbox settles it; with no stop there is no such order. R-3108 is another fault of what these syncs keep.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3120: a pair synced as 1, 2, 3, 4 with 3 served with no title, rekordbox put to 1, 2, 4, 3 and synced; Tidal put to 3, 1, 2, 4 and rekordbox skipped; Tidal put to 3, 4, 1, 2 and rekordbox skipped again. Both sides end 4, 1, 2, 3 once 3 reads (4, 3, 1, 2 before R-3106). With nothing skipped they end 3, 4, 1, 2. No track is lost.

**A start tried, and why it is not enough.** Reading the second word whichever way rekordbox stands mends the script above, and in the review undid a place rekordbox gave the track after its move on Tidal, which `main` keeps: rekordbox 1, 2, 4, 3, synced; Tidal 3, 1, 2, 4, rekordbox skipped; rekordbox 1, 2, 3, 4, skipped; rekordbox 1, 2, 4, 3, skipped; Tidal 3, 2, 1, 4. That ended 3, 2, 1, 4 where `main` ends 2, 1, 4, 3. It also half undid an order after the track was put back on Tidal beside a rekordbox reorder: rekordbox 1, 3, 2, 4, synced; Tidal 1, 2, 4, 3, rekordbox skipped; Tidal 1, 2, 3, 4 and rekordbox 4, 1, 2, 3, skipped; Tidal 2, 1, 3, 4, which ended 2, 3, 1, 4 where `main` ends 2, 1, 3, 4. Asking also that Tidal led the kept order mends the first only until one more skipped sync. So what the kept order says has to change: a move on Tidal that a later rekordbox order overrides is no longer one to follow.

**Closes when:** a track moved on Tidal and read so by a sync that skipped rekordbox stands there over later moves of others, and a place rekordbox gave it after that is still kept, both driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.
