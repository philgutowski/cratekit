---
title: During the minute the swipe service waits before an unattended apply, crate swipe verdicts and the menu bar app still say the answers apply at the next sync
found: at the review of #2011, U1229, 2026-12-29.
issue: no
---

**The mechanism.** The wait is held in the service's own process. The phone's
History and status ask that service, so they say it. `crate swipe verdicts` and
the menu bar app read the answers store alone, which holds no run asked for, and
say `waits for the next sync` and `They apply at the phone's next sync`.

**Measured cost.** The verb was driven by the review, the app read only. The
answers are applied within a minute of the last one, five at most, with no
further sync. Nothing is written wrongly. Before U1229 the same words were
early by the seconds a run took.

**Closes when:** the store records that a run is asked for, or the words say
the next sync or a minute after the last. Ledger only.
