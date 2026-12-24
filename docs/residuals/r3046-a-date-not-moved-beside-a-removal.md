---
title: A sync pair whose removal landed and whose pairs document then cannot be written keeps a record of an add it never sent
found: at the review of R-3046, #1859, 2026-12-24.
issue: no
---

**The mechanism.** The date R-3046 moves is written in the step that asks for the add, so a pairs document that
cannot be written there stops the write as a failed request does. Beside a removal that landed, that keeps each
track asked for as not known to have landed (R-2996), its row too (R-3026), though none was sent.

**Measured cost.** None found. Driven on fakes through `sync pair`, the disk full at that write: the next sync put the track on Tidal and the pair
settled in 8 of 8 cases.

**Closes when:** a failure before the request is told from one of the request. Ledger only.
