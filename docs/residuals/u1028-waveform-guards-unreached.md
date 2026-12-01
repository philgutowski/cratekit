---
title: Six of the Sift waveform's guards are reached by no browser scenario
found: at the review of #1254, U1028, 2026-12-01.
issue: no
---

**The mechanism.** `src/cratekit/swipe/web/wave.js` guards a late decode drawing over the next card (`if (this.track !== track) return;` after the decode), a second frame loop (`if (this.frame) return;` in `run`), the playhead following a held drag (`this.scrub` in `at`), the loop stopping on pause, the end clamp `duration - 0.01`, and the `pointercancel` reset; `app.css` hides `.timeline` with no card. Review round one removed each and every scenario still passed; it drove the first four by probe and saw each change behaviour (card 2 wearing card 1's bars when card 1 decoded late, 819 draws a second, a playhead stuck at 0 under a drag, 63 draws a second while paused). Rows 1 to 15 of `docs/mutation/u1028.md` are killed; row 16, the late decode, survives.

**Measured cost.** None at this head: every guard holds. A later change can break any of them under a green run.

**Closes when:** a scenario holds each, for the late decode with a decode slowed by an init script so it lands after a swipe. Ledger only.
