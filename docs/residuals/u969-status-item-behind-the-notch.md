---
title: The menu bar app's status item sits behind the camera notch when the menu bar is full, so it cannot be seen or clicked
found: at attended sitting 115, 2026-12-02, U969's read back of the installed app after U1039 (#1088).
issue: no
---

**The mechanism.** macOS places a new status item to the left of those already there. With many status items on a laptop whose display has a camera notch, the app's item was placed at x 814 of 1512 across the menu bar, under the notch, where macOS draws nothing and takes no click. This is how macOS places status items, not something the app chooses.

**Measured cost.** Phillip saw no menu bar icon after the app was reopened; the session read its position, x 814 of 1512. The app's every line is reachable only once other status items are hidden or quit.

**Closes when:** the app's documentation names the notch and the remedy (fewer status items, or a menu bar manager), or the app offers another way in, such as a window opened from the Dock or a shortcut. Ledger only: a placement fact of macOS with a known remedy.
