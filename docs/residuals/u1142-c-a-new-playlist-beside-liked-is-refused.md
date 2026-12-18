---
title: crate playlist add --new beside the swipe app's Liked or Disliked refuses, though the new playlist is no one's
found: at the review of #1571, U1142, 2026-12-18.
issue: no
---

**The mechanism.** `assert_writable` walks the chain of the playlist `--beside`
names, so a playlist another verb keeps by id refuses a sibling made beside
it, although the new playlist would sit at the top of the tree outside
anything swipe apply keeps. A copy of Liked with tracks worked in, the card's
own use applied to Liked, cannot be made in one command.

**Measured cost.** Driven at review round two: `--new "Liked Plus" --beside
Liked 4` with Liked made by swipe's own writer refused `playlist-add-refused`
and wrote nothing. The refusal is pinned by a test; nothing is lost.

**Closes when:** a playlist kept by id refuses as the target of an append
only, and a `--new` beside it checks the folder the new playlist lands in.
Ledger only.
