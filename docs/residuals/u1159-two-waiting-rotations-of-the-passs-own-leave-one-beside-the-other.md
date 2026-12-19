---
title: Two waiting rotation runs of the pass's own command are left side by side, one planned again in place and the row info
found: at the review of #1630, U1159, 2026-12-19.
issue: no
---

**The mechanism.** `sync_owned_step.plan_rotate` goes through `_plan`, which plans again in place the first unanswered run of `inbox rotate --if-writes` and leaves any other waiting; U1159 closed this shape for the mirror (`mirror_held` holds every run of the pass's own when more than one waits) and left the rotation, which predates it (U1119).

**Measured cost.** Driven: a second rotation run stays waiting beside the one planned again, and the row is info. Low: a rotation keeps no frozen plan, so the stale one's answer refuses as stale.

**Closes when:** `plan_rotate` holds or withdraws every extra waiting run of its own, as the mirror does.
