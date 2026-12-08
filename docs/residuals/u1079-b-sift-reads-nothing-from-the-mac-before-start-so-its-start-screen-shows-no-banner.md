---
title: Sift asks the Mac nothing before Start is tapped, so the start screen shows the unreachable banner only after a read from the deck
found: at the build of #1397, U1079, 2026-12-08.
issue: no
---

**The mechanism.** The banner (`#reach-banner`) shows when a request to the Mac
gets no answer. Sift's first request after opening is Start's status read and
deal (or a send of answers already waiting, once their hold has passed), so a
phone off the tailnet opened to the start screen with nothing waiting shows no
banner until Start is tapped. The banner then shows over the deck and stays
over the start screen until an answer comes. U1079 added no read at opening,
since a status read there would also run the automatic Approve (U1053) before
the person has started Sift.

**Measured cost.** Driven in Chromium (`reach_nothing_unsent` began as a start
screen check and saw no banner there): the person sees the banner one tap
later, on the deck, with the step.

**Closes when:** Sift reads the Mac once at opening without the automatic
Approve, or Phillip says the tap is fine. Ledger only.
