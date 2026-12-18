---
title: The pair write's check reads every list before a stale refusal, though the card asked it to stop at the first moved one
found: at the build of #1593, U1144, 2026-12-18.
issue: no
---

**The mechanism.** `sync/pair_check.py::check` reads every paired account list before it refuses `decision-stale`, as it did before U1144. The card asked it to stop at the first moved list a write cannot survive. U1144 kept the full read: a refusal that named only the first moved list would let go of that list's held read alone, so the next plan would take the other moved lists from their held reads again and refuse again, one refusal, plan, rehearsal and pair of gates per moved list. Stopping early and letting go of every list the check did not reach instead costs the next plan and `sync removed` about what the full check costs (sitting 133: 852 check calls against about 750 to read the unreached lists afresh).

**Measured cost.** A refused write spends the whole check, about 850 calls on the measured account, where an early stop would spend a share of that on the refusal and the rest on the next plan. Not driven against the hour's line; the totals over the two commands are about equal.

**Closes when:** a design that stops the check early and still leaves the next plan reading every list it could not vouch for, with the calls measured at an attended pass, is built, or Phillip decides the full read stands. Ledger only.
