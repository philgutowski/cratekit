---
title: An adopted binding stays releasable over the state it adopted, for good
found: at the review of #1106, U976, 2026-11-30.
issue: no
---

**The mechanism.** A library bound over account state it already held records
that state as adopted, and `crate account rebind` may release such a binding
while the state is held: the way back from a first binding taken under the
wrong login, which round one of the review found blocking. Nothing ends that
allowance, so every library that existed before U976 can be rebound over its
pairs, at a terminal through an explicit gate that shows what is held, which
the brief's rule otherwise refuses. A root that is a directory but not the
library's volume (an empty mount point) is also read as present.

**Measured cost.** Not driven past the tests. A person who releases a correct
adopted binding and signs in as another account reads every pair as gone.

**Closes when:** Phillip decides how long the allowance lasts (asked on #1106),
or the binding confirms itself, for example once the adopted state has been
read whole under it. Ledger only.
