---
title: crate job show reports a finished master with counts only, not its cuts, lengths or notices
found: at the round two review of #1536, U1122, 2026-12-14.
issue: no
---

**The mechanism.** The master report is kept per item under the queue root
and read back only by `crate master ... --job ID`. A job driven by `crate job
resume ID` and read with `crate job show ID` (`cli/jobs.py`) shows its state
and counts, the pattern every verb keeping per item reports shares.

**Measured cost.** Driven by the reviewer: `job show` said succeeded with no
cuts, parts left out or lengths. Rerunning `crate master ... --job ID` on the
finished job shows them.

**Closes when:** `job show` reads a verb's kept reports. Ledger only.
