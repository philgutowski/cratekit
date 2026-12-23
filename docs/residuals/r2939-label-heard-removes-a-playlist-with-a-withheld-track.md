---
title: label heard removes a dated playlist that holds a track the provider withholds, and names no track it left behind
found: at the second review of R-2939, #1770, 2026-12-23.
issue: yes
---

**The mechanism.** `label heard` (`src/cratekit/label/heard.py`) merges the tracks the dated playlist
lists into the year and removes the playlist. A track the provider counts and does not list is in
neither, and nothing says so. It read this way before R-2939, whose card leaves a playlist with
tracks truly withheld as it was. A different finding from the one filed beside it on `export set`,
which is about a stale read.

**Measured cost.** Driven over the adapter's listing: a playlist that counts 5 and lists 4 was
removed, the verb ended ok, and the fifth track was not named. How often a dated playlist holds a
withheld track is not measured.

**Closes when:** a dated playlist listed short is kept, or the short count is said at the gate and
in the report (`PlaylistListing.short` is already in hand in `_whole`).
