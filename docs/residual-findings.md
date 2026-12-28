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
