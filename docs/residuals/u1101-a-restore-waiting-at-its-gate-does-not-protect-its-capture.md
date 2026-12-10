---
title: A restore waiting at its gate does not protect the capture it offered from a prune
found: at the review of #1462, U1101, 2026-12-10.
issue: no
---

**The mechanism.** `crate restore run SESSION_ID` asks its question before it opens a session, so while the answer is pending nothing in the session log or the reconciliation latches names the capture it offered. A clean write in that window prunes the store after it closes (`session.assert_gates`, then `restore_retention.prune_after_write`), and `crate restore prune` lists it, so a capture past the newest five and older than thirty days can go before the person answers.

**Measured cost.** Driven at review round two: a session's capture aged sixty days with five newer, `crate restore run` left at its gate, then a clean write, printed the capture gone; the gated prune listed it too. The person approving is then told the capture is gone. It needs a write run while a restore waits, which already makes the restore's plan stale, and the capture is one the decided rule drops.

**Closes when:** a restore's pending offer protects the capture it names (a pin the provider reads), or the restore re-reads its plan and says the capture was pruned since it was offered. Ledger only.
