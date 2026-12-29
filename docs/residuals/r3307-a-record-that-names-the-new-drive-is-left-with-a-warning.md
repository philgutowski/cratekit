---
title: A pairs record a library kept on the replacement drive left there is read by the next sync as the recovered library's
found: at the second review of #2067, R-3307, 2026-12-29.
issue: no
---

**The mechanism.** A record names the volume it was written on. One left by a library that was kept on the replacement drive names that drive, and so does the configuration once `crate setup` records it, so `sync pair` accepts it. `restore bare-metal` lays the mirror's record over it where the mirror holds one. Where it holds none, the recovery leaves it alone, since it touches only what it laid down, and says to move it out before a sync.

**Measured cost.** Driven in the review with the volume set by the probe to the drive's own: with no count kept the sync took one track off the account, named at its account gate, and with a count it took nothing. The warning said the sync would refuse it, which was corrected; the sync's reading was not changed.

**Closes when:** a recovery refuses a drive that holds another library's state, or a record is told from this library's by more than its volume. Ledger only: it needs a mirror with no pairs, a drive that held a library with pairs from before U1220, and the warning and the gate passed over.
