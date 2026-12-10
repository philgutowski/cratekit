---
title: An account set playlist the ledger never recorded, whose rekordbox twin took a number in the run that refused its retitle, is held by every rerun
found: at the review of #1466, U1105, 2026-12-10.
issue: no
---

**The mechanism.** `crate playlist redate --account` renames a set's rekordbox playlists to `<new> 2` when `<new>` is already held, and the account copy the ledger never recorded is recorded under its old name, then retitled to match. If the account refuses that retitle, the rerun reads the set through its ledger record and finds the new name held as both `<new>` and `<new> 2`. Under R-2598's rule, which never guesses, the copy is listed `referenced` and left for good. The failure message still says a rerun finishes it. This is the class of R-2598, reached from U1105's found playlists.

**Measured cost.** Driven at round one with a fake account (probe B): the rerun ends `no_op` and lists the copy as held, "its new name is held under several numbers (1, 2)". It is named, not hidden. A person retitles it by hand.

Beside it, round two measured one extra `playlist.redate.approve` gate when a set whose only holder is a job is rerun after a refused retitle, since the rerun's ledger item moves the job through the rekordbox half, as U1097's recorded path does.

**Closes when:** the found playlist's record carries the number the plan chose, and the job it moves, so a rerun reads them rather than guessing. Ledger only: it closes at a person's hand and is listed, never silent.
