---
title: A file imported again for a row put in for another is read as put there by hand once another track is dragged behind it in rekordbox
found: at the review of R-3320, #2071, 2026-12-29.
issue: no
---

**The mechanism.** Where the row put in for another has left the collection, `pair_plan._put_in_before` reads the one there now as a person's place for the track unless it stands behind every row the last whole sync had, where rekordbox puts an import (R-3112). A row dragged last since stands behind it with the membership that sync recorded, so the playlist reads the same as one where a person put the new row before it.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 at the front, and synced; 9 deleted from the collection, its file imported again as 8, last, and 3 dragged behind it. Both sides end 1, 2, 4, 3, where before R-3320 they ended 4, 1, 2, 3. With 9 left in the collection it ended so before as well. No track is lost.

The other way, a row a person did place there goes to Tidal's place, as before R-3320, where every row behind it was taken off and added back since, by a person or by a sync: 8 put in between 1 and both others added back ends 4, 1, 2, 3 on Tidal, on both trees.

**Closes when:** a row a person placed is told from one rekordbox appended, as R-3112 asks. Ledger only: nothing kept says which, and the end keeps the order rekordbox stands in.
