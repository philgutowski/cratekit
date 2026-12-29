---
title: A merge's session record that cannot be read turns the deleted playlist rule off, unsaid
found: at review round two of #1999, U1217, 2026-12-29.
issue: no
---

**The mechanism.** `inbox_join.removals` reads what a merge removed from `detail.inbox_merge`. A group with no `keep`, no `pieces`, or a piece that names no identifier marks the whole reading unread, and `inbox_join.deleted` then answers no for every account playlist, since a record that cannot be read is no proof of a deletion.

**Measured cost.** With one such record standing, a playlist a person deleted is made again by its next landing, and neither the gate nor the report says why. Not seen: the shape of the one merge on the real library was read off the card, not off its record.

**Closes when:** the landing's screen names the record it could not read, or U1218's merge is the only writer and its shape is tested against the reader. Ledger only.
