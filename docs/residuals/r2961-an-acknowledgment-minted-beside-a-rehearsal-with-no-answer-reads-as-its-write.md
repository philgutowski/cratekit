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
where the phones' answers store moved too, since the service mints it before it
applies answers. Alone it keeps the refusal it had, because the witness of a file that
lets a live write through is not loosened by a card about the answers store.

**Measured cost.** Driven at the review on disposable libraries, through the
real service and both homes: a phone's `POST /land` over a landing that had
changed since the phone read it was answered `landing-stale`, and the rehearsal
beside it ended `internal-error`, "a rehearsal changed the live
library state (local/backup_ack.json), which rehearsal code must never touch;
this is a defect, report it". The person is told something false and rehearses
again; nothing is written or lost. A run of the service's own still under way when the rehearsal ends says
the same, since it mints first and writes the store last, driven with its timing
held. A landing approval that goes on to write is said as the live database
moving instead. How often any of them meets a rehearsal on the Mac is unmeasured.

**Closes when:** an acknowledgment that moved alone is still refused, in words
that do not claim the rehearsal wrote it. It meets the board bar by (b),
something false is said.
