---
title: A `sync removed` with a row to offer reads each playlist the store cannot hold twice on every run, so over a hundred of them never pass the default ceiling
found: at the review of #1824, R-3008, 2026-12-23.
issue: no
---

**The mechanism.** A playlist listed with no stamp, written in the last half hour, or holding a track
twice (R-2005) is never held, so every run reads it, and since R-3008 reads it once more to ask about
it where a row would be offered.

**Measured cost.** On a stand in at three calls a playlist, 110 with no stamp stopped at the 500 call
ceiling on four runs in a row, the stop saying a rerun reads only the rest; before, 337 calls reached
the gate, and about 160 would have stopped the same. A raised `--calls`, which the stop's next command
names, passes it. Sitting 112 read 42 such playlists on the measured account.

**Closes when:** the stop says how many cannot be held, or the ask of one read in the same run needs no
second listing. Ledger only: a raised ceiling passes it, and no account was seen holding that many.
