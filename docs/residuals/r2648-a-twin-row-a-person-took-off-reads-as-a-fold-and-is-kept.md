---
title: A paired twin keeps a row of one recording a person took off when the service put one release in place of two, and keeps it silently when that release is later taken off
found: at the review of #1494, R-2648, 2026-12-11, round one.
issue: no
---

**The mechanism.** `sync/pair_plan._service_edits` relinks every gone twin
row of one recording to the one release the service put in their place
(R-2648): the first takes the release's link, and each further row is kept,
its gone releases recorded kept off, never asked about. A person who takes
one twin off while the service swaps the other for a new release reads the
same, byte for byte, so that row is kept for good, and with the rows in the
other order the release is linked to the row the person took off. After a
fold is kept, a person who takes the one release off the account removes the
row it is linked to; the other stays under `KEPT_BEFORE`, which the gate
names in no warning. Removing the linked row in rekordbox removes the release
from the account while the other row stays.

**Measured cost.** Driven by the review on the disposable database: rows 2
and 7 of one ISRC, linked to t2 and t7; t2 swapped for t2r and t7 taken off
by a person (still offered) kept row 7 with no offer asked, where the base
removed it; after a kept fold, t2r taken off left rekordbox `[1, 3, 7]` and
the gate named only row 2. Pinned by
`test_a_folded_release_a_person_then_takes_off_takes_out_the_row_it_is_linked_to`.
Rows are kept, never lost: the safe direction under Phillip's rule of sitting
126. Whether the live provider folds two releases is unmeasured.

**Closes when:** a row kept beside another's relink is read as the release
it was folded into on a later sync, so the release taken off removes every
row it stands for and a kept row is named on the gate. Ledger only: no row
is lost and nothing false is said.
