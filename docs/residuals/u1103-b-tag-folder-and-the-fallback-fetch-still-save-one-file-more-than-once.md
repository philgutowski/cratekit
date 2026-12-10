---
title: crate tag folder and the fallback fetch still save one file more than once in one verb
found: at the review of #1464, U1103, 2026-12-10.
issue: no
---

**The mechanism.** U1103 made a set and a clear on one file one save (`write_tags(..., clear=...)`, used by mirror edits and the restore's tag put back), but `crate tag folder` still saves a FLAC up to three times (art repair, genre, cover art) and the fallback fetch twice (strip, then write), each logged as its own row.

**Measured cost.** Driven by the review on fixtures. A backup sends the final file once whatever the number of saves before it, so the cost is local disk writes and extra rows in `crate report tag-writes`, which name the verb correctly; no backup bytes.

**Closes when:** each verb gathers its edits on one open handle and saves once, or the sitting level queue proposed on #1464 lands. Ledger only.
