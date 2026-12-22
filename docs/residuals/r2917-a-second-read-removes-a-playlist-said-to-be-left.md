---
title: A playlist crate organize says it left because it could not be read is removed when the same run's second read answers
found: at review round two of #1745, R-2917, 2026-12-22.
issue: no
---

**The mechanism.** `_read_left_behind` in `src/cratekit/organize/account_mirror.py` keeps the
listing of a playlist whose batch left INBOX when the read succeeds and keeps nothing when it
fails. The mirror's own plan then reads it again. A first read that fails and a second that
answers put two lines in one report: `mirror-edits` and the area's fact say the playlist is left
and tell the person to delete it by hand, and the INBOX step plans its removal, which applies.

**Measured cost.** A run that contradicts itself. No edit is lost, since the second read showed
none. Driven with the failure injected at the fake; how often an outage outlasts the adapter's
retries and clears before the second read is not measured.

**Closes when:** the first read's failure is carried into the mirror's plan, so both sides of the
run say and do one thing. Ledger only. Beside it in the same file is the reading that takes an unread
listing for no edit, filed with this one.
