---
title: A phone's genre answer kept because the taxonomy no longer declares it gives no reason and no genre that works
found: at the review of #1973, U1214, 2026-12-27.
issue: no
---

**The mechanism.** `crate swipe apply` keeps a waiting genre answer whose word
the active taxonomy stopped declaring, by the test `tag set` asks, and writes
"no longer a genre the active taxonomy declares" beside it
(`UNDECLARED` in `src/cratekit/swipe/genres.py`). U1214 gave the refusals of
that test the taxonomy's own reason and the genres that work. This line is not
a refusal: it is stored with the answer and is part of the plan a gate's digest
covers, so a card that changed refusal wording alone left it.

**Measured cost.** Driven on a stand in database: an answer of `Electronica`
reads kept, with that sentence alone. Reached only when the taxonomy is edited
between the answer and the pass, which was not driven end to end.

**Closes when:** the kept reason carries `Taxonomy.folder_problem`. Ledger only.
