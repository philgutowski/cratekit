---
title: The behaviour compare's byte count rule explains any change when two process words change length in opposite directions, and never checks the counted files hold the words
found: at the review of #1688, U1173, 2026-12-22.
issue: no
---

**The mechanism.** `scripts/behaviour_compare.py`'s `explained_by_lengths` reads a byte count's change as explained when it is a sum of whole multiples of the process words' length changes. When one word grows and another shrinks (a pid losing two digits while the start time gains one), every change up to `MOST_EXPLAINED` is such a sum, so any byte count under a key ending in `bytes`, in output, a written file or a row, may move freely. And the rule never checks that the files a count was taken over hold the process words at all; any such count may move by the pid's length change.

**Measured cost.** Not reached today: a capture has one pid, and its start time is a fixed width `.3f` epoch, so only the pid changes length and the steps never have opposite signs. A real change of a count by exactly a multiple of the pid's length change would read as none, which no scenario has shown. Maintainer facing.

**Closes when:** the rule requires every step to have one sign, or the capture records, per file, how many times it holds each process word and the rule reads counts by those. Ledger only.
