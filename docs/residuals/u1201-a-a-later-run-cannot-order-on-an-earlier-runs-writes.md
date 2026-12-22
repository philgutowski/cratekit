---
title: A later sync pair run refuses a stale count's order that a continue of the run that wrote the playlist would send
found: building #1711, U1201, 2026-12-22.
issue: no
---

**The mechanism.** An account playlist whose declared count stays low is
ordered only on what the same run's own writes left there, recorded in that
run's ordering step (`LEFT`, `sync/pair_stopped.py`). A new `crate sync pair`
that finishes the stopped order wrote nothing itself, so `order_tracks` has
nothing to hold the reading to and refuses `count-stale`, though the record
carried from the earlier run holds the same list.

**Measured cost.** Driven on the fake provider at the adapter: an order with
no writes of its own refuses after four readings, nothing moved. The pair
waits for the count to come right, or for `crate --run RUN sync pair` of the
run that wrote it. How long the provider's count stays low is not measured
past the hour of the sitting that found it.

**Closes when:** the attended check reads how long the count stays low, and
either that is short enough to wait out or a finish of a stopped order is
handed the carried record of the run it finishes. Ledger only: a continue of
the run does the work.
