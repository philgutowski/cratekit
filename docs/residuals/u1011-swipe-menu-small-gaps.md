---
title: The swipe menu revokes a phone with no confirmation and shows when a phone last synced as a raw stamp
found: at the review of #1206, U1011, 2026-12-01.
issue: no
---

**The mechanism.** The Phones submenu's Revoke runs `crate swipe phones --revoke` on one tap, though a revoke is permanent and pairing again gives a new id; and each phone's line shows `last_synced` as the stored UTC stamp, not a local time or an age.

**Measured cost.** Not driven, no Swift toolchain in the container. A revoke made by mistake costs one pairing; the stamp is true but hard to read.

**Closes when:** Revoke asks once before it runs, and the line shows the stamp as an age or local time, read against the terminal at the next attended sitting. Ledger only.
