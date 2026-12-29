---
title: A row put in for one that was itself put in for another goes where Tidal lists the track while another does not read, in a pair whose Tidal order is never written
found: at the review of R-3196, #1995, 2026-12-29.
issue: no
---

**The mechanism.** In a pair outside GIG READY a sync with nothing to write moves the snapshot where a row was replaced. Beside a track that does not read, that snapshot takes in a place a person gave the track on Tidal, never put into rekordbox, and nothing says so once it reads. With the gone row read as its track, a second replacement was such a sync, and Tidal's order was lost for good. So `plan_pair` reads the gone row as no track there while any track does not read, as `main` did.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: outside GIG READY, synced as 1, 2, 3; 9, of 3's recording, put in for 3 with 3 left in the collection, and synced; 1 stops reading and 8, of 3 too, put in for 9 between 1 and 2. The next sync put rekordbox to 1, 2, 8. No track is lost. `test_put_in_there_beside_a_track_that_does_not_read_it_goes_back_as_it_did` pins it. The first replacement of a row beside such a move on Tidal already loses Tidal's order on `main`: synced as 1, 4, 2, 3 beside 1, 2, 3, 4, 9 put in for 4 where 4 stood, with 2 unread and moved behind 3 on Tidal, ends 1, 9, 2, 3 beside 1, 3, 2, 4 for good.

**Closes when:** a snapshot outside GIG READY says that a track that does not read stands elsewhere on Tidal than in rekordbox, and the sync that reads it takes Tidal's place for it. Ledger only, by METHOD's rule of 2026-12-27 on song order findings, since it needs a track Tidal lists with no title.
