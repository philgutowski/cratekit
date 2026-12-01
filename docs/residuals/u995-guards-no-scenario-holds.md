---
title: Four guards of the phone screen kill no browser scenario
found: at the review of #1159, U995, 2026-12-01.
issue: no
---

**The mechanism.** Round two of the review reverted each new guard alone and
ran every scenario. These survived: the phone id stamped when an answer is
first sent (`outbox.js`), the genres asked for each time the chooser opens
(`app.js`), the generation check in the deck's backoff timer (`queue.js`),
and the refusal to undo an answer already sent (`outbox.undo`, the table's
M5, which the screen cannot reach).

**Measured cost.** Maintainer facing: a regression in any of them would pass
the scenarios. Each guard works at the merge.

**Closes when:** a scenario holds each: a re-pair before a send, a genre list
that changes between two openings, a source change during a backoff. Ledger
only.
