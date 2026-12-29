---
title: A band answered in Sift on a track marked by hand and since dragged to another band settles as already there, and the track stays where it was
found: at the review of #2075, R-3329, 2026-12-29.
issue: yes
---

**The mechanism.** `energies.plan_energies` asks whether a track is already in the band chosen by the file alone: a level in that band with the hand mark settles the answer as no effect. It never reads the playlist holding the track.

**Measured cost.** Driven through the gate: a file at Med with the hand mark, its track dragged from Med to Low, then Medium answered on the phone and applied. The answer settles "it is already in that band, set by hand", the track is still in Low, and Sift says "now" on Low again, so a tap on Medium can never take effect. Before R-3329 Sift showed Medium by hand there, which hid it. It earns an issue as the product saying something false.

**Closes when:** an answer for the band the file names moves a track another band playlist holds, and settles as no effect only where the band chosen holds it.
