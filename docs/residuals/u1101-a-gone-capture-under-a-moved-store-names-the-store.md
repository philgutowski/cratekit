---
title: A session whose recorded snapshot store is itself gone names the store as its capture
found: at the review of #1462, U1101, 2026-12-10.
issue: no
---

**The mechanism.** `restore.capture_root_of` returns the recorded path's parent when that parent is not a directory, so a session recorded under a store that no longer exists at that path (a library whose root moved) is reported as "the capture <store> is gone", naming the store rather than the capture.

**Measured cost.** Driven at review round two with a recorded `.../elsewhere/snapshots/stamp-x`: the message named `.../elsewhere/snapshots`. A misleading path in a refusal; nothing is lost. The producer, a volume remounted under another name, was not driven.

**Closes when:** a gone capture is named by the recorded path whenever no directory along it holds a manifest. Ledger only.
