---
title: Where Tidal's order leads and Tidal serves its list without the row a sync that skipped rekordbox added last there, that row goes behind the track a person put it just before in rekordbox once that track reads again
found: at the review of R-3133, #1956, 2026-12-27.
issue: no
---

**The mechanism.** A sync served the list without the row cannot place it, and may put it in rekordbox behind the row before it there, which is that sync's guess and no person's. R-3133 so asks nothing of an order such a sync kept (`pair_plan._left_behind`), and the row goes where Tidal lists it, last. To ask it, the kept order would have to say which places in it are a guess.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` at `5e72608`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; 1 reads again, a sync served the list without 6, and a whole one: both sides end 4, 3, 2, 1, 6. The same where that sync skipped rekordbox and 1 read only after it. Served without another track instead they end 4, 3, 2, 6, 1. No track is lost.

**Closes when:** a row owed its place keeps the one the person gave it over a list served without it, a place such a sync guessed still moving nothing, driven through `sync pair`. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.
