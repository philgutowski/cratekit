---
title: The menu bar app's next Sync continues a pass a person has since landed by hand
found: at round two of the review of #1086, U967, 2026-12-01.
issue: no
---

**The mechanism.** A Sync that stopped at the acknowledgment shows the pass's steps, which say to mint the acknowledgment and land with `crate intake land`. If a person does that, the app still holds the pass (`SyncController`, from `summary.pass_run`) and the next Sync passes `--pass-run` for it. That call runs no `sync all`, so it ends "nothing to land" at `missing`, and only the Sync after it fetches the account's new music.

**Measured cost.** Driven by the round two reviewer with the hand landing simulated (the file owned in the library, staging emptied), not driven through `intake land`'s gate: one false "nothing to land" and one lost click. Continuing a pass already landed writes nothing.

**Closes when:** the app drops the pass it holds once the glance or a run record shows its landing, or the gate view card (#1087) answers the landing itself and clears it. Ledger only.
