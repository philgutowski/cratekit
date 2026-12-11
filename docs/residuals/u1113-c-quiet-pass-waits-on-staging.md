---
title: A quiet pass lists nothing earlier playlists owe while the staging folder holds any file a landing would take
found: at the review of the U1113 branch, round one, 2026-12-11.
issue: no
---

**The mechanism.** A pass whose `sync all` queued nothing new lists what
earlier playlists owe only when the staging folder holds no landable file
(`sync_land._staging_clear`), so a quiet night beside a pass waiting at its
landing gate ends as it did before U1113 rather than refusing at its download.
The check reads the folder, not whose files they are, so a stray file nobody
lands keeps every quiet pass from listing. A file stray there is said on the pass's report as "so they alone start no pass".

**Measured cost.** Driven in `tests/test_sync_held_back.py`: the pass ends
NO_OP saying why. A non quiet pass is refused by `_alone` naming each file as
before, so the stray file is found by the next pass that queues new music.

**Closes when:** the quiet pass reads the folder through `beside.beside` and
lists when everything there is its own. Ledger only.
