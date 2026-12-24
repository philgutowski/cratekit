---
title: A track whose own add landed and raised, taken off in rekordbox, still comes back where the sync served the old list also has another change to write or record
found: at round one's review of R-3035, #1846, 2026-12-24.
issue: yes
---

**The mechanism.** R-3035 leaves such a pair pending with no snapshot, so what the stopped write
said lives until the track is listed. That is done only where the pair stands exactly as its last
snapshot holds it (`pair_plan._stands_as_synced`). Beside anything else, a track added or taken off
on either side, an order sent, or a track the stopped sync itself brought into rekordbox, the pair
is recorded as it was before R-3035, and the next list to show the track puts it back in rekordbox.

**Why not wait there too.** Driven through `sync pair`: a pair left pending keeps a base from before
that other change, so what a person takes off next came back, an order they made on Tidal was
written over, and a track they put back on Tidal was taken off again. Each is right today.

**Measured cost.** It needs the failed add, the removal in rekordbox, an old list at the next sync
and another change in that same sync. The track comes back once; taken off once more it stays off.

**Closes when:** a snapshot can be recorded that still says which of its tracks may be on the
account unlisted, dropped once one is listed, back in rekordbox or six hours past, driven through
`sync pair` beside an add, a removal and an order. An issue: a removal a person made is undone and
the pair said synced.
