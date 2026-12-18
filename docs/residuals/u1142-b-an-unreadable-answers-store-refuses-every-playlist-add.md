---
title: An answers store this build cannot read refuses every crate playlist add, swipe playlist or not
found: at the review of #1571, U1142, 2026-12-18.
issue: no
---

**The mechanism.** `crate playlist add` reads the swipe app's answers store on
every run (`intake/playlist_add_cli.elsewhere`), to refuse Liked and Disliked
by the ids it records. A store that exists and cannot be read, such as one a
later build wrote at another schema, refuses `swipe-store-unusable` before any
plan, so a hand made playlist nobody's verb keeps cannot be added to either.

**Measured cost.** Driven at review round two with the store's schema version
set to 999 by hand: `crate playlist add "Sets / Warmup" 4` refused with the
swipe message and wrote nothing. Nothing real was driven to produce such a
store; the refusal is the conservative reading, since which playlists swipe
apply keeps is not known while it cannot be read.

**Closes when:** an unreadable store refuses only a playlist the store could
name (one at the top named Liked or Disliked, or any if its ids cannot be
read), and the guide says which. Ledger only: nothing is lost or written.
