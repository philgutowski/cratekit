---
title: A row a sync that skipped rekordbox added last on Tidal, whose release there was since replaced with another of the same row, last too, is still put before the track Tidal lists with no title or artist
found: at the review of R-3132, #1955, 2026-12-26.
issue: no
---

**The mechanism.** `pair_plan._added_last` compares rows and not releases, so the new release reads as the add the sync made, still last.

**Measured cost.** Driven on fakes through `sync pair` with no stop, the same on `main`: 5 put before 1 in rekordbox, 1 served with no title, rekordbox skipped, then the release of 5 replaced on Tidal by another of the same recording, last: both sides end 4, 3, 2, 5, 1, where with every track read they end 4, 3, 2, 1, 5. A row a stopped sync added beside it reads the same way since R-3132. The place it takes is the one the person gave it in rekordbox, and which of the two they meant a listing does not say. No track is lost.

**Closes when:** a release that is not the one the sync added keeps Tidal's place. Ledger only: the order it ends in is one the person made.
