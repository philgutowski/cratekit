---
title: Where a row of a paired playlist had its ISRC changed since the last sync, a duplicate of it taken out of rekordbox can take their track off Tidal
found: at the review of R-3195, #1994, 2026-12-28.
issue: no
---

**The mechanism.** No record says which row each track was matched to at the last sync, so a row put in for another is known as its track's by its ISRC as it stands now (`pair_plan._stood_for`). A row that was the track's then, and carries another ISRC or none since, or was matched to it by the catalogue under another one, is not counted as one that may have been it.

**Measured cost.** Driven on fakes through `sync pair` by the reviewers: 7, put in for 4 and synced as its track's row; 9, a second row of the recording, added beside it and synced; the ISRC then taken out of 7's file, or changed in the database, and 9 taken out of rekordbox. The track leaves Tidal, and 7 stays in rekordbox. The same where the catalogue alone had named 7 for the track and does no more. Before this card the track stayed on Tidal. The ISRC was changed by hand in each: no verb was found that changes one.

**Closes when:** the row each track was matched to is kept beside the snapshot, as R-3196 asks, and is read here in place of the ISRC. Ledger only: it needs the ISRC of a row edited by hand between two syncs, with a duplicate of it in the same playlist taken out, and nothing that makes that edit was driven.
