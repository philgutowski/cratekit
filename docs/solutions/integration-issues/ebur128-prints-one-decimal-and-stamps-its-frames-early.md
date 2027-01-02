---
title: "ffmpeg's ebur128 prints one decimal, and its frames miss the last tenth of a second"
date: 2027-01-01
category: integration-issues
module: modules/tools
problem_type: integration_issue
component: crate master
symptoms:
  - "a loudness or a peak from ebur128's summary is a tenth of a decibel coarse"
  - "a click in the last 30 ms is absent from the frames' peak and present in the summary's"
  - "a float recording whose peaks pass full scale reads exactly 0 dBTP"
  - "one channel's peak is given for every channel on ffmpeg 8.0 without the x86 assembly"
root_cause: wrong_api
resolution_type: code_fix
severity: medium
tags: [ffmpeg, ebur128, astats, loudness, true-peak, float, mastering]
---

# What each of ebur128's reports can be trusted for

Read in `f_ebur128.c` from n6.1 to n9.1 and driven on 6.1.1 (U1253).

- **The summary** prints `%5.1f` in every version. No option raises it.
- **The frame metadata** (`metadata=1`, read with `ametadata=print`) gives `lavfi.r128.I`
  and `LRA` at three decimals, the figure so far, so the last frame is the whole file's
  only when the report was not cut off. Hold it to the summary, which is printed at the end.
- **The metadata's peak** is a linear amplitude at three decimals, and stamped on whole
  tenths of a second only, so a peak after the last one is missing.
- **On silence** the loudness is -70.0, not `-inf`, and so is anything under 400 ms. A
  reader that takes it for a measurement asks for 56 dB of gain.
- **Its scale ends at +10 LUFS**, so a float source far over full scale reads low.
- **At a sample that is no number** it stops counting and still exits 0, so a float source
  with one NaN ten seconds in reads as its first ten seconds. `astats` counts them
  (`Number_of_NaNs+Number_of_Infs`); refuse unless both are 0.
- **Only 8.0** reads the first channel's peak for every channel in its C code, the one a
  machine with no x86 assembly runs. 8.0.1 fixed it.

So the peak is measured beside it, the way ebur128 does it: resampled to 192 kHz and read
by `astats`. **Name the sample format before `astats`**, `aformat=sample_fmts=dbl`. Left
to ffmpeg, the resampler is given an integer format and a float source's peaks are cut off
at full scale, which reads as a tidy +0.00 dBTP.

`modules/tools/mastering.py`'s `measure_filter` and `parse_loudness` are the one place
this is done; `tests/test_master_measured.py` holds each point with a real ffmpeg.
