---
title: Offline, a playlist whose tracks on the phone are all swiped shows the Mac did not answer rather than an empty deck
found: at the review of #1311, U1045, 2026-12-02.
issue: no
---

**The mechanism.** The brief asked that a playlist with none of its tracks on
the phone show an empty deck offline. The branch instead disables such a
playlist in the source sheet while the Mac is out of reach, the conservative
call, so it cannot be chosen. A playlist chosen with some tracks on the phone
and swiped to its end offline asks the Mac, fails, and shows "Loading the next
tracks" with "The Mac did not answer", as Whole library does on `main` when
its pack runs out offline.

**Measured cost.** Driven in the review (`r_offline_runout`): the deck says
the Mac did not answer, and another playlist can be chosen from the sheet.

**Closes when:** the deck says offline that this source has no more tracks on
the phone and offers the source sheet. Ledger only.
