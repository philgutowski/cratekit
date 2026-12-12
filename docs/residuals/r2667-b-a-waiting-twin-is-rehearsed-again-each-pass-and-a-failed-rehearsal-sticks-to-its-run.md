---
title: A waiting twin is rehearsed again on every pass, and a failed rehearsal sticks to its run
found: at the review of #1514, R-2667, 2026-12-12.
issue: no
---

**The mechanism.** The owned step plans a waiting unanswered twin run again in place and runs `sync twins --job --rehearse --if-required` under it every pass (`cli/sync_owned_step.py`, `rehearse`). `--if-required` asks whether the rule requires a rehearsal, not whether an equal one is kept, so a twin the rule requires to rehearse is copied again each night and each Sync. A rehearsal whose write fails keeps its area under the run, so every later rehearsal of that run refuses `output-exists`; the step's message names answering the run `abort`, after which the next pass plans afresh. `sync_pair_step.rehearse` has the same shape (U1095).

**Measured cost.** Driven in the review: a second pass copied the live database again under the same run; a forced write failure left the run refusing every later rehearsal. Time and disk only; a real producer of a rehearsal write failure was not driven.

**Closes when:** the step skips a rehearsal an equal kept record already answers, and plans a fresh run when the reused one's rehearsal failed.
