---
title: crate status still loads the write and catalogue packages while a night pass waits at its gate
found: at the review of #1199, U1004, 2026-12-01.
issue: no
---

**The mechanism.** The glance settles a waiting night record through `sync_night.settle`, whose `_landed` imports `cratekit.intake.native` to ask whether the pass has landed. That import brings in `cratekit.acquire` and `cratekit.write`, 24 modules and `keyring`. In the `waiting-at-gate` and `waiting-at-acknowledgment` states, `crate status` loads 128 Cratekit modules against 65 in every other state.

**Measured cost.** Time only, driven with a night record planted through the verb's own writer: warm medians of about 430 ms against about 230 ms with no waiting record. U1004's guard covers the states with no waiting pass.

**Closes when:** the landing check reads `landings_of_pass` from a module that does not import the write package, and the probe in `tests/test_cli_lazy.py` plants a waiting record. Ledger only, since the cost is time.
