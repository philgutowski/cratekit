---
title: A track the mirror added and had not read back when the service replaced its release is read as a person's addition
found: at the build of #2027, U1242, 2026-12-29.
issue: no
---

**The mechanism.** A swap is told from a playlist's snapshot, and an add the provider has not confirmed waits beside it, under `unconfirmed` (R-2986), not in it. When the service replaces such a release before the next run reads it, no snapshot holds the old one, so `mirror_swaps.find` has nothing gone to tie the new one to. The new release is read as a track a person added that no row is.

**Measured cost.** Read off the code, not driven. One track downloaded a second time, seen at the landing as a duplicate. It needs a call that failed and a release replaced between the same two runs.

**Closes when:** `find` also reads an unconfirmed add its playlist lacks as gone, or the case is seen. Ledger only.
