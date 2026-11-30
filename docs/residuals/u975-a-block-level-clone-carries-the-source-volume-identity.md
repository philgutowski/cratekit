---
title: A block level clone of the library drive carries its volume identity, so the volume record cannot tell it from the source
found: at the review of #1105, U975, round one, 2026-11-30.
issue: no
---

**The mechanism.** The volume record and the fork's target gate tell drives
apart by volume identity. A block level clone of a drive (a disk utility's
restore, `dd`) keeps the source's volume UUID, so a cloned drive reads as the
library's own: the record passes it and the fork refuses it as the source.

**Measured cost.** Read, not driven: no macOS volume in the container.
Preflight's identity is the only signal any gate here has.

**Closes when:** a second signal beside the identity, such as a token written
into the volume record and the configuration together, tells a clone apart,
or the guide says a clone needs a new identity before it is used.
