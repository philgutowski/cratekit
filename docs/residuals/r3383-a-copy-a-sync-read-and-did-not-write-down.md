---
title: A track taken off Tidal comes back once where a second copy of its row was added before that, and the only sync between stopped at another playlist or read a short Tidal list
found: at the review of R-3383, #2105, 2026-12-30.
issue: no
---

**The mechanism.** What a sync saw of a pair is kept as that pair's own write begins (`PairStore.saw_copies`). A run that stops at an earlier pair never begins it, and one that reads Tidal's list short with nothing to write asks no gate and writes nothing, nor does one with both sides skipped at its gates, so the copy is on no record and reads as added after the track went. The second is R-3388 for a copy.

**Measured cost.** Driven on fakes through `sync pair`: two pairs, 3 added once more in the second, a sync whose add in the first failed, and `t3` taken off Tidal. The next sync puts `t3` back there, where the unchanged code took both copies out. The same after a sync over a list one short of its count. A single row taken out and put in again ends so already on the unchanged code. Taken off once more, the track stays off.

**Closes when:** a sync keeps what it read of each pair before it writes any, or though it writes nothing. Ledger only: a stopped sync or a short list has to come between, and the track is left on both sides.
