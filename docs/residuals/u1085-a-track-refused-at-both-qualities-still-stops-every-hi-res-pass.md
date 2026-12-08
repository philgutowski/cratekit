---
title: A track the account may not stream at either quality still stops every hi res pass with the sign in step
found: at the review of #1416, U1085, 2026-12-08.
issue: yes
---

**The mechanism.** U1085 reads one 401 on a track's stream as the track's own
refusal (R-927), but keeps a second refusal on the same track a dead session,
as the card and the build thread's instruction ask. Under `hi_res`, the
default, the probe's refusal is that one: the track is taken at CD quality,
and when the provider refuses the CD quality stream too, `AdapterAuthFailed`
blocks the job as `auth-failed` with the sign in step. Track 176357803, the
one A260 measured at sitting 122, was refused at both HI_RES_LOSSLESS and
LOSSLESS, so it is this case. Driven by the review on the suite's own fakes
(`playbackinfopostpaywall` and `playbackinfo` both refused for one track):
three drives with a fresh session between each all exit 40 `auth-failed`, the
job stays blocked. The same input before U1085 behaves the same; the branch did
not cause it, it does not close it.

**Measured cost.** Every hi res pass over a playlist holding such a track stops
before its gate with a sign in nobody needs, R-927's own cost, until the job is
cancelled and the pass requeued at `lossless`, where the one refusal is the
track's and it is skipped. The card's live verification with 176357803 will not
reach its gate.

**Closes when:** a second refusal on the same track is judged by the same
confirming lookup U1085 asks before the first (one more lookup of the track
succeeding means the session is alive), so a track refused at both qualities is
declined and named, while a dead session still fails that lookup and stops the
run. It earns an issue: a pass a DJ runs daily cannot finish (board bar c).
