---
title: A row billing more artists than the catalogue credits is still not exact, so the subset rule asked for on #1651 is unbuilt
found: at the build of #1651, U1164, 2026-12-21.
issue: no
---

**The mechanism.** `candidates.normal_form` compares artist sets for
equality. A comment on #1651 asks for a looser rule as well: a row whose
artists are a superset of the catalogue entry's, with the first artist the
same, taken only when exactly one catalogue entry passes. It was left out,
since the brief makes each rule exact on the normalised form and the same
comment's near misses show the subset joining a solo album cut to a
collaboration.

**Measured cost.** Driven on fakes: `A & B - T` against a catalogue `A - T`
is not exact and is named as unmatched by `export set` and offered for review
by `intake missing --list`, where a person accepts it once.

**Closes when:** a card decides the subset rule and its refusals, for
example a second test that lists only a single passing entry. Ledger only:
the review queue finishes the workflow.
