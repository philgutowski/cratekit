---
title: A backfill apply that breaks after creating a set's playlist leaves it recorded and empty, and the backfill never fills it
found: at the review of #1486, R-2634, 2026-12-11, on main's code as well.
issue: yes
---

**The mechanism.** `export set`'s backfill (`_export_set_backfill` in
`src/cratekit/export/set_cli.py`) lists INSPIRATION playlists with no account
playlist recorded in the ledger. `sets.apply_set` records the playlist when it
is created, before any track is added, so an apply that fails on a set's first
add leaves that set recorded with no tracks. The next backfill, continued or
fresh, reads it as already on the account and plans nothing for it, while the
failure's advice says "resume or run crate export set again for the rest".

**Measured cost.** Driven on fakes at the review, identical with main's
`set_cli.py`: a backfill of sets A and B with the account failing B's add made
A, created B empty and recorded it; the continue and a fresh `export set` both
said every INSPIRATION playlist already has an account playlist. B stays empty
until a person runs `export set TRACKLIST --name B`. The product's advice is
false (METHOD's board bar, b).

**Closes when:** the backfill plans a recorded set whose ledger holds no added
or refused track, or the failure names the set and the `export set TRACKLIST
--name` that fills it. A test drives the broken apply and the next backfill.
