---
title: A file left in rekordbox without its track is moved in the playlist when another file of the recording is added later
found: by the review of R-3398, #2115, 2026-12-30.
issue: yes
---

**The mechanism.** Not traced to a line. The file added puts the track on Tidal again, so the file left is matched anew and no longer read as left (`pairs.Pair.files_left`). The sync after that puts it behind the file added.

**Measured cost.** Driven on fakes through `sync pair`, with whole syncs alone and one release (R-3384): 1, 2, 3, 4 with 9, of 3's recording, added and synced; `t3` taken off Tidal, which leaves 1, 2, 4, 9; 5 added behind 9 and synced; 8, of the same recording, added behind 5. The next sync puts `t3` on Tidal for it and the one after ends rekordbox at 1, 2, 4, 5, 8, 9, an order nobody made. The same where the playlist holds two releases, since R-3398. No file or track is lost, and it then holds.

**Closes when:** the file left keeps its place when its track comes back for another file. An issue, since ordinary syncs reach it, though only the order is changed.
