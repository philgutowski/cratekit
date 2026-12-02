---
title: Four branches holding U1041's Swift mutations are left on origin, because the cloud proxy refuses a branch delete
found: at the mutation table of #1303, U1041, 2026-12-02.
issue: no
---

**The mechanism.** A Swift guard's mutation is measured by a pushed commit and its App run (the cloud-unit skill, step 7). U1041 pushed its four as `cloud/1303-mut-s1` to `s4` so the unit branch never carried one. Deleting them was refused by the session's proxy both ways: `git push --delete` with HTTP 403, and `DELETE git/refs/heads/...` with "Write access to this GitHub API path is not permitted through this proxy".

**Measured cost.** Four stale branches, each one commit off `cloud/1303-...` at `7fed95a`, each marked never to merge. Nothing reads them.

**Closes when:** they are deleted from a session or a person that may delete a branch, and the skill says to measure a Swift row on a branch the unit's own merge removes, or that this proxy cannot delete one. Ledger only.
