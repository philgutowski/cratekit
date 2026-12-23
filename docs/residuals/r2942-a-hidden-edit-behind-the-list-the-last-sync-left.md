---
title: An account list served as the last sync left it hides an edit made on the account since, and a sync that writes the pair puts back the track a person took off
found: while building R-2942, #1771, 2026-12-23.
issue: no
---

**The mechanism.** A listing equal to what the pair's last sync recorded is taken
with no further question, since nearly every pair of a pass reads so and asking
of each would cost a request a pair. When a person has since swapped a track on
the account and the provider still serves the list from before it, the sync
plans as if the account had not changed.

**Measured cost.** Driven on the stand in: a pair of three, one track swapped on
the account, the old three served, and one track added in rekordbox. The sync
wrote its addition; the next sync, read right, brought the person's new track
into rekordbox and put the track they had taken off back on the account. With
nothing changed in rekordbox nothing is written and the edit syncs later. No
track is lost. The same before R-2942, and never seen live.

**Closes when:** the check before the write also asks once more of each pair it
is about to write, a request a written pair, or the version tag tells a stale
read (A297). Ledger only: the removal is made again by hand.
