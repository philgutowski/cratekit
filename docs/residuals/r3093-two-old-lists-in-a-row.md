---
title: Two old lists served to two syncs in a row, the first showing a new track and the second from before it, take its row out of rekordbox
found: at the review of R-3093, #1907, 2026-12-25.
issue: no
---

**The mechanism.** A sync that skipped rekordbox put 6 on Tidal, and a person moved it first there and took the first track off. The next
sync is served the list from before those two edits, 6 last, which it records as a whole sync and with that lets go of what
was kept of the add. The one after is served the list from before the add, where 6 is a track the snapshot held and now gone,
as any track taken off on Tidal is, and differs from the playlist in the first place alone (R-2964).

**Measured cost.** Driven by the review on fakes through `sync pair`, the same on `main`: 6 leaves the rekordbox playlist and comes back six
hours on. The list differs from the one the first sync left past its first place, so it is read again, and that read agrees.

**Closes when:** R-2964's first place can be read. Ledger only: it takes two different old lists in a row, one move and one
removal, and the row comes back by itself.
