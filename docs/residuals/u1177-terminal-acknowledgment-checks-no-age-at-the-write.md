---
title: A person's terminal acknowledgment still carries a live write over a backup five days old or more, pending Phillip's answer
found: at the build of #1692, U1177, 2026-12-22.
issue: no
---

**The mechanism.** U1177 judges an ages rule acknowledgment (the session's, the
app's or a phone's) again at every live write, and leaves one minted at a
terminal judged by its twelve hour window alone, as before, the conservative
reading of the standing rules. The card asked Phillip whether a terminal
acknowledgment may carry a write over a backup five days old or more; the
question is on #1692, and the build took the recommended answer, yes,
unchanged, with both ages now shown on every database writing gate.

**Measured cost.** None driven: it is the shipped behaviour kept. A person at
a terminal can write over an old backup by choice, having been shown its age.

**Closes when:** Phillip answers. Yes closes it as recorded; no files a follow
up card that makes the terminal rule refuse at the write too, recovery still
exempt. Ledger only: the decision is Phillip's.
