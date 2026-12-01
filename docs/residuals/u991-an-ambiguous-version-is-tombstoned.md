---
title: Swipe apply tombstones a version the deletion pass calls ambiguous
found: at review round one of #1155, U991, 2026-12-01.
issue: no
---

**The mechanism.** `deletion/run.py: finish_removed` tombstones every named row's version whose file stays, the ambiguous ones included, where `delete review` would not, since a tombstone for one of two rows sharing a version suppresses the other.

**Measured cost.** Driven to the tombstone; the cost needs the twin to be wanted again by a later sync, which was not driven.

**Closes when:** a person decides whether a dislike's tombstone should stand over an ambiguous version. Ledger only.
