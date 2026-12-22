---
title: Rehearsing a sync removed run whose apply already landed is refused and leaves its copy in the rehearsal folder
found: at the review of #1681, U1178, 2026-12-22.
issue: no
---

**The mechanism.** The frozen rows are gone from the live database once the
apply lands, so a later `crate --run RUN sync removed --rehearse` finds them
missing on the copy and refuses `whitelist-violation`. The shared rehearsal
code keeps a failed area for reading, as it does for every verb.

**Measured cost.** Driven: the live database and state unchanged, a full
database copy left under `rehearsals/` and named in the message.

**Closes when:** a run whose gate was answered and applied refuses its
rehearsal before the copy is made. Ledger only.
