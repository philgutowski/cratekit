---
title: The menu bar app offers Approve on a landing whose backup acknowledgment has expired, and the landing it approves is refused
found: at attended sitting 126, 2026-12-10, A261 (#1411).
issue: no
---

**The mechanism.** The app's Sync now ran a pass to its landing gate, and its Approve was pressed at 02:51Z. The landing was refused, nothing landed, because the backup acknowledgment the session had minted ran out at 02:48:53Z ("no backup acknowledgment within its validity window"). The app showed Approve on a gate the landing could not carry out, and it neither mints an acknowledgment as `app` nor says one is needed before offering Approve. The ending it then showed was U1106's wording, read live: "The landing was answered in the app but not carried out, so nothing landed; Details says why."

**Measured cost.** One refused landing. The session minted a new acknowledgment and continued the pass from the shell, and the same 55 rows landed at 03:00Z.

**Closes when:** the app reads the acknowledgment before it offers Approve, and either mints one as `app` when both backups are under five days old or says what is missing in place of Approve. Ledger only: the refusal is safe and its ending says why.
