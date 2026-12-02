---
title: An unattended swipe apply whose only answer is a dislike kept by a hand made playlist ends with nothing to apply and leaves the answer waiting with no reason
found: at sitting 116, U998 (#1162), 2026-12-02.
issue: no
---

**The mechanism.** A phone's batch holding one dislike of a track a hand made playlist holds started the service's unattended apply, which planned it kept (`swipe plan` read "in a playlist of yours") and ended as `nothing to apply`, without settling the answer. The answer stayed `waiting` with an empty reason until a later batch carried a write, and that run settled it kept.

**Measured cost.** Run `2026-12-02T22:28:45Z-a964efbf34193b20`, on Bunker Analog, Stereo Test: about five minutes waiting with no reason on the phone's History, settled by run `2026-12-02T22:33:34Z-67f5bcc68cf4f828`. Nothing was written wrongly.

**Closes when:** an unattended pass with only kept answers settles them as kept, the way a pass with a write does. Ledger only.
