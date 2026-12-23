---
title: crate organize --report in text counts the rows the root step leaves and gives no reason for any, so a debris row left over a stale read is not said there
found: at the review of #1793, R-2974, 2026-12-23.
issue: no
---

**The mechanism.** The text report of `crate organize --only root --report` prints "leave 1, each
with its reason" and no reason. The gate's screen and the JSON carry each row's sentence, a stale
read's included.

**Measured cost.** Driven at the review over a debris playlist beside a stale one: the text report
does not say why the row was left. Every left row of the step has read this way since before R-2974.

**Closes when:** the text report prints each left row's reason, or stops saying it does. Ledger
only: nothing is removed, and the gate says it.
