# Mutation table r3081: notes

- **A first run was stopped at the two hour limit of a background job**, at row 8 of 25, three of its rows having killed nothing and been measured again on the whole suite. Every row was then tried on its own subset in a scratch worktree, and each that killed nothing was driven over the review's scripts.
- **Three had no test and have one now**: rekordbox's order read as it is now and not as the skipped sync read it, Tidal written the unread track's place where rekordbox's order leads, and a row moved on Tidal between two that do not read.
- **Five were taken out, since no script tells them apart.** That a row not put before one stops being owed its place (124 scripts), and that a stop which owed an order of tracks that read is not set aside (158). In `_put_before`: that a row passes no track that reads (120), and that a run ends at a known track, since the skipped sync's own order has already placed a row put before one that reads; and that a row goes before the unread track it was put before and no other, which the guard on those rekordbox has ahead of it now does.
- **The second of those runs found a loss `main` has too**: without the run's end four of 120 scripts end otherwise. The smallest is `docs/residuals/r3081-a-second-row-added-by-a-sync-that-stopped-before-its-first-move.md`.
- **One row found a false sentence**: where rekordbox's order leads, the gate said Tidal's order puts the row before the unread track, which it leaves. Fixed, with a test.
- Left out for the cap of 25: a short add, and the release named in the order sent.
