---
title: The fold's artist test is kept beside the normal form, so a primary artist alone and a joined credit spelled as one name still read exact
found: at the build of #1651, U1164, 2026-12-21.
issue: no
---

**The mechanism.** `candidates.read_answer` marks a candidate exact when the
old fold test holds or the normal forms agree, so no row exact before U1164
stops being exact. The fold test compares the provider row's primary artist
alone, and folds `A & B` and an artist named `A B` alike, so both stay exact
under it though the normal form tells them apart.

**Measured cost.** Not driven against a live catalogue. On fakes a row
`A - T` is exact against a catalogue entry crediting `A` and `B`, which a
person may or may not call the same recording; `sole_exact` still refuses
when two identifiers are exact.

**Closes when:** a card decides whether the normal form replaces the fold
test outright, with the rows that would stop matching measured. Ledger only.

A version naming one of the row's own artists is subtracted as a remixer is:
`Lumen & Orrin - X (Lumen Edit)` is exact against `Orrin - X (Lumen Edit)`,
which the review read as fitting the rule; no table holds the opposite case.
