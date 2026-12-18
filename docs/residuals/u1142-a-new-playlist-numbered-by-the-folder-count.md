---
title: A new playlist crate playlist add makes is numbered after its folder's count, not after its last sibling
found: at the review of #1571, U1142, 2026-12-18.
issue: no
---

**The mechanism.** `crate playlist add --new NAME --beside PLAYLIST` makes the
playlist through the binding's `create_playlist` with no sequence given, so no
sibling is renumbered. The binding numbers it the count of the folder's rows
plus one, removed rows included. When the siblings' own numbers have a gap
(one at 5 in a folder of two), the new playlist sorts between them rather than
last. The gate and the guide say only "in the folder of", since the U1142
review round one, so nothing it says is false.

**Measured cost.** Driven at review round one with a sibling's `Seq` set to 5
on a disposable database: the new playlist took 3, between the two. Whether
rekordbox itself leaves such gaps was not measured; every creator in the
codebase shares the binding's numbering.

**Closes when:** a creation with no renumbering can be put past the highest
sibling number (a sequence given that shifts nothing), proven on a disposable
copy and at an attended sitting that rekordbox shows it last. Ledger only: the
playlist is made whole and in order, only its place among siblings differs.
