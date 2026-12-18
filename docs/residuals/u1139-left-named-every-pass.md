---
title: A playlist owned whole left by three passes is named under owned_left on every later pass, not once
found: at the build of #1564, U1139, 2026-12-17.
issue: no
---

**The mechanism.** The card asks that a playlist listed and left by three passes in a row be named once as left. `owned_left.split` names it, with no command, under `summary.owned_left` and one info row on every pass from the fourth until something about it changes, the conservative reading, so it never drops out of sight.

**Measured cost.** One line per pass in the report for each such playlist. Nothing is offered or planned for it.

**Closes when:** Phillip says whether "named once" means one report only; if so, the record keeps that it was named and the pass says nothing more until it changes. Ledger only.
