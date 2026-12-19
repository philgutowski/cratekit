---
title: A mirror run answered at its current offer whose continue never ran is unseen by the pass, which plans a second beside it
found: at the review of #1630, U1159, 2026-12-19.
issue: no
---

**The mechanism.** `sync_owned_step.mirror_held` reads a run as waiting by `gates.waiting`, which clears a run once an answer binds its current offer, whether or not the continue that applies it ran; run records keep no outcome, so an applied run and an answered one not yet continued look alike. Such a run is not held, and the pass plans a fresh `organize --only mirror --if-writes` beside it.

**Measured cost.** Driven on a constructed record (`run decide` with the matching digest and no continue): a second run is planned and the row is info. The producer in use, the app's Approve, decides and continues in one command, so the window is a continue that failed or was interrupted; not driven. Answering both would apply the old frozen plan and then a plan read before it, which may make a playlist twice.

**Closes when:** a run record says whether its continue finished, and `mirror_held` holds an answered run until it has.
