---
title: A row the background route leaves owed a Dynamic run reads analysed at the next visit, whose step 1.5 then skips to the clear
found: at the build of #1612, U1155, 2026-12-19.
issue: no
---

**The mechanism.** On the rekordbox visit's background route the Auto Analysis
dialog's OK analyses every waiting row on Normal, and the clear keeps each
`dyn` row in INBOX / Analyze with `--leave` (U1154), owed a Dynamic run. At the
next visit `crate analyze check` reads those rows as analysed, so a batch of
only such rows exits 0, and step 1.5 says to skip to the adopt and the clear;
an Auto Analysis dialog leaves an analysed row alone. The skill's step 1.5 and
step 2 do not say to make the Dynamic run on rows a record names as owed one,
so the next visit follows the steps only if it reads the prior record.
`analyze check`'s `analysis-check-dyn-constant` warning names them, which
U1154's own residual says cannot tell a row owed a run from one that had it.
The same holds for a row the route's dialog analysed on rekordbox's own
fields after a Cancel that did not hold: the record names it owed a run on
the table's fields, and no step of the next visit sends it to the Analyze
Tracks path. Vocal off being the field the dialog is expected to differ on,
such a row would most likely carry no vocal reading, so the adopt gives it no
level and no `vox`.

**Measured cost.** Not driven: no visit has followed the route yet. At worst a
`dyn` row keeps the constant grid a Normal run gave it and leaves INBOX /
Analyze at the next clear. Nothing is lost or written beyond what rekordbox
wrote itself.

**Closes when:** step 1.5 or step 5 of the skill says a row a prior record
names as owed a Dynamic run, or a run on the table's fields, takes it, on the Analyze Tracks path, before the
clear, kept with `--leave` until it has. Ledger only: a wording gap in an
attended skill, closed at a sitting.
