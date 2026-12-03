---
title: crate audit vocals tells a no-level row whose ID is stored as bytes that adopt --library gives it rekordbox's level, and the library scope never plans that row
found: at the review of #1269, U1031, 2026-12-03.
issue: no
---

**The mechanism.** `crate audit vocals` (U1031) reads every active row through `db.get_content()` and names a `no-level` row with a reading `read`, saying `crate analyze adopt --library` gives it that level. The library scope adopt plans over, `rekordbox_check.library_scope`, leaves out a row whose ID is stored as bytes and counts it in what the scope passed over (`adopt-rows-unread`), so such a row is promised a level the adopt never plans, and stays `no-level` after every run.

**Measured cost.** Not driven on a real database: the reviewer saw the producer only in a fake `_Db`, and whether any live row with a bytes ID is analysed with Vocal on and carries no level is unmeasured. Where it occurs, the audit's sentence is false for that row, and the adopt's own warning names it as unread.

**Closes when:** the audit reads the same bytes ID rule as the library scope, naming such a row apart from `read`, or the library scope reads bytes IDs. Ledger only.
