---
title: A gap or a removed row in INBOX makes the landing's plan name a playlist the write never moves
found: at the review of #1521, U1119, 2026-12-12.
issue: no
---

**The mechanism.** `native_plan.inbox_moves` reads every count of new
playlists from none to all the plan could make, and names a row any of them
moves; with a gap or a removed row the count the write makes can leave that
row's `Seq` where it was. The wider net is deliberate, since a narrower one
would let a marked handle refuse its own renumbering.

**Measured cost.** Driven by the review's round two on three INBOX shapes:
one rehearsal the landing did not need, or for a set's part the refusal of
the set residual above. The producer of the gap, a person removing an INBOX
playlist in rekordbox, was not driven.

**Closes when:** the plan knows how many playlists the write makes, or the
cost is accepted.
