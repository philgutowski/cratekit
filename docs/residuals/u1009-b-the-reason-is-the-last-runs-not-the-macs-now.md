---
title: The swipe waiting reason is the last unattended run's, not a reading of the Mac now
found: building #1204, U1009, 2026-12-01.
issue: no
---

**The mechanism.** `swipe/status.py` reads `rekordbox_open` or
`backup_stale` off the last unattended run U994 recorded. Once rekordbox is
quit or a backup made, the phone's line and the glance's `swipe.reason` (and
`attention: swipes-waiting`) still say it until the next batch a phone sends
starts a run, as U994's wait lifts only then. The card names the reason U994
records, so this was the conservative reading.

**Measured cost.** Not driven live. The glance's own `rekordbox` and
`backup` keys read the Mac now beside it, so a reader of the glance can see
both; the phone sees only the recorded reason.

**Closes when:** a wait lifts on its own (a run tried when rekordbox quits or
a backup lands), or the reason is shown with the time it was recorded.
Ledger only.
