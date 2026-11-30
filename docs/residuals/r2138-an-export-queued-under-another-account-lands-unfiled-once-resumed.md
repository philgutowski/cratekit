---
title: An export queued under another account plans no filing and lands unfiled once resumed
found: at the review of R-2138, #1129, 2026-11-30.
issue: no
---

**The mechanism.** `export.cli.planned_filing` swallows any refusal of the
account read, so `crate export playlist` queued under a session signed in as
another account freezes an empty `filing` and says nothing. Since R-2138 the
job parks rather than failing, and its resume under the bound account lands
the playlist with no filing.

**Measured cost.** Driven at the review: queued under account 222 on a library
bound to 111, parked, resumed under 111, the export landed with `unfiled: ["the
gate that queued this export planned no filing"]` and the
`export-playlist-unfiled` warning; the same export queued under 111 filed into
Exports. Three sign ins before the block, two at the queue and one at the
drive. Nothing is lost and the warning is true; the playlist waits at the
account root until the next `crate organize`.

**Closes when:** the queueing verb refuses or warns on a binding refusal of
the filing read, rather than freezing an empty filing. Ledger only.
