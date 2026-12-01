---
title: U1024's conservative calls on an energy band chosen, each a product choice Phillip may reverse
found: at the build of #1243, U1024, 2026-12-01.
issue: no
---

**The mechanism.** Four choices the card left open, each taken the conservative way in `src/cratekit/swipe/energies.py` and its callers. (1) An energy answer waits for a person at the gate, as a genre chosen does (#1158's call): it is in `auto_apply.APPLIED_KINDS` and not in `apply.UNATTENDED_KINDS`, so `crate swipe apply --unattended` leaves it waiting with the reason `waits for a person to run crate swipe apply`. (2) A row whose genre is written on the same pass has its energy answer `left` with `GENRE_TOO`: the band is chosen inside the genre the file has when the pass plans, so it waits for the next pass rather than band the row under its old genre. (3) A row already in the chosen band whose file carries no `energyhand` mark is given the mark alone (the answer reads `energy`, level unchanged), as a genre confirmed is (U1025), so a later restamp cannot move it; only a marked row in the band reads `no effect`. (4) A phone's Approve (U1010) drives the full verb, so it applies energy bands too; its counts gained `energy` so the phone is shown them.

**Measured cost.** None driven: each is the safer of its two ways. (2) costs a second attended pass for a row given both a genre and a band on the phone in one sitting.

**Closes when:** Phillip confirms or reverses any of the four; ledger only.
