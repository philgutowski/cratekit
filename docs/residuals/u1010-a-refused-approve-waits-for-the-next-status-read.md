---
title: After the Mac's rules refuse an Approve, the phone shows no Approve again until its next status read
found: at the review of #1205, U1010, 2026-12-01.
issue: no
---

**The mechanism.** A 409 `approval-waits` reply puts its reason on the phone's status line and hides the counts and Approve, and the phone does not read the status again at once, since the Mac's own reading (with `swipe.auto_apply` off, `needs_person`) would replace the reason it just said. The status and the counts are next read after a sync's read back, at Start after a reload, or when the connection comes back.

**Measured cost.** Driven by the review in a scratch browser scenario: an hour with no sync left the line "Waiting: rekordbox is open" and no Approve. A person who quits rekordbox swipes once or reopens the app to see Approve again. Friction, nothing false or written.

**Closes when:** the phone reads the counts again after a short wait, or offers Approve again with the refused line kept, with a scenario for it. Ledger only.
