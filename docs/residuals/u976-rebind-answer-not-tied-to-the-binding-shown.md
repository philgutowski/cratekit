---
title: The rebind answer is not tied to the binding it was shown
found: at the review of #1106, U976, 2026-11-30.
issue: no
---

**The mechanism.** `crate account rebind` shows the record in its gate's
context and, on the continuing invocation, removes whatever record is there.
The answer binds the gate, not the account shown.

**Measured cost.** Driven at the review: the gate showed account 1, the record
was changed to account 2 between the answer and the continue, and the continued
run released account 2. It needs a write between the two acts on a library
whose rebind is allowed.

**Closes when:** the continue compares the record with the one shown and
refuses a change, with a test. Ledger only.
