---
title: A track an unconfirmed add did land, taken off by a person before the next sync of its pair, is put back on both sides
found: round two's review of R-2941, #1794, 2026-12-23.
issue: no
---

**The mechanism.** A pair left pending records no snapshot, so the next sync reads an
unconfirmed track as added since the last one, on whichever side still holds it. A
person's removal from the other side has no time the merge knows, and an addition
beside a removal of unknown time is kept (U202).

**Measured cost.** Driven by the reviewer on the stand in, with and without an order
owed: the track landed with no name, then was taken out of rekordbox, or off the
account, before the next sync, which put it back. The person takes it off once more.
It was so before R-2941. A removal made after the next sync is kept.

**Closes when:** the pair keeps its unconfirmed tracks beside what the write left, and
the next plan reads one missing from a side as taken off there where it is known to
have landed. Ledger only: it needs a lost answer, a stale read and an edit in minutes.
