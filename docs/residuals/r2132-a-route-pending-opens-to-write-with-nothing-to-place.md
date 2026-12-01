---
title: route pending opens with write intent before it knows it has anything to place
found: at the review of #1124, R-2132, 2026-12-01.
issue: no
---

**The mechanism.** `route_pending` in `write/routing_cli.py` opens the
database once, with `require_closed=True`, ahead of its loop over sessions.
Since R-2132 that open asks the two process refusal, the application pin and
U978's probe, so a pass that only closes a settled run, or whose intents
reach no row yet, is refused while rekordbox runs (exit 21) or off the pin
with no baseline (exit 23), where before it ran and placed nothing. With no
session outstanding, or no native tree, it still opens nothing.

**Measured cost.** Driven by the review on the resort fixture, with the
states made by `routing_pass.record_intents` and an unknown session id, not
by a landing verb, so whether the live library reaches them is unmeasured.
Nothing is lost: the refusal says why and the pass runs again once
rekordbox is closed.

**Closes when:** `route_pending` opens with write intent only once a session
has an outstanding intent whose location reaches a row, reading the rest
first, with a test for each of the three states. Ledger only.
