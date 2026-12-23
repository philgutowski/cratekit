---
title: A backup acknowledgment another process mints beside a rehearsal, with no answer from a phone, is still said to be the rehearsal's own write
found: at the review of #1780, R-2961, 2026-12-23.
issue: yes
---

**The mechanism.** `rehearsal_scoped.assert_state_untouched` names the live
library state a rehearsal changed. The backup acknowledgment is one file of it,
and other processes write it: the swipe service before a phone's landing
approval (`swipe/landing.py`, `_approve`), the menu bar app and a session at a
terminal. #1780 says it moved, and never that the rehearsal wrote it, only
where the phones' answers store moved too, since the service mints it after an
answer. Alone it keeps the refusal it had, because the witness of a file that
lets a live write through is not loosened by a card about the answers store.

**Measured cost.** Driven on a disposable library: the acknowledgment written
while a rehearsal ran ended it `internal-error`, "a rehearsal changed the live
library state (local/backup_ack.json), which rehearsal code must never touch;
this is a defect, report it". The person is told something false and rehearses
again; nothing is written or lost. A landing approval that goes on to write is
said as the live database moving instead, so the false words need one refused
after the acknowledgment is minted, which was read in the source and not
driven. How often either meets a rehearsal on the Mac is unmeasured.

**Closes when:** an acknowledgment that moved alone is still refused, in words
that do not claim the rehearsal wrote it. It meets the board bar by (b),
something false is said.
