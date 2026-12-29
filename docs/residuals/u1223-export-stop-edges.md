---
title: An export's stop at a create without a known end takes some that had one, and misses a sign in refused just after a create that landed
found: at the second review of #2005, U1223, 2026-12-29.
issue: no
---

**The mechanism.** `_create` in `modules/outbound/export.py` parks on every `unavailable-transient`, which a 400, a 429 and a call that never connected also are, and its message can say to resume while its steps say to look first. The client's own create asks for the new playlist after making it: a 401 or a 403 on that read is taken for the create's own, so the playlist that landed is not said, and a later create makes a second.

**Measured cost.** Driven with the statuses set by hand on fakes and a listener: told to look for a playlist that was not made, or one stray empty playlist. Whether Tidal ever answers so there is not known.

**Closes when:** the create says whether its own request was answered, apart from the read after it. Ledger only.
