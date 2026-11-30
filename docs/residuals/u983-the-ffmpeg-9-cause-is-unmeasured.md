---
title: The option ffmpeg 9 refused in crate master's encode was never measured, so U983's fix is argued, not proven
found: at the build of #1122, U983, 2026-11-30.
issue: no
---

**The mechanism.** On ffmpeg 9.0.2 the normalize and encode stage of
`modules/tools/mastering.py` failed with `Task finished with error code: -22
(Invalid argument)`. The cloud container has ffmpeg 6.1.1 only, and fetching
and running an ffmpeg 9 build there was refused by the session's permission
policy. U983 moved the rate and format conversion from the CLI's `-ar` and
`-sample_fmt` into the filter chain (an `aresample` naming rate, format and
dither, pinned by `aformat`), which removes the stage's dependence on how the
CLI fits those options onto a filter graph. On 6.1.1 the change writes a byte
identical FLAC for 33 source shapes at both depths. Other candidates are kept:
the `aresample` swr options themselves, loudnorm's measured arguments with
`linear=true`, `-compression_level 8`, and the FLAC muxer.

**Measured cost.** Not driven on ffmpeg 9. If the standing macOS battery on
ffmpeg 9 still errors in the mastering tests of `tests/modules/test_tools.py`,
`crate master` refuses every recording while #1122 reads closed. The refusal
now names the ffmpeg version and keeps the line naming the cause ahead of the
stderr tail, so that run's message says which option.

**Closes when:** the standing macOS battery on ffmpeg 9 reads the mastering
tests green, including `test_a_real_master_keeps_the_source_rate_and_depth`;
or, if it does not, a card fixes the option its refusal names. Ledger only:
the standing battery reads it with no card.
