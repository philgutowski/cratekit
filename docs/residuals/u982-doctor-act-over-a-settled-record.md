---
title: Doctor adds the attach the drive act to a night line that says nothing waits
found: at the review of #1119, U982, 2026-11-30.
issue: no
---

**The mechanism.** `_check_night_pass` appends the refused firing's act when
that firing was a drive away. A record kept whole over an owed pass, whose
pass has landed since, reads `settled` through `sync_night.settle`, and the
line then says nothing waits, with the act after it.

**Measured cost.** Driven by the review with a hand written waiting record, a
real refused firing after a real unmount, and the landing's proof stood in.
The act is still true for the next night (keep the Mac awake with the drive
attached at the night's hour), so nothing false is said; the line reads oddly.

**Closes when:** the act is worded as the next night's, or left off a settled
record. Ledger only, a wording.
