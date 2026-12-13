---
title: An active taxonomy copy still declaring [intake_old] display "Old" is read as Archive with no line saying so
found: at the build of #1523, U1120, 2026-12-12.
issue: no
---

**The mechanism.** `inbox_order.archive_display` reads a declared display of
`Old` as `Archive`, so a library whose active taxonomy was copied before U1120
(the live one carries `[intake_old]` written on 2026-10-07) archives into
`INBOX / Archive` while its copy still says Old. Nothing on the rotation's
screen or in `crate doctor` names the difference; doctor's origin check only
says the copy differs from the shipped template.

**Measured cost.** None to the library: every INBOX reader (the rotation, the
mirror, the landing's order) goes through the one helper, so they agree. A
person reading the copy reads a name the tree no longer carries. Not driven
on the live copy, which a cloud session never reads.

**Closes when:** the live copy's display is edited to `Archive` by hand, or
doctor's taxonomy check names a declared `Old` once. Ledger only.
