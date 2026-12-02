---
title: The head fold reads only a leading spaced head, so an old tombstone with a head at its end or written without spaces still suppresses nothing
found: at the review of #1320, U1050, 2026-12-02.
issue: no
---

**The mechanism.** U1050's recorder and its fold of records written before it
read only the leading head (`naming.split_head` under the library's
template), the one the landing writes. A record whose title carried a head at
its end (`Strobe - 08A - 128`), or a head without spaces (`08A-128-Strobe`)
followed by a composed version, is not folded, so its listing is not
suppressed.

**Measured cost.** Driven by the round one review on store records of both
shapes: the listing `Strobe (Extended Mix)` was not suppressed. No producer of
either shape in a rekordbox Title was measured; the landing writes the leading
spaced form. Reading heads at both ends instead cut a title that only ends
like a head (`Area 51 - 9B - 140`) and withheld another recording, which is why
the round one fix read the leading head only.

**Closes when:** a live library row of either shape is measured, and the fold
reads it without cutting a title that is not a head. Ledger only.
