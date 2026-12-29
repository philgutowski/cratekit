---
title: A bare metal recovery leaves no session record, so a playlist it lost reads as deleted by a person
found: by reading at review round two of #1999, U1217, 2026-12-29.
issue: no
---

**The mechanism.** `inbox_join.deleted` explains a playlist absent from the database by a session that put an older library back after its newest landing. A captured restore records one. `bare_metal_session` keeps none, so an INBOX playlist landed after the backup it came from is read as deleted by a person, and is never made again.

A smaller neighbour: after a deletion, `inbox refill` by the account's name still offers, at its gate, to fill a playlist a person made by hand under that name.

**Measured cost.** Not driven. Whether such a recovery has run on the real library since landings began recording INBOX playlists by identifier (U113) was not checked.

**Closes when:** a bare metal recovery leaves a record a landing can read, or its guide says to land again with `crate intake playlist REF --as-pass`. Ledger only.
