---
title: A whole mirror run planned again in place with --folder keeps the command of the whole one.
found: at the review of #2031, U1246, 2026-12-29.
issue: no
---

**The mechanism.** A run keeps the command line it began with. One begun as `organize --only mirror`, stopped at its gate and planned again as `--run RUN_ID organize --only mirror --folder NAME`, freezes the narrower plan, and every command printed for it is still the one that names no folder.

**Measured cost.** Driven at the review: `crate run decide --continue` refuses, since the plan covers other folders than the command names, and nothing is written. The command with `--folder` typed again applies it.

**Closes when:** a run planned again in place keeps the command that planned it. Ledger only: it fails safe, and its refusal names the folders to give.
