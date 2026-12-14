---
title: crate master's loudness range notice suggests a longer drift window, which the verb does not take
found: at the build of #1536, U1122, 2026-12-14.
issue: no
---

**The mechanism.** `mastering.notices` prints `loudness-range-dropped` when
the range falls by more than 2 LU, suggesting a longer drift window, as the
card asks. The window is `Settings.drift_window`, which `crate master` does
not expose; the card puts the drift settings out of scope. `docs/GUIDE.md`
says so.

**Measured cost.** A person told to raise the window cannot from the verb.

**Closes when:** the verb takes a drift window, or the notice names what the
person can do instead. Ledger only.
