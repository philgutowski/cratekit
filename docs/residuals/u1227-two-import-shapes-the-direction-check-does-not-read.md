---
title: The direction check between features misses an import that only a package's own initializer makes, and a name reached through another module that is also imported for typing
found: at the review of #2009, U1227, 2026-12-29.
issue: no
---

**The mechanism.** `scripts/refactor_measure.py` reads what an import statement names. Importing `cratekit.swipe.apply` also runs `cratekit/swipe/__init__.py`, and `largest_circle` does not follow that, so a circle closed only by an initializer is not counted. And `upward` drops a name read off a module the file also imports under `TYPE_CHECKING`, taking it for an annotation's, so `plan.apply.other()` at runtime beside a type only import of `swipe.apply` is not found.

**Measured cost.** None today. With every initializer's import added the largest circle on the tree of `b427bd02` is still 83, and the one use the second reading drops, in `intake/native.py`, is an annotation. Both shapes were driven on made up modules.

Beside R-2043, open, a third shape of the same measure: a module handed over other than by a top level import.

**Closes when:** the circle follows the initializers an import runs, and a use says which local name it was read from. Ledger only: no person using a verb pays for it.
