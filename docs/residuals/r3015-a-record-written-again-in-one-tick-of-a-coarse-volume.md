---
title: On a volume that keeps a file's time in whole seconds, a removal's record rewritten by something else in the two seconds after a later pass's last step is still said to be that pass's
found: at the review of #1833, R-3015, 2026-12-23.
issue: no
---

**The mechanism.** A record cannot name its own size, so a step names the time the
record is given instead, and `file_steps.since` reads a record that holds any other
time as written by something else. The time given is a whole two seconds. On APFS a
later write takes a time to the nanosecond and is always told apart; on a volume that
keeps whole or two second times, a write in the same tick takes the same time.

**Measured cost.** Driven with a coarse volume simulated, the record changed and its
time set back: the rehearsal is refused as `rehearsal-library-moved` where it should be
the defect. It is still refused and nothing is lost. Nothing in Cratekit was found that
rewrites a finished removal's record in that time, and no real coarse volume was driven.

**Closes when:** a step also names what the record holds apart from the step itself.
Ledger only: the refusal stands, and only who wrote is misnamed.
