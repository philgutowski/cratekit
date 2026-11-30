---
title: Edges of crate master's refusals the U983 review found and left
found: at the review of #1122, U983, 2026-11-30.
issue: no
---

**The mechanism.** In `modules/tools/mastering.py`: the zero exit, no output
refusal (`_wrote_or_refuse`) does not name the ffmpeg version, though it is an
encode failure too; `encoder_version` runs outside the injected runner, so a
stand in runner's failed stage still reads the real binary's version, and its
timeout, its exception scope and its parse guards kill no test; the
16 bit dither method is asserted by name only (`rectangular` passes); a
source format other than `s16` and `s32` (`flt`, `u8`, `s64`) takes the
24 bit branch, correct when driven for `f32` and `u8` but untested.

**Measured cost.** None observed: each was driven by hand and behaves; the
cost is a later change passing the suite unseen.

**Closes when:** a later card in mastering pins them, or never. Ledger only.
