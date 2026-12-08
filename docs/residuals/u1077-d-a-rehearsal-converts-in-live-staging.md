---
title: intake land --rehearse converts a staged file in live staging, before its witness
found: at review round two of #1393, U1077, 2026-12-08.
issue: no
---

**The mechanism.** The conversion runs in `intake land` before the plan, in every mode, so the rehearsal and the live landing plan the same converted file and their digests agree. A `--rehearse` run therefore resamples the staged file in place and moves its original to `converted originals`, before `_rehearse_native` takes its witness of the staging folder, which sees the folder as converted.

**Measured cost.** None to the library or the database, which the rehearsal still does not write. A person reading "a rehearsal changes nothing live" from an older note would be told something false; the `--rehearse` help and `docs/GUIDE.md` now say the conversion happens. The tail already rewrites staged files (tags, names) before a landing, so this is the same class of write.

**Closes when:** the conversion becomes a tail step of its own before the rehearsal (its own verb, record and report line), if Phillip wants a rehearsal that touches nothing in staging. Ledger only.
