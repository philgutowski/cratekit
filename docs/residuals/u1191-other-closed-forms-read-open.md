---
title: The residual overlap warning reads an entry closed in a form other than a Closed line as open, and misses relative module paths
found: at the review of #1680, U1191, 2026-12-22.
issue: no
---

**The mechanism.** `shared_identifiers` in `scripts/board.py` reads an entry
as open unless it carries a line opening `**Closed`, the form the card names.
The ledger also closes entries as `**Decided ..., closed without building.**`,
`**How it is closed.**` and a sentence saying one half closed, and those read
as open, so a new file naming their symbols is warned against a dead entry.
`identifiers` follows the card's shapes and no more: a module path relative to
the package, such as `modules/tools/backup.py`, the commonest path form in the
ledger (about 925 spans), is never an identifier, nor a class qualified or
parametrised test, `tests/x.py::TestA::test_y` or `::test_y[a]`; and a
directory span such as `src/cratekit/` or a two letter abbreviation such as
`e.g` counts as one.

**Measured cost.** Driven by the review over 41 spans and today's ledger: a
missed overlap reads as none and a dead entry reads as live. Noise, never a
refusal or a changed number, since the warning changes nothing landed.

**Closes when:** the ledger settles on one closed form, or the reader learns
the others, and the identifier shapes take relative module paths. Ledger only.
