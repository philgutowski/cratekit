---
title: A rehearsal refusing over a version record live cannot read names the area's copy, or says no record is kept
found: at the review of #1456, U1099, 2026-12-10.
issue: no
---

**The mechanism.** With rekordbox off the pin, a live write open over a
version record it cannot read refuses `app-version-pin-drift` naming the live
file. Inside a rehearsal area the same refusal names the area's carried copy
when the record is readable as a file but not as a record, and says "no
database fingerprint is recorded" when the file cannot be read at all, since
`_carry_installation_state` carries nothing then (so the area does not refuse
a rehearsal that live, under the pin, lets through).

**Measured cost.** Driven by the review with a record of garbage bytes and with
the record's path a directory: the reason slug and the remedy, `crate
rekordbox accept`, are the same as live; the message sends a person to a file
in the kept area, or names no file. No producer of an unreadable record on a
real Mac was driven.

**Closes when:** a refusal inside an area names the live record it was carried
from, and an unreadable one is named as unreadable. Ledger only.
