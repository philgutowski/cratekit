---
title: The write snapshot store holds thirty days of whole database copies on the volume
found: at the build of #1544, U1127, 2026-12-17.
issue: no
---

**The mechanism.** Every guarded write session keeps a whole copy of the database in the store under the state folder's history, and U1101's rule keeps the newest five and every one under thirty days. A sync sitting makes about ten such writes (the landing, the adopt, the clear, the pairs, the marks, each resort), so the rule's floor is the thirty days, never the five.

**Measured cost.** 82 GB on the volume at the sitting of 2026-12-16, about 50 captures of 0.29 GB in the five days before it; at that rate about 300 captures and 85 GB held at any time, growing with the database. U1127 stopped the files backup sending them (15 GB of that sitting's 66 GB); the disk is still used. Captures older than the rule and made before 2026-12-11 are `crate restore prune`'s to remove at its gate.

**Closes when:** Phillip decides whether thirty days of rollback points per write is what he wants on the volume, or a rule by count or by size; a change to retention is a guard's change and its own card. Ledger only: disk, nothing lost.
