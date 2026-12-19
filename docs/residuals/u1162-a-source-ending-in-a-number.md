---
title: A source word ending in a number can lose it from the INBOX name when a shorter batch landed that day
found: at the build of #1637, U1162, 2026-12-19.
issue: no
---

**The mechanism.** `batch_name.date_first_form` reads a last ` N` as the folder's count, the one `free` gave, only when the name without it is a batch's (its folder is there, a record keeps it, or for `playlist redate` INBOX holds it). A label named `Sector 7` landed on a day a label named `Sector` also landed reads `2026-12-18 Sector 7` as `Sector`'s seventh batch, so its INBOX playlist is `Sector dec 26` numbered, not `Sector 7 dec 26`. The folder keeps its right name.

**Measured cost.** Not driven against a real library; the unit test drives both readings. A wrong word in one playlist's name, nothing moved or merged, since the name is still numbered free.

**Closes when:** a landing records the source words it named by, and both readers take them from the record. Ledger only.
