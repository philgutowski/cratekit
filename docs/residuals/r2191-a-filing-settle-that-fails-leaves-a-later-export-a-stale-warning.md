---
title: A filing whose settle fails leaves a later export of the crate a stale unfiled warning
found: at the review of R-2191, #1171, 2026-12-01.
issue: no
---

**The mechanism.** `export.apply` tries a created playlist's filing, then
clears the ledger's `filing_owed` through `ledger.settle_filing`, swallowing a
failure of that write since the filing's outcome is already reported. When
that write fails, the field stays, and the next export of the same crate,
whose gate planned no filing for a recorded playlist, warns
`export-playlist-unfiled` although the playlist may be filed.

**Measured cost.** Not driven: it needs the outbound ledger to become
unwritable between the batch's own ledger write and the settle. Once, since
that later export settles the field.

**Closes when:** the settle rides the batch's own ledger write
(`record_playlist_tracks`), or a later export reads an owed filing with no
planned filing as settled. Ledger only.
