---
title: The tag verbs still read a separator as needing a genre and ask about its hyphens
found: at the review of #1662, U1169, round one, 2026-12-22.
issue: no
---

**The mechanism.** The tag verbs' walk (`tagging/rows.py`, `confine_to_root`
False) files nothing, so U1169 left it reading every row as it always has: a
separator under the tools folder, its genre ten hyphens, reads `readable` and
`needs-genre`, and `tag backlog` and `tag campaign` list it and may ask a
question about the hyphen word. Adoption and every filer leave it alone, so
nothing is ever filed by an answer.

**Measured cost.** Driven by review round one on `scan_rows`; the base does the
same. A question nobody needs, on every backlog over a library that keeps
separators.

**Closes when:** the backlog leaves out what the genre tree leaves alone, or
names it apart. Ledger only.
