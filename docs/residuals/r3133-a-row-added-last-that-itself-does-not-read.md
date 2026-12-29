---
title: Where Tidal's order leads and a row a sync that skipped rekordbox added last on Tidal is itself listed with no title or artist at the next sync, it goes behind the track a person put it just before in rekordbox
found: at the review of R-3133, #1956, 2026-12-27.
issue: no
---

**The mechanism.** R-3081 and R-3133 put such a row back before the track it was put before, among the tracks that read (`pair_plan._put_before`). One Tidal lists with no title by the next sync is none of those. The kept order said it is owed its place in rekordbox, and R-3081's rule reads that word only for a row that reads, so the row goes where Tidal lists it, last. A second such row that reads and stands just before it in rekordbox ends behind the track as well, since the first stands between.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` at `5e72608`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; then 1 read again, 6 served with no title, and a whole sync: both sides end 4, 3, 2, 1, 6, and stay so once 6 reads, where they end 4, 3, 2, 6, 1 with every track read. The same with 1 still not read. No track is lost.

**Closes when:** a row still last on Tidal and owed its place stays before the track it was put before though it does not itself read, the order written on Tidal or kept as owed until it does, driven through `sync pair`. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.
