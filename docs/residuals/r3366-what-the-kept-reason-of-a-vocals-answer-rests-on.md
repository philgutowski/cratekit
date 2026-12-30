---
title: A Vocals answer waiting alone over a vox taken off by hand is counted as waiting again after every change of the rekordbox database, until a plan reads it
found: at the review of R-3366, #2096, 2026-12-30.
issue: no
---

**The mechanism.** The answer reads `no effect` and opens no gate, so with nothing else to write it stays waiting. Its kept reason rests on the rekordbox database (`vocals.TAKEN_OFF` in `swipe/apply.py`'s `RESTS`), so that it goes once the person adds `vox` back, and any other change of the database ends it too. It does not rest on Cratekit's record of the vocal tags, so with that record deleted by hand the old reason still shows until a plan reads it.

**Measured cost.** Driven on a disposable library: the answer alone, `crate swipe apply`, then a change to another row, three rounds. Each time the count read one answer waiting on a person until the next plan, which found nothing to do and put it back to none. With the record deleted the count read none, and the next `crate swipe apply` offered to add `vox`. Nothing is written wrongly, and an approved pass that writes anything settles the answer.

**Closes when:** the reason rests on the row's own vocal tags and record rather than on the whole database, or an answer of no effect is settled with no gate. Ledger only.
