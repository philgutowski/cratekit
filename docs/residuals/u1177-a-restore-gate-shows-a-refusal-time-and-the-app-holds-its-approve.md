---
title: A restore's gate shows the ages rule's refusal time, and the app would hold its Approve over old backups, though a recovery reads no age
found: at the review of #1692, U1177, 2026-12-22.
issue: no
---

**The mechanism.** `session_ack.gate_ages` knows the acknowledgment's rule
but not the verb's intent, so on `restore run`, which declares database write
surfaces, an ages rule record shows `refuses_from` though a restore enters the
gates as a recovery and reads no age. The app's `GateSession` asks `session
ack --as app` before any screen whose gate writes the database, so over old
backups it would hold Approve on a restore gate, the remedy itself.

**Measured cost.** Not driven: whether a restore gate is ever answered in the
app was not established. A person is shown a refusal time that never comes,
and a restore from the app would wait for a backup; the terminal still answers
it.

**Closes when:** a verb's gate knows whether its write is a recovery (a
declaration beside its write surfaces), `gate_ages` leaves `refuses_from` off
it, and the app asks no backup check before a recovery's Approve. Ledger only.
