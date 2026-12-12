---
title: A waiting rotation run again by hand without `--if-writes` keeps an empty gate waiting
found: at the review of #1521, U1119, 2026-12-12.
issue: no
---

**The mechanism.** `inbox rotate` withdraws a gate it left waiting only under
`--if-writes` (`rotate_cli.inbox_rotate`); without the flag an empty plan
still asks, as the verb always has, so `crate --run RUN inbox rotate` over a
run whose rotation was applied another way exits `decision-required` and
leaves the run waiting with nothing to write. `sync mark` withdraws on any
rerun.

**Measured cost.** Driven by the review's round two on a fixture. The pass,
`--continue` and the crate-sync skill all carry `--if-writes`, so only an
undocumented hand command reaches it, and answering it writes nothing.

**Closes when:** the verb withdraws on any rerun under a run that showed its
gate, or the empty question is kept as the verb's rule.
