---
title: A retired source's vocabulary table is skipped before its shape is checked, so a malformed one loads with no word
found: at the review of #1363, U1070, 2026-12-03.
issue: no
---

**The mechanism.** `_build_vocabularies` in `src/cratekit/core/taxonomy_build.py` skips a source in `RETIRED_VOCABULARY_SOURCES` before it reads the table, so `[vocabulary.cyanite] words = 3`, or `[vocabulary] cyanite = 5`, loads with nothing said.

**Measured cost.** Driven by the review through `load_taxonomy` on the shipped text plus each: both load. Nothing reads the table and the card allows a silent skip, so no person pays.

**Closes when:** a later card gives the loader a note channel and names a skipped retired table there, or never. Ledger only.
