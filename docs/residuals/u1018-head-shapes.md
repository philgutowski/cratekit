---
title: analyze adopt names head-at-end for a stamp refused for another cause, and still stamps a second head on a key and tempo in lower case or uneven spacing
found: at review round two of #1220, U1018, 2026-12-01.
issue: no
---

**The mechanism.** `analysis/head_adopt.py`, `_shapes`: `head-unread` reads a
leading head only in the spaced, upper case form the engine writes, so
`13a - 124 - Romeo`, `13A-124 - Mike`, `13A  - 124 - Quebec` and
`8a - 125 - Lima` are stamped a second head, as on main (R-1986's class).
`refused_stamp` reads a trailing head loosely, so a title the stamp refused
for another cause that also ends like a head, ` Oscar - 3a - 12` set with a
leading blank in the database, is named `head-at-end`.

**Measured cost.** Driven at review round two through the native landing, the
visit and the gate: the four titles take a second head in the row, the title
tag and the key tag, restorable from the session record; round one's wider
pattern left them, at the price of leaving 19 of 62 shapes main stamped. The
false reason is a word on a row left; the native landing strips the leading
blank, so it did not produce it. No back catalogue title of either shape was
measured; the attended title audit can count stamped items whose old title
begins with digits and a letter at its gate.

**Closes when:** the audit measures how many live titles carry such a shape,
and the leading pattern is widened to what it finds, or R-1986 closes in
`stamp_head`. Ledger only.
