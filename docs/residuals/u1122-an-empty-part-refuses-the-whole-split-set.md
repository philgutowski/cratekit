---
title: crate master refuses a split set holding a part with no samples, as an encoder failure
found: at the round two review of #1536, U1122, 2026-12-14.
issue: no
---

**The mechanism.** A WAV, AIFF or FLAC holding no samples probes with no
length, and the decode `_length` falls back to ends at `time=N/A` ("Output
file is empty"), so the run refuses `encoder-failed`, "reported no usable
length, and decoding it gave none", before anything is written. The left out
branch for a part of zero length in `scan_span` is reached only by a stand-in.

**Measured cost.** Driven by the reviewer on five files ffmpeg wrote with
`-frames:a 0`, through the verb: the whole set is refused until the empty
part is taken off the command line, and the reason names the encoder. Whether
a DJ recorder leaves a header only file is not measured; an unfinished
recording with samples probes fine and is left out when silent.

**Closes when:** an empty part is told apart from an unreadable one (packet
count and size), left out and named with its own warning, an unreadable one
still refused. Ledger only.
