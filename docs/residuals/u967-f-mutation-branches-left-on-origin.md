---
title: A cloud session cannot delete the branches its Swift mutation rows were pushed on
found: at the mutation table of #1086, U967, 2026-12-01.
issue: no
---

**The mechanism.** A Swift guard's mutation is read on the App workflow from a pushed commit. U967 pushed each row on its own branch, `cloud/1086-mut-m1` to `cloud/1086-mut-m15`, so the fifteen ran in parallel. Deleting them afterwards was refused by this container's GitHub proxy, both by `git push --delete` and by the REST refs endpoint (HTTP 403).

**Measured cost.** Fifteen stale branches on origin, each one commit off `3e7b8865` with one guard reverted. No pull request names them and nothing merges them, but they show in the branch list.

**Closes when:** Phillip deletes them, or the cloud-unit skill says to push a Swift mutation row on the unit's own branch, reverted and restored in turn. Ledger only.
