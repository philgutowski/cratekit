---
title: A non square embedded picture becomes a squashed square swipe cover
found: at the review of #1152, U988, 2026-12-01.
issue: no
---

**The mechanism.** The cover is made by `art.to_cdj_jpeg_remembered` at 600 pixels, which resizes to a square without cropping, as it does for art embedded for CDJs. A 1200 by 600 picture becomes 600 by 600, squashed.

**Measured cost.** Driven by the review with a patched picture reader; no real file was driven. A distorted image on the phone, nothing lost. Also, the first picture that decodes is taken as the front cover, since `read_pictures` carries no picture type.

**Closes when:** the phone's cover is cropped or letterboxed to a square and chosen by its picture type. Ledger only.
