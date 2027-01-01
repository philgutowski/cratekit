---
title: dynaudnorm can leave a float recording's opening above full scale, and a 24 bit write then clips it
date: 2027-01-01
category: integration-issues
module: "src/cratekit/modules/tools/mastering.py"
problem_type: integration_issue
component: mastering_drift
root_cause: wrong_assumption
resolution_type: code_fix
severity: medium
symptoms:
  - "the master of a 32 bit float recording has flat tops in its first half second that the recording does not have"
tags: [ffmpeg, dynaudnorm, float, clipping, mastering]
---

**The symptom.** A float recording peaking over full scale was mastered with
no loss wherever the peak sat, except in the first half second, where a thump
as the recorder started came out with flat tops.

**The cause, measured on ffmpeg 6.1.** `p=0.95` reads like a promise that
nothing leaves `dynaudnorm` above 0.95. It is not one at the start: the filter
smooths its gain over the window, and before the first frame it assumes a gain
of 1. A first frame that needs a gain of 0.48 (+6 dBFS) is averaged with those
and leaves above full scale, if what follows is quieter and the recording is
long enough to fill the window. Of 8, 16, 20 and 34 seconds, 8 did not show
it, so a short fixture passes over the bug. The filter itself works in
floating point, so nothing is lost until the stage writes `pcm_s24le`.

**The fix.** A float source's intermediate is written as `pcm_f32le`. A fixed
point source keeps 24 bits: its own peak is at most full scale and the assumed
gain is 1, and eight shapes of full scale 24 bit source left the filter at
0.968 or under.
