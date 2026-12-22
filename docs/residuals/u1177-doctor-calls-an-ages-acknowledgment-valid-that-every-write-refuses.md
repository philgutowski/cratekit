---
title: Doctor reports an ages rule acknowledgment valid until its expiry while every write over it refuses on a backup's age
found: at the review of #1692, U1177, 2026-12-22.
issue: no
---

**The mechanism.** `doctor_backup._check_backup_acknowledgment` says an
acknowledgment on record is valid until its expiry and which rule minted it.
Since U1177 a write over an ages rule record also needs both backups under
five days at that moment, which the row does not say.

**Measured cost.** Read, not driven. Low: the two backup age rows beside it say
the backup is due, and the write's refusal names the portion and the remedy.

**Closes when:** the row says, for an ages rule record, that writes over it
refuse from the moment the oldest portion turns five days, as the gate's
`backup_ages.acknowledgment.refuses_from` does. Ledger only.
