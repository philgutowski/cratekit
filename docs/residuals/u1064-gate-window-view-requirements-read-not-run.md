---
title: The gate window's view only requirements, Apply in view, Details closed and capital labels, are held by reading alone
found: at the review of #1352, U1064, 2026-12-03.
issue: no
---

**The mechanism.** U1064 keeps the answer buttons in `AnswerBar` below the `ScrollView` in `app/Sources/CratekitBar/GateView.swift`, opens Details with `@State detailsShown = false`, and labels each button `option.capitalized`. The `CratekitBar` target has no test target and SwiftUI is never rendered in the App workflow, so moving the bar back inside the scroll, opening Details by default or dropping the capitals fails no test. What the bar offers and what Return answers are in `CrateEngine` (`offeredOptions`, `defaultOption`) and are tested.

**Measured cost.** Not driven; the round one review named it from the code. Nothing on screen has regressed, and the attended reading the card's verification asks for is where a person sees it.

**Closes when:** the app grows a view test (a rendered snapshot or an accessibility read of the gate window on the macOS runner), or the window's layout moves into a tested type. Ledger only.
