---
title: The U1082 review probe and Swift mutants branch is left on origin, since the cloud proxy refuses a branch delete
found: at the review of #1408, U1082, 2026-12-08.
issue: no
---

**The mechanism.** A Swift guard is read on the App workflow from a pushed commit, so the round one reviewer and the mutation table pushed to `cloud/1408-review-probe`. Neither `git push --delete` nor the REST delete of the ref is let through by the container's proxy, so the branch stays, holding a probe test or a mutant and no work of the unit.

**Measured cost.** A stale branch on origin; nothing builds from it.

**Closes when:** the branch is deleted from a session that may delete refs. Ledger only.
