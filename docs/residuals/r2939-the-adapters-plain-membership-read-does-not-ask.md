---
title: An add to an account playlist reads its membership without asking whether the read is stale, so right after a change it can send tracks the playlist already holds
found: while building R-2939, #1770, 2026-12-23.
issue: no
---

**The mechanism.** The adapter's `playlist_tracks` answers "what is on it already"
for the year, dated and heard playlists, a collection export, a typed set and an
INBOX batch. It walks the pages and compares nothing with the declared count, so
a playlist served from before a recent change reads as holding fewer tracks. None
of those callers says the provider withholds anything, which is why R-2939 left
them. A removal or an order by position reads again and refuses a stale read.

**Measured cost.** Not driven. Read from the code: the tracks already there and
not served would be sent again, and what the provider does with a track sent
twice there was not measured. Several of these readings also have no listing
to say stale in.

**Closes when:** the adapter's membership read refuses or waits out a stale read
before an add is sent from it. Ledger only, since no cost was driven.
