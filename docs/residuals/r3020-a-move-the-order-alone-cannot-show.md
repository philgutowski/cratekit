---
title: A row a stopped sync pair write added, moved on Tidal since past a reissued track or below one a person added, is put back where a second stop was taking it
found: at round two of the review of R-3020, #1836, 2026-12-23.
issue: no
---

**The mechanism.** The later stop's order is read only while each track new since the first
stop stands where that stop left it (`StoppedWrite.ordered`), compared by Tidal's own ids over
the tracks that stop knew. A track the service reissued since is not one of them, nor is one a
person added, so a move past that track alone is not seen.

**Measured cost.** Driven on fakes through `sync pair`, right on `main`. A first stop among its
moves, 4 put second, the second add landed and raised. With 4 then dragged above 2, and 2
reissued under another id before the next sync, 4 went back to second; no producer of a
reissue in that window was driven. With 6 added on Tidal and 4 dragged below it, 4 went to
second and 6 last. That listing is also what putting 6 above an untouched 4 leaves, where
`main` sends 4 last, so the order alone cannot tell the two apart. No track is lost.

**Closes when:** the comparison is made by the plan's own key for each track, which settles the
reissued one; the other needs Tidal's added dates. Ledger only: it needs two stops, an add that
landed and raised, and then both changes before the next sync.
