---
title: A track a skipped sync put on Tidal is taken out of rekordbox where a person moves it first there, takes the first track off, and the list from before the add is then served
found: at the build of R-3067, #1881, 2026-12-25.
issue: no
---

**The mechanism.** The rule that keeps a track that stood first or second (`r3067-first-or-second-goes-back.md`) says a track cannot stand at the first place unseen while one left ahead of it is
listed further on, which holds unless a person moved it. With the first track taken off as well, the old list and the
right one differ in the first place alone, which the read from the second track agrees with (R-2964).

**Measured cost.** Driven on fakes through `sync pair`: 6 put on Tidal last, moved first there and 1 taken off, then the list
from before the add served. 6 leaves the rekordbox playlist, listed at the gate as a removal, and stays on Tidal. The pair is
held while the list differs from the record in its first track alone, and six hours on the next sync brings 6 back and
takes 1 out. Before R-3067 the row stayed.

**Closes when:** R-2964's first place can be read. Ledger only: it takes a move, a removal and an old list, from before
the add within six hours of it or from between a person's own edits at any time, and the track comes back by itself, with a side skipped or a write failed beside it too.
