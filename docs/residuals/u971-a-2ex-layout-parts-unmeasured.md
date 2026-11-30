---
title: The vocal reader holds a .2EX to two parts of its layout nobody measured on one, and lets one measured field through
found: at the review of #1099, U971, 2026-11-30.
issue: no
---

**The mechanism.** `rekordbox_check.find_tag`, the walk both the grid and the
vocal reader take, refuses an analysis file whose `PMAI` header states a
length other than the file's size. That was measured on `.DAT` files; on the
`.2EX` the fixture builds it so and the 19 real files were not read for it.
`vocal_frames` reads bytes 18 to 19 of the `PVDI` section, which read 1 on all
19 and whose meaning is unknown, and holds them to nothing. A second `PVDI`
section in one file is ignored, the first winning.

**Measured cost.** None driven. If a real `.2EX` states another length, every
row reads `unreadable` in `crate analyze check`, which is visible and never a
false share. A later rekordbox that changes bytes 18 to 19 alone, or writes a
second section, is read as this one.

**Closes when:** the attended trial card, A243, reads the real `.2EX` files of
sitting 52 with the check and compares their counts to the card's, and
records the header length against the size and bytes 18 to 19. Ledger only:
it closes at an attended sitting.
