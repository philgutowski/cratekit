---
title: A job that recorded no name and has already landed is refilled only while the account lists its playlist
found: at round one of the review of #1751, U1205, 2026-12-23.
issue: no
---

**The mechanism.** `crate inbox refill --jobs` reads the name of a job that recorded none from the account, as the landing did, though the job's own landing record already names its INBOX playlist.

**Measured cost.** Driven at the review: the playlist gone from the account, the refill is refused `intake-jobs-unusable` and writes nothing. Before U1205 every such job was refused. A job that recorded its name is not touched.

**Closes when:** the refill takes an unnamed job's name from its standing landing record. Ledger only, since only a job that recorded no name meets it, one queued before U1205 or with the warning `intake-playlist-unnamed`.
