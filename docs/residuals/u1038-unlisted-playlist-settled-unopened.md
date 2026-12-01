---
title: swipe unlist settles past a synced playlist the account listing leaves out without opening its id, so a live playlist omitted from a listing keeps the disliked track for good
found: at the review of #1285, U1038, 2026-12-01.
issue: no
---

**The mechanism.** U1038 made an `unlisted` read block no settle, as the card asked, so retired playlists stop holding every dislike. `unlist._read` does not open an unlisted id, where `sync removed`'s `read_one` does. The reviewer drove a synced playlist the listing omitted while its id still opened and held the version: the plan took nothing off, settled the version, and a rerun had nothing queued.

**Measured cost.** The track stays on that playlist for good, and the gate screen says no synced playlist lists it. Reachability is unmeasured: the producer is an account listing that leaves out a live playlist (the listing has no total, R-385), and no input producing one was driven.

**Closes when:** an unlisted id is opened as `sync removed` opens it, blocking the settle unless it answers not found or is retired. Ledger only.
