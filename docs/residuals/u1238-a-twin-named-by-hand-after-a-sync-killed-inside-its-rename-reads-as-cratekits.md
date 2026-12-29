---
title: A twin given by hand one of the two names of a rename whose sync was killed inside its write reads as named by Cratekit
found: at round two of the review of U1238, #2023, 2026-12-29.
issue: no
---

**The mechanism.** `pair_rename.noted` keeps the name it is about to give on the pair (`Pair.naming`) and clears it when the write ends, by an error or Ctrl-C too. A process killed inside the write leaves the note, and the next plan settles it by the name the twin carries: the new one means the rename landed, the old one that it did not. Killed before the commit with the person then typing the new name, or after it with the person putting the old one back, the twin reads as Cratekit's, since nothing kept tells the two apart.

**Measured cost.** Driven on fakes by a child killed at the commit. The person's name is followed by a later rename on Tidal, which the gate lists before anything is written. Any third name stands. No track is touched.

**Closes when:** the write's own session record says whether the rename landed, and the next plan reads that rather than the name. Ledger only: a kill inside one write and then exactly one of two names (METHOD's board bar).
