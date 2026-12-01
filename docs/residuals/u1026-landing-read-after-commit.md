---
title: The native landing reads every row's vocal tags after its commit unguarded, so an unreadable removal marker reports a landed row as not added
found: at the review of #1245, U1026, 2026-12-01.
issue: no
---

**The mechanism.** `intake/native.py` `apply_rows` records the baseline after its commit through `metadata_cli.record_vocals`, which reads every vocal association with `vox_tag.vocal_carriers`. One association whose removal marker cannot be read refuses there, after the rows landed, and the landing reports that no row was added. The `_vox_read_back` a few lines below catches the same refusal because the commit has landed.

**Measured cost.** Driven at the review with one marker set to NULL by SQL: exit 25 over a row that was added. No producer of a NULL marker was driven.

**Closes when:** the landing's baseline record catches a refusal after the commit as `_vox_read_back` does, leaving the rows unjudged and saying so. Ledger only.
