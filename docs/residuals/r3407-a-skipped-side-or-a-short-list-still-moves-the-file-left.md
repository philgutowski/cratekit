---
title: A file left in rekordbox without its track is still moved once where a sync that skipped a side, or found Tidal's list short, comes after the one that put its track back for another file
found: by the build of R-3407, #2122, 2026-12-30.
issue: no
---

**The mechanism.** `pair_plan._stands_at` reads the last whole sync alone, and is asked nothing where the merge stands on another base: a stopped or skipped write (`judged`), a short list, a track Tidal would not read. The match then orders the file left as its track, as before R-3407.

**Measured cost.** Driven on fakes through `sync pair`: 1, 2, 4 with 9 left of `t3`, 5 and then 8, of the same recording, added and synced, which puts `t3` back. One sync that finds Tidal's list short then ends rekordbox at 1, 2, 4, 5, 8, 9. The same where 7, of that recording too, is added and a sync skips rekordbox before the next. It then holds, no file or track is lost, and all of it is the same without R-3407.

**Closes when:** the place is read on those bases as well. Ledger only: a side has to be skipped or a list short first, and only the order is changed.
