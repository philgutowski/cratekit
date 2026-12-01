---
title: sync removed counts Liked and Disliked as playlists of yours, so a marked track in Disliked is kept from it
found: at the review of #1168, U1003, 2026-12-01.
issue: no
---

**The mechanism.** `swipe plan` counts the recorded Liked and Disliked as
Cratekit's own, but `sync removed` has its own set, the intake and routing
trees with the twin, and does not read the answers store, so either playlist
keeps a track from `sync removed` as a playlist of yours.

**Measured cost.** Read from `sync/removed.py`, not driven. It errs safe: a
track kept, not removed.

**Closes when:** `sync removed` reads the recorded playlists too, or the
difference is a decision. Ledger only.
