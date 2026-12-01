---
title: Every deal and playlist request copies the whole database and filters every row for a clip
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** `/deal` and `/playlists` each open `rb_writer.read_only_copy`, a copy of the database, per request; the deal's clip filter resolves every scoped row's clip file.

**Measured cost.** The filter alone took 1.23, 1.40 and 1.36 s for 20,000 clip rows on this container, a fixture; the copy was not timed and no real library was measured.

**Closes when:** a deal on the real library is timed at the first attended card (#1161), and the copy is held between requests if it is slow. Ledger only.
