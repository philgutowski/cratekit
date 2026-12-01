---
title: The clip detector holds about five times its input in memory, so a long mix decoded at full rate takes gigabytes
found: at the review of #1151, U987, 2026-12-01.
issue: no
---

**The mechanism.** `swipe.clip_start` converts the samples to float64 and takes one FFT over every half second frame at once, so the peak is about five times the size of a float32 input.

**Measured cost.** Measured by the review, one run each: about 861 MB peak for a ten minute track at 44.1 kHz, about 447 MB for the same at 22.05 kHz mono, about 5 GB for a one hour mix at 44.1 kHz. No caller exists yet, so nobody pays it today.

**Closes when:** the card that cuts clips decodes at a low rate (the energy curve needs nothing above a few kilohertz) or the curve is built in blocks. Ledger only.
