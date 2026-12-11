---
title: sync removed never lets go a withdrawn release the playlist lists again under another id, so a later removal of it by a person is never offered
found: at the build of #1498, R-2653, 2026-12-11.
issue: no
---

**The mechanism.** `held_withdrawn` in `src/cratekit/sync/removed.py` lets
an entry of `sync_removed_withdrawn.json` go only when a playlist it was
taken off, read whole, lists the recorded release by its own id. A track the
service puts back under another release id, or by its ISRC alone, is held by
the playlist again (so it is no removal), but its entry stays; when a person
later takes it off, the downloaded report still names the recorded id, so
the row is kept as the service's edit and never offered. An entry whose row
has left the collection also stays, so the record only grows.

**Measured cost.** Not driven: reasoned from the let-go's test. It errs
toward keeping, as the rule of sitting 126 asks, so the cost is a person's
removal that waits to be taken out of rekordbox by hand, and a record a few
entries larger than it needs to be.

**Closes when:** a later reading lets an entry go whenever its row is held by
a playlist it was taken off by any of the three tests (id, ISRC, recording),
or its row has left the collection. Ledger only: it never offers a track no
person removed.
