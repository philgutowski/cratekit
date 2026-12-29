---
title: Where a track kept in rekordbox's place reads again and a row a sync that skipped rekordbox added last on Tidal goes before it, a sync that skips Tidal then forgets the row's place, and the next puts it behind the track
found: at the merge review of R-3133, #1956, 2026-12-28.
issue: no
---

**The mechanism.** A row put back before a track that Tidal lists it behind is said to be still owed that place until Tidal has it (`kept_before` in `pair_plan`). Where R-3114 or R-3099 holds the track in rekordbox's place the row passes nothing in Tidal's own order, so the sync that skips Tidal says nothing is owed, and the next has Tidal's order for the row.

**Measured cost.** Driven on fakes through `sync pair`, five histories, each ending as without R-3133: a pair synced as 4, 3, 2, 1 with 4 served with no title; 4 put behind 1 in rekordbox and synced; 6 put between 1 and 4, rekordbox skipped; 4 reads again, Tidal skipped, which leaves rekordbox at 3, 2, 1, 6, 4; then a whole sync ends both sides 3, 2, 1, 4, 6. With no skip there both end 3, 2, 1, 6, 4. No track is lost.

**Closes when:** such a row is said to be owed its place until Tidal has it, driven through `sync pair` with Tidal skipped once the track reads. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.
