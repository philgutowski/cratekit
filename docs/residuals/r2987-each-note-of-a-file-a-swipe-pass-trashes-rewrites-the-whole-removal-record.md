---
title: Each note of a file a swipe pass trashes rewrites the whole removal record, so the notes' cost grows with the square of the pass
found: at the review of #1805, R-2987, 2026-12-23.
issue: no
---

**The mechanism.** `file_steps.noted` writes the session record as soon as a file
is done, so a rehearsal that ends part way through a pass can read it. A
removal's record holds every row it took out, so a pass of many dislikes writes
all of them again for each file.

**Measured cost.** At the review, on this container, one removal record grown to
as many rows as files noted: 50 files 0.08 seconds, 300 files 1.6, 1000 files
15.5. No pass of that size was driven, and nothing is measured on the Mac, where
each file's own checks and its move to the Trash are the larger part.

**Closes when:** a pass of many hundred dislikes is slow enough to notice and the
notes are kept apart from the removal's rows. Ledger only: a cost in time no
measured pass pays.
