# Residual findings

Findings that are accepted but not yet fixed. The Definition of Done requires
this file to be current before each merge, so a known problem is a recorded
decision rather than something a future reader has to rediscover.

Each entry says what was found, why it was not fixed here, and what closes it.

The older findings are archived by number range in `docs/ledger/`, every entry
byte for byte as filed, and `board.py residuals --search WORDS` searches them
all. An amendment to an archived entry is made in its archive file.

---

## R-3163. After a sync pair that left rekordbox's order owed, an old list Tidal serves again from before the last whole sync, or one no sync read, can read as a person's move of a track with no title or artist

**Found:** at review round one of R-3110, #1928, 2026-12-26.

**The mechanism.** `pair_plan._listed_since` tells an old list by the orders Tidal is known to have had since the last whole sync. A whole sync lets go of the ones before it (`pairs.PairStore.record`), and an order no sync read was never kept. A track with no title carries no date, so where the last sync added and took off nothing, nothing else says that such a list is old, and the place it has there leads over the order made in rekordbox. A stop at a removal after a sync that skipped a side is read as that skipped side, since the kept order does not say which it was. R-3101 is the same gap for the track a stopped sync added.

**Measured cost.** Driven on fakes through `sync pair`: 1 served with no title; Tidal put to 2, 1, 3, 4 and synced, put back to 1, 2, 3, 4 and synced; rekordbox put to 2, 3, 4, 1 and rekordbox skipped; a sync served 2, 1, 3, 4 at every read, one side skipped; a sync. Both sides end 1, 2, 3, 4. Before R-3110, and with every track read, they end 2, 3, 4, 1. The same with 4 the untitled one, and with a list no sync read, though there a pair whose tracks all read ends the same way where Tidal was skipped first. And with rekordbox skipped at 2, 3, 4, 1, then 4 taken off rekordbox and a sync stopped at that removal, the same old list ends both sides 1, 2, 3 where `main` ended 2, 3, 1. It needs every read of the playlist, at any offset, to serve the old list, which was never seen: with the start of the list alone old, as measured live (R-2926), 5 of 5 such scripts ended right. No track is lost.

**Closes when:** a sitting measures whether every offset can serve an old list, and, if it can, the orders from before the last whole sync are kept as known for as long as Tidal may serve them. Ledger only: its input was never seen produced.

---

## R-3164. Where one sync pair stops among its moves and the next skips a side, a move made on Tidal before both of a track Tidal did not name does not lead once the track reads

**Found:** at the build of R-3102, #1918, 2026-12-27.

**The mechanism.** A stop keeps which tracks it could not read had been moved. Where its own move then puts another track past one of them again, a sync that skips a side reads that track as put back, and keeps nothing of it (`pair_write._unseen`). R-3102 has a second stop keep it, the whole list standing as the first one's moves can have left it, and leaves a skipped side as it was, since its card held one stop out of scope.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 1, 3, 2, 4 and that sync, one from before R-3054, stopped at its first move; the next sync skips either side, rekordbox put to 2, 1, 3, 4 before it or not; rekordbox put to 1, 4, 3, 2 and 4 read again: both sides end 1, 4, 3, 2 in all four, and the move made on Tidal is undone. With what R-3102 has a stop do done at a skipped side too, all four ended with that move leading. No track is lost.

**Closes when:** a sync that skips a side after one stop alone keeps such a move, as a second stop does, and one of a track nobody moved still leads nothing, driven through `sync pair`. R-3135 is another way such a move is let go of: others moved past it by the person. Ledger only, by METHOD's rule on song order findings: a stopped and a skipped sync and a track with no title come before it, and no track is lost.

---

## R-3165. A track Tidal did not name, moved there and then only partly put back after a stopped sync pair, still leads over an order made last in rekordbox once it reads

**Found:** at the review of R-3102, #1918, 2026-12-27.

**The mechanism.** A move of a track Tidal did not name is let go of only where the track is back for certain where it was before (`pair_plan._unseen_at_stop`). One moved again, neither where the person first put it nor quite where it began, is not told from one left where it was put, so it still leads.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 2 served with no title and put behind 3 on Tidal; rekordbox put to 3, 2, 1, 4 and that sync, one from before R-3054, stopped after two moves; Tidal put to 2, 3, 1, 4; rekordbox put to 4, 3, 2, 1 and 2 read again: both sides end 3, 2, 1, 4, on `main` before R-3102 too. Since R-3102 a second stop between, rekordbox put to 4, 1, 3, 2 and stopped at its first move, ends 4, 1, 3, 2 the same way, where it ended in the order made last. The order is one move to put right, and no track is lost.

**Closes when:** a track moved on Tidal and moved again before it reads leads only by where it stands then, after one stop and after several, driven through `sync pair`. Not an issue: it takes two moves of one track Tidal does not name with a stop between, and a third order in rekordbox.

---

## R-3166. A phone's genre answer kept because the taxonomy no longer declares it gives no reason and no genre that works

**Found:** at the review of #1973, U1214, 2026-12-27.

**The mechanism.** `crate swipe apply` keeps a waiting genre answer whose word
the active taxonomy stopped declaring, by the test `tag set` asks, and writes
"no longer a genre the active taxonomy declares" beside it
(`UNDECLARED` in `src/cratekit/swipe/genres.py`). U1214 gave the refusals of
that test the taxonomy's own reason and the genres that work. This line is not
a refusal: it is stored with the answer and is part of the plan a gate's digest
covers, so a card that changed refusal wording alone left it.

**Measured cost.** Driven on a stand in database: an answer of `Electronica`
reads kept, with that sentence alone. Reached only when the taxonomy is edited
between the answer and the pass, which was not driven end to end.

**Closes when:** the kept reason carries `Taxonomy.folder_problem`. Ledger only.
