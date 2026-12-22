---
title: A credit holding brackets of its own is misread in two rare spellings, an unbalanced title beside it and a cut named in a word the version list lacks
found: at the second review of #1704, U1200, 2026-12-22.
issue: no
---

**The mechanism.** Two edges of the nested reading. `Tide Line (feat. Mira (Sund)) (Live]` does not balance, so its credits are read flat and none is found, while its head balances alone and yields one; `Wanted.addresses` sees the two differ and composes no other spelling. And a nested credit is kept as a version only when it holds a word of the version list, so `(feat. Mira (Nightwave Dubplate))` is dropped as a credit.

**Measured cost.** Driven through `crate match run` on made up titles. The first is listed as `missing` where a deletion recorded as `(Live)` used to suppress it, so a deleted track is offered for download again. The second reads the plain file as `exact`, where it used to read as `missing`, so that cut would not be fetched. No provider row of either shape was found.

**Closes when:** the credits of a head are read with the balance of the whole spelling, and a nested credit that names an unknown cut asks a question. Ledger only until a real row of either shape is seen.
