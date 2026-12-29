---
title: The phone still says an answer waits on the Mac after its approval read found nothing to apply, until its next status read
found: at the review of #2007, U1225, 2026-12-29.
issue: no
---

**The mechanism.** The page reads the status, and only then the approval, whose plan keeps what no pass would act on, so the Mac's count is lower from that moment. The page does not read the status again after an approval that offers nothing.

**Measured cost.** Driven in Chromium against a fake answering as the service does: `1 answer waiting on the Mac`, and the dot on the Stats button, stood 4.5 seconds later and with Stats open, with no Approve offered. The next sync cleared both.

**Closes when:** the page reads the status once more after an approval read that offers nothing. Ledger only: the next status read ends it.
