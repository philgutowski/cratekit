---
title: A band answer on a marked track filed in two genre folders leaves the second folder's Peak playlist where that folder lacks the band chosen
found: at the review of #1543, U1126, round two, 2026-12-17.
issue: no
---

**The mechanism.** A Low, Med or High answer on a track that carries the Peak mark takes the mark off and refiles the track by `route resort`'s rule (`organize.mirror_edits._refile`), which leaves every routed playlist routing does not name. `swipe.energies._unreached` makes the answer wait only where the band chosen in the genre's own folder is missing, so where a second genre's folder holds the Peak playlist and not the band, the track leaves that folder's Peak playlist and joins nothing there; the gate says it, "not in the tree yet: Afro House / Med". `crate tag peak --clear` from the same state makes the missing band (`_peak_memberships`) and files the track in it, so the two ways of taking the mark off disagree on that folder.

**Measured cost.** Driven by the reviewer on a fixture: Deep House and Afro House both file the track, Afro House holding only High; `tag peak`, then a phone Med answer, and the track ends in Deep House / Med alone. An unmarked track does the same since U1024. The session record keeps the mark for a restore, and the next `route resort` making the band was not driven.

**Closes when:** the band answer makes a missing band place in a folder that already exists, as the peak move does, or leaves that folder's Peak playlist alone. Ledger only.
