---
title: A dislike a later swipe stands over is left out of the count of swipes waiting, even where a stopped pass already took its row out
found: at the build of #2012, U1230, 2026-12-29.
issue: no
---

**The mechanism.** The count of swipes waiting leaves out a dislike that a later swipe of its row stands over, read from the answers alone. A pass that stopped after the row left, and before its answers settled, is finished by the next one from its session record, whatever the row's later swipe says. The count reads no session record, so it does not see that this one dislike still has a pass to run.

**Measured cost.** Not driven: it takes a stop between two writes and then a later swipe of a row no phone is dealt any more. The row's removal is already done, the next pass that runs for any reason finishes it, and only the count reads one short until then.

**Closes when:** the count reads the unfinished removals beside the answers. Ledger only.
