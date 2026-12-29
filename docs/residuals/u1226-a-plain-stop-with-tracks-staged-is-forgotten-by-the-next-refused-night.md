---
title: A night that stopped for a plain reason with tracks staged is forgotten when the next night is refused beside them
found: at the review of #2008, U1226, 2026-12-29.
issue: no
---

**The mechanism.** A refused firing keeps the last record only when that names a pass waiting at a gate, one the next firing continues, or, since U1226, one a fault or a kill ended. A pass stopped by an ordinary refusal after its download, such as `intake-list-unusable`, or by a provider that never answered (`provider-no-answer`, U1223), is none of them, so the next night, refused over the staged tracks, writes its own refusal in its place.

**Measured cost.** Driven on fakes: a night stopped as `unavailable-transient`, and one as `intake-list-unusable`, each with a track staged, then a refused night, left no pass on the record. The same before U1226. The night's record then names no pass, so its command has to be found in `crate run show` of that night's run.

**Closes when:** every stop that leaves tracks staged keeps its pass until it lands, told apart from a stop that staged nothing, which must not read as owed for ever. Ledger only.
