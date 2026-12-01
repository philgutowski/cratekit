---
title: A whole library audit refused over a majority of unmapped rows still prints a counts line of zeros
found: at review round two of #1219, U1017, 2026-12-01.
issue: no
---

**The mechanism.** `modules/audit_listing.py`, `payload`, always closes the checks with a counts line, and both verbs build the payload before reading the refusal, so a refused run prints `titles.counts: agrees 0, differs 0, ...` under the `library-paths-majority-unresolved` cause over rows it never read.

**Measured cost.** Driven at review round two over five rows under an unmapped prefix. The refusal above the line is plain, so no one is shown a clean report.

**Closes when:** the refused payload carries no counts line, or one saying no row was read. Ledger only.
