---
title: A night firing refused before its pass cuts no phone clips, so the fill stalls while a pass waits
found: at the review of #1301, U1040, 2026-12-02.
issue: no
---

**The mechanism.** `sync_night` cuts clips only after a pass it ran; a firing refused before the pass, as every firing is while staging holds a pass waiting at its landing gate, cuts nothing and its line says nothing of clips.

**Measured cost.** Driven at the round one review with one file in staging: the line read the refusal and no cache was made. The choice keeps a refused firing to its refusal; cutover's record shows nights refused this way, during which the library does not fill.

**Closes when:** a firing refused for staging held still cuts clips under the cache lock, or the refusal's line says the fill waits, with a test.
