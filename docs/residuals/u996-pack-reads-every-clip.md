---
title: Every read of the phone's pack loads every clip and cover it holds
found: at the review of #1160, U996, 2026-12-01.
issue: no
---

**The mechanism.** `Pack.rows` in `swipe/web/pack.js` is a `getAll` of the one
store, which holds each track's clip and cover bytes beside its facts, and it
runs several times a swipe (the mark, the take, the top up, the read back).

**Measured cost.** On desktop Chromium with 100 tracks of real sized clips, a
read took 108 to 150 ms and materialised about 36 MB. On a phone both are
unmeasured; a slow read was what widened the race review round one found,
which is now closed by a mark kept in memory.

**Closes when:** the facts and the bytes live in separate stores, or reads go
through a cursor that leaves the bytes behind. Ledger only.
