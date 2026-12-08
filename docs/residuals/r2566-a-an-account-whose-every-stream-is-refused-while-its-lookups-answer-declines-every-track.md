---
title: An account whose every stream is refused while its lookups answer declines every track of a hi res pass
found: at the review of #1420, R-2566, 2026-12-08.
issue: no
---

**The mechanism.** R-2566 lets each refusal of a track's stream ask its own
confirming lookup (`_VendoredSource._judge_stream`), so under `hi_res`, the
default, a track refused at both qualities is declined as
`unavailable-permanent` while `tracks/{id}` answers. Before it, the second
refusal stopped the job with the sign in step, which incidentally stopped a
pass whose every stream was refused. The review drove that case on the suite's
own fakes through `crate acquire download` and a job resume, every
`playbackinfo` and `playbackinfopostpaywall` refused with a 401 and every
lookup answering: the branch ends the job succeeded with all three tracks
skipped and "no sign in is needed"; the base exits 40 `auth-failed`. Under
`lossless` both skip all three, as R-927 already did.

**Measured cost.** None measured: whether the provider ever refuses every
stream with a 401 while lookups answer (a lapsed subscription, say) has not
been driven, since no container may call it. If it does, a whole pass marks
every track refused for good, never requeued (`docs/adapters.md`), and says no
sign in is needed.

**Closes when:** a source that has served no stream, or that sees several
refusals in a row on different tracks, reads the next refusal as the
session's, so an account that lost streaming stops the pass while one track
the account may not stream is still declined.
