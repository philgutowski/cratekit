---
title: A restore of a swipe apply session puts back the memberships and the Peak mark of a phone's band answer, and not the energy level or its hand mark
found: at the build of #2029, U1244, 2026-12-29.
issue: no
---

**The mechanism.** `mirror_edits.write` keeps each file's Peak mark in the
session record for every change that sets or clears it. The energy level and
its hand mark are kept only where the caller hands them in as `kept`, which
`tag energy` does (U1244) and `swipe/energies.py` does not.

**Measured cost.** Read from the code and not driven through a restore. After
one, a file keeps the level and mark the phone's answer gave it while its row
sits in the band it left, and the next `route resort` adds the row to the hand
band's playlist too. `docs/GUIDE.md` names the tags a restore puts back, and
does not claim this one.

**Closes when:** `apply_energies` hands the same `kept` list in, with a restore
test. Ledger only: nothing is lost, and the restore says what it covers.
