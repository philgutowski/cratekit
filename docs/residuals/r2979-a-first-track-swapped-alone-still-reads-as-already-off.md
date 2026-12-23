---
title: A prune still records a track as taken off where it is the playlist's first and the old list differs in that track alone, or where the read from past the start is as old
found: while building R-2979, #1801, 2026-12-23.
issue: no
---

**The mechanism.** Before a prune calls a track already off, the adapter asks for the playlist from
its second track on and refuses where the answer is not the rest of the list. Where the old list and
the playlist differ in the first track alone, every later place agrees, as R-2975 records of
`crate sync pair`; and a second read as old as the first agrees with it too. A track withheld as well
makes the list short, which is judged as before.

**Measured cost.** The first driven on the adapter over a stand in for the provider: a playlist of two
whose first track was swapped for the one to take off, the old two served. The removal answered that
the track was off with nothing sent, so a prune records it as pruned and it stays on. The product adds
to the end of a playlist, so the track is first only where a person moved it there or the playlist
holds one track. Never seen live.

**Closes when:** a stale read can be told by something other than its tracks. A refusal here would
hold every track a person truly took off. Ledger only.
