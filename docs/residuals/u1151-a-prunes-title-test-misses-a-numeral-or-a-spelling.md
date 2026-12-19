---
title: export set --prune's guard for an unmatched line compares title words, so a numeral or a spelling difference lets the line's own track be taken off
found: at the review of #1608, U1151, 2026-12-19.
issue: no
---

**The mechanism.** `sets._resembles` leaves a recorded track on the playlist
when an unmatched line's title words hold the track's or are held by them. A
line typed `Title Three` and an account track titled `Title 3`, or one spelled
another way, share no containment, so when that line matches nothing on a
rerun with `--prune` its own track is planned to leave.

**Measured cost.** Driven at round one with the fake account naming the track
`Title 3`: it is planned under `take off` and named there by artist and title,
so the person answering the gate sees it, and a later run whose line matches
again adds it back. Nothing is lost for good. How often a provider title
differs from a typed line this way is unmeasured.

**Closes when:** the guard compares titles through the matcher's own
normalisation (numerals, accents, version words), or a prune leaves every
recorded track while any line is unmatched. Ledger only: the gate names the
track and the loss is recoverable.
