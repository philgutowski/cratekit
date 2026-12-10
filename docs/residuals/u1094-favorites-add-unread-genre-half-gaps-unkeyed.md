---
title: A favorites add whose genre half cannot be predicted keys its rehearsal on no genre gap, so a gap made after the rehearsal is closed live under an equal verdict
found: at the review of #1443, U1094, 2026-12-09.
issue: no
---

**The mechanism.** `favorites/add_cli.py` keys a rehearsal on the plan's
digest and the gaps its commits would close (`rehearsal_digest`). The genre
half's gaps are read on the Favorites playlists `add.predict_genre` names in
`into`, which is empty when the genre half cannot be predicted (All Favorites
holds no live track until the placement fills it). Such a plan is counted a
change and rehearsed, but a gap made in a genre Favorites by hand between the
rehearsal and the apply leaves the key unchanged, so the verdict reads
`equal` and the live commit closes that gap with no rehearsal of the move.

**Measured cost.** Driven by the round one review with a gap made by SQL
(its `test_h16`): one held membership moved from place 3 to 1, unrehearsed.
Track order is kept and nothing is lost. The producer needs the library's
first favourite ever and a change in rekordbox between the two commands;
neither was driven against rekordbox.

**Closes when:** an unpredicted genre half keys on `write.numbers.held_moves`
over every live genre Favorites playlist under the tree root. Ledger only: no
row is lost and the order holds.
