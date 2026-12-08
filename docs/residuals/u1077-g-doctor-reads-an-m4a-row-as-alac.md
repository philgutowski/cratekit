---
title: doctor's library.sample_rates reads every .m4a row as ALAC, so an AAC row at an odd rate would be named
found: at review round one of #1393, U1077, 2026-12-08.
issue: no
---

**The mechanism.** A collection row records its path and `SampleRate` but not its codec, so `export_rates.survey` holds every `.m4a` row to the lossless list, while a landing reads the codec off the file and holds an `.m4a` only when it is ALAC.

**Measured cost.** An AAC `.m4a` row stored below 44.1 kHz (or at 88.2 kHz and above) would be named by doctor though rekordbox may export it. No such row was measured; AAC at those rates is rare. The line is INFO and stops nothing; `docs/GUIDE.md` says an `.m4a` row is read as ALAC.

**Closes when:** the survey reads the row's file codec where the file resolves, or rekordbox's own `FileType` and bit rate tell ALAC from AAC. Ledger only.
