---
title: The behaviour compare's byte count rule reads every key ending in bytes, not only the rehearsal's, and never checks the counted files hold the process words
found: at the review of #1688, U1173, 2026-12-22.
issue: no
---

**The mechanism.** `scripts/behaviour_compare.py`'s `explained_by_lengths` reads a byte count's change as explained when it is a sum of at most `MOST_TIMES` (four) of the process words' length changes. The rule reads any number under a JSON key ending in `bytes`, in what a command prints, a written file or a table's row, so a count that has nothing to do with the rehearsal's copied state (an export's or a restore's printed `bytes`) may move by up to four times the pid's length change, when the two captures' pids differ in digit count, and read as none. It never checks that the files a count was taken over hold the words at all. `BYTE_COUNT` also accepts a key with one quote escaped and the other not, which only matters where both texts hold the same key.

**Measured cost.** Driven at the review: with pids 1910 and 10002 a printed count moved by 4 reads as the same, by 5 as a difference. A real regression of one to four bytes in a printed or stored count, on a compare whose pids differ in digit count, would be missed. No such regression has been seen. Maintainer facing.

**Closes when:** the capture records, per file, how many times it holds each process word and the rule reads counts by those, or the rule is limited to the rehearsal's own keys. Ledger only.
