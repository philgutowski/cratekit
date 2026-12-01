---
title: With rekordbox open a phone shows no Approve and no reason, since the counts cannot be read
found: at the review of #1205, U1010, 2026-12-01.
issue: no
---

**The mechanism.** `GET /api/v1/approval` plans on a read only copy, which refuses while rekordbox or its agent runs, so it answers 503 and the phone hides the counts and Approve. With `swipe.auto_apply` off the status reads `needs_person`, as U1009 reads it, so the phone says the Mac needs a person and never that rekordbox is why, until an Approve is tapped, which cannot be shown.

**Measured cost.** Driven by the review: setting off, rekordbox planted running, before any Approve; 503, no Approve, the line reads "Waiting: the Mac needs a person". Nothing is written or claimed falsely; the phone says less than it could.

**Closes when:** the approval route answers a refusal of the copy with the status code (`rekordbox_open`) and the phone shows it on its line, or the status reads rekordbox's state now. Ledger only.
