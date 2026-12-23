---
title: An add the provider lands and does not name is still called refused when both the count and the tracks it reads back are from before the add
found: while building R-2941, #1794, 2026-12-23.
issue: no
---

**The mechanism.** A read back is judged by its length against its declared count,
by whether it holds what the answers named, and by whether it still holds a track
this run took off just before. When nothing was named, nothing taken off, and the
count is as old as the tracks, all three say the read back is right, so each asked
track reads as refused.

**Measured cost.** Driven on the stand in: eight tracks held, one added and landed
with nothing named, eight declared and the old eight served. The add answers it
refused, so a set or a label year records it as one never to ask for again, though
it is on the playlist. Never seen live. It needs a lost answer beside a count that
has not moved; one named track in the same call is enough to show the staleness.

**Closes when:** a read back after an add that named nothing is asked once more from
one track past its start, as `listing.start_is_stale` asks for a pair. Ledger only:
both faults must fall on the same call. Beside R-2964, the same old list as long as
its count.
