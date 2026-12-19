---
title: A tag suggest continue naming the run's own scope in another order or spelling refuses
found: at the review of #1610, U1153, 2026-12-19.
issue: no
---

**The mechanism.** `_scoped` in `src/cratekit/tagging/suggest_cli.py` compares
a continue's `--playlist` list with the one kept on the run as given. A run
planned on `--playlist Batch --playlist "Gigs / Late"` and continued with the
two in the other order, or with a row id in place of its path, refuses
`review-selection-invalid`, though it names the same playlists.

**Measured cost.** Driven at review: one refusal whose remedy, continue with no
`--playlist`, is correct and applies the approved plan. Nothing is written
wrongly and the scope is never widened.

**Closes when:** the comparison reads the resolved playlist rows rather than
the words given, or the refusal stays as the documented rule. Ledger only.
