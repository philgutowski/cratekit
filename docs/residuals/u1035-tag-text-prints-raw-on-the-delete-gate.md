---
title: A track's tag text prints raw on the delete review gate, terminal control bytes and all
found: at the review of #1286, U1035, 2026-12-02.
issue: no
---

**The mechanism.** U1035 puts each offered file's artist and title on `delete.review.confirm`'s screen. `cli.render._item_value` quotes a value only for a comma, equals sign or line break, so an escape byte in a tag reaches the terminal as written, and a crafted title such as `Evil\x1b[1A\x1b[2KGone` could erase a neighbouring line of the screen a person reads before trashing files.

**Measured cost.** Driven at the round one review with the title written to the row by SQL: the sequence printed raw. Whether rekordbox keeps an escape byte from a file's tag is unmeasured, and no file is trashed that the gate did not offer.

**Closes when:** the gate screen renderer prints control characters in a carried value escaped, with a test driving an escape byte through it.
