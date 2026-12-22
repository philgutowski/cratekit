---
title: The check that holds the app's never applies set to the engine finds a refusal only through answered_by_app
found: at the review of #1675, U1186, 2026-12-22.
issue: no
---

**The mechanism.** `tests/test_app_never_applies.py` finds the verbs that
refuse an answer the menu bar app records by the modules under `src/cratekit`
that call `answered_by_app(`, and classifies each against one gate. A verb that
refuses the app by another route, such as comparing `approving_actor(ctx,
spec)` (`cli/output.py`) with `session.APP_ACTOR`, is not seen, and neither is
a second refusing gate in a module already classified. The reviewer planted such a
module in a copy of `src/` and the check still passed.

**Measured cost.** None today: each of the eight callers of `approving_actor`
passes the actor to `rehearsal_verbs.assert_may_apply` or into a payload, and
none refuses the app, so no producer exists. A later verb that refuses the
app by that route would leave the app offering an Apply the engine refuses
after the tap, which the engine still refuses with nothing written.

**Closes when:** the refusal of an app answer goes through one named helper
(or a gate declaration carries it), and the check reads that rather than a
call site's text. Ledger only: a maintainer facing gap in a test, with
nothing to produce it yet.
