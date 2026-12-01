---
title: A rebind retires closed account work before its unbind, which may then refuse with the binding kept
found: at the review of #1130, R-2140, 2026-11-30.
issue: no
---

**The mechanism.** Once the gate is answered, `crate account rebind` retires
each cancelled or retryably failed account job of the library, reads the open
work again, and only then calls `account_binding.unbind`. An unbind that then
refuses (the record's lock held, the library gone) leaves the binding in place
and the jobs closed for good, so work that could have been resumed under the
same account must be queued again.

**Measured cost.** Driven at review round two with the record lock made to
refuse: the answer exited 30 and the record still named the account, the job
already retired. Real lock contention was not driven. The order is the fail
closed choice: a retire after the unbind that failed would leave a re-armable
job under no binding.

**Closes when:** a retire and the record's removal are undone or done
together, or the person is told which jobs to queue again, with a test.
