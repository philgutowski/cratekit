---
title: swipe unlist trusts a held read's count and stamp for a week, a span no live read has measured
found: at the build of #1281, U1037, 2026-12-01.
issue: no
---

**The mechanism.** `removed_kept.MARKED_FOR` is seven days: `swipe unlist`
answers a synced playlist from a held read while the account lists it with
the count and last updated stamp it listed when read. `sync removed` measured
the stamp moving on a write within its six hours (sitting 86); nothing has
measured it over days, or for a change the provider makes itself (a track
relinked or withdrawn) rather than a person or Cratekit.

**Measured cost.** Not driven live. A change that moved neither count nor
stamp would leave a disliked version on that playlist and settle it. The cold
cost the week bounds is about 2,300 calls at 743 playlists (sitting 114), paid
at most once a week, over the 1,500 ceiling, so that first run parks and the
next continues without reading a held playlist again.

**Closes when:** an attended pass compares a held read past six hours against
a fresh read of the same playlists and finds them equal, or a difference
shortens the bound. Ledger only: it closes at an attended sitting.
