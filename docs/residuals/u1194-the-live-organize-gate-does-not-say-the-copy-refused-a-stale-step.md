---
title: The live organize gate reads equal and does not say its rehearsal refused a step an earlier one left stale
found: at review round two of #1696, U1194, 2026-12-22, driven.
issue: no
---

**The mechanism.** `facts` in `src/cratekit/organize/rehearsed.py` shows the
steps a plan leaves unwritten, read off the plan. A step refused on the copy as
stale is known only to the rehearsal, whose answer and record name it
(`LEFT_STALE`), so the gate shows `equal` alone.

**Measured cost.** The approved run then exits 11, `decision-stale`, for that
step, having written the others, which the refusal explains. With the earlier
step made to fail live by a patch, the edit the copy had refused was written
under `equal`; no producer of that was driven.

**Closes when:** the gate shows the kept rehearsal's own list of steps not
written. Ledger only.
