---
title: A genre a person accepts on a tag retag review question is written with no hand mark
found: at review round one of #1244, U1025, 2026-12-01.
issue: no
---

**The mechanism.** `tag retag` asks a person when it has no specific answer, and writes the genre the person accepts through `retag_one`, with `tags.write_genre`. That is a person's choice, and it carries no `genrehand` mark, so a later automatic pass is not told it was set by hand. The brief named three marking writers (`tag set`, `tag suggest --set`, the phone through `swipe apply`) and this was outside it.

**Measured cost.** Driven: an accepted verdict wrote `Deep House` and the file reads unmarked. No later automatic pass that would overwrite a specific genre was driven: `tag retag` selects only coarse words and `tag remap` only words a tag job recorded, so the cost is unmeasured.

**Closes when:** `retag_one` writes the mark with a genre that came from an accepted review answer, read back. Ledger only.
