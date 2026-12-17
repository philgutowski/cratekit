---
title: A twin in its home keeps the account playlist's whole name, its folder's prefix included
found: at the build of #1557, U1133, 2026-12-17.
issue: no
---

**The mechanism.** `twins.twin_name` drops only the old `DOWNLOADED ` prefix,
so an account playlist titled `TOOLBOX Beatless No Vox` in the account folder
`TOOLBOX` has its twin at `TOOLBOX / TOOLBOX Beatless No Vox`, while
`sync pair`'s discovery names a rekordbox playlist in TOOLBOX by the title
less its folder (`pair_discover.name_of`). The landing and the move keep the
name as it was, since the brief asks for a move and no rename, and a rename
of a twin already landed would be a second change on the rehearsal rule.

**Measured cost.** Not driven against a library: the name reads twice in
rekordbox's tree. Nothing is lost and the pair holds.

**Closes when:** Phillip says whether a homed twin drops its folder's prefix;
if so, the landing names it by `name_of` and `sync twins` renames those
already homed, gated as a change. Ledger only.
