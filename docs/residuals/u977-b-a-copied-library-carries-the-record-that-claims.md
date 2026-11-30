---
title: A library made by copying another's drive carries its record of backups, which claims the first library's mirror while that mirror is still unmarked
found: at the review of #1107, U977, round one, 2026-11-30.
issue: no
---

**The mechanism.** An unmarked destination holding files is claimed by the
library whose files fact records a completed backup to it
(`backup_owner._vouched`). The fact lives in the library's state folder, so a
second library made by copying the first one's drive, then given its own
volume identity and left on the same `backup.dest`, carries the first
library's fact and claims its mirror at its first backup, if the first
library has not backed up since U977 and so not yet marked it. Once the first
library's mirror carries its marker, the copy is refused.

**Measured cost.** Driven at round one with a directory copy of the library,
not a product verb: the copy's backup rewrote the first library's mirror,
with what it replaced in the dated archive. `crate fork` (U975, #1105), merged
into this branch before it landed, leaves the fact file behind
(`ForkAnswer.LEFT_BEHIND` in `core/state_files.py`), so the fork is not a
producer; a copy made outside the product is.

**Closes when:** the first library's next backup marks its destinations,
which the attended sitting for the second library (#1108) runs first, or the
fact records the identity that wrote it and a copy's differing identity
vouches for nothing. Ledger only.
