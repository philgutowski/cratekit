---
title: rebuild does not declare rekordbox.pins though its write now enforces the application pin
found: at the review of #1124, R-2132, 2026-12-01.
issue: no
---

**The mechanism.** Since R-2132, `rebuild`'s write opens with write intent
and so checks the pinned rekordbox version, but `verbs_requiring("rekordbox.pins")`
omits `rebuild` in both profiles.

**Measured cost.** None found. The one consumer read, the missing binary row
in `doctor_keys.py`, names no verbs in its failing pins row, and the route
verbs already make the check required, so no line of doctor's output
changes. Not driven to any other output.

**Closes when:** `rebuild` declares `rekordbox.pins`, or a reading of every
consumer of the declaration shows none would change. Ledger only.
