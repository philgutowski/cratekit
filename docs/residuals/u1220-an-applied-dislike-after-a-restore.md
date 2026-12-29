---
title: A row a restore brings back after its dislike was applied is offered to no phone again
found: at the build of #2002, U1220, 2026-12-29.
issue: no
---

**The mechanism.** Swipe answers survive a restore. An applied dislike's row can be back in the restored database, and the deck leaves out every row with a standing dislike, applied ones among them, so it is neither removed again nor offered.

**Measured cost.** Not driven, read from `swipe/deck.py`. The row stays in the library until a person removes it by hand; nothing is removed for it.

**Closes when:** a restore puts an applied answer whose row is back to waiting, or `swipe status` names such rows. Ledger only.
