---
title: Five of Sift's new spacing values and the short rule's three new lines kill no scenario
found: at the review of #1274, U1032, 2026-12-01.
issue: no
---

**The mechanism.** `spacing` reads the gaps at three sizes against floors, so a value reverted to the base's still passes where the floor allows: the buttons' height clamp, the actions' padding and the short rule's `--gap`, `.timeline` margin and `--row-gap` lines among them. `navigator.standalone` set and the gate's frame lines are held by `frame_standalone`.

**Measured cost.** The review's mutation pass: 12 of 18 survived the first head; the fix round's table, `docs/mutation/u1032.md`, kills its own rows. A change to these values would show only in a screenshot.

**Closes when:** a scenario reads each value at a size where it is not at its floor, or the values are accepted as look only. Ledger only.
