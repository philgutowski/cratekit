---
title: With the library root away, crate swipe record makes a root and a store there and reports clean
found: at the review of #1149, U985, 2026-12-01.
issue: no
---

**The mechanism.** The store is made with `mkdir_private`, which refuses under the mount slot of a drive that is away (U982) but not a root that is simply absent elsewhere, so a record makes the root and `.cratekit/local/swipe/answers.db` and answers `recorded`, and `swipe verdicts` lists an empty store. `review list` does the same on the base.

**Measured cost.** Driven by the reviewer with the root moved away in a disposable library; the Mac's volume case, under the mount slot, was read and not driven.

**Closes when:** both verbs run the library's mounted precondition before opening the store. Ledger only.
