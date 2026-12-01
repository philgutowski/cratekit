---
title: Sift's notice card rests on :has() and display: contents, read only in Chromium
found: at the review of #1278, U1033, 2026-12-01.
issue: no
---

**The mechanism.** The card's look, and hiding the empty notice, use `:has()` (Safari 15.4) and `display: contents` on the approval group; Sift already needs Safari 16.2 for `color-mix()`. In Chromium the status role, the counts and the button keep their accessibility through `display: contents`.

**Measured cost.** Not driven in WebKit; only Chromium is in the container.

**Closes when:** the card reads right on Phillip's iPhone. Ledger only.
