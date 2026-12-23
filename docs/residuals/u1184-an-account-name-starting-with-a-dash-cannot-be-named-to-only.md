---
title: A one word account playlist name that starts with a dash cannot be given to sync land --only
found: at the review of #1686, U1184, 2026-12-23.
issue: no
---

**The mechanism.** `crate sync land --only=-Minus` hands its `sync all` step the two words `--only` and `-Minus`, which argparse reads as an option, so the step ends at status 2 and the pass stops saying the step's answer is unknown. A name with a space in it is read as a value and lands. `crate intake playlist --as-pass` runs the same pass, so it stops the same way.

**Measured cost.** Driven by the round two review: nothing is queued, and the playlist's URL or id works.

**Closes when:** the step and every way on a pass prints write `--only=NAME` for a name that starts with a dash. Ledger only.
