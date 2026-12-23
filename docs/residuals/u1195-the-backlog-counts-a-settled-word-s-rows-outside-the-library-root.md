---
title: The backlog says a settled word's row follows a retag when its file is outside the library root
found: at the review of #1697, U1195, 2026-12-22.
issue: no
---

**The mechanism.** `tagging/backlog.py` counts a settled word's rows as reached
when the file carries the word alone, with no look at whether the file is under
the library root, and `taxonomy alias` walks only the root. The campaign's gate
shows those lines beside its own count.

**Measured cost.** Driven on a fixture: the `campaign` line says one row follows
by `crate tag rows`, over a `plan writes` line that counts no change. The row is
never written, on this campaign or a later one, until its file is retagged by
hand.

**Closes when:** the backlog counts a row whose file is outside the root as not
reached. Ledger only.
