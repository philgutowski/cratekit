---
title: The missing arm of a set playlist's read back check kills no test on its own
found: at the mutation table of #1561, U1136, 2026-12-18.
issue: yes
---

**The mechanism.** `assert_read_back` in `src/cratekit/intake/set_playlist.py` refuses a commit whose read back lacks a member the plan named, and, on a playlist this commit filled, one out of set order. Row S2 of `docs/mutation/u1136.md` empties the missing list and kills nothing across the full suite: on a filled playlist the order arm refuses the same read back, and no test reads back a playlist found by name and added to with a member absent. Its composite, C2 in `docs/mutation/u1136-composites.md`, drops both arms and is killed (1).

**Measured cost.** Not driven against a database: with the arm gone, a set playlist found by name and added to whose commit lost a member would be reported written and read back with the member missing, the product saying something false. The arm is in the code today; what is absent is a test that would notice it going.

**Closes when:** a test drives `assert_read_back` with a playlist found and added to (`added` below the members) whose read back lacks a member, and asserts `session-committed-unverified` naming it missing. Earns an issue by the board bar's (d): a guard on a path that writes kills nothing on its own.
