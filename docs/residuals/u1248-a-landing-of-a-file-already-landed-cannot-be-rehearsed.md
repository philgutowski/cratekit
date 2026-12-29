---
title: A landing holding a file already landed at its own target cannot be rehearsed, so it is refused whenever a rehearsal is required
found: at the build of #2034, U1248, 2026-12-29.
issue: no
---

**The mechanism.** A staged file whose target under the batch folder is
occupied and whose row is in the collection plans as `already present` live. On
the rehearsal's copy, whose music folder is the scratch area's own, the same
file plans as an add, so the two plans differ in what is written and the
rehearsal is refused `decision-stale` with nothing kept. The live apply is then
refused `rehearsal-required`. Before U1248 it needed INBOX to hold a playlist
or folder besides `Analyze`; since U1248 `Analyze` alone is enough, because a
new playlist moves it down.

**Measured cost.** Driven on the code before U1248 with an Archive folder in
INBOX: `intake land --name BATCH --label NAME`, the same `--name` as the
landing before it, over one file that landing landed and one new file, its
rehearsal refused in 21 lines. Under the default batch name the same files
rehearse and land. Nothing is written or lost, and the new file lands once the
other leaves staging. Three label landing tests land such a file and leave
INBOX's order out for it, by the `inbox_order_left_alone` fixture. No producer was driven that stages a file
again under the batch folder it already landed in, so how often it is reached
is unmeasured.

**Closes when:** a rehearsal plans a file already landed at its target as the
live plan does. Ledger only.
