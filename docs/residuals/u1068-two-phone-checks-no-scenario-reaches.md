---
title: Two New downloads checks on the phone are reached by no browser scenario
found: at the review of #1362, U1068, 2026-12-03.
issue: no
---

**The mechanism.** In `app.js`'s `showLoaded`, the line that disables New downloads offline when the phone holds none of its tracks, and the check that a playlists reply's `new.since` is a string, can each be removed with `new_downloads` still passing.

**Measured cost.** Small: offline with no new track held, the choice stays live and an empty deck says "Nothing new in the last 30 days", which is true. No Mac sends `new` without `since`.

**Closes when:** the scenario chooses New downloads offline with none held, and serves a reply with `new` and no `since`. Ledger only.
