---
title: The quick Undo's five seconds are a timer, the hold is the wall clock
found: at the review of #1236, U1021, 2026-12-01.
issue: no
---

**The mechanism.** The quick Undo after a Delete lives for `QUICK_UNDO_MS` on a `setTimeout`; the outbox's hold is measured from `queuedAt` on the wall clock. If the phone suspends the page's timers for longer than the hold and an `online` event then sends what is due, the Delete can be sent while the bar still shows. The tap then says "Already sent to the Mac." (added in the fix round) and the track does not return.

**Measured cost.** Driven only with a simulated clock (`clock.setSystemTime` with timers held); whether iOS holds a page's timers through a suspension this way was not measured. With ordinary clocks no path sent the Delete while the bar showed.

**Closes when:** the bar's life is measured from the answer's `queuedAt` against the wall clock, or a scenario on an iPhone shows timers are not held. Ledger only.
