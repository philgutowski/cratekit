---
title: Rows a stopped deal lets go after the new source ran out are not named until the next switch
found: at the review of #1247, U1027, round two, 2026-12-01.
issue: no
---

**The mechanism.** When a source switch stops a deal in flight, `Pack.dealOnce`
(`src/cratekit/swipe/web/pack.js`) adds the tracks it never stored to
`released` only once the clip fetch then under way returns. If the new source
is exhausted before that (`this.exhausted`, and the queue's own flag), no deal
follows to name them, so they stay held on the Mac until the DJ switches
source again, or for `swipe.unanswered_days` if the page reloads first.

**Measured cost.** Simulated by the reviewer with a fake that stalled one clip
eight seconds while a small playlist ran out; not driven on a phone. At most
one deal's six rows, on a source whose only unanswered rows were in flight.

**Closes when:** a release added under a stopped run clears the source's
exhaustion, in the pack and the queue, so a deal follows. Ledger only.
