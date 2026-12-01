---
title: crate audit vocals sorts a file whose voxlevel tag is not a number as no-level, the reason a level that is absent gets
found: at review round one of #1219, U1017, 2026-12-01.
issue: no
---

**The mechanism.** `tags.read_vox_from_file` answers None for a present value that is not a whole number, as the tagger reads it, so a `voxlevel` of `loud` is sorted `no-level` with the detail that the file carries no vocal level. The audit keeps the tagger's read on purpose, so the two never parse a level apart.

**Measured cost.** Driven at review round one with a written `loud`. No producer of such a tag is known; every Cratekit writer stamps an integer.

**Closes when:** a reader of the level distinguishes a malformed value (`tags.read_energy_checked` is the pattern) and both the tagger and the audit name it. Ledger only.
