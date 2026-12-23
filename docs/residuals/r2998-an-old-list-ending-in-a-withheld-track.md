---
title: An old list one short of its count because the playlist's last track is withheld is not asked about, so it still retires a playlist, vouches for a debris copy and proves a set
found: at the review of R-2998, #1817, 2026-12-23.
issue: yes
---

**The mechanism.** Every reader that doubts a list asks past its start only where the list is not short
of its count: `_listed` in `src/cratekit/label/cli.py` where there is no shortfall, `playlist_listing` in
`src/cratekit/modules/outbound/tidal_reads.py` where the ids are as many as the count. A list short by a
withheld track is asked by `read_is_stale` alone, from where its page ended. Where the withheld track
is the last on the playlist that place is empty, which reads as withheld, so an old list ending there
is taken as the playlist. A withheld track elsewhere moves every later place, which is why the
question from past the start is not asked of a short list today.

**Measured cost.** Driven at the review over a stand in for the provider, on three readers. The year
playlist had lost a track and its old list was served, a withheld track last on both: the debris copy
holding that track was removed. A batch that left INBOX with one track swapped by hand was retired with
the track put on by hand. A set was planned as taken though the library lacks a track still on it.
`sync removed` reads any short list as not whole and offers nothing, by reading. The readers of R-2979
and R-2991 ask by the same rule and were not driven. The provider serving this state was never seen
live, and it needs a withheld track in the last place as well.

**Closes when:** a doubted list short of its count is asked past its start too, by an answer that
allows for the places withheld tracks hold. It earns an issue because a playlist can leave the
account with a track nobody was shown.
