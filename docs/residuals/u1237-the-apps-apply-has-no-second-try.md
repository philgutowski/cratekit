---
title: An apply the menu bar app starts is not tried again when a backup refuses it
found: at the build of #2022, U1237, 2026-12-29.
issue: no
---

**The mechanism.** `crate swipe serve --apply-waiting`, which the menu bar app runs when rekordbox quits, is one run and ends. Refused `database-backup-running`, it is kept as waiting, and only the running service asks for another a minute later (`auto_apply.Runner._again`). The app starts this apply before the backup it takes when rekordbox quits, so the two meet only when a backup was already under way.

**Measured cost.** The answers wait for the next phone's sync, a person's Approve or the next time rekordbox quits. None is lost. Not seen; read from the code.

**Closes when:** the app runs the apply again once a backup it knows of ends. Ledger only.
