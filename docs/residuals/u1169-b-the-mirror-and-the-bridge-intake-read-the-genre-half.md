---
title: The account mirror, the swipe and tag Peak moves and the bridge era intake do not read the tools folder
found: at the build of #1662, U1169, 2026-12-22, and its review round one.
issue: no
---

**The mechanism.** `organize`'s genre and band moves (`mirror_edits._refile`
and the Peak memberships) read no configuration, so they ask
`routing.left_alone` with `tools=None`: a separator's punctuation genre is
left alone and keeps every place it holds, but a track in the tools folder
with a real genre is refiled by that genre as before. The swipe energy moves
(`swipe/energies.py`) and `tag peak` (`tagging/peak.py`) choose a bucket by
`routing.resolve_bucket` alone, as before this card. The bridge era intake,
`intake.ingest.decide_placement`, which records routing intents for a tree
still on the XML bridge, does not ask either: review round one drove `intake
land --export` on a bridge library with a separator staged, and `route
pending` filed it into Electronica / Other, as the base does. A None from
`decide_placement` would refuse the whole landing with a sentence about a
missing sub, so the fix needs its own outcome that records no intent.

**Measured cost.** Each is a person's own move of a track in the tools folder,
or a routing tree still on the bridge; the cut over library this card was
filed from has neither. A misfiled membership, never a removal.

**Closes when:** each asks `left_alone` with `library.tools_folder`, the
bridge intake with a left alone outcome rather than the no sub refusal.
Ledger only.
