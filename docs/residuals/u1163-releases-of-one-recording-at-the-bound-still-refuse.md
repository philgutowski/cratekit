---
title: Several releases of one recording at the page bound still refuse, since the narrowing asks about one exact candidate only
found: at the build of #1650, U1163, 2026-12-21.
issue: no
---

**The mechanism.** `candidates.bound_exact` names a candidate only when the
answer that filled its page bound holds one exact identifier, as the brief
says. A row whose bound holds two releases of one recording is left out,
saying the page bound was reached with that many releases of one recording.

**Measured cost.** Driven on fakes
(`test_releases_of_one_recording_at_the_bound_ask_nothing_and_say_so`): the
row is left out and named on the gate. A person answers it through
`intake missing --list` as before.

**Closes when:** the narrowing is widened to a group by asking the ISRC route
with `any_agreeing` and checking the track it names is one of the group, if a
sitting shows such rows. Ledger only.
