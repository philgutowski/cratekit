---
title: An undo that already took back a swipe cannot move to a swipe made before it that arrives later
found: at the review of #1149, U985, 2026-12-01.
issue: no
---

**The mechanism.** An undo takes back the phone's last swipe made before it, among those already recorded, and history is never rewritten. A batch is taken in the phones' time order, and a swipe arriving after an undo that found nothing is recorded as undone. One order is left: an undo that already took back an earlier swipe, then, in a later batch, a swipe of the same phone made between the two. The undo stays on the earlier swipe and the later one stands.

Round two drove four more orders the rule cannot repair, each needing out of order delivery or a clock that steps back: an undo stamped earlier than its swipe no longer undoes it; two late swipes arriving in the wrong order after an early undo take back the earlier one; a swipe already retracted counts as sitting between an unspent undo and a late swipe; and an early undo that later took a late swipe still says, on a resend and in `verdicts`, that it found nothing, while the swipe carries `undone_by`.

**Measured cost.** Driven with hand written batches; not driven against a phone; it needs one phone's answers delivered out of time order across two batches, which depends on the service card's retry.

**Closes when:** each phone numbers its answers in its own order and the store resolves an undo by that number rather than by time, which the service card can give. Ledger only.
