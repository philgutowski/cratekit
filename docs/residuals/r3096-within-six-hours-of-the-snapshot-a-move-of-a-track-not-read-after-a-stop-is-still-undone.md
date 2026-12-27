---
title: Within six hours of the last sync that wrote both sides, a move made on Tidal of a track it gives no title after a stopped sync pair is still undone
found: at the review of R-3096, #1914, 2026-12-25.
issue: no
---

**The mechanism.** R-3096 keeps such a move where Tidal's list stands off every order the stop can have left. An
order from before the snapshot, served again, does the same, and no record holds one, so within
`pair_held.LATELY` of the snapshot `pair_write._moved_off` keeps nothing and the pair ends as it did before.
Telling the two from a later list was built and undone at the review: a skipped sync between takes the old
order for the one that stands, and it then ended on both sides.

**Measured cost.** Driven on fakes through `sync pair`: R-3096's own history with the snapshot under six hours
old ends 4, 1, 2, 3 where the person's was 2, 3, 1, 4. It takes a sync, a stop, a title Tidal leaves out, a move
of that track and two more syncs within those hours, and no track is lost.

**Closes when:** something other than the list tells a person's order from an older one served again, such as a
date Tidal gives of the playlist's last change. No issue: it is the six hours the pair's other orders wait
(R-3061), and nothing read today can shorten it.
