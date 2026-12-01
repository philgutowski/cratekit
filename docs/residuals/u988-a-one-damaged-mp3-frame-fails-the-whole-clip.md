---
title: One damaged frame in an MP3 fails its whole swipe clip, though rekordbox plays the file
found: at the review of #1152, U988, 2026-12-01.
issue: no
---

**The mechanism.** `swipe.clips._run` fails any decode or encode on which ffmpeg prints an error at error level, whatever its exit code, as `analysis.decode` does, so a damaged file never yields the part before the damage. A single damaged MP3 frame prints `Header missing` and exits 0, so the row is reported failed and gets no clip.

**Measured cost.** Driven by the review: 600 bytes zeroed in the middle of an MP3 fail the row, which the run reports and passes over; a truncated MP3 is cut. How many library files carry such a frame is not measured. The track has no clip on the phone, and the listing says so.

**Closes when:** the cutter tolerates a recoverable frame error in the window it encodes, or the first attended card measures the count as negligible. Ledger only.
