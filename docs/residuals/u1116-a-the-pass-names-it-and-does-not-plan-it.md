---
title: The pass names an owned whole playlist's mark and twin and does not plan them, so the app's Sync and a night never make them
found: at the review of #1511, U1116, 2026-12-11.
issue: yes
---

**The mechanism.** U1116's brief asks that a pass whose intake job finds every track of a playlist already owned plan that playlist's twin and its mark in the same pass, and that its report say "every track already owned, twin made". The unit took the conservative reading: `crate sync land` names each such playlist in its `owned` row and `summary.owned_whole` with the two commands, `crate sync mark --job` and `crate sync twins --job`, and the crate-sync skill's step 5 runs them on their own gates at an attended sitting, whose closing report says "twin made". `crate sync night` and the menu bar app's Sync run `sync land` and never run either command, so a DJ who syncs only from the app sees the playlist named and never gets its twin or its mark. A playlist `crate intake playlist` took by hand with every track owned is named by no pass, since the pass reads only the jobs the sync source queued; `sync mark --job` and `sync twins --job` both take it when named.

**Measured cost.** Driven in the review: a pass over a playlist owned whole names it and plans no gate; the app's fixture `sync_land_nothing.json` carries the row. Whether Phillip wants the night and the app to open a database gate for these is his call.

**Approach.** Either the pass dispatches `sync mark --job` and `sync twins --job --rehearse --if-required` at its end and leaves their gates waiting, as the pair step (U1089) does for `sync pair`, with the app's approval window offering them; or the twin joins the next landing's commit when there is one. A hand job could be read beside the source's.

**Closes when:** a pass with an owned whole playlist plans its mark and twin at gates the app can answer, or Phillip decides the attended sitting is where they are made.
