---
title: An intake shelve rehearsal writes the rows on the copy and never the folder rename they follow
found: at the build of #1696, U1194, 2026-12-22, by the card's own design.
issue: no
---

**The mechanism.** `apply(files=False)` in `src/cratekit/intake/shelve.py`
moves the copy's rows to their new paths and renames no folder, since the
folders are the live ones (R-1810, R-1927). A live apply cannot turn its file
half off. The rehearsal's screen and record say the folder half was not
rehearsed.

**Measured cost.** A rename the volume refuses is met first by the live run,
which renames back what it moved and writes no row, as before this unit.

**Closes when:** a rehearsal can prove a rename on the library's own volume
without moving a batch. Ledger only.
