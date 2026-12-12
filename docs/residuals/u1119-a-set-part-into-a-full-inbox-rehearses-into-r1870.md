---
title: A set landing that pushes a playlist already in INBOX down now rehearses, and its rehearsal refuses with no remedy named
found: at the review of #1521, U1119, 2026-12-12.
issue: yes
---

**The mechanism.** Since U1119 a landing leaves INBOX newest first in its own
commit, so every playlist already in INBOX that its new playlist pushes down
is a change to the rehearsal rule (`native_plan.inbox_moves`, classified by
`land_native.classify`), and the landing is rehearsed. A set landing whose set
holds a track an earlier landing brought in (a set's second part, the usual
way a mix lands) rehearses into R-1870: the copy's ownership view reads only
the area's clones, the live plan calls the track owned, and the rehearsal
refuses `decision-stale`; the live apply is then refused `rehearsal-required`.
Round two of the review found the refusal wider than R-1870: beside its
member lines the copy's plan differs in `batch_playlist`, `playlist`,
`set_playlist.playlist`, `set_playlist.name`, `posted_fallback` and
`inbox_leftovers`, read from session records the rehearsal area does not
hold, so a forced rehearsal of a set's second part refused before U1119 too.
`tests/test_u135_set_inbox_join.py` drove it: the second part could not land
until the reorder was stood out of that test.

**Measured cost.** Driven in the suite, not on the live library. The set does
not land until INBOX is already in order (`crate inbox rotate` first, whose
rehearsal passed in that state, so the set's part pushes nothing down), or
until `intake set` refreezes its reports for R-1870's half; no refusal names
either step. Before U1119 such a landing only added and was not rehearsed.

**Closes when:** a set landing's rehearsal plans against the live session
records and files (R-1870 and the record lines), or the refusal names a
remedy. Phillip answered on #1521 on 2026-12-12 to keep the renumbering a
change, so the rehearsal stays and R-1870 is the fix. It meets the board bar (c): a set a DJ
needs lands only after a step nothing names.
