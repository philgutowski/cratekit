---
title: crate audit vocals lists a row whose vox association rekordbox marked removed as untagged-vocal, and the tagger writes nothing for it
found: at review round one of #1219, U1017, 2026-12-01.
issue: no
---

**The mechanism.** `vocals/audit.py` reads the tag through `vox_tag.vox_tagged`, which skips an association whose `rb_local_deleted` is set, while `rb_writer.add_my_tag` counts that row as already tagged. A level 80 row with a removed association is listed `untagged-vocal`, the apply reports `written 0, already 1`, and the next audit lists it again. Its detail says the apply tags a row that never carried the tag, so the wording no longer claims it, but the row stays listed.

**Measured cost.** Driven at review round one on a disposable database. Whether rekordbox leaves a removed My Tag as a soft deleted association is unmeasured (R-2063), so no live row is known.

**Closes when:** R-2063 is measured; if rekordbox does keep such rows, the audit names them as removed in rekordbox, or R-2277 gives the tagger a way to settle them. Ledger only.
