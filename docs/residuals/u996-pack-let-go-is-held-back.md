---
title: Tracks the phone's pack lets go of unanswered are held back by the Mac for fourteen days
found: at the build of #1160, U996, 2026-12-01.
issue: no
---

**The mechanism.** The pack deals up to 100 tracks ahead (`swipe/web/pack.js`),
and the Mac records each as dealt, holding it back from that phone for fourteen
days unless it is swiped. Choosing another source deletes the unanswered tracks
dealt from the old one (`Pack.switchTo`), and storage the browser clears loses
them too; neither tells the Mac, so those tracks are not dealt to that phone
again until the hold lapses.

**Measured cost.** Not driven against the service. Read from the deck's rules
in `docs/GUIDE.md`: a phone that switches source after filling its pack waits
up to two weeks to see those tracks again. Nothing is lost or written.

**Closes when:** the phone keeps another source's unanswered tracks, or the
service gains a route that releases a deal, a contract change for a later
card. Ledger only.
