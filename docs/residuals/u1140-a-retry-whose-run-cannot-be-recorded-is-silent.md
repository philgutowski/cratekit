---
title: A night retry that finds the internet but cannot record its run runs no pass and says so only on its own output
found: at the review of #1565, U1140, 2026-12-17.
issue: no
---

**The mechanism.** `crate sync night --retry` writes the retry as `ran` under the staging lock before its pass, and runs no pass when that write fails (`cli/sync_night.py`), so a later slot never runs a second pass. It then answers a no op with the write's reason and writes nothing else, so `crate sync night --last` and `crate schedule show` still name the same retry as pending at its next slot.

**Measured cost.** Driven with the write stood in to fail: no pass, a no op, and `--last` unchanged. The producer, a state file that reads but cannot be written, was not driven. Each later slot repeats the same no op until the window's last hour, and the night's pass waits for the next night.

**Closes when:** the record line says the slot found the internet and could not record its run. Ledger only.
