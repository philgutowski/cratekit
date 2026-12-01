---
title: The swipe app's sheets still start under Safari's blurred status area in a Safari tab
found: at the review of #1235, U1020, 2026-12-01.
issue: no
---

**The mechanism.** U1020 keeps the top bar below a 62px floor in an iPhone Safari tab, where the status area reports no inset. `.sheet` in `src/cratekit/swipe/web/app.css` still pads its top with `env(safe-area-inset-top)` alone, so the History, Source and Genre sheets start at the top edge there.

**Measured cost.** Driven with the `top_inset` scenario's WebKit emulation: the close button's top is at 10px and the heading's at 15.5px in a Safari tab, under the blur; in the Home Screen app they sit at 69px. The card named only the top bar, and #1236 edits the same files next, so it was left. Nothing is lost; the close button reads washed out.

**Closes when:** `.sheet` pads `max(env(safe-area-inset-top), var(--top-floor))`, with a scenario that opens a sheet in a Safari tab. Ledger only.
