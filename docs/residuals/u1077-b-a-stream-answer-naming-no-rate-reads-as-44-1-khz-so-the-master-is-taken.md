---
title: A stream answer naming no sample rate reads as 44.1 kHz, so the hi res master is taken and recorded as hi res
found: at review round one of #1393, U1077, 2026-12-08.
issue: no
---

**The mechanism.** tidalapi's `Stream.parse` fills `sample_rate` with 44100 when the provider's `playbackinfopostpaywall` answer has no `sampleRate` (its own comment says the field is absent for some quality modes). `_VendoredSource._master_rate` cannot tell that default from a real 44.1 kHz, so `choose_tier` takes HI_RES_LOSSLESS and the record says `hi res`.

**Measured cost.** Driven with the installed client's own parser and no `sampleRate` in the answer: the choice was `hi_res` at 44100. If the master was 192 kHz it lands at 192 kHz and `intake land` converts it to 96 kHz as the last resort, so the library stays exportable, but a conversion happened where CD quality was there to take, and the run's report counted it hi res. Whether the live provider omits the field for HI_RES_LOSSLESS is unmeasured (it needs the live API).

**Closes when:** the probe reads the rate off the stream's manifest (`get_stream_manifest().sample_rate`, from the DASH answer) or the raw JSON, treats an absent rate as unread and takes CD quality, with a test over the real parser. Ledger only; the attended sitting that proves U1077 reads the answer once.
