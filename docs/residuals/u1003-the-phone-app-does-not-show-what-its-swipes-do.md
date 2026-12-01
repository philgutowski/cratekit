---
title: The phone app does not yet show what its like and dislike do, though the deal now says
found: at the build of #1168, U1003, 2026-12-01.
issue: no
---

**The mechanism.** The deal reply carries `swipes`, what this phone's like and
dislike do now under the weaker of the library's setting and its cap, so the
app can say on the card whether a dislike removes. `src/cratekit/swipe/web/`
does not read it yet, so a phone capped `mark` still looks the same as one
that removes.

**Measured cost.** A person swiping left on a phone capped `mark` is not told
on the card that nothing will be removed; the History shows `kept` with the
marked reason once the pass runs.

**Closes when:** the app reads `swipes` and words the card and the left swipe
from it, with a browser scenario. Ledger only.
