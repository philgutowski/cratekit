---
title: A provider quality name streamrip 2.1.0 does not list reads as tier zero and is refused
found: at the build of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** `streamrip.provider_tier` reads the track answer's
`audioQuality` by the four names streamrip 2.1.0 itself maps (`LOW`, `HIGH`,
`LOSSLESS`, `HI_RES`) and `HI_RES_LOSSLESS`, which the vendored adapter
reads. Any other name the provider may answer reads as tier zero, so a
lossless track under it is refused under strict policy.

**Measured cost.** Not measured: no other name is known in the tree. The cost is a lossless
track refused, never a lossy one taken.

**Closes when:** the provider's current quality names are confirmed and each
lossless one mapped to a lossless tier. Ledger only.
