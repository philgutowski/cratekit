---
title: crate taxonomy alias accepts a word a Discogs row answers, and Discogs goes on writing the row's folder
found: at the review of #1754, U1208, 2026-12-23.
issue: no
---

**The mechanism.** `taxonomy_word.off_taxonomy` asks the resolver with no
source, so it cannot see a source's vocabulary table, and a table is asked
before the aliases. A word with a `[vocabulary.discogs]` row reads as unplaced,
the alias is saved, and a Discogs style of that word still files by the row.
True of the table's first rows since U244; U1208 adds six more words.

**Measured cost.** Driven through the planner, not the whole verb: with the
row Neo Soul to Soul in the copy, an alias of Neo Soul to R&B is accepted and
Discogs writes Soul. The files already carrying the word are retagged as asked.
Editing the row's tag is what moves the style. An alias saved before the
upgrade is respected: the row is then not added.

**Closes when:** the verb names each source's row for the word, or refuses with
the row to edit. Ledger only.
