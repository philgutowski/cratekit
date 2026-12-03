---
title: A dislike another phone's later answer replaced stays waiting, counted among that phone's answers waiting
found: at the build of #1342, U1058, 2026-12-02.
issue: no
---

**The mechanism.** Latest swipe wins across phones (`answers.latest`), so a dislike from phone B made before phone A's Keep of the same track never stands and no pass plans or settles it; it stays `waiting`, as a like does, and `swipe/status.py` counts it in B's answers waiting. It is left waiting on purpose: an undo of A's later answer lets it stand again.

**Measured cost.** Not driven past the store: B's Stats and the menu's Phones line show one answer waiting that only a change on another phone would apply. No row is removed or kept wrongly.

**Closes when:** a pass settles a replaced dislike with a reason naming the answer that replaced it, or the counts leave out answers that do not stand. Ledger only.
