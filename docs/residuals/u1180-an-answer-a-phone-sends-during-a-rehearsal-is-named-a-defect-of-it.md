---
title: An answer a phone sends while a verb rehearses fails the rehearsal and is named a defect to report
found: at the review of #1683, U1180, 2026-12-22.
issue: no
---

**The mechanism.** A rehearsal that witnesses the live state folder
(`rehearsal_verbs.rehearse` with `witness_state`, U1178) lists every live state
file before and after and refuses any difference as its own defect. It leaves out
only what a backup writes. The phone service keeps each answer in the swipe
answers store in that folder, so an answer that arrives while the copy is written
is a difference the rehearsal did not make. The six verbs U1180 put on the rule
witness the folder too, `metadata mytags-vocals` the longest, since it reads the
library's tags inside that window.

**Measured cost.** Driven on a fixture, the phone's write simulated from a second
connection: the rehearsal exits 1 naming `local/swipe/answers.db-wal` and says to
report it, the copy is kept, and nothing live was written. A store only held open
does not trip it. Running the command again succeeds. No real phone was driven.

**Closes when:** the listing leaves the answers store out, or the refusal says
another writer may have made the change and to run the rehearsal again. Ledger
only: it fails safe and a second run clears it.
