---
title: A recovery that fails to record the new drive after letting go of the pairs says nothing of them
found: at the review of #2067, R-3307, 2026-12-29.
issue: no
---

**The mechanism.** `restore bare-metal` lets go of the pairs inside its session and records the replacement drive's volume as the session closes. A write that fails there, as on a full disk, leaves the database down and the pairs let go of, and the bare `OSError` names neither.

**Measured cost.** Driven in the review with the failure patched in, no producer driven. Nothing leaves the account. A person reads a failure with no word of the pairs, and a rerun, once the database is removed as the refusal of a rerun asks, does the whole again.

**Closes when:** the failure of that last write is said as the recovery's own refusal, with what had landed. Ledger only.
