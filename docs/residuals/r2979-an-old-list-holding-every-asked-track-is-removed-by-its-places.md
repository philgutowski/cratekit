---
title: A removal planned on an old list that holds every asked track at other places takes the wrong tracks off, where the old list carries the playlist's current version tag
found: at the review of #1801, R-2979, 2026-12-23.
issue: yes
---

**The mechanism.** `remove_tracks` in `src/cratekit/modules/outbound/tidal_account.py` sends places,
read once. R-2979 asks from past the start only where an asked track is missing from that reading. An
old list as long as the count that holds them all, at other places, is asked nothing more, and its
places are sent.

**Measured cost.** Driven at the review through both acts of `label prune` over a stand in for the
provider: a year of four, the old four holding both tracks to take off at its first two places. Two
other tracks came off, and the read back refused as `read-back-differs`, saying to check by hand. With
the old list carrying its own old tag the provider refuses the removal and nothing is lost. Which tag
a stale read carries was never measured live. The same before R-2979.

**Closes when:** every removal asks from past the start before it sends places, one request more for
each, or a live reading shows a stale read never carries the current tag. It earns an issue because
tracks nobody named leave a playlist.
