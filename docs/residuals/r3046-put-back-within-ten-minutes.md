---
title: A track a sync asked Tidal for itself, taken off both sides and put back on Tidal within ten minutes of that, is taken off there again
found: at the review of R-3046, #1859, 2026-12-24.
issue: yes
---

**The mechanism.** A sync about to ask Tidal for a track moves the date the snapshot holds of it to ten minutes from
then (R-3046, `OWN_ADD_WITHIN`), since its own add's date would read as a person's. Where that sync skipped
rekordbox, or its add raised, no snapshot is recorded, so a track a person takes off both sides and puts back on Tidal with
a date inside those ten minutes reads as taken off in rekordbox alone. The same where the add is
known not to have landed, or was refused, since the date is moved before the request and not put back: there two
acts are enough, the row dropped in rekordbox and the track added on Tidal by hand after the sync that failed. An answered
add makes no read back, so what Tidal dated it is not known without a request more.

**Measured cost.** Driven on fakes through `sync pair`: the next sync takes it off Tidal, where before
R-3046 it was kept. Added once more after that, it stays. Dated past the ten minutes it is kept, where the last whole sync had a Tidal date for it; with none it was taken off before R-3046 too. How far
Tidal's clock runs from a Mac's was not measured, so the ten minutes are a choice.

**Closes when:** the date Tidal gives such an add is read where that costs no request (R-3045), or the ten
minutes are cut to a measured spread. Earns an issue by the board
bar's (a): a track a person added is taken off their playlist.
