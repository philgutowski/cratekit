---
title: An artist or label written where crate tag measure cannot tell a name from other words is kept on both sides, or shared too widely
found: at the review of #1736, U1203, 2026-12-22.
issue: no
---

**The mechanism.** `measure.keys_of` reads names from the artist tag, the title and
its version. A guest in brackets ahead of a title, `(Cy) Low Tide`, does not
take that title apart, and a remixer with no credit anywhere cannot be known.
The other way, a label or a mood in a version's brackets, `[Kept Records]` or
`(Sunset Mix)`, reads as a maker, so tracks sharing it are taken out of training.

**Measured cost.** The first is a missed key, driven on `keys_of` alone. The second
costs training tracks and never a fair score: on 1,200 made up tracks with a
label and a mix word on 171 each, every part still learned from over 660. The
report's table of what each part was taught on shows a library where it costs more.

**Closes when:** the attended measurement shows a part taught on few tracks.
Ledger only.
