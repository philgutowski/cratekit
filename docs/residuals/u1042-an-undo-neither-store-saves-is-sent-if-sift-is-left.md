---
title: An undo neither of the phone's stores can save is sent to the Mac if Sift is left before it saves
found: at the review of #1304, U1042, 2026-12-02.
issue: no
---

**The mechanism.** With both of the phone's stores refusing writes, an undo, Remove or replaced answer is held in memory only. The deck stops, and its line says that leaving Sift before it saves sends the answer taken back. If the person leaves anyway, the next start reads the answer from the stores, which never learnt of the undo, and sends it after the hold. A Delete taken back can then reach the Mac and `crate swipe apply`.

**Measured cost.** Driven by review round two on a stub that refuses every outbox write (`lsall,dbwrite`); whether both stores refuse together on a real iPhone is not measured. The person is told before it can happen.

**Closes when:** an undo is refused outright while neither store can save it, leaving the answer as it was, or Phillip judges the warning enough. Ledger only.
