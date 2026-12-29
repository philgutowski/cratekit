---
title: Five writers make a playlist and record no identifier of it, so the sitting's list reads `no record` for it
found: at the build of #2026, U1241, 2026-12-29.
issue: no
---

**The mechanism.** `scripts/sitting_playlists.py` says a run made a playlist
when its session record names it. A landing's record names its INBOX, twin,
label, set and month playlists, but not the Analyze playlist it makes when
INBOX has none. `playlist add` with a new name, `sync pair` making a rekordbox
or an account side (its pair in the pairs store says one side was made, not
which), `sync twins` and the account mirror's genre playlists record counts under
a source, and no identifier.

**Measured cost.** Driven for Analyze, over a landing on a disposable library:
it is listed in the first group, `no record`, with the landing shown as going
when it was made. Its review drove the account side of a pair, the same. The other
three were read in the source, not driven. A person
closing a sitting reads one line more and the run beside it. Nothing is said to
be a test's, and nothing is missed.

**Closes when:** each of the five records the identifier of the playlist it
made. Ledger only: the list names the run that was going, and claims no maker.
