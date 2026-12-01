---
title: Three U1036 guards no test kills, the write handle's check for a finishing row, one probe per Trash and the unreadable row's warning
found: at the review of #1280, U1036, 2026-12-01.
issue: no
---

**The mechanism.** The round two review's mutants survived the suite: the write handle's check built from the offered rows only (the finishing test stops before the gate, so only the copy's check is pinned), skipping every Trash after the first (no test has leaving rows on two Trashes), and `--installed`'s "could not be read" row without its warn status.

**Measured cost.** None today; each was driven to the right answer on the head. A regression in any would ship green.

**Closes when:** a test drives each: a finishing row with the Trash sealed between the copy's check and the write, two Trashes with the second sealed, and a store at an unknown schema read by `--installed`.
