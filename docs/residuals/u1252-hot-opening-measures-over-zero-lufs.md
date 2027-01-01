---
title: A short float recording whose first half second is a steady tone far over full scale is refused by loudnorm's own range check
found: at the review of #2130, U1252, 2027-01-01.
issue: no
---

**The mechanism.** A float source's drift intermediate is no longer clipped (U1252), so it can measure above 0 LUFS, which loudnorm refuses as `measured_I`. `master` then stops with ffmpeg's text and keeps no master.

**Measured cost.** A 24 s file, its first 0.5 s a steady tone at +14 to +20 dBFS and the rest at 0.05, is refused; before U1252 it mastered with the opening clipped. +12 dBFS passes, and at +14 and +20 so do 40 s and longer. Eight decaying thumps from +6 to +26 dBFS were driven and none produces it.

**Closes when:** the refusal names the cause, or the opening is held under full scale by the drift stage. Ledger only, since no recording that produces it is known.
