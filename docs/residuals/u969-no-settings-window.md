---
title: The menu bar app has no settings window, so its crate path is set only by defaults write though the app's own line sends a person to the settings
found: at attended sitting 115, 2026-12-01, U969's read back of the installed app (#1088).
issue: no
---

**The mechanism.** The app reads the path to `crate` from one defaults key, `cratePath` (`CrateSettings.cratePath` in `app/Sources/CrateEngine/CrateSetup.swift`), and declares no settings scene, so nothing in the app writes that key. When it is unset the menu reads "Set the path to crate in the settings", a window that does not exist. The sitting set the path, and moved it to the development checkout's `crate` once U1039 landed, with `defaults write` from a terminal.

**Measured cost.** Driven at the sitting: the unset and the wrong path states each read right in the menu, and the only way to answer them was a terminal command. A person without one cannot point the app at `crate` at all.

**Closes when:** the app offers a settings window, or a menu item, that sets and checks the crate path, and the unset line names what it opens. Ledger only: a setup step a terminal still answers, below the board bar.
