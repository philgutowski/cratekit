---
title: The prune after a write still prunes nothing while any session is open, so the store grows until crate restore prune is run
found: at the build of #1476, U1109, 2026-12-10.
issue: no
---

**The mechanism.** U1109 lets `crate restore prune` keep only what each open session holds. The prune a guarded write runs once it closes clean, `restore_retention.prune_after_write`, still calls `prune` with no session named and no `hold_open_sessions`, so a session open anywhere in the log refuses it, as U1101 built it. With the eight XML bridge sessions of sitting 125 open until the U29 cutover, no write prunes the store after itself.

**Measured cost.** Not driven on the live store. On the fixtures the automatic prune refuses while an import proven session is open (`test_the_automatic_prune_still_refuses_while_a_session_is_open`). At sitting 125 the store grew about 280 MB per live write; each run of the gated verb clears what has built up. Kept as built because widening a prune nobody answers was not the card's, and the conservative reading keeps a capture when in doubt.

**Closes when:** the automatic prune reads the holds as the verb does, if Phillip wants writes to prune behind open sessions without a gate, or the eight sessions end at the cutover. Ledger only: nothing is lost and the verb finishes the job.
