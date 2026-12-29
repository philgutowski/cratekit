---
title: An edit both sides made beside a named mirror run is agreed with nothing remembered.
found: at the second review of #2031, U1246, 2026-12-29.
issue: no
---

**The mechanism.** What a named run puts on or takes off is remembered, `ledger.record_mirror_partial`, so an edit it could not read is held after it. Where the account already had the change, the run writes nothing, the snapshot follows, and nothing is remembered, so a second edit of the same track on a genre folder left out is decided by the next full run with no hold.

**Measured cost.** Driven at the review: a track put both where rekordbox moved it and on a playlist left out is moved to the second place by the next full run, where a full run alone holds it once and reaches the same place on its second run. No lasting difference was found.

**Closes when:** a snapshot that moves on with a genre folder left out is remembered as a write is. Ledger only.
