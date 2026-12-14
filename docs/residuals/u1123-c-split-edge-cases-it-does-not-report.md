---
title: A split says nothing of the audio before its first cue, takes a lowercase cut as a DJ, and calls a float master bit identical
found: at the review of #1537, U1123, 2026-12-14.
issue: no
---

**The mechanism.** Three edges of `master split` read and left: a first cue later than `0:00:00` drops the head of the master with no line in the report; a row named `cut` in lower case is a DJ of that name with a set of its own, since only `CUT` drops a span; and a WAV master in float or 32 bit integer samples is written as 24 bit FLAC with no note, so the guide's "bit identical" and "at the master's bit depth" do not hold for it. A name whose title fits a file name but whose hidden partial name passes 255 bytes fails at the encode rather than before it.

**Measured cost.** Read, not driven. `crate master` writes 16 or 24 bit FLAC, so the last needs a master made elsewhere.

**Closes when:** the report names the audio before the first cue, `cut` in any case is a cut or refused, and a master outside 16 and 24 bit integer and a name too long for its partial are refused before any write. Ledger only.
