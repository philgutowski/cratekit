---
title: A track a sync with rekordbox skipped put on Tidal itself, taken off both sides since and put back on Tidal, is taken off there again
found: at the build of R-3046, #1859, 2026-12-24.
issue: yes
---

**The mechanism.** R-3045's, with no stop. Before a sync asks Tidal for a track it forgets the date the
snapshot holds of it (R-3046, `forget_dates`), since its own add's later date would read as a person's.
Where that sync skipped rekordbox no snapshot is recorded, so nothing holds a later date to compare, and
a track a person takes off both sides and puts back on Tidal before a sync writes both reads as
taken off in rekordbox alone. Before R-3046 it was kept, by the same rule that brought back every such
track taken off in rekordbox. An answered add makes no read back, so the date Tidal gives it is not
known without a request more.

**Measured cost.** Driven on fakes through `sync pair`. 5 synced and dated, off both sides, back in rekordbox, a
sync with rekordbox skipped, 5 off both sides and put back on Tidal: the next sync takes it off Tidal. Added
once more after that, it stays.

**Closes when:** the date Tidal gives such an add is kept in place of the one forgotten, from the first
later listing that shows the track there while rekordbox still holds it, or from a read back R-3045 keeps.
The time this machine asked is no stand in for it, as R-3045 says, though a put back hours later than that would show as one.
Earns an issue by the board bar's (a): a track a person added is taken off their playlist.
