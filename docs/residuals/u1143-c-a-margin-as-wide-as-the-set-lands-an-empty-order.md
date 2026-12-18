---
title: setbuild --from-playlist with a margin at or over --minutes answers an empty order as landing
found: at review round two of #1572, U1143, 2026-12-18.
issue: no
---

**The mechanism.** The order runs until the music reaches the target less the
margin. With `--minutes 5` and the default margin of 5, or `--minutes 10
--margin 10`, that floor is zero, so nothing is placed and the answer says
`lands: true` with no items; with `--rows-out` it says no file was written.

**Measured cost.** Driven at review round two. Nothing false is said, since
zero minutes is within the margin asked, but the person gets an empty set
for a request they likely meant otherwise.

**Closes when:** a margin at or over the minutes is refused at the parser,
or the floor is held above zero. Ledger only.
