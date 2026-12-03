---
title: U1070's rewording of the default template's vocabulary comment makes doctor show a template changed INFO on every copy made from the template before it
found: at the review of #1363, U1070, 2026-12-03.
issue: no
---

**The mechanism.** U1070 rewrote the comment in `src/cratekit/templates/taxonomy.default.toml` that named the Cyanite table. The template's digest moves with any byte, so `doctor_library._origin_verdict` reads a copy whose origin record names the old digest as made from a template that has changed since.

**Measured cost.** Driven by the review through `_origin_verdict` with an origin record and an active copy at the base's template text: an INFO, "that template has changed since: the difference is inside sections both declare", pointing at `crate taxonomy upgrade`, which has nothing to add. A line of noise, no failure; every template edit does the same.

**Closes when:** the origin verdict compares the template without its comments, or the INFO says a change in comments alone needs nothing. Ledger only.
