---
title: A phone's batch already recorded is refused whole on a resend once a genre it names has left the taxonomy
found: at the review of #1149, U985, 2026-12-01.
issue: no
---

**The mechanism.** `crate swipe record` judges every genre answer against the active taxonomy before it looks at what the store already holds. A batch recorded while its genre was declared is refused `swipe-batch-invalid` when sent again after the genre left the taxonomy copy, and a new answer sent in the same batch is refused with it. The refusal's step, send the batch again once it is corrected, is not something a phone can do.

**Measured cost.** Driven by the reviewer with a hand edit of the taxonomy copy; `crate taxonomy alias` and `folder` were not driven as producers. The service card that resends batches does not exist yet.

**Closes when:** a resent answer already held is answered `already recorded` before its genre is judged, or the service card decides how a phone learns a genre was withdrawn. Ledger only.
