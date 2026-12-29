---
title: The app lets the database's backup age pass five days while the database has not changed
found: at the plan of #2028, U1243, 2026-12-29.
issue: no
---

**The mechanism.** A launch now owes a database backup only when the database
changed since its last good one, and nothing else asks between two quits of
rekordbox. With rekordbox unopened for five days the age passes the limit
`session_ack.SESSION_MAX_BACKUP_AGE` sets, though that backup still holds the
database as it is. Before U1243 a relaunch of the app happened to renew it.

**Measured cost.** Read, not driven. The glance reads `backup-due` and a live
write is refused until Back up now is clicked, which finds the database
unchanged, uploads nothing and renews the age.

**Closes when:** the app asks for the database once its age nears the limit, or
the age rule counts an unchanged database as backed up. Ledger only: one click
settles it.
