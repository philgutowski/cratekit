---
title: The tree writes of route and rebuild open the database with no write intent, so neither the application pin nor U978's probe judges them
found: at the round one review of #1110, U978, 2026-11-30.
issue: yes
---

**The mechanism.** `write/rebuild.py` and `write/routing_cli.py` (three sites)
open the live database with `rb_writer.open_db(cfg=cfg)`, leaving
`require_closed` at its default of False, so the two process refusal at the
open, the application pin and, since U978, the probe of a rekordbox update on
a copy are never asked. `commit_guarded` still refuses a running rekordbox at
the commit.

**Measured cost.** Driven by the round one review with the real `crate route
resort` on the suite's native fixture: under the pin it wrote four memberships
and recorded no baseline fingerprint; under an installed version off the pin
with no baseline it wrote the same rows; with a baseline recorded, a column
added and the version refused by the probe, a write intent open refused and
`route resort` still exited 0 and wrote the four memberships. The same on
origin/main before U978, with `app-version-pin-drift` in place of the probe's
refusal. A rekordbox update that migrated the schema reaches these writes
unjudged.

**Closes when:** every site in `src` that commits through `commit_guarded`
opens with `require_closed=True`, a guard in the suite walks the callers of
`commit_guarded` and refuses one that opened without write intent, and the
tree verbs' scenarios still pass. An issue: a guard on a path that writes is
absent (the board bar's d).
