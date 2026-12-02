---
title: Sift's Approve automatically ships off by default, against the card's on, while CLAUDE.md calls a phone's Approve a person answering the gate
found: at the build of #1328, U1053, 2026-12-02.
issue: no
---

**The mechanism.** The card asked for Approve automatically on by default and for CLAUDE.md's standing constraint on a phone's Approve to be rewritten to allow it. The build thread was told not to edit CLAUDE.md and to take the conservative reading of its words, "a person answering the same gate as the phone's id", so `AUTO_DEFAULT` in `src/cratekit/swipe/web/app.js` is `false`: the phone approves with no tap only after the person holding it turns the switch on in Stats, a standing answer given on that phone. A Question for Phillip on #1328 offers on by default with the rule rewritten (recommended) or off.

**Measured cost.** One tap in Stats per phone before answers are approved on their own; until then the counts wait for a tap there, as before U1053. Nothing is written that the person did not allow.

**Closes when:** Phillip answers the card's question; on by default flips the one constant, rewrites CLAUDE.md's constraint and GUIDE's Approve paragraph, and changes `test_the_swipe_screen_holds_no_approval_and_the_cache_moved_for_u1053` and the `auto_approve` scenario's default. Ledger only.
