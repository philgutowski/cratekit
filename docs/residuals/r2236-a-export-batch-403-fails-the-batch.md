---
title: A 403 on an export's batch add fails every track of that batch, not the one the provider refused
found: at the review of R-2236, #1183, 2026-12-01.
issue: no
---

**The mechanism.** The export worker adds a batch of up to 100 planned tracks
in one `outbound_export.apply`, and a failure of that call is every planned
track's outcome (`export/cli.py`, the batch's `except`). Since R-2236 a 403
alone on the add fails rather than parks, so a 403 about one track in the
batch fails the whole batch, as it did before R-2191; a 403 during a track's
planning fails that track alone.

**Measured cost.** Not driven against the real provider: whether it answers
403 for a whole add because of one track is unknown. The fake account's add
answering 403 every time fails all three tracks of a three track export.

**Closes when:** a refused batch add is retried track by track, or the real
provider is shown never to refuse a whole add for one track. Ledger only.
