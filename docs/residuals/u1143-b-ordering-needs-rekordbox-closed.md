---
title: setbuild --from-playlist reads the database on a copy, so it refuses while rekordbox or its agent is running
found: at the build of #1572, U1143, 2026-12-18.
issue: no
---

**The mechanism.** The playlists are read through `rb_writer.read_only_copy`,
the conservative read that never hands the live path to the binding, and that
copy refuses while `rekordbox` or `rekordboxAgent` runs, since the copy could
be torn. A DJ with rekordbox open, building the set they are about to play,
is told to quit it first.

**Measured cost.** A refusal that names rekordbox, never a wrong order. Not
driven on the machine.

**Closes when:** a read handle on the live file, as `crate playlist add`
plans on, is judged safe for this verb at an attended sitting, or left as is.
Ledger only.
