---
title: A row put in for another before a pair's first sync by the version that keeps which rows are each track's, or standing in an older rekordbox database put back, still brings the replaced one back when taken out
found: at the build of R-3195, #1994, 2026-12-29.
issue: no
---

**The mechanism.** A removal of such a row is read only where the pair's record names it (`pairs.Pair.matched`), and a track's record is begun only at a sync that finds the row its link names in the playlist (`pair_write._matched_now`). One replaced before then may be a second row of its recording, the first not readable now, so it is given no record. A database put back lets go of the record with the rest of the rekordbox side (`Pair.without_rekordbox`, U1220), so a row that stood put in there is one of these. `r3195-row-back-unknown.md` names the same record for the opposite end, a removal taken.

**Measured cost.** Driven on fakes through `sync pair`, as `main` had it before this card: 9 put in for 4, 4 left in the collection, both synced with no record kept, then 9 taken out of rekordbox. 4 comes back, and with the track taken off Tidal instead the track comes back there. The same after a restore with 9 in the playlist restored (`test_an_older_database_put_back_lets_go_of_it_and_nothing_comes_off`). Nothing is lost, and the row that came back can be taken out for good.

**Closes when:** such a pair says which row is its track's without a guess, as by asking the person once, or its replaced rows are gone. Ledger only: it ends as it did, loses nothing, and cannot happen to a row put in since, but by a restore.
