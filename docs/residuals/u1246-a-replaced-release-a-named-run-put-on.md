---
title: A release the service replaced stays beside the new one after a named mirror run put it on another playlist.
found: at the second and third reviews of #2031, U1246, 2026-12-29.
issue: no
---

**The mechanism.** `mirror_swaps.find` tells no swap while the old release is still listed on any mirrored playlist (U1242). When the service replaced a release, the library then moved its row to a folder a run names, and the account still takes the old release, that run puts the old one on, since the playlists listing the new one are left out and not read. The next full run finds the old release listed and follows no swap.

**Measured cost.** Driven at the reviews: the new release stays where the service put it and the old one on the named playlist, each named and held on every full run. The library's place and genre do not change, and nothing is downloaded, though one line on the account fact can say the new one is queued. Putting the new release in place of the old one by hand, or taking the old one off, settles it whole. Remembering what a named run put on was tried and taken out: it followed a release a person swapped by hand, and lost an edit made after an unanswered gate.

**Closes when:** a named run can tell that the release was replaced before it puts it on, or the full run can tell its own listing apart by playlist. Ledger only: it is named, loses nothing and has a way out.
